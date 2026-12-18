# PhotoSelect

Review a folder of photos in your browser. **Select** copies the original into
`selected_photos/` next to the source files. **Skip** leaves it alone. Both
advance to the next photo, and **Undo** walks back through your decisions.

## Install and run

Use Python 3.10 or later on Linux, macOS or Windows. In a virtual environment,
install the included wheel or build from this checkout:

```sh
python -m pip install dist/photoselect-1.0.0-py3-none-any.whl
# Or, from the repository root:
python -m pip install .
```

```sh
photoselect
photoselect --dir ./photos
photoselect --dir /home/user/Pictures
photoselect --dir "C:\Users\Alex\My Pictures" --port 8080
photoselect --help
```

`python -m photoselect` works too. The default is the current working directory.
PhotoSelect starts on `127.0.0.1:5000` and opens your default browser. If the
port is busy, it chooses a free one. Use `--port 0` to always pick a free port.
If no window opens, follow the URL printed in the terminal. Stop with **Ctrl+C**.

The app uses local files and bundled web assets. No internet connection is
needed at runtime. To install offline, first download dependencies on a machine
with the same OS, architecture and Python version:

```sh
python -m pip download --only-binary=:all: -d wheels dist/photoselect-1.0.0-py3-none-any.whl
```

Copy `wheels/` to the offline machine and run
`python -m pip install --no-index --find-links wheels photoselect`.

## Reviewing

| Control | Shortcut |
| --- | --- |
| Select | Right arrow |
| Skip | Left arrow |
| Undo | Ctrl+Z or Backspace |
| Toggle fullscreen | F |
| Exit fullscreen | Escape |

PhotoSelect scans the folder once, in natural filename order (`2` before `10`).
It ignores subfolders, including `selected_photos`, and symbolic links. Restart
to rescan. All tabs share one review; reload a stale tab to catch up. History
and counts last until the server stops. Copies persist.

* The first selection creates `selected_photos/`. Copies keep their names,
  original bytes and embedded metadata. Exclusive creation, chunked copying and
  `shutil.copystat` preserve filesystem metadata where possible without opening
  an existing file for overwrite.
* An identical file with the same name counts as selected without making
  another copy. Undo leaves it in place. Different content blocks selection;
  skip the image or resolve the conflict before retrying.
* Undo checks the identity, size and timestamps of a copy before removing it.
  A changed or missing copy stops undo without changing the counts. Avoid
  editing the source and destination folders during a review.

## Formats and memory

JPEG, PNG, WebP, GIF, BMP, AVIF and SVG use the browser where possible.
SVG is served with a sandbox policy. TIFF and other Pillow formats get
on-demand previews. For optional formats, install the matching extras from
this checkout (availability depends on platform and Python version):

```sh
python -m pip install ".[heif]"      # HEIC / HEIF via pillow-heif
python -m pip install ".[raw]"       # camera previews via rawpy / LibRaw
```

RAW review uses the embedded thumbnail, when available, for formats including
CR2, CR3, NEF, DNG, RAF and ARW. The displayed resolution is the embedded
preview's for RAW and the browser's intrinsic size for SVG. Unsupported,
missing or corrupt images can be skipped.

The index contains filenames, not decoded images. Only the current preview
is requested. Large raster previews are reduced to a 3072-pixel longest edge;
converted animations and multi-page images show a single frame. Raster previews
are limited to 64 megapixels, 65,535 pixels per side and 512 MiB input;
SVG files are limited to 4 MiB. Limits apply to previewing, not copying.
No preview files are written. The browser releases the previous object URL
on each switch. Memory for a single decode depends on its size and codec.

## Development

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
python -m pip wheel --no-deps . -w dist
```

See [benchmark results and methodology](BENCHMARKS.md). Licensed under
the [BSD 3-Clause License](LICENSE).
