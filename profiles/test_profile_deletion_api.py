from django.contrib.auth import SESSION_KEY
from django.contrib.auth.models import User
from django.urls import reverse

from profiles.models import Profile
from favorites.models import Favorite
from listings.test_detail import create_listing
from reports.test_models import create_report
from sustainableguides.models import Guide
from django.test import TestCase, override_settings
from rest_framework.test import APIClient


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class ProfileDeletionAPITests(TestCase):
    url = "/api/v1/profiles/me/"
    password = "Kain-Lama!9472-segar"

    def setUp(self):
        self.user = User.objects.create_user("profile.owner", password=self.password)
        self.client = self.token_client(self.user)

    def token_client(self, user):
        client = APIClient(enforce_csrf_checks=True)
        response = client.post("/api/v1/auth/token/", {
            "username": user.username, "password": self.password,
        }, format="json")
        self.assertEqual(response.status_code, 200)
        client.credentials(HTTP_AUTHORIZATION="Token " + response.json()["token"])
        return client

    def create_profile(self, client=None, **fields):
        response = (client or self.client).post("/api/v1/profiles/", {
            "display_name": "Pemilik", **fields,
        }, format="json")
        self.assertEqual(response.status_code, 201)
        return response.json()

    def test_token_deletes_profile_without_csrf_and_can_recreate_it(self):
        self.create_profile(bio="Private bio", city="Depok", email="private@example.com",
                            contact_type="email", contact_value="seller@example.com",
                            phone_number="081234567890",
                            avatar_url="https://images.example.com/avatar.jpg",
                            cover_url="https://images.example.com/cover.jpg")
        response = self.client.delete(self.url)
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.content, b"")
        self.assertEqual(response["Cache-Control"], "private, no-store")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["error"]["code"], "profile_incomplete")
        self.assertEqual(response.json()["next"], "/api/v1/profiles/")
        self.assertEqual(self.client.get(f"/api/v1/profiles/{self.user.pk}/").status_code, 404)
        response = self.client.delete(self.url)
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.content, b"")
        recreated = self.create_profile(display_name="New profile", email="private@example.com")
        self.assertEqual(recreated["profile"]["bio"], "")
        self.assertEqual(recreated["profile"]["contact_value"], "")
        self.assertEqual(recreated["profile"]["avatar_url"], "")
        self.assertEqual(self.client.get(self.url).json(), recreated)

    def test_incomplete_and_absent_profiles_can_be_deleted(self):
        for state in ("absent", "incomplete"):
            with self.subTest(state=state):
                if state == "incomplete":
                    Profile.objects.create(user=self.user, display_name="   ", bio="Old data")
                response = self.client.delete(self.url)
                self.assertEqual(response.status_code, 204)
                self.assertEqual(response.content, b"")
                # A new row (201), not completing an existing blank profile (200).
                self.create_profile()
                self.assertEqual(self.client.delete(self.url).status_code, 204)

    def test_session_requires_valid_csrf_and_stays_authenticated(self):
        self.create_profile()
        browser = APIClient(enforce_csrf_checks=True)
        browser.get("/accounts/login/")
        browser.force_login(self.user)
        session_key = browser.session.session_key
        for headers in ({}, {"HTTP_X_CSRFTOKEN": "invalid"}):
            response = browser.delete(self.url, **headers)
            self.assertEqual(response.status_code, 403)
            self.assertEqual(response.json()["error"]["code"], "csrf_failed")
            self.assertEqual(browser.get(self.url).status_code, 200)
        response = browser.delete(self.url, HTTP_X_CSRFTOKEN=browser.cookies["csrftoken"].value)
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.content, b"")
        self.assertEqual(browser.session.session_key, session_key)
        self.assertEqual(browser.session[SESSION_KEY], str(self.user.pk))
        self.assertEqual(browser.get(self.url).json()["error"]["code"], "profile_incomplete")
        # The independently authenticated token is still usable too.
        self.create_profile()

    def test_guest_and_invalid_token_cannot_delete(self):
        self.create_profile()
        guest = APIClient(enforce_csrf_checks=True)
        response = guest.delete(self.url)
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["error"]["code"], "not_authenticated")
        self.assertNotIn("Location", response)
        guest.credentials(HTTP_AUTHORIZATION="Token invalid")
        self.assertEqual(guest.delete(self.url).status_code, 401)
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_no_target_id_can_delete_another_profile_and_other_methods_stay_unsupported(self):
        self.create_profile()
        other = User.objects.create_user("other.owner", password=self.password)
        other_client = self.token_client(other)
        expected = self.create_profile(other_client, display_name="Other")
        response = self.client.delete(f"/api/v1/profiles/{other.pk}/")
        self.assertEqual(response.status_code, 405)
        self.assertEqual(response.json()["error"]["code"], "method_not_allowed")
        for method in ("post", "put"):
            response = getattr(self.client, method)(self.url, {}, format="json")
            self.assertEqual(response.status_code, 405)
        response = self.client.delete(self.url + f"?user_id={other.pk}", {
            "user_id": other.pk, "profile_id": expected["profile"]["user_id"],
            "username": other.username,
        }, format="json")
        self.assertEqual(response.status_code, 204)
        self.assertEqual(other_client.get(self.url).json(), expected)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_deletion_preserves_account_and_related_data_across_reonboarding(self):
        self.create_profile(email="retained@example.com")
        other = User.objects.create_user("seller", password=self.password)
        other_client = self.token_client(other)
        self.create_profile(other_client)
        # Relational fixtures; all observations use public HTTP interfaces.
        owned_listing = create_listing(self.user)
        other_listing = create_listing(other)
        Favorite.objects.create(user=self.user, listing=other_listing, note="Keep my note")
        Favorite.objects.create(user=other, listing=owned_listing, note="Keep their note")
        guide = Guide.objects.create(author=self.user, category="REUSE", title="Keep guide",
                                     ringkasan="Summary", konten="Guide content")
        report = create_report(self.user, other_listing)
        other_report = create_report(other, owned_listing)
        paths = [reverse("listings_api:mine"), "/api/v1/favorites/",
                 f"/api/v1/guides/{guide.pk}/",
                 reverse("reports_api:report-detail", args=[report.pk])]
        before = []
        for path in paths:
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200)
            before.append(response.json())
        other_paths = ["/api/v1/favorites/", reverse("reports_api:report-detail", args=[other_report.pk])]
        other_before = [other_client.get(path).json() for path in other_paths]
        credentials = {"username": self.user.username, "password": self.password}
        token_before = APIClient().post("/api/v1/auth/token/", credentials, format="json").json()["token"]
        response = self.client.delete(self.url)
        self.assertEqual(response.status_code, 204)
        # Token login proves the account/password/email remain, but membership is gone.
        login = APIClient().post("/api/v1/auth/token/", {
            "username": self.user.username, "password": self.password,
        }, format="json")
        self.assertEqual(login.status_code, 200)
        self.assertEqual(login.json()["account"]["email"], "retained@example.com")
        self.assertFalse(login.json()["profile_complete"])
        self.assertEqual(login.json()["token"], token_before)
        for path, expected in zip(other_paths, other_before):
            self.assertEqual(other_client.get(path).json(), expected)
        self.create_profile(email="retained@example.com")
        for path, expected in zip(paths, before):
            self.assertEqual(self.client.get(path).json(), expected)
