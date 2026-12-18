import os
import re
import stat
from pathlib import Path

RAW = set(".arw .cr2 .cr3 .dng .nef .nrw .orf .pef .raf .rw2 .srw .3fr .raw".split())
FORMATS = RAW | set(
    ".jpg .jpeg .jpe .jfif .png .apng .webp .gif .bmp .tif .tiff "
    ".heif .heic .avif .svg .ico .ppm .pgm .pbm .tga .jp2 .j2k .qoi".split()
)


def checked_stat(path: Path, *, directory=False):
    info = path.lstat()
    expected = stat.S_ISDIR if directory else stat.S_ISREG
    if not expected(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise OSError(f"Unsafe file or folder: {path.name}")
    return info


def natural_key(name):
    parts = re.split(r"([0-9]+)", name.casefold())
    return [int(p) if i % 2 else p for i, p in enumerate(parts)], name


def scan(directory):
    names = []
    with os.scandir(directory) as entries:
        for entry in entries:
            if os.path.splitext(entry.name)[1].lower() in FORMATS:
                try:
                    if entry.is_file(follow_symlinks=False):
                        names.append(entry.name)
                except OSError:
                    continue
    return sorted(names, key=natural_key)
