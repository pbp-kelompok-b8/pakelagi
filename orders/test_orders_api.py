from concurrent.futures import ThreadPoolExecutor
from unittest import skipUnless

from django.db import connection
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse

from listings.models import Listing
from listings.test_detail import create_listing, make_user
from orders.models import CartItem, Order

CART_URL = reverse("cart_api:cart")
CHECKOUT_URL = reverse("orders_api:checkout")
LIST_URL = reverse("orders_api:list")
SALES_URL = reverse("orders_api:sales")


def url(name, order_id):
    return reverse(f"orders_api:{name}", args=[order_id])


class OrderTestMixin:
    def post(self, path, data=None, client=None):
        return (client or self.client).post(path, data or {}, content_type="application/json")

    def add_to_cart(self, listing, client=None):
        return self.post(CART_URL, {"listing_id": listing.pk}, client).json()["id"]

    def checkout(self, data=None, client=None):
        return self.post(CHECKOUT_URL, data, client)

    def pay(self, order_id, simulate="success", client=None, method="bank_transfer"):
        return self.post(url("pay", order_id), {"method": method, "simulate": simulate}, client)


class CheckoutAPITests(OrderTestMixin, TestCase):
    def setUp(self):
        self.seller = make_user("sari", "Sari Wulan")
        self.buyer = make_user("budi", "Budi Santoso")
        self.first = create_listing(self.seller, title="Kemeja", price=120000)
        self.second = create_listing(self.seller, title="Rok", price=80000)
        self.client.force_login(self.buyer)

    def test_guest_cannot_checkout_or_list_orders(self):
        self.client.logout()
        self.assertEqual(self.checkout().status_code, 403)
        self.assertEqual(self.client.get(LIST_URL).status_code, 403)
        self.assertEqual(self.client.get(SALES_URL).status_code, 403)

    def test_checkout_all_available_items_creates_pending_order_and_empties_cart(self):
        self.add_to_cart(self.first)
        self.add_to_cart(self.second)
        response = self.checkout()
        self.assertEqual(response.status_code, 201)
        order = response.json()
        self.assertEqual(order["status"], "pending_payment")
        self.assertEqual(order["status_label"], "Menunggu pembayaran")
        self.assertEqual(order["total"], 200000)
        self.assertEqual({item["title"] for item in order["items"]}, {"Kemeja", "Rok"})
        self.assertIsNone(order["payment_result"])
        self.assertFalse(CartItem.objects.exists())
        # Checkout belum mengubah listing; baru pembayaran yang membuatnya Sold.
        self.first.refresh_from_db()
        self.assertEqual(self.first.status, Listing.Status.AVAILABLE)

    def test_default_checkout_skips_unavailable_items(self):
        self.add_to_cart(self.first)
        self.add_to_cart(self.second)
        Listing.objects.filter(pk=self.second.pk).update(status=Listing.Status.SOLD)
        order = self.checkout().json()
        self.assertEqual([item["title"] for item in order["items"]], ["Kemeja"])
        # Item yang tidak tersedia tetap di keranjang supaya pembeli bisa melihat alasannya.
        self.assertEqual(list(CartItem.objects.values_list("listing_id", flat=True)), [self.second.pk])

    def test_selected_items_must_all_be_available(self):
        sold_item = self.add_to_cart(self.second)
        Listing.objects.filter(pk=self.second.pk).update(status=Listing.Status.HIDDEN)
        response = self.checkout({"cart_item_ids": [sold_item]})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["unavailable"], [self.second.pk])
        self.assertFalse(Order.objects.exists())

    def test_empty_cart_and_invalid_ids(self):
        self.assertEqual(self.checkout().status_code, 400)
        self.assertEqual(self.checkout({"cart_item_ids": []}).status_code, 400)
        self.assertEqual(self.checkout({"cart_item_ids": ["1"]}).status_code, 400)
        other_item = CartItem.objects.create(member=make_user("lain", "Lain"), listing=self.first)
        self.assertEqual(self.checkout({"cart_item_ids": [other_item.pk]}).status_code, 400)


class PaymentAPITests(OrderTestMixin, TestCase):
    def setUp(self):
        self.seller = make_user("sari", "Sari Wulan")
        self.buyer = make_user("budi", "Budi Santoso")
        self.listing = create_listing(self.seller, title="Kemeja", price=120000)
        self.client.force_login(self.buyer)
        self.add_to_cart(self.listing)
        self.order_id = self.checkout().json()["id"]

    def test_successful_payment_marks_listing_sold(self):
        response = self.pay(self.order_id)
        self.assertEqual(response.status_code, 200)
        order = response.json()
        self.assertEqual(order["status"], "paid")
        self.assertEqual(order["payment_result"], "success")
        self.assertTrue(order["payment_reference"].startswith("SIM-"))
        self.assertIsNotNone(order["paid_at"])
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, Listing.Status.SOLD)
        self.assertIsNotNone(self.listing.sold_at)
        # "Listing saya" milik penjual ikut berubah.
        self.client.force_login(self.seller)
        mine = self.client.get(reverse("listings_api:mine"), {"status": "terjual"}).json()
        self.assertEqual([row["id"] for row in mine["results"]], [self.listing.pk])

    def test_failed_payment_keeps_order_waiting(self):
        order = self.pay(self.order_id, simulate="failure").json()
        self.assertEqual(order["status"], "pending_payment")
        self.assertEqual(order["payment_result"], "failed")
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, Listing.Status.AVAILABLE)
        # Bisa dicoba lagi.
        self.assertEqual(self.pay(self.order_id, method="e_wallet").json()["status"], "paid")

    def test_cannot_pay_twice_or_with_invalid_input(self):
        self.assertEqual(self.pay(self.order_id).status_code, 200)
        self.assertEqual(self.pay(self.order_id).status_code, 409)
        bad = self.post(url("pay", self.order_id), {"method": "kartu_kredit", "simulate": "maybe"})
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(set(bad.json()), {"method", "simulate"})

    def test_other_member_cannot_see_or_pay_the_order(self):
        self.client.force_login(make_user("lain", "Orang Lain"))
        self.assertEqual(self.client.get(url("detail", self.order_id)).status_code, 404)
        self.assertEqual(self.pay(self.order_id).status_code, 404)

    def test_cancel_and_complete_follow_the_status_rules(self):
        self.assertEqual(self.post(url("complete", self.order_id)).status_code, 409)
        self.assertEqual(self.post(url("cancel", self.order_id)).json()["status"], "cancelled")
        self.assertEqual(self.pay(self.order_id).status_code, 409)

        self.listing.refresh_from_db()
        self.add_to_cart(self.listing)
        new_id = self.checkout().json()["id"]
        self.pay(new_id)
        self.assertEqual(self.post(url("cancel", new_id)).status_code, 409)
        self.assertEqual(self.post(url("complete", new_id)).json()["status"], "completed")

    def test_history_and_sales_lists(self):
        self.pay(self.order_id)
        history = self.client.get(LIST_URL).json()
        self.assertEqual(history["count"], 1)
        self.assertEqual(self.client.get(LIST_URL, {"status": "cancelled"}).json()["count"], 0)
        self.assertEqual(self.client.get(SALES_URL).json()["count"], 0)  # pembeli tidak menjual apa-apa

        self.client.force_login(self.seller)
        sales = self.client.get(SALES_URL).json()
        self.assertEqual(sales["count"], 1)
        self.assertEqual(sales["results"][0]["buyer"], {"id": self.buyer.pk, "display_name": "Budi Santoso"})
        self.assertEqual(sales["results"][0]["title"], "Kemeja")

    def test_history_keeps_snapshot_after_listing_is_deleted(self):
        self.pay(self.order_id)
        self.listing.delete()
        item = self.client.get(url("detail", self.order_id)).json()["items"][0]
        self.assertIsNone(item["listing_id"])
        self.assertEqual((item["title"], item["price"]), ("Kemeja", 120000))


class PurchaseRaceTests(OrderTestMixin, TestCase):
    """Dua pembeli checkout barang yang sama; hanya pembayar pertama yang mendapatkannya."""

    def test_second_payer_gets_conflict_and_order_is_cancelled(self):
        seller = make_user("sari", "Sari Wulan")
        listing = create_listing(seller, title="Jaket satu-satunya", price=300000)
        first, second = Client(), Client()
        first.force_login(make_user("budi", "Budi"))
        second.force_login(make_user("cici", "Cici"))
        for client in (first, second):
            self.add_to_cart(listing, client)
        first_order = self.checkout(client=first).json()["id"]
        second_order = self.checkout(client=second).json()["id"]

        self.assertEqual(self.pay(first_order, client=first).status_code, 200)
        response = self.pay(second_order, client=second)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["unavailable"], [listing.pk])
        self.assertEqual(Order.objects.get(pk=second_order).status, Order.Status.CANCELLED)
        self.assertEqual(Order.objects.get(pk=first_order).status, Order.Status.PAID)


@skipUnless(connection.vendor == "postgresql", "Requires PostgreSQL row locks")
class ConcurrentPaymentTests(OrderTestMixin, TransactionTestCase):
    def test_only_one_of_two_simultaneous_payments_succeeds(self):
        listing = create_listing(make_user("sari", "Sari"), price=300000)
        clients, orders = [], []
        for name in ("budi", "cici"):
            client = Client()
            client.force_login(make_user(name, name.title()))
            self.add_to_cart(listing, client)
            orders.append(self.checkout(client=client).json()["id"])
            clients.append(client)

        def pay(index):
            try:
                return self.pay(orders[index], client=clients[index]).status_code
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=2) as executor:
            codes = sorted(executor.map(pay, [0, 1]))
        self.assertEqual(codes, [200, 409])
        self.assertEqual(Order.objects.filter(status=Order.Status.PAID).count(), 1)
