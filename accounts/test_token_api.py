from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from profiles.models import Profile


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class TokenAPITests(TestCase):
    password = "Kain-Lama!9472-segar"

    def setUp(self):
        self.client = APIClient(enforce_csrf_checks=True)
        self.user = User.objects.create_user("token.member", password=self.password)

    def login_token(self):
        response = self.client.post("/api/v1/auth/token/", {
            "username": self.user.username, "password": self.password,
        }, format="json")
        self.assertEqual(response.status_code, 200)
        return response.json()

    def authenticate_token(self):
        data = self.login_token()
        self.client.credentials(HTTP_AUTHORIZATION="Token " + data["token"])
        return data["token"]

    def test_login_returns_account_and_no_session_and_reuses_token(self):
        data = self.login_token()
        self.assertEqual(data["account"]["id"], self.user.pk)
        self.assertFalse(data["profile_complete"])
        self.assertEqual(data["next"], "/api/v1/profiles/")
        self.assertNotIn("sessionid", self.client.cookies)
        self.assertEqual(self.login_token()["token"], data["token"])
        Profile.objects.create(user=self.user, display_name="Member")
        self.assertTrue(self.login_token()["profile_complete"])
        self.assertEqual(self.login_token()["next"], "/api/v1/profiles/me/")

    def test_public_register_issues_token_without_session_or_csrf(self):
        response = self.client.post("/api/v1/auth/register/", {
            "username": "new.member", "email": "new@example.com",
            "password": self.password, "password_confirmation": self.password,
        }, format="json")
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(Token.objects.get(key=data["token"]).user.username, "new.member")
        self.assertFalse(data["profile_complete"])
        self.assertNotIn("sessionid", self.client.cookies)

    def test_token_profile_create_get_patch_logout_and_revocation(self):
        key = self.authenticate_token()
        other = User.objects.create_user("other", password=self.password)
        other_token = Token.objects.create(user=other)
        response = self.client.post("/api/v1/profiles/", {"display_name": "Token Member"}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.client.get("/api/v1/profiles/me/").status_code, 200)
        response = self.client.patch("/api/v1/profiles/me/", {"city": "Jakarta"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["profile"]["city"], "Jakarta")
        response = self.client.post("/api/v1/auth/logout/", {"token": other_token.key}, format="json")
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.content, b"")
        self.assertFalse(Token.objects.filter(key=key).exists())
        self.assertTrue(Token.objects.filter(key=other_token.key).exists())
        self.assertEqual(self.client.get("/api/v1/profiles/me/").status_code, 401)
        self.assertEqual(self.client.post("/api/v1/auth/logout/").status_code, 401)
        self.client.credentials()
        self.assertNotEqual(self.login_token()["token"], key)

    def test_invalid_tokens_never_bypass_csrf_or_fall_back_to_session(self):
        self.client.force_login(self.user)
        for value in ("Token invalid", "Token", "Token too many parts"):
            self.client.credentials(HTTP_AUTHORIZATION=value)
            response = self.client.post("/api/v1/accounts/login/", {}, format="json")
            self.assertEqual(response.status_code, 401)
        self.assertEqual(self.client.get("/api/v1/profiles/me/").status_code, 401)

    def test_token_delete_revokes_token_without_csrf(self):
        key = self.authenticate_token()
        response = self.client.post("/api/v1/accounts/delete/", {
            "username": self.user.username, "password": self.password,
        }, format="json")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Token.objects.filter(key=key).exists())
        self.assertFalse(User.objects.filter(pk=self.user.pk).exists())

    def test_logout_requires_actual_token_not_session_or_body(self):
        token = Token.objects.create(user=self.user)
        for logged_in in (False, True):
            if logged_in:
                self.client.force_login(self.user)
            response = self.client.post("/api/v1/auth/logout/", {"token": token.key}, format="json")
            self.assertEqual(response.status_code, 401)
            self.assertTrue(Token.objects.filter(pk=token.pk).exists())

    def test_credentials_invalid_inactive_and_malformed_payloads(self):
        for data in ({}, [], {"username": 42, "password": self.password},
                     {"username": self.user.username, "password": "wrong"}):
            self.assertEqual(self.client.post("/api/v1/auth/token/", data, format="json").status_code, 401)
        self.user.is_active = False
        self.user.save()
        self.assertEqual(self.client.post("/api/v1/auth/token/", {
            "username": self.user.username, "password": self.password,
        }, format="json").status_code, 401)
        self.assertEqual(self.client.generic("POST", "/api/v1/auth/token/", b"{",
                                             content_type="application/json").status_code, 400)

    def test_explicit_api_authentication_overrides_accept_token(self):
        self.authenticate_token()
        Profile.objects.create(user=self.user, display_name="Member")
        for url in ("/api/v1/listings/mine/", "/api/v1/favorites/",
                    "/api/v1/guides/my-submissions/", "/api/v1/reports/"):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
                self.client.credentials(HTTP_AUTHORIZATION="Token invalid")
                self.assertEqual(self.client.get(url).status_code, 401)
                self.client.credentials(HTTP_AUTHORIZATION="Token " + Token.objects.get(user=self.user).key)

    def test_inactive_account_token_is_rejected(self):
        self.authenticate_token()
        self.user.is_active = False
        self.user.save()
        self.assertEqual(self.client.get("/api/v1/profiles/me/").status_code, 401)
        self.assertEqual(self.client.post("/api/v1/auth/logout/").status_code, 401)

    def test_session_login_register_still_require_csrf_with_unrelated_header(self):
        for endpoint in ("login", "register"):
            for header in ("", "Bearer arbitrary"):
                self.client.credentials(HTTP_AUTHORIZATION=header)
                self.assertEqual(self.client.post(f"/api/v1/accounts/{endpoint}/", {},
                                                  format="json").status_code, 403)
