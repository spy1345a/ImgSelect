# ImgSelect

Review photos and videos in your browser. Press **← to skip** or **→ to select**.
ImgSelect copies your picks to `selected_photos/` in the same folder and leaves
the originals untouched. Everything runs locally and works offline after setup.

## Quick start

Requires Python 3.10+ on Linux, macOS, or Windows.

```sh
python -m pip install -U imgselect
imgselect --dir "./Summer Trip"
```

Video support requires **0.2.0 or later**. To install directly from this
repository, run `python -m pip install .` in the project root.

Run `imgselect` without `--dir` to review the current folder. ImgSelect skips
subfolders and symbolic links. If your browser doesn't open, use the local URL
printed in the terminal. Press `Ctrl+C` in the terminal to stop.

## Controls

| Key | Action |
| --- | --- |
| `←` | Skip to the next file |
| `→` | Copy the original and advance |
| `Ctrl+Z` or `Backspace` | Undo the last decision |
| `F` / `Esc` | Toggle fullscreen / exit fullscreen |

ImgSelect never overwrites existing files. Undo removes only the copy created
by that selection. Undo history lasts until you stop the app.

## Previews

**Videos** start muted, play once, and stop on the last frame until you choose.
Use the player controls to unmute, pause, or replay. ImgSelect supports MP4,
MOV, WebM, MKV, AVI, and more. If the browser can't play a video directly,
FFmpeg converts the preview locally. Codec support and seeking may vary.

**Images** include JPEG, PNG, WebP, GIF, TIFF, AVIF, and SVG. For HEIC, HEIF,
and embedded camera RAW previews, install the optional plugins:

```sh
python -m pip install "imgselect[heif,raw]"
```

[PyPI](https://pypi.org/project/imgselect/) · [Benchmarks](BENCHMARKS.md) · [BSD 3-Clause License](LICENSE)
