from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from chats.models import Conversation
from listings.test_detail import create_listing, make_user

LIST_URL = reverse("chats_api:list")
UNREAD_URL = reverse("chats_api:unread")


def messages_url(conversation_id):
    return reverse("chats_api:messages", args=[conversation_id])


def read_url(conversation_id):
    return reverse("chats_api:read", args=[conversation_id])


class ChatTestMixin:
    def setUp(self):
        cache.clear()  # hitungan throttle tidak terbawa dari test lain
        self.seller = make_user("sari", "Sari Wulan")
        self.buyer = make_user("budi", "Budi Santoso")
        self.listing = create_listing(self.seller, title="Kemeja linen", price=120000)

    def start(self, listing=None):
        return self.client.post(LIST_URL, {"listing_id": (listing or self.listing).pk}, content_type="application/json")

    def send(self, conversation_id, body):
        return self.client.post(messages_url(conversation_id), {"body": body}, content_type="application/json")


class StartConversationTests(ChatTestMixin, TestCase):
    def test_guest_and_incomplete_profile_are_forbidden(self):
        self.assertEqual(self.client.get(LIST_URL).status_code, 403)
        self.assertEqual(self.start().status_code, 403)
        self.client.force_login(make_user("baru"))
        self.assertEqual(self.start().status_code, 403)

    def test_buyer_starts_conversation_once(self):
        self.client.force_login(self.buyer)
        first = self.start()
        self.assertEqual(first.status_code, 201)
        data = first.json()
        self.assertEqual(data["role"], "buyer")
        self.assertEqual(data["other"], {"id": self.seller.pk, "display_name": "Sari Wulan"})
        self.assertEqual(data["listing"]["title"], "Kemeja linen")
        self.assertIsNone(data["last_message"])
        second = self.start()
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.json()["id"], data["id"])
        self.assertEqual(Conversation.objects.count(), 1)

class MessagingTests(ChatTestMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.buyer)
        self.conversation_id = self.start().json()["id"]

    def test_participants_exchange_plain_text_messages(self):
        sent = self.send(self.conversation_id, "  Halo kak, masih ada? <b>serius</b>  ")
        self.assertEqual(sent.status_code, 201)
        self.assertEqual(sent.json()["body"], "Halo kak, masih ada? <b>serius</b>")  # disimpan apa adanya, di-trim
        self.client.force_login(self.seller)
        self.assertEqual(self.send(self.conversation_id, "Masih, kak.").status_code, 201)
        rows = self.client.get(messages_url(self.conversation_id)).json()
        self.assertEqual([m["body"] for m in rows["results"]], ["Halo kak, masih ada? <b>serius</b>", "Masih, kak."])
        self.assertFalse(rows["has_more"])

    def test_outsiders_cannot_read_or_write(self):
        self.client.force_login(make_user("lain", "Orang Lain"))
        self.assertEqual(self.client.get(messages_url(self.conversation_id)).status_code, 404)
        self.assertEqual(self.send(self.conversation_id, "halo").status_code, 404)
        self.assertEqual(self.client.post(read_url(self.conversation_id)).status_code, 404)

    def test_message_flood_is_throttled(self):
        for _ in range(30):
            self.assertEqual(self.send(self.conversation_id, "halo").status_code, 201)
        self.assertEqual(self.send(self.conversation_id, "halo").status_code, 429)

    def test_validates_body(self):
        for body in ("", "   ", None, 5, "x" * 1001):
            self.assertEqual(self.send(self.conversation_id, body).status_code, 400, body)
        self.assertEqual(self.send(self.conversation_id, "x" * 1000).status_code, 201)

    def test_unread_counts_and_mark_read(self):
        self.send(self.conversation_id, "Halo")
        self.send(self.conversation_id, "Bisa nego?")
        self.assertEqual(self.client.get(UNREAD_URL).json(), {"unread": 0})  # pesan sendiri tidak dihitung

        self.client.force_login(self.seller)
        self.assertEqual(self.client.get(UNREAD_URL).json(), {"unread": 2})
        row = self.client.get(LIST_URL).json()["results"][0]
        self.assertEqual(row["role"], "seller")
        self.assertEqual(row["unread_count"], 2)
        self.assertEqual(row["last_message"]["body"], "Bisa nego?")
        self.assertEqual(row["other"]["display_name"], "Budi Santoso")

        self.assertEqual(self.client.post(read_url(self.conversation_id)).json(), {"unread_count": 0})
        self.assertEqual(self.client.get(UNREAD_URL).json(), {"unread": 0})
        self.client.force_login(self.buyer)
        rows = self.client.get(messages_url(self.conversation_id)).json()["results"]
        self.assertTrue(all(m["read_at"] for m in rows))
