"""Test kontrak API moderasi (`/api/v1/moderation/`) untuk aplikasi mobile."""

import json
from datetime import timedelta

from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from listings.test_detail import create_listing, make_user
from reports.models import Report
from reports.test_models import create_report
from sustainableguides.models import Guide


def make_guide(author, **overrides):
    data = {
        "author": author,
        "category": "PERAWATAN",
        "title": "Panduan",
        "ringkasan": "Ringkasan panduan",
        "konten": "## Langkah\nCuci dengan air dingin.",
    }
    data.update(overrides)
    return Guide.objects.create(**data)


class ModerationAPITestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user("admin", "Admin Pakelagi")
        cls.admin.is_superuser = True
        cls.admin.is_staff = True
        cls.admin.save(update_fields=["is_superuser", "is_staff"])
        cls.staff = make_user("staff", "Staf")
        cls.staff.is_staff = True
        cls.staff.save(update_fields=["is_staff"])
        cls.seller = make_user("seller", "Seller")
        cls.member = make_user("member", "Member")
        cls.other = make_user("other", "Other")
        cls.listing = create_listing(cls.seller)

    def browser(self, user=None):
        client = Client(enforce_csrf_checks=True)
        client.get("/accounts/login/")
        if user:
            client.force_login(user)
        return client

    def as_admin(self):
        return self.browser(self.admin)

    def get(self, name, *args, client=None, **params):
        client = client or self.as_admin()
        return client.get(reverse(f"moderation_api:{name}", args=args), params)

    def send(self, method, name, *args, data=None, client=None):
        client = client or self.as_admin()
        return client.generic(
            method,
            reverse(f"moderation_api:{name}", args=args),
            json.dumps(data if data is not None else {}),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value,
        )


class ModerationSummaryTests(ModerationAPITestCase):
    def test_summary_requires_superuser(self):
        for user in (None, self.member, self.staff):
            with self.subTest(user=user):
                response = self.get("summary", client=self.browser(user))
                self.assertEqual(response.status_code, 403)
        self.assertEqual(self.get("summary").status_code, 200)

    def test_summary_counts(self):
        second = create_listing(self.seller, title="Rok plisket hijau")
        create_report(self.member, self.listing)
        create_report(self.other, self.listing)
        create_report(self.member, second, status="reviewing")
        create_report(self.other, second, status="resolved")
        make_guide(self.member)
        make_guide(self.member, status="DISETUJUI", title="Disetujui")
        make_guide(
            self.member, status="DISETUJUI", is_published=True,
            date_published=timezone.now() - timedelta(days=1), title="Terbit",
        )
        make_guide(self.member, status="DITOLAK", rejected_notes="Kurang jelas", title="Tolak")

        response = self.get("summary")

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["reports"], {"open": 2, "reviewing": 1, "resolved": 1, "rejected": 0})
        self.assertEqual(body["guides"], {"pending": 1, "approved": 1, "published": 1, "rejected": 1})
        self.assertEqual(len(body["latest_reports"]), 2)
        self.assertTrue(all(row["status"] == "open" for row in body["latest_reports"]))
        self.assertIn("no-store", response["Cache-Control"])

    def test_summary_counts_scheduled_guide_as_approved(self):
        make_guide(
            self.member, status="DISETUJUI", is_published=True,
            date_published=timezone.now() + timedelta(days=2),
        )
        body = self.get("summary").json()
        self.assertEqual(body["guides"]["approved"], 1)
        self.assertEqual(body["guides"]["published"], 0)


class ModerationTokenTests(ModerationAPITestCase):
    def test_summary_accepts_token_and_still_requires_superuser(self):
        from rest_framework.authtoken.models import Token

        url = reverse("moderation_api:summary")
        member = Token.objects.create(user=self.member).key
        admin = Token.objects.create(user=self.admin).key
        self.assertEqual(Client().get(url, HTTP_AUTHORIZATION=f"Token {member}").status_code, 403)
        self.assertEqual(Client().get(url, HTTP_AUTHORIZATION=f"Token {admin}").status_code, 200)
