"""Bilder (f.eks. et bilde av en side i læreboka) som Claude leser selv.

Bildet skaleres ned til høyst MAX_SIDE piksler på den lengste siden før det
sendes. Det er nok til å lese tekst, og Claude regner pris etter antall
piksler, så et mobilbilde på 4032 × 3024 ville kostet mange ganger mer uten
å bli lettere å lese. Mobilbilder snus også riktig vei (EXIF-retningen).
"""

import io
from dataclasses import dataclass

from PIL import Image, ImageOps, UnidentifiedImageError

MEDIA_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif",
               ".webp": "image/webp"}
MAX_SIDE = 1568
MAX_BYTES = 4_000_000  # API-et tar høyst 5 MB per bilde, så vi holder god avstand
TOKENS_PER_IMAGE = 1600  # anslag for et bilde på 1568 piksler, til kostnadsanslaget


class ImageError(ValueError):
    """Bildet kan ikke leses. Meldingen kan vises til brukeren."""


@dataclass(frozen=True)
class PreparedImage:
    data: bytes
    media_type: str
    width: int  # størrelsen på originalen
    height: int


def prepare_image(data: bytes) -> PreparedImage:
    """Bildet klart til å sendes: riktig vei, høyst MAX_SIDE piksler og under MAX_BYTES.

    Et lite PNG-, JPEG-, GIF- eller WebP-bilde sendes som det er. Ellers lagres
    det på nytt som JPEG (eller PNG hvis det har gjennomsiktighet).
    """
    try:
        with Image.open(io.BytesIO(data)) as original:
            width, height = original.size
            fmt = original.format
            upright = original.getexif().get(0x0112, 1) == 1  # EXIF-retning 1 = riktig vei allerede
            fits = max(width, height) <= MAX_SIDE and len(data) <= MAX_BYTES
            if fits and upright and fmt in ("PNG", "JPEG", "GIF", "WEBP"):
                return PreparedImage(data, f"image/{fmt.lower()}", width, height)
            image = ImageOps.exif_transpose(original)  # mobilbilder lagres ofte på siden
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as error:
        raise ImageError(f"Kunne ikke lese bildet: {error}") from None

    image.thumbnail((MAX_SIDE, MAX_SIDE))  # beholder forholdet mellom bredde og høyde
    buffer = io.BytesIO()
    has_alpha = image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info)
    if has_alpha:  # JPEG har ikke gjennomsiktighet
        image.save(buffer, format="PNG", optimize=True)
        media_type = "image/png"
    else:
        image.convert("RGB").save(buffer, format="JPEG", quality=85)
        media_type = "image/jpeg"
    return PreparedImage(buffer.getvalue(), media_type, width, height)
