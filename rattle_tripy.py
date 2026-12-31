"""Ear-clipping triangulation of simple integer polygons with area checks."""
import subprocess
from pathlib import Path


def _execute(payload):
    binary = Path(__file__).with_name('_rattle_tripy_data') / 'worker'
    if not binary.is_file():
        raise RuntimeError('Build and install the package before using the worker')
    reply = subprocess.run([str(binary)], input=payload, capture_output=True, timeout=60)
    if reply.returncode == 2:
        raise ValueError('Input violates the worker contract')
    if reply.returncode:
        raise RuntimeError(f'Worker failed with exit status {reply.returncode}')
    return reply.stdout

from itertools import chain
import struct


def triangulate(vertices):
    '''Triangulate a simple unclosed ring of integer pairs.'''
    if type(vertices) not in (list, tuple) or not 3 <= len(vertices) <= 2048:
        raise ValueError('Expected 3 through 2048 vertices')
    if any(type(p) not in (list, tuple) or len(p) != 2 for p in vertices):
        raise ValueError('Expected coordinate pairs')
    flat = list(chain.from_iterable(vertices))
    if any(type(v) is not int or abs(v) > 1_000_000 for v in flat):
        raise ValueError('Expected integers of magnitude up to 1,000,000')
    result = _execute(struct.pack(f'<{len(flat)}i', *flat))
    if len(result) != 24*(len(vertices)-2):
        raise RuntimeError('Incorrect triangle count')
    return [((x, y), (a, b), (c, d)) for x,y,a,b,c,d in struct.iter_unpack('<6i', result)]
