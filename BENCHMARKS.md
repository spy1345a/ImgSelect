# PhotoSelect benchmarks

Linux x86-64, CPython 3.12.16, Flask 3.1.3, Werkzeug 3.1.9, Pillow 13.0.0.
Each row is one complete review in a fresh server process.

| Images | Startup (ms) | Idle (MiB) | Peak (MiB) | Median switch (ms) | Growth (MiB) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 1124.627 | 36.168 | 46.473 | 7.617 | 0.000 |
| 1,000 | 709.958 | 34.078 | 38.805 | 7.506 | 0.375 |
| 10,000 | 817.264 | 36.590 | 43.297 | 7.452 | 3.199 |

## Workload

`tests/benchmark.py` creates 100, 1,000 and 10,000 real directory entries
using hard links to one solid-color 1920 × 1080 JPEG. Each request goes through
the loopback HTTP server. The client fetches the first image, skips every
image in order and reads each subsequent preview in full. It checks the final
skip count. Fixture creation is outside the timing window.

* **Startup:** elapsed from spawning `python -m photoselect` through receipt of
  the index HTML, including imports, scan, sort and server startup.
* **Idle:** server resident memory after serving the index, before previewing.
* **Peak:** Linux `VmHWM` for the server process, including startup.
* **Switch:** median elapsed time for the skip POST plus the next preview GET.
  The final skip has no next image and is excluded.
* **Growth:** final server RSS minus RSS after the first preview. Includes
  action history and any memory retained by Python's allocator.

These results measure the direct JPEG path with cached file data. They exclude
browser memory, image decoding and painting in the browser, user input delays,
copying selections and conversion of large or non-native formats. The browser
launcher is set to `/bin/true`. This workload tests index and review overhead;
varied photographs and slower storage can take longer.

## Reproduce on Linux

From the repository root in a fresh virtual environment:

```sh
python -m pip install dist/photoselect-1.0.0-py3-none-any.whl psutil
python tests/benchmark.py
```
