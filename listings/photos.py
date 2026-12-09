"""Pemrosesan foto upload dari aplikasi mobile.

Foto disimpan di database (bukan di disk server) karena deploy PWS memakai git push,
sehingga file di disk bisa hilang saat redeploy. Supaya database tetap kecil dan privasi
penjual terjaga, setiap foto diperkecil dan disimpan ulang tanpa metadata (EXIF/GPS).
"""

from io import BytesIO

from django.conf import settings
from django.urls import reverse
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 40_000_000
MAX_SIDE = 1600
JPEG_QUALITY = 85
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}


class PhotoError(Exception):
    """Pesan untuk field `image` (dibalas 400 oleh API)."""


def process_upload(upload):
    """Validasi file upload lalu kembalikan (bytes JPEG, lebar, tinggi)."""
    if upload is None:
        raise PhotoError("Pilih foto untuk diunggah.")
    if upload.size > MAX_UPLOAD_BYTES:
        raise PhotoError("Ukuran foto maksimal 5 MB.")

    data = upload.read()
    try:
        with Image.open(BytesIO(data)) as probe:
            image_format = probe.format
            width, height = probe.size
            probe.verify()  # cek file rusak/terpotong tanpa memuat seluruh piksel
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        raise PhotoError("File bukan gambar yang valid.")

    if image_format not in ALLOWED_FORMATS:
        raise PhotoError("Format foto harus JPG, PNG, atau WebP.")
    if width * height > MAX_PIXELS:
        raise PhotoError("Resolusi foto terlalu besar.")

    try:
        with Image.open(BytesIO(data)) as image:
            image = ImageOps.exif_transpose(image)  # ikuti orientasi kamera sebelum EXIF dibuang
            if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
                rgba = image.convert("RGBA")
                background = Image.new("RGB", rgba.size, (255, 255, 255))
                background.paste(rgba, mask=rgba.getchannel("A"))
                image = background
            elif image.mode != "RGB":
                image = image.convert("RGB")
            image.thumbnail((MAX_SIDE, MAX_SIDE))
            output = BytesIO()
            # Tanpa argumen exif, metadata asli (termasuk lokasi GPS) tidak ikut tersimpan.
            image.save(output, "JPEG", quality=JPEG_QUALITY, optimize=True)
            return output.getvalue(), image.width, image.height
    except (OSError, ValueError, Image.DecompressionBombError):
        raise PhotoError("File bukan gambar yang valid.")


def photo_url(request, photo):
    """URL absolut foto. Di PWS (di belakang proxy) paksa https karena Android menolak gambar http."""
    path = reverse("listings_api:photo", args=[photo.pk])
    url = request.build_absolute_uri(path)
    if getattr(settings, "PRODUCTION", False) and url.startswith("http://"):
        url = "https://" + url[len("http://"):]
    return url
