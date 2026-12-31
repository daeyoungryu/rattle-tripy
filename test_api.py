"""Differential tests and repeatable end-to-end timings."""
import rattle_tripy as api
import math
import tripy
from collections import deque

native = api.triangulate
SIZES = (8, 512, 1024)


def inputs(n):
    pts = []
    for i in range(n):
        angle = i*math.tau/n
        r = 500000 if i%2 else 850000
        pts.append((round(math.cos(angle)*r), round(math.sin(angle)*r)))
    return (pts,)


def reference(points):
    return tripy.earclip(points)


def cross(p, q, r):
    return (q[0]-p[0])*(r[1]-p[1]) - (q[1]-p[1])*(r[0]-p[0])


def area(points):
    return sum(p[0]*q[1]-q[0]*p[1] for p,q in zip(points, points[1:]+points[:1]))


def specialized(points):
    ring = points[:] if area(points) > 0 else points[::-1]

    def acceptable(i):
        a, b, c = ring[i-1], ring[i], ring[(i+1)%len(ring)]
        if cross(a, b, c) <= 0:
            return False
        xmin, _, xmax = sorted((a[0], b[0], c[0]))
        ymin, _, ymax = sorted((a[1], b[1], c[1]))
        for p in ring:
            if xmin <= p[0] <= xmax and ymin <= p[1] <= ymax and p not in (a,b,c):
                if cross(a,b,p) >= 0 and cross(b,c,p) >= 0 and cross(c,a,p) >= 0:
                    return False
        return True

    queue = deque(v for i,v in enumerate(ring) if acceptable(i))
    triangles = []
    while len(ring) > 2:
        b = queue.popleft()
        i = ring.index(b)
        a, c = ring[i-1], ring[(i+1)%len(ring)]
        triangles.append((a,b,c))
        ring.pop(i)
        if len(ring) > 3:
            for p in (a,c):
                if acceptable(ring.index(p)):
                    if p not in queue:
                        queue.append(p)
                elif p in queue:
                    queue.remove(p)
    return triangles


def checks():
    for points in [[(0,0),(2,1),(0,2)], [(0,0),(6,0),(6,4),(3,1),(0,4)],
                   [(0,0),(3,0),(3,3),(0,3)], *(inputs(i)[0] for i in (6,12,32,64))]:
        for ring in (points, points[::-1]):
            result = native(ring)
            assert result == reference(ring) == specialized(ring)
            assert sum(cross(*t) for t in result) == abs(area(ring))
    for bad in [[], [(0,0),(1,0),(2,0)], [(0,0),(2,2),(0,2),(2,0)],
                [(0,0),(1,0),(2,3),(0,0)], [(0,0),(2,0),(2,1000001)]]:
        try:
            native(bad)
        except ValueError:
            continue
        raise AssertionError('invalid ring accepted')


import hashlib
import json
from pathlib import Path
import platform
import re
from statistics import median
import subprocess
import sys
import tempfile
from time import perf_counter_ns


def rust_runner(directory):
    src = Path(__file__).with_name('main.rt').read_text()
    rs = Path(directory) / 'main.rs'
    exe = Path(directory) / 'worker'
    rs.write_text('\n'.join(line for line in src.splitlines()
                            if not re.match(r'\s*(#!\[dialect\(|#\[total\]|ensures \{)', line)) + '\n')
    subprocess.run(['rustc', '--edition=2021', '-C', 'opt-level=3',
                    '-C', 'target-feature=+avx2', str(rs), '-o', str(exe)], check=True)

    def invoke(payload):
        run = subprocess.run([str(exe)], input=payload, capture_output=True, timeout=60)
        if run.returncode == 2:
            raise ValueError('Invalid request')
        run.check_returncode()
        return run.stdout
    return invoke


def exercise(timed):
    if not __debug__:
        raise RuntimeError('Run without -O to keep assertions enabled')
    normal = api._execute
    report = {'python': platform.python_version(), 'platform': platform.system(),
              'machine': platform.machine(), 'rustc': subprocess.check_output(
                  ['rustc', '--version'], text=True).strip(), 'cases': []}
    with tempfile.TemporaryDirectory() as tmp:
        rust = rust_runner(tmp)
        try:
            for engine in (rust, normal):
                api._execute = engine
                checks()
                for b in (b'', b'\xff', b'\xff'*13):
                    try:
                        engine(b)
                    except ValueError:
                        continue
                    raise AssertionError('corrupt request accepted')
            for n in SIZES:
                data = inputs(n)
                want = reference(*data)
                calls = {'upstream': reference, 'python': specialized,
                         'rust': native, 'rattle': native}

                def run(key):
                    api._execute = rust if key == 'rust' else normal
                    fn = calls[key]
                    start = perf_counter_ns()
                    got = fn(*data)
                    elapsed = perf_counter_ns() - start
                    assert got == want, (n, key)
                    return elapsed

                for key in calls:
                    run(key)
                if not timed:
                    continue
                samples = {k: [] for k in calls}
                # Two rounds, two independent four-sample blocks per round.
                sequences = ('0132', '1203', '2310', '3021')
                for order in (sequences, sequences[::-1], sequences[::-1], sequences):
                    for sequence in order:
                        for i in sequence:
                            key = tuple(calls)[int(i)]
                            samples[key].append(run(key))
                med = {k: round(median(s)/1e6, 4) for k, s in samples.items()}
                baseline, worker = [], []
                for block in range(0, 16, 4):
                    t = {k: median(v[block:block+4]) for k, v in samples.items()}
                    baseline.append(min(t['python'], t['upstream']))
                    worker.append(t['rattle'])
                ratio = min(x/y for x, y in zip(baseline, worker))
                saved = min(x-y for x, y in zip(baseline, worker))
                report['cases'].append({
                    'size': n, 'ns': samples, 'medians_ms': med,
                    'output_sha256': hashlib.sha256(repr(want).encode()).hexdigest(),
                    'block_min_ratio': ratio, 'block_min_saved_ms': saved/1e6,
                    'pass': ratio >= 2 and saved >= 10_000_000})
        finally:
            api._execute = normal
    if timed:
        print(json.dumps(report))
    else:
        print('Both workers matched the reference and passed the edge cases.')


if __name__ == '__main__':
    exercise('--bench' in sys.argv)
