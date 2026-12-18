from io import BytesIO

from flask import send_file
from PIL import Image, ImageOps

from .scanner import RAW, checked_stat

MAX_PIXELS = 64_000_000
MAX_EDGE = 3072
DIRECT = {"JPEG", "PNG", "GIF", "WEBP", "BMP", "AVIF"}
RASTER = sorted(DIRECT | {"TIFF", "ICO", "PPM", "TGA", "JPEG2000", "QOI"})


def raw_thumbnail(path):
    import rawpy

    with rawpy.imread(str(path)) as raw:
        thumb = raw.extract_thumb()
        if thumb.format == rawpy.ThumbFormat.JPEG:
            return Image.open(BytesIO(thumb.data), formats=["JPEG"])
        return Image.fromarray(thumb.data)


def preview(path):
    info = checked_stat(path)
    suffix = path.suffix.lower()
    if suffix == ".svg":
        if info.st_size > 4 * 1024**2:
            raise ValueError("SVG too large")
        return send_file(path, mimetype="image/svg+xml")
    if info.st_size > 512 * 1024**2:
        raise ValueError("File too large")
    is_raw = suffix in RAW
    if is_raw:
        opened = raw_thumbnail(path)
    elif suffix in {".heic", ".heif"}:
        from pillow_heif import HeifImageFile

        opened = HeifImageFile(path)
    else:
        opened = Image.open(path, formats=RASTER)
    with opened as image:
        width, height = image.size
        if width * height > MAX_PIXELS or max(image.size) > 65535:
            raise ValueError("Image too large")
        if image.getexif().get(274) in (5, 6, 7, 8):
            width, height = height, width
        if (not is_raw and image.format in DIRECT and max(image.size) <= MAX_EDGE
                and info.st_size <= 16 * 1024**2):
            response = send_file(path, mimetype=Image.MIME[image.format])
        else:
            image.thumbnail((MAX_EDGE, MAX_EDGE))
            ImageOps.exif_transpose(image, in_place=True)
            data = BytesIO()
            if image.has_transparency_data:
                image.save(data, "PNG")
                mime = "image/png"
            else:
                with image.convert("RGB") as rgb:
                    rgb.save(data, "JPEG", quality=90)
                mime = "image/jpeg"
            data.seek(0)
            response = send_file(data, mimetype=mime)
        response.headers["X-Resolution"] = f"{width}x{height}"
        return response
