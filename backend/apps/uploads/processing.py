"""B16 étape 3 — traitement d'une image par le worker : type réel, métadonnées lues puis retirées,
1 600 px au plus en WebP, miniature de 320 px, empreinte perceptuelle de 64 bits (B8)."""

from dataclasses import dataclass
from datetime import datetime
from io import BytesIO
from typing import Any
from zoneinfo import ZoneInfo

import imagehash
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_SIDE = 1600
THUMB_SIDE = 320
WEBP_QUALITY = 82
# Garde contre les images piégées (« bombes de décompression ») : 40 mégapixels au plus.
MAX_PIXELS = 40_000_000
FORMATS = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}
# Les appareils écrivent l'heure locale sans fuseau : on la lit à l'heure de Niamey.
NIAMEY = ZoneInfo("Africa/Niamey")
EXIF_IFD, GPS_IFD = 0x8769, 0x8825
DATE_TIME_ORIGINAL, DATE_TIME = 36867, 306


class MediaRejected(Exception):
    """Le fichier est refusé ; `code` est stable et traduit à l'affichage."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class ProcessedImage:
    data: bytes
    thumb: bytes
    width: int
    height: int
    phash: str
    taken_at: datetime | None
    location: tuple[float, float] | None  # (lat, lng)


def _taken_at(exif: Image.Exif) -> datetime | None:
    raw = exif.get_ifd(EXIF_IFD).get(DATE_TIME_ORIGINAL) or exif.get(DATE_TIME)
    if not isinstance(raw, str):
        return None
    try:
        return datetime.strptime(raw.strip()[:19], "%Y:%m:%d %H:%M:%S").replace(tzinfo=NIAMEY)
    except ValueError:
        return None


def _degrees(value: Any) -> float:
    hours, minutes, seconds = (float(part) for part in value)
    return hours + minutes / 60 + seconds / 3600


def _location(exif: Image.Exif) -> tuple[float, float] | None:
    gps = exif.get_ifd(GPS_IFD)
    try:
        lat = _degrees(gps[2]) * (-1 if gps.get(1) == "S" else 1)
        lng = _degrees(gps[4]) * (-1 if gps.get(3) == "W" else 1)
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lng <= 180) or (lat, lng) == (0.0, 0.0):
        return None
    return round(lat, 6), round(lng, 6)


def _webp(image: Image.Image, side: int) -> tuple[bytes, int, int]:
    copy = image.copy()
    copy.thumbnail((side, side), Image.Resampling.LANCZOS)
    buffer = BytesIO()
    # Aucune métadonnée n'est recopiée : ni position, ni appareil, ni heure.
    copy.save(buffer, "WEBP", quality=WEBP_QUALITY, method=4)
    return buffer.getvalue(), copy.width, copy.height


def process_image(raw: bytes, declared_mime: str) -> ProcessedImage:
    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    try:
        with Image.open(BytesIO(raw)) as probe:
            probe.verify()
        image: Image.Image = Image.open(BytesIO(raw))
        image.load()
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError):
        raise MediaRejected("FILE_INVALID") from None
    if image.format != FORMATS.get(declared_mime):
        raise MediaRejected("FILE_INVALID")
    exif = image.getexif()
    taken_at, location = _taken_at(exif), _location(exif)
    # Redresser selon l'orientation de l'appareil avant d'oublier les métadonnées.
    image = ImageOps.exif_transpose(image)
    has_alpha = image.mode in ("RGBA", "LA") or "transparency" in image.info
    image = image.convert("RGBA" if has_alpha else "RGB")
    data, width, height = _webp(image, MAX_SIDE)
    thumb, _width, _height = _webp(image, THUMB_SIDE)
    return ProcessedImage(
        data=data,
        thumb=thumb,
        width=width,
        height=height,
        phash=str(imagehash.phash(image)),
        taken_at=taken_at,
        location=location,
    )


def check_pdf(raw: bytes) -> None:
    """Devis et factures (étape 11) : un vrai PDF, rien d'autre."""
    if not raw.startswith(b"%PDF-"):
        raise MediaRejected("FILE_INVALID")
