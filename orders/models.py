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
