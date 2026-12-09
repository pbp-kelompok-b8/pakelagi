"""Aplikasi mobile memakai header "Authorization: Token <key>" (tanpa cookie dan CSRF)."""

from django.test import Client, TestCase
from django.urls import reverse
from rest_framework.authtoken.models import Token

from listings.test_detail import create_listing, make_user
from orders.models import Order


class TokenAuthTests(TestCase):
    def setUp(self):
        self.seller = make_user("sari", "Sari Wulan")
        self.buyer = make_user("budi", "Budi Santoso")
        self.listing = create_listing(self.seller, title="Kemeja linen", price=120000)
        # Client dengan cek CSRF aktif: membuktikan request token tidak butuh CSRF.
        self.app = Client(enforce_csrf_checks=True)

    def auth(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        return {"HTTP_AUTHORIZATION": f"Token {token.key}"}

    def test_token_reaches_member_endpoints_without_csrf(self):
        headers = self.auth(self.buyer)
        added = self.app.post(
            reverse("cart_api:cart"), {"listing_id": self.listing.pk},
            content_type="application/json", **headers,
        )
        self.assertEqual(added.status_code, 201)
        checkout = self.app.post(reverse("orders_api:checkout"), {}, content_type="application/json", **headers)
        self.assertEqual(checkout.status_code, 201)
        chat = self.app.post(
            reverse("chats_api:list"), {"listing_id": self.listing.pk},
            content_type="application/json", **headers,
        )
        self.assertEqual(chat.status_code, 201)

    def test_invalid_or_missing_token_is_rejected(self):
        self.assertEqual(self.app.get(reverse("cart_api:cart")).status_code, 403)
        bad = self.app.get(reverse("cart_api:cart"), HTTP_AUTHORIZATION="Token bukan-token-asli")
        # 401 + WWW-Authenticate: aplikasi menganggap sesi habis dan meminta login ulang.
        self.assertEqual(bad.status_code, 401)
        self.assertEqual(bad["WWW-Authenticate"], "Token")

    def test_token_only_grants_its_own_data(self):
        self.app.post(
            reverse("cart_api:cart"), {"listing_id": self.listing.pk},
            content_type="application/json", **self.auth(self.buyer),
        )
        self.app.post(reverse("orders_api:checkout"), {}, content_type="application/json", **self.auth(self.buyer))
        order = Order.objects.get()
        other = self.auth(make_user("lain", "Orang Lain"))
        self.assertEqual(self.app.get(reverse("orders_api:detail", args=[order.pk]), **other).status_code, 404)

    def test_moderation_still_requires_superuser_with_token(self):
        url = reverse("listings_api:moderation")
        self.assertEqual(self.app.get(url, **self.auth(self.buyer)).status_code, 403)
        admin = make_user("admin", "Admin")
        admin.is_superuser = True
        admin.save(update_fields=["is_superuser"])
        self.assertEqual(self.app.get(url, **self.auth(admin)).status_code, 200)
