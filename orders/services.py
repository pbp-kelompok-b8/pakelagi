"""Checkout dan pembayaran simulasi.

Rebutan barang dicegah dengan mengunci baris listing (`select_for_update`) di dalam satu
transaksi, lalu mengecek ulang statusnya. Pembayar pertama menang; pesanan pembayar kedua
dibatalkan dan API membalas 409.
"""

import uuid

from django.db import transaction
from django.utils import timezone

from listings.models import Listing
from orders.models import CartItem, Order, OrderItem


class OrderError(Exception):
    def __init__(self, message, status=400, unavailable=None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.unavailable = unavailable or []


def _purchasable(listing, buyer):
    return listing is not None and listing.status == Listing.Status.AVAILABLE and listing.seller_id != buyer.pk


@transaction.atomic
def checkout(buyer, cart_item_ids=None):
    """Buat pesanan `pending_payment` dari item keranjang.

    Tanpa `cart_item_ids`: semua item yang masih bisa dibeli (yang tidak tersedia dilewati).
    Dengan `cart_item_ids`: semua item yang dipilih harus masih bisa dibeli, kalau tidak 409.
    """
    items = CartItem.objects.filter(member=buyer)
    if cart_item_ids is not None:
        items = items.filter(pk__in=cart_item_ids)
    items = list(items)
    if cart_item_ids is not None and len(items) != len(set(cart_item_ids)):
        raise OrderError("Ada item keranjang yang tidak ditemukan.", status=400)

    listing_ids = [item.listing_id for item in items]
    locked = {
        listing.pk: listing
        for listing in Listing.objects.select_for_update().filter(pk__in=listing_ids).order_by("pk")
    }
    unavailable = [pk for pk in listing_ids if not _purchasable(locked.get(pk), buyer)]

    if cart_item_ids is not None and unavailable:
        raise OrderError("Ada barang yang sudah tidak tersedia.", status=409, unavailable=unavailable)
    items = [item for item in items if item.listing_id not in unavailable]
    if not items:
        raise OrderError("Tidak ada barang di keranjang yang bisa dibeli.", status=400)

    listings = [locked[item.listing_id] for item in items]
    order = Order.objects.create(buyer=buyer, total=sum(listing.price for listing in listings))
    OrderItem.objects.bulk_create([
        OrderItem(
            order=order, listing=listing, seller_id=listing.seller_id,
            title=listing.title, price=listing.price, image_url=listing.image_url,
        )
        for listing in listings
    ])
    CartItem.objects.filter(pk__in=[item.pk for item in items]).delete()
    return order


def pay(order, method, simulate):
    """Bayar pesanan (simulasi). Mengembalikan pesanan terbaru atau melempar OrderError."""
    conflict = None
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        if order.status != Order.Status.PENDING_PAYMENT:
            raise OrderError("Pesanan ini tidak sedang menunggu pembayaran.", status=409)

        order.payment_method = method
        if simulate == "failure":
            order.payment_result = Order.PaymentResult.FAILED
            order.save(update_fields=["payment_method", "payment_result", "updated_at"])
            return order

        items = list(order.items.all())
        locked = {
            listing.pk: listing
            for listing in Listing.objects.select_for_update()
            .filter(pk__in=[item.listing_id for item in items if item.listing_id])
            .order_by("pk")
        }
        unavailable = [
            item.listing_id for item in items
            if not _purchasable(locked.get(item.listing_id), order.buyer)
        ]
        if unavailable:
            # Pembatalan tetap disimpan; error dilempar setelah transaksi selesai.
            order.status = Order.Status.CANCELLED
            order.payment_result = Order.PaymentResult.FAILED
            order.save(update_fields=["status", "payment_method", "payment_result", "updated_at"])
            conflict = OrderError(
                "Barang sudah dibeli orang lain. Pesanan dibatalkan.", status=409, unavailable=unavailable,
            )
        else:
            for listing in locked.values():
                listing.status = Listing.Status.SOLD
                listing.save(update_fields=["status", "updated_at"])  # save() juga mengisi sold_at
            order.status = Order.Status.PAID
            order.payment_result = Order.PaymentResult.SUCCESS
            order.payment_reference = "SIM-" + uuid.uuid4().hex[:12].upper()
            order.paid_at = timezone.now()
            order.save(update_fields=[
                "status", "payment_method", "payment_result", "payment_reference", "paid_at", "updated_at",
            ])
    if conflict:
        raise conflict
    return order


def change_status(order, allowed_from, new_status, message):
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        if order.status != allowed_from:
            raise OrderError(message, status=409)
        order.status = new_status
        order.save(update_fields=["status", "updated_at"])
    return order
