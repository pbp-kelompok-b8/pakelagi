from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse

from listings.models import Listing
from listings.test_detail import create_listing, make_user

LIST_URL = reverse("listings_api:moderation")


def moderate_url(listing):
    return reverse("listings_api:moderate", args=[listing.pk])


def make_moderator(username="moderator"):
    user = make_user(username, "Moderator Pakelagi")
    user.is_superuser = True
    user.is_staff = True
    user.save(update_fields=["is_superuser", "is_staff"])
    return user


class ModerationListAPITests(TestCase):
    def setUp(self):
        self.seller = make_user("sari", "Sari Wulan")
        self.available = create_listing(self.seller, title="Kemeja tersedia")
        self.sold = create_listing(self.seller, title="Rok terjual", status=Listing.Status.SOLD)
        self.hidden = create_listing(self.seller, title="Jaket disembunyikan", status=Listing.Status.HIDDEN)

    def test_guest_member_and_staff_without_superuser_are_forbidden(self):
        self.assertEqual(self.client.get(LIST_URL).status_code, 403)
        self.client.force_login(self.seller)
        self.assertEqual(self.client.get(LIST_URL).status_code, 403)
        staff = make_user("staf", "Staf Biasa")
        staff.is_staff = True
        staff.save(update_fields=["is_staff"])
        self.client.force_login(staff)
        self.assertEqual(self.client.get(LIST_URL).status_code, 403)

    def test_moderator_sees_every_status_with_counts_and_seller(self):
        self.client.force_login(make_moderator())
        data = self.client.get(LIST_URL).json()
        self.assertEqual(data["count"], 3)
        self.assertEqual(data["counts"], {"all": 3, "Available": 1, "Sold": 1, "Hidden": 1})
        item = next(row for row in data["results"] if row["id"] == self.hidden.pk)
        self.assertEqual(item["status"], "Hidden")
        self.assertEqual(item["seller"], {"id": self.seller.pk, "display_name": "Sari Wulan"})
        self.assertIn("updated_at", item)

    def test_filters_by_status_and_search(self):
        self.client.force_login(make_moderator())
        hidden = self.client.get(LIST_URL, {"status": "Hidden"}).json()
        self.assertEqual([row["title"] for row in hidden["results"]], ["Jaket disembunyikan"])
        self.assertEqual(hidden["status"], "Hidden")
        # Status tidak dikenal diabaikan; counts selalu lengkap.
        everything = self.client.get(LIST_URL, {"status": "Rusak"}).json()
        self.assertEqual(everything["count"], 3)
        self.assertEqual(everything["counts"]["all"], 3)
        by_title = self.client.get(LIST_URL, {"q": "rok"}).json()
        self.assertEqual([row["title"] for row in by_title["results"]], ["Rok terjual"])
        by_seller = self.client.get(LIST_URL, {"q": "Wulan"}).json()
        self.assertEqual(by_seller["count"], 3)

    def test_seller_without_profile_falls_back_to_username(self):
        orphan = User.objects.create_user("tanpaprofil")
        create_listing(orphan, title="Celana tanpa profil")
        self.client.force_login(make_moderator())
        rows = self.client.get(LIST_URL, {"q": "tanpa"}).json()["results"]
        self.assertEqual(rows[0]["seller"]["display_name"], "tanpaprofil")


class ModerateAPITests(TestCase):
    def setUp(self):
        self.seller = make_user("sari", "Sari Wulan")
        self.listing = create_listing(self.seller, title="Kemeja tersedia")
        self.moderator = make_moderator()

    def post(self, listing, data):
        return self.client.post(moderate_url(listing), data, content_type="application/json")

    def test_only_moderator_can_moderate(self):
        self.assertEqual(self.post(self.listing, {"action": "hide"}).status_code, 403)
        self.client.force_login(self.seller)
        self.assertEqual(self.post(self.listing, {"action": "hide"}).status_code, 403)
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, Listing.Status.AVAILABLE)

    def test_hide_then_unhide(self):
        self.client.force_login(self.moderator)
        response = self.post(self.listing, {"action": "hide"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "Hidden")
        # Hidden hilang dari katalog publik.
        self.client.logout()
        self.assertEqual(self.client.get(reverse("listings_api:list")).json()["count"], 0)

        self.client.force_login(self.moderator)
        response = self.post(self.listing, {"action": "unhide"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "Available")

    def test_hide_is_idempotent_and_unhide_restores_sold_listing_to_available(self):
        sold = create_listing(self.seller, title="Rok", status=Listing.Status.SOLD)
        self.client.force_login(self.moderator)
        self.assertEqual(self.post(sold, {"action": "hide"}).status_code, 200)
        self.assertEqual(self.post(sold, {"action": "hide"}).status_code, 200)
        self.assertEqual(self.post(sold, {"action": "unhide"}).json()["status"], "Available")

    def test_unhide_on_visible_listing_is_conflict(self):
        self.client.force_login(self.moderator)
        response = self.post(self.listing, {"action": "unhide"})
        self.assertEqual(response.status_code, 409)

    def test_invalid_action_and_unknown_listing(self):
        self.client.force_login(self.moderator)
        self.assertEqual(self.post(self.listing, {"action": "delete"}).status_code, 400)
        self.assertEqual(self.post(self.listing, ["hide"]).status_code, 400)
        missing = reverse("listings_api:moderate", args=[999999])
        self.assertEqual(
            self.client.post(missing, {"action": "hide"}, content_type="application/json").status_code, 404,
        )

    def test_owner_still_cannot_lift_hidden_through_status_endpoint(self):
        self.client.force_login(self.moderator)
        self.post(self.listing, {"action": "hide"})
        self.client.force_login(self.seller)
        response = self.client.post(
            reverse("listings_api:status", args=[self.listing.pk]), {"status": "Available"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 409)

    def test_session_post_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.moderator)
        response = client.post(moderate_url(self.listing), {"action": "hide"}, content_type="application/json")
        self.assertEqual(response.status_code, 403)
