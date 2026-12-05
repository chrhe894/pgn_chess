"""Validering och förminskning av uppladdade blankettbilder."""

import io

from PIL import Image, ImageOps, UnidentifiedImageError

Image.MAX_IMAGE_PIXELS = 60_000_000  # skydd mot dekompressionsbomber

MAX_FILES = 4
MAX_BYTES = 10 * 1024 * 1024
MAX_EDGE = 2200
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}


class ImageError(ValueError):
    pass


def prepare(data: bytes, name: str = "bild") -> bytes:
    """Kontrollerar att filen är en riktig bild och returnerar en JPEG som är rättvänd och högst MAX_EDGE px."""
    if len(data) > MAX_BYTES:
        raise ImageError(f"{name}: filen är större än {MAX_BYTES // (1024 * 1024)} MB.")
    try:
        with Image.open(io.BytesIO(data)) as img:
            if img.format not in ALLOWED_FORMATS:
                raise ImageError(f"{name}: filformatet stöds inte. Använd JPG, PNG eller WebP.")
            img = ImageOps.exif_transpose(img)
            img = img.convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ImageError(f"{name}: filen är ingen läsbar bild.") from None
    img.thumbnail((MAX_EDGE, MAX_EDGE))
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=88)
    return out.getvalue()
