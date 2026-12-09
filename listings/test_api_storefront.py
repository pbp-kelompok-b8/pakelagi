from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from listings.models import Listing
from listings.test_detail import create_listing, make_user


def storefront_url(user):
    return reverse("listings_api:storefront", args=[user.pk])


class SellerStorefrontAPITests(TestCase):
    def setUp(self):
        self.seller = make_user(
            "sari", "Sari Wulan", city="Depok", contact_type="email", contact_value="sari@example.com",
        )
        self.available = create_listing(self.seller, title="Kemeja tersedia", price=90000)
        self.cheap = create_listing(self.seller, title="Kaos murah", price=30000)
        self.sold = create_listing(self.seller, title="Rok terjual", status=Listing.Status.SOLD)
        self.hidden = create_listing(self.seller, title="Jaket disembunyikan", status=Listing.Status.HIDDEN)

    def test_guest_sees_available_listings_with_counts_and_seller(self):
        response = self.client.get(storefront_url(self.seller))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["tab"], "dijual")
        self.assertEqual(data["counts"], {"available": 2, "sold": 1})
        self.assertEqual({row["title"] for row in data["results"]}, {"Kemeja tersedia", "Kaos murah"})
        self.assertEqual(data["seller"]["display_name"], "Sari Wulan")
        self.assertEqual(data["seller"]["city"], "Depok")
        # Kontak penjual tidak pernah dikirim lewat etalase.
        self.assertNotIn("sari@example.com", response.content.decode())

    def test_sold_tab_and_hidden_never_shown(self):
        data = self.client.get(storefront_url(self.seller), {"tab": "terjual"}).json()
        self.assertEqual([row["title"] for row in data["results"]], ["Rok terjual"])
        # Pemilik pun tidak melihat listing Hidden di etalase publiknya.
        self.client.force_login(self.seller)
        for tab in ("dijual", "terjual"):
            titles = [row["title"] for row in self.client.get(storefront_url(self.seller), {"tab": tab}).json()["results"]]
            self.assertNotIn("Jaket disembunyikan", titles)

    def test_sort_and_unknown_values_fall_back_to_defaults(self):
        cheapest = self.client.get(storefront_url(self.seller), {"sort": "harga_terendah"}).json()
        self.assertEqual(cheapest["results"][0]["title"], "Kaos murah")
        fallback = self.client.get(storefront_url(self.seller), {"tab": "rahasia", "sort": "acak"}).json()
        self.assertEqual((fallback["tab"], fallback["sort"]), ("dijual", "terbaru"))

    def test_paginates_twelve_per_page(self):
        for i in range(12):
            create_listing(self.seller, title=f"Tambahan {i}")
        first = self.client.get(storefront_url(self.seller)).json()
        self.assertEqual(len(first["results"]), 12)
        self.assertIsNotNone(first["next"])
        second = self.client.get(storefront_url(self.seller), {"page": 2}).json()
        self.assertEqual(len(second["results"]), 2)

    def test_unknown_user_or_incomplete_profile_is_404(self):
        self.assertEqual(self.client.get(reverse("listings_api:storefront", args=[999999])).status_code, 404)
        no_profile = User.objects.create_user("tanpaprofil")
        self.assertEqual(self.client.get(storefront_url(no_profile)).status_code, 404)
        blank = make_user("kosong", "   ")
        self.assertEqual(self.client.get(storefront_url(blank)).status_code, 404)
