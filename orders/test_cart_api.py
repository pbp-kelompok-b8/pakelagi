from django.test import Client, TestCase
from django.urls import reverse

from listings.models import Listing
from listings.test_detail import create_listing, make_user
from orders.models import CartItem

CART_URL = reverse("cart_api:cart")


def item_url(item_id):
    return reverse("cart_api:item", args=[item_id])


class CartAPITests(TestCase):
    def setUp(self):
        self.seller = make_user("sari", "Sari Wulan")
        self.buyer = make_user("budi", "Budi Santoso")
        self.listing = create_listing(self.seller, title="Kemeja linen", price=120000)

    def add(self, listing_id):
        return self.client.post(CART_URL, {"listing_id": listing_id}, content_type="application/json")

    def test_guest_and_incomplete_profile_are_forbidden(self):
        self.assertEqual(self.client.get(CART_URL).status_code, 403)
        self.assertEqual(self.add(self.listing.pk).status_code, 403)
        self.client.force_login(make_user("baru"))
        response = self.client.get(CART_URL)
        self.assertEqual(response.status_code, 403)
        self.assertTrue(response.json()["detail"].startswith("Lengkapi profil"))

    def test_member_adds_and_lists_items_with_total(self):
        other = create_listing(self.seller, title="Rok plisket", price=80000)
        self.client.force_login(self.buyer)
        response = self.add(self.listing.pk)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["listing"]["seller"], {"id": self.seller.pk, "display_name": "Sari Wulan"})
        self.add(other.pk)
        data = self.client.get(CART_URL).json()
        self.assertEqual(data["count"], 2)
        self.assertEqual(data["total_available"], 200000)
        self.assertTrue(all(item["available"] for item in data["items"]))
        self.assertEqual(data["items"][0]["listing"]["title"], "Rok plisket")  # terbaru dulu

    def test_adding_the_same_listing_twice_is_idempotent(self):
        self.client.force_login(self.buyer)
        first = self.add(self.listing.pk)
        second = self.add(str(self.listing.pk))
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.json()["id"], first.json()["id"])
        self.assertEqual(CartItem.objects.count(), 1)

    def test_rejects_own_sold_hidden_unknown_and_invalid_listings(self):
        self.client.force_login(self.seller)
        own = self.add(self.listing.pk)
        self.assertEqual(own.status_code, 400)
        self.assertEqual(own.json()["listing_id"], ["Tidak bisa memasukkan listing milikmu sendiri."])

        self.client.force_login(self.buyer)
        sold = create_listing(self.seller, status=Listing.Status.SOLD)
        hidden = create_listing(self.seller, status=Listing.Status.HIDDEN)
        self.assertEqual(self.add(sold.pk).status_code, 409)
        self.assertEqual(self.add(hidden.pk).status_code, 404)
        self.assertEqual(self.add(999999).status_code, 404)
        for bad in (None, "abc", True, [1], -3):
            self.assertEqual(self.add(bad).status_code, 400, bad)
        self.assertFalse(CartItem.objects.exists())

    def test_items_that_become_sold_or_hidden_are_marked_unavailable(self):
        hidden_later = create_listing(self.seller, title="Jaket")
        self.client.force_login(self.buyer)
        self.add(self.listing.pk)
        self.add(hidden_later.pk)
        Listing.objects.filter(pk=self.listing.pk).update(status=Listing.Status.SOLD)
        Listing.objects.filter(pk=hidden_later.pk).update(status=Listing.Status.HIDDEN)
        data = self.client.get(CART_URL).json()
        reasons = {item["listing"]["id"]: item["unavailable_reason"] for item in data["items"]}
        self.assertEqual(reasons, {self.listing.pk: "sold", hidden_later.pk: "hidden"})
        self.assertEqual(data["total_available"], 0)

    def test_delete_only_own_item(self):
        self.client.force_login(self.buyer)
        item_id = self.add(self.listing.pk).json()["id"]
        self.client.force_login(make_user("lain", "Orang Lain"))
        self.assertEqual(self.client.delete(item_url(item_id)).status_code, 404)
        self.client.force_login(self.buyer)
        self.assertEqual(self.client.delete(item_url(item_id)).status_code, 204)
        self.assertFalse(CartItem.objects.exists())

    def test_detail_reports_cart_item_id_for_the_viewer(self):
        detail = reverse("listings_api:detail", args=[self.listing.pk])
        self.assertIsNone(self.client.get(detail).json()["cart_item_id"])
        self.client.force_login(self.buyer)
        self.assertIsNone(self.client.get(detail).json()["cart_item_id"])
        item_id = self.add(self.listing.pk).json()["id"]
        self.assertEqual(self.client.get(detail).json()["cart_item_id"], item_id)

    def test_post_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.buyer)
        response = client.post(CART_URL, {"listing_id": self.listing.pk}, content_type="application/json")
        self.assertEqual(response.status_code, 403)
