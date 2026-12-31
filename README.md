# rattle-tripy

Pass an unclosed boundary of 3 to 2,048 vertices, with no holes, intersections, repeated points or consecutive collinear vertices. Coordinates are integers from -1,000,000 to 1,000,000. Either winding is accepted. The result is an ordered list of counterclockwise triangles. Degenerate intermediate rings, failure to find a valid ear or an area mismatch raise ValueError.

The benchmark uses alternating radii and n vertices. Both compiled builds check input intersections and the total doubled area. Python controls operate directly on these valid rings. Their triangles must match in order, including all three vertices.

An earlier 512-vertex trial without the compiled bounding-box rejection missed the target in at least one block (minimum 1.73x). The results below measure the new implementation with that optimization, retaining the 512-vertex case and adding a larger ring.

## Quick start

~~~python
from rattle_tripy import triangulate

assert len(triangulate([(0, 0), (3, 0), (3, 2), (0, 2)])) == 2
~~~

## Install

Use Python 3.10+ on Linux x86-64 with AVX2. Source builds require the [pinned unofficial rattleup release](https://github.com/mikamika06/rattleup/releases/tag/rattle-3237c1496) on PATH. Verify SHA-256 of the Linux archive before extracting it:
`71fce15c5c67b74e81a5236d9e5d1a3018adb6ad7244cd82bafa6cd810b3d78f`.
Keep the bundled compiler, library and notices together. In a virtual environment, run:

~~~sh
python -m pip install .
~~~

The wheel packages its own worker and toolchain notices. Each nonempty call starts a process. Use trusted local inputs. Small jobs may be faster in Python.

## Scope of verification

The two postconditions prove comparison of the shifted area and the zero offset. The cross product, coordinate bounds, shift, ring validation and complete triangulation are outside the proof. The build uses `rattle-run --proved --release`. The rest of the algorithm, I/O and Python adapter are tested, not formally proved. This is a mixed Rust-dialect and Rattle-dialect implementation.

## Reproduce

The reference is [tripy 1.0.0](https://pypi.org/project/tripy/1.0.0/). This is an independent implementation of the documented subset, not a replacement for the entire upstream package. No upstream implementation or dataset is bundled.

From a clean checkout with Python 3.12 and rustc 1.90.0 on PATH, run:

~~~sh
python -m pip install '.[test]'
python -I test_api.py
python -I test_api.py --bench
~~~

The benchmark generates deterministic inputs before timing. Every call is checked against the upstream result. Both compiled paths include conversion, process launch, I/O and output construction. The Rust control uses the same kernel with dialect declarations and proof annotations removed. The test command prints raw nanosecond samples. Shared host timings vary.

## Measurements

Wall time in milliseconds on one shared Linux x86_64 host. Python 3.12.16, rustc 1.90.0 (1159e78c4 2025-09-14), Rattle 3237c1496. Each time is the median of 16 calls. The last columns show the minimum speedup and time saved across four blocks, using the faster of the two Python medians in each block.

| n | Upstream | Specialized Python | Rust | Rattle | Min speedup | Min saved (ms) |
|---:|---:|---:|---:|---:|---:|---:|
| 8 | 0.1453 | 0.0437 | 1.5985 | 0.8805 | 0.0323x | -1.234 |
| 512 | 978.5617 | 24.5841 | 5.4624 | 5.1092 | 2.7306x | 14.784 |
| 1024 | 3694.7696 | 85.2815 | 10.3785 | 9.4500 | 6.2984x | 70.854 |

The large-input target is at least 2x speedup and 10 ms saved in every block. Startup dominates small inputs. Differences between the two compiled builds on this host do not establish a general speed advantage for either language.
