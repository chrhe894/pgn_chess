"""Lagring av blankettbilder i Cloudinary (valfritt)."""

import io
import logging
import os

log = logging.getLogger("pgn_chess.storage")


def enabled() -> bool:
    return all(os.environ.get(k) for k in
               ("CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET"))


def save(jpeg: bytes) -> str | None:
    """Laddar upp bilden och returnerar dess URL, eller None om lagring inte är konfigurerad eller misslyckas."""
    if not enabled():
        return None
    try:
        import cloudinary
        import cloudinary.uploader

        cloudinary.config(
            cloud_name=os.environ["CLOUDINARY_CLOUD_NAME"],
            api_key=os.environ["CLOUDINARY_API_KEY"],
            api_secret=os.environ["CLOUDINARY_API_SECRET"],
            secure=True,
        )
        result = cloudinary.uploader.upload(
            io.BytesIO(jpeg),
            folder=os.environ.get("CLOUDINARY_FOLDER", "pgn-chess"),
            resource_type="image",
        )
        return result.get("secure_url")
    except Exception:  # lagringen får inte stoppa tolkningen
        log.exception("Cloudinary-uppladdning misslyckades")
        return None
