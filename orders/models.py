from django.conf import settings
from django.db import models


class CartItem(models.Model):
    # Satu listing hanya sekali di keranjang seorang member: barang preloved stoknya selalu 1.
    member = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="cart_items")
    listing = models.ForeignKey("listings.Listing", on_delete=models.CASCADE, related_name="cart_items")
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-added_at", "-id"]
        constraints = [models.UniqueConstraint(fields=["member", "listing"], name="unique_member_listing_cart")]

    def __str__(self):
        return f"CartItem {self.pk} (member={self.member_id}, listing={self.listing_id})"


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING_PAYMENT = "pending_payment", "Menunggu pembayaran"
        PAID = "paid", "Dibayar"
        CANCELLED = "cancelled", "Dibatalkan"
        COMPLETED = "completed", "Selesai"

    class PaymentMethod(models.TextChoices):
        BANK_TRANSFER = "bank_transfer", "Transfer bank (simulasi)"
        E_WALLET = "e_wallet", "Dompet digital (simulasi)"

    class PaymentResult(models.TextChoices):
        SUCCESS = "success", "Berhasil"
        FAILED = "failed", "Gagal"

    buyer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="orders")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING_PAYMENT)
    total = models.PositiveBigIntegerField()
    # Pembayaran hanya simulasi: tidak ada data kartu atau kunci payment gateway yang disimpan.
    payment_method = models.CharField(max_length=20, choices=PaymentMethod.choices, blank=True)
    payment_result = models.CharField(max_length=10, choices=PaymentResult.choices, blank=True)
    payment_reference = models.CharField(max_length=40, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["buyer", "-created_at"])]

    def __str__(self):
        return f"Order {self.pk} ({self.get_status_display()})"


class OrderItem(models.Model):
    # Salinan judul, harga, dan foto saat checkout: riwayat tidak berubah walau listing diedit atau dihapus.
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    listing = models.ForeignKey("listings.Listing", on_delete=models.SET_NULL, null=True, related_name="order_items")
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="sold_order_items",
    )
    title = models.CharField(max_length=120)
    price = models.PositiveIntegerField()
    image_url = models.URLField(max_length=2048)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"OrderItem {self.pk} (order={self.order_id})"
