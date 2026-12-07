from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from PIL import Image

from listings.models import Listing, ListingPhoto
from listings.test_api import valid_payload
from listings.test_detail import make_user

UPLOAD_URL = reverse("listings_api:photo_upload")


def image_file(name="foto.jpg", fmt="JPEG", size=(800, 600), mode="RGB", exif=None):
    buffer = BytesIO()
    image = Image.new(mode, size, (200, 80, 40) if mode == "RGB" else None)
    kwargs = {"exif": exif} if exif is not None else {}
    image.save(buffer, fmt, **kwargs)
    content_type = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp", "GIF": "image/gif"}[fmt]
    return SimpleUploadedFile(name, buffer.getvalue(), content_type=content_type)


class PhotoUploadAPITests(TestCase):
    def setUp(self):
        self.member = make_user("sari", "Sari Wulan")

    def upload(self, file):
        return self.client.post(UPLOAD_URL, {"image": file})

    def test_guest_and_incomplete_profile_cannot_upload(self):
        self.assertEqual(self.upload(image_file()).status_code, 403)
        self.client.force_login(make_user("baru"))  # belum punya profil
        self.assertEqual(self.upload(image_file()).status_code, 403)
        self.assertFalse(ListingPhoto.objects.exists())

    def test_member_uploads_jpeg_and_gets_a_url(self):
        self.client.force_login(self.member)
        response = self.upload(image_file())
        self.assertEqual(response.status_code, 201)
        data = response.json()
        photo = ListingPhoto.objects.get()
        self.assertEqual(data["id"], str(photo.pk))
        self.assertEqual(data["url"], f"http://testserver/api/v1/listings/photos/{photo.pk}/")
        self.assertEqual((data["width"], data["height"]), (800, 600))
        self.assertEqual(photo.uploader, self.member)
        self.assertEqual(data["size"], len(bytes(photo.content)))

    def test_png_and_webp_are_converted_to_jpeg(self):
        self.client.force_login(self.member)
        for file in (image_file("a.png", "PNG", mode="RGBA"), image_file("b.webp", "WEBP")):
            self.assertEqual(self.upload(file).status_code, 201)
        for photo in ListingPhoto.objects.all():
            self.assertEqual(Image.open(BytesIO(bytes(photo.content))).format, "JPEG")

    def test_large_photo_is_resized_to_1600_on_the_long_side(self):
        self.client.force_login(self.member)
        data = self.upload(image_file(size=(3200, 1600))).json()
        self.assertEqual((data["width"], data["height"]), (1600, 800))

    def test_exif_metadata_such_as_gps_is_removed(self):
        exif = Image.Exif()
        exif[0x010F] = "Kamera Rahasia"  # Make
        exif[0x8825] = {2: (6.0, 24.0, 0.0)}  # GPSInfo
        self.client.force_login(self.member)
        self.assertEqual(self.upload(image_file(exif=exif.tobytes())).status_code, 201)
        stored = Image.open(BytesIO(bytes(ListingPhoto.objects.get().content)))
        self.assertEqual(len(stored.getexif()), 0)

    def test_rejects_missing_non_image_gif_and_oversized_files(self):
        self.client.force_login(self.member)
        self.assertEqual(self.client.post(UPLOAD_URL, {}).json()["image"], ["Pilih foto untuk diunggah."])
        text = SimpleUploadedFile("catatan.jpg", b"bukan gambar", content_type="image/jpeg")
        self.assertEqual(self.upload(text).json()["image"], ["File bukan gambar yang valid."])
        gif = self.upload(image_file("anim.gif", "GIF", mode="P"))
        self.assertEqual(gif.status_code, 400)
        self.assertEqual(gif.json()["image"], ["Format foto harus JPG, PNG, atau WebP."])
        big = SimpleUploadedFile("besar.jpg", b"0" * (5 * 1024 * 1024 + 1), content_type="image/jpeg")
        self.assertEqual(self.upload(big).json()["image"], ["Ukuran foto maksimal 5 MB."])
        self.assertFalse(ListingPhoto.objects.exists())

    def test_upload_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.member)
        self.assertEqual(client.post(UPLOAD_URL, {"image": image_file()}).status_code, 403)

    @override_settings(PRODUCTION=True)
    def test_url_uses_https_in_production(self):
        self.client.force_login(self.member)
        url = self.upload(image_file()).json()["url"]
        self.assertTrue(url.startswith("https://testserver/api/v1/listings/photos/"))


PWS_HOST = "david-liman-pakelagi.pws.cs.ui.ac.id"


class PhotoServeAPITests(TestCase):
    def setUp(self):
        self.member = make_user("sari", "Sari Wulan")
        self.client.force_login(self.member)
        # Host PWS asli: host test bawaan ("testserver") tidak punya TLD, jadi ditolak URLValidator.
        self.data = self.client.post(UPLOAD_URL, {"image": image_file()}, HTTP_HOST=PWS_HOST).json()
        self.client.logout()

    def test_anyone_can_fetch_the_photo_with_long_cache(self):
        response = self.client.get(self.data["url"])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/jpeg")
        self.assertIn("immutable", response["Cache-Control"])
        self.assertEqual(Image.open(BytesIO(response.content)).size, (800, 600))

    def test_unknown_photo_is_404_and_post_is_not_allowed(self):
        missing = reverse("listings_api:photo", args=["00000000-0000-0000-0000-000000000000"])
        self.assertEqual(self.client.get(missing).status_code, 404)
        self.assertEqual(self.client.post(self.data["url"]).status_code, 405)

    def test_uploaded_url_can_be_used_as_listing_image(self):
        self.client.force_login(self.member)
        response = self.client.post(
            reverse("listings_api:list"), valid_payload(image_url=self.data["url"]),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(Listing.objects.get().image_url, self.data["url"])
        self.assertTrue(self.data["url"].startswith(f"http://{PWS_HOST}/api/v1/listings/photos/"))
