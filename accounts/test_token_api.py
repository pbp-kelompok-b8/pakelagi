"""Login token untuk aplikasi mobile: kontrak yang dipakai `ApiSession` di Flutter."""

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import Client, TestCase
from rest_framework.authtoken.models import Token

from profiles.models import Profile

PASSWORD = "Rahasia-Kuat-2026"


class TokenAuthAPITests(TestCase):
    def setUp(self):
        cache.clear()  # hitungan throttle tidak terbawa dari test lain
        # Cek CSRF aktif: membuktikan alur token tidak butuh cookie maupun CSRF.
        self.app = Client(enforce_csrf_checks=True)
        self.user = User.objects.create_user("nina", password=PASSWORD)
        Profile.objects.create(user=self.user, display_name="Nina Arum")

    def post(self, path, data=None, token=None):
        extra = {"HTTP_AUTHORIZATION": f"Token {token}"} if token else {}
        return self.app.post(f"/api/v1/auth/{path}", data or {}, content_type="application/json", **extra)

    def test_login_returns_token_and_account(self):
        response = self.post("token/", {"username": "nina", "password": PASSWORD})
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["token"], Token.objects.get(user=self.user).key)
        self.assertEqual(body["account"]["username"], "nina")
        self.assertIs(body["profile_complete"], True)
        self.assertIs(body["is_moderator"], False)
        self.assertEqual(body["next"], "/api/v1/profiles/me/")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertNotIn("sessionid", response.cookies)  # tidak membuat sesi

    def test_wrong_password_and_unknown_user_get_the_same_401(self):
        wrong = self.post("token/", {"username": "nina", "password": "salah"})
        unknown = self.post("token/", {"username": "siapa", "password": PASSWORD})
        for response in (wrong, unknown):
            self.assertEqual(response.status_code, 401)
            self.assertEqual(response.json()["error"]["code"], "invalid_credentials")
        self.assertEqual(wrong.json(), unknown.json())
        self.assertFalse(Token.objects.exists())

    def test_new_login_revokes_the_old_token(self):
        first = self.post("token/", {"username": "nina", "password": PASSWORD}).json()["token"]
        second = self.post("token/", {"username": "nina", "password": PASSWORD}).json()["token"]
        self.assertNotEqual(first, second)
        # 401: aplikasi menganggap sesi habis dan meminta login ulang.
        self.assertEqual(self.app.get("/api/v1/profiles/me/", HTTP_AUTHORIZATION=f"Token {first}").status_code, 401)

    def test_register_returns_token_for_a_new_incomplete_account(self):
        response = self.post("register/", {
            "username": "budi", "password": PASSWORD, "password_confirmation": PASSWORD,
        })
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertIs(body["profile_complete"], False)
        self.assertEqual(body["next"], "/api/v1/profiles/")
        self.assertTrue(Token.objects.filter(user__username="budi", key=body["token"]).exists())

    def test_register_validation_errors_use_mobile_field_names(self):
        response = self.post("register/", {
            "username": "nina", "password": PASSWORD, "password_confirmation": "beda",
        })
        self.assertEqual(response.status_code, 400)
        fields = response.json()["error"]["fields"]
        self.assertIn("username", fields)  # sudah dipakai
        self.assertIn("password_confirmation", fields)

    def test_token_works_on_profile_api_without_csrf(self):
        token = self.post("token/", {"username": "nina", "password": PASSWORD}).json()["token"]
        auth = {"HTTP_AUTHORIZATION": f"Token {token}"}
        self.assertEqual(self.app.get("/api/v1/profiles/me/", **auth).status_code, 200)
        patched = self.app.patch(
            "/api/v1/profiles/me/", {"bio": "Lemari kedua."}, content_type="application/json", **auth,
        )
        self.assertEqual(patched.status_code, 200)
        self.assertEqual(self.app.get("/api/v1/favorites/", **auth).status_code, 200)
        self.assertEqual(self.app.get("/api/v1/reports/", **auth).status_code, 200)

    def test_session_cookie_requests_still_need_csrf(self):
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(self.user)
        # Header token palsu tidak bisa dipakai untuk melewati CSRF pada request bercookie.
        response = browser.patch(
            "/api/v1/profiles/me/", {"bio": "x"}, content_type="application/json",
            HTTP_AUTHORIZATION="Token palsu",
        )
        self.assertEqual(response.status_code, 403)

    def test_logout_revokes_the_token(self):
        token = self.post("token/", {"username": "nina", "password": PASSWORD}).json()["token"]
        self.assertEqual(self.post("logout/", token=token).status_code, 204)
        self.assertFalse(Token.objects.exists())
        self.assertEqual(self.app.get("/api/v1/profiles/me/", HTTP_AUTHORIZATION=f"Token {token}").status_code, 401)
        self.assertEqual(self.post("logout/", token=token).status_code, 401)

    def test_login_attempts_are_rate_limited(self):
        for _ in range(10):
            self.post("token/", {"username": "nina", "password": "salah"})
        response = self.post("token/", {"username": "nina", "password": PASSWORD})
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json()["error"]["code"], "throttled")
