# ImgSelect

**Review a folder of photos and videos in your browser and keep a copy of your favorites.**
Go left to skip, right to select, and undo as many decisions as you need.
Your originals stay exactly where they are.

ImgSelect runs locally on Linux, macOS, and Windows with Python 3.10 or later.
After installation, it works offline. No account, uploads, or cloud storage required.

[Quick start](#quick-start) · [Controls](#review-controls) · [Video playback](#video-playback) · [Image formats](#image-formats) · [CLI options](#command-line-options)

## Quick start

Install [ImgSelect from PyPI](https://pypi.org/project/imgselect/) in a Python
environment, then open a terminal in the folder containing your photos or videos:

```sh
python -m pip install imgselect
imgselect
```

Your default browser opens the first file. Click **Select** to save a copy or
**Skip** to move on. If the browser doesn't open, use the local URL printed in
the terminal. Leave the terminal open while you review.

To review a different folder, pass its path directly. Quote paths with spaces:

```sh
# Relative to the current directory
imgselect --dir ./photos

# Linux or macOS
imgselect --dir "$HOME/Pictures/Summer Trip"

# Windows PowerShell, using a preferred port
imgselect --dir "C:\Users\Alex\Pictures\Summer Trip" --port 8080
```

**Choose the folder that directly contains the images or videos.** ImgSelect skips
subfolders and symbolic links. It scans once at startup and sorts filenames
naturally, so `photo2.jpg` appears before `photo10.jpg`.

## Review controls

The preview shows the filename, resolution, and file size. The progress bar
and counters track how many files you've reviewed, selected, and skipped.

| Control | Keyboard shortcut | What happens |
| --- | --- | --- |
| **Skip** (left) | `←` | Leave the file alone and show the next file. |
| **Select** (right) | `→` | Copy the original to `selected_photos/` and advance. |
| **Undo** (bottom center) | `Ctrl+Z` or `Backspace` | Return to the previous file and reverse your last decision. Repeat to go back further. |
| **Fullscreen** (top right) | `F` | Toggle fullscreen. Press `Esc` to exit. |

After the last file, the summary shows your totals and the destination path.
You can still **Undo** from this screen. Press `Ctrl+C` in the terminal to
stop ImgSelect. Your copies remain on disk; the counters and undo history
last only for the current session.

## Where your picks go

The first selection creates `selected_photos/` inside the folder you opened.
For example, if you select `IMG_002.jpg` and skip the other two photos:

```text
Summer Trip/
├── IMG_001.jpg
├── IMG_002.jpg
├── IMG_003.jpg
└── selected_photos/
    └── IMG_002.jpg
```

ImgSelect copies the **original file**, even when the preview is resized or
converted. The filename, extension, and embedded metadata stay intact.
Filesystem timestamps and permissions are preserved where possible.

| If… | ImgSelect… |
| --- | --- |
| An identical file already exists under that name | Counts it as selected without creating a duplicate. Undo leaves the existing file alone. |
| A different file has the same name | Stops on the current photo so you can resolve the conflict or skip it. Nothing is overwritten. |
| You undo a selection | Removes only the copy created by that action. |
| The copy was changed or removed outside ImgSelect | Stops undo and keeps the review counts unchanged. |

## Video playback

Videos start muted, play once, and stop on the last frame until you select
or skip. Use the player controls to unmute, pause, or replay.

ImgSelect recognizes MP4, MOV, WebM, MKV, AVI, WMV, MTS, and other video
extensions listed in `src/photoselect/scanner.py`. If the browser can't play
a file directly, ImgSelect uses FFmpeg (via `imageio-ffmpeg`) to stream a
WebM preview locally. Converted previews may have limited seeking. Codec
support varies, and damaged or encrypted files may have no preview.
Selecting a video always copies the original to `selected_photos/`.

## Image formats

| Format | Preview support |
| --- | --- |
| JPEG, PNG, WebP, GIF, BMP, AVIF, SVG | Displayed directly in the browser where supported. |
| TIFF and other supported raster formats | Converted on demand using Pillow. |
| HEIC / HEIF | Install `imgselect[heif]` for `pillow-heif` support. |
| Camera RAW, including CR2, CR3, NEF, DNG, RAF, and ARW | Install `imgselect[raw]` to read embedded previews with `rawpy`. Availability depends on the camera and file. |

To install both optional format plugins:

```sh
python -m pip install "imgselect[heif,raw]"
```

RAW resolution refers to the embedded preview. Converted animations and
multi-page images show one frame. If a preview is unavailable, you can still
skip the file and continue reviewing.

### Large collections

ImgSelect indexes filenames and requests one preview at a time. It doesn't
build a thumbnail library or write temporary previews to disk. In a
[10,000-image JPEG benchmark](https://github.com/spy1345a/ImgSelect/blob/main/BENCHMARKS.md),
the server peaked at **43.3 MiB of RAM**. This measurement excludes browser
memory and uses a cached JPEG; larger images and format conversions can use more.

Large raster previews are resized to a maximum long edge of 3,072 pixels.
Preview limits are 64 megapixels, 65,535 pixels per side, and 512 MiB per
raster file, or 4 MiB for SVG. These limits don't change what gets copied.

## Offline installation

On a connected computer with the same operating system, architecture, and
Python version as the offline computer, download ImgSelect and its dependencies:

```sh
python -m pip download --only-binary=:all: --dest wheels imgselect
```

Copy the `wheels/` folder to the offline computer. From its parent directory, run:

```sh
python -m pip install --no-index --find-links wheels imgselect
```

## Troubleshooting

- **No images or videos found?** Point `--dir` at the folder containing the files, not
  its parent. Restart ImgSelect to pick up files added after the scan.
- **Browser didn't open?** Use the exact `http://127.0.0.1:…` address printed
  in the terminal. If the preferred port was busy, the actual port will differ.
- **Review changed in another tab?** All tabs share one session. Reload the
  page to see the current photo and counts.
- **Can't save a selection?** Check that you can write to the source folder
  and `selected_photos/`, and that the destination has enough free space.

## Development

From the [repository](https://github.com/spy1345a/ImgSelect) root, install
an editable copy, run the tests, and build a wheel:

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
python -m pip wheel --no-deps . -w dist
```

Licensed under the [BSD 3-Clause License](https://github.com/spy1345a/ImgSelect/blob/main/LICENSE).

## Command-line options

```text
imgselect [--dir PATH] [--port PORT] [--help] [--version]
```

| Option | Default | What it does | Example |
| --- | --- | --- | --- |
| `--dir PATH` | Current working directory | Review images and videos directly inside an absolute or relative folder path. | `imgselect --dir "./Summer Trip"` |
| `--port PORT` | `5000` | Request a local port on `127.0.0.1`. Accepts `0`–`65535`. Use `0` to pick a free port automatically. A busy port also triggers automatic selection. | `imgselect --port 8080` |
| `-h`, `--help` | — | Print usage and all available options, then exit without starting the server. | `imgselect --help` |
| `--version` | — | Print the installed ImgSelect version and exit without starting the server. | `imgselect --version` |
