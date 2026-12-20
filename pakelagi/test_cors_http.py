from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from profiles.models import Profile
from pakelagi.test_cors import cors_settings


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class CorsHTTPTests(TestCase):
    def test_default_flutter_origin_can_read_public_listings_and_categories(self):
        origin = "http://localhost:54510"
        with override_settings(**cors_settings(True)):
            for path in ["/api/v1/listings/", "/api/v1/categories/"]:
                with self.subTest(path=path):
                    response = self.client.get(path, HTTP_ORIGIN=origin)
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response["Access-Control-Allow-Origin"], origin)

    def test_token_and_private_profile_keep_cors_and_privacy_contracts(self):
        user = User.objects.create_user("cors.member", password="test-password")
        Profile.objects.create(user=user, display_name="Member", contact_type="email",
                               contact_value="seller@example.com")
        client = APIClient(enforce_csrf_checks=True)
        origin = "https://flutter.example"
        with override_settings(**cors_settings(True, origin)):
            response = client.post("/api/v1/auth/token/", {
                "username": user.username, "password": "test-password",
            }, format="json", HTTP_ORIGIN=origin)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response["Access-Control-Allow-Origin"], origin)
            self.assertNotIn("sessionid", response.cookies)
            token = response.json()["token"]
            client.credentials(HTTP_AUTHORIZATION="Token " + token)
            response = client.get(f"/api/v1/profiles/{user.pk}/", HTTP_ORIGIN=origin)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response["Access-Control-Allow-Origin"], origin)
            self.assertEqual(response["Cache-Control"], "private, no-store")
            self.assertEqual(response.json()["contact"]["value"], "seller@example.com")
            self.assertNotIn("account", response.json())
            denied = client.get(f"/api/v1/profiles/{user.pk}/", HTTP_ORIGIN="https://evil.example")
            self.assertNotIn("Access-Control-Allow-Origin", denied)
            client.credentials()
            guest = client.get(f"/api/v1/profiles/{user.pk}/", HTTP_ORIGIN=origin)
            self.assertEqual(guest["Access-Control-Allow-Origin"], origin)
            self.assertEqual(guest["Cache-Control"], "private, no-store")
            self.assertIsNone(guest.json()["contact"])

    def test_cors_does_not_bypass_website_session_csrf(self):
        user = User.objects.create_user("cors.browser")
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(user)
        origin = "https://flutter.example"
        with override_settings(**cors_settings(True, origin)):
            response = client.post("/api/v1/profiles/", {"display_name": "No CSRF"},
                                   format="json", HTTP_ORIGIN=origin)
            self.assertEqual(response.status_code, 403)
            self.assertEqual(response["Access-Control-Allow-Origin"], origin)
            self.assertFalse(Profile.objects.filter(user=user).exists())
