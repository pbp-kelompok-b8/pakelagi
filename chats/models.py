from django.conf import settings
from django.db import models

MAX_MESSAGE_LENGTH = 1000


class Conversation(models.Model):
    # Satu percakapan per (listing, pembeli). Penjual selalu pemilik listing saat percakapan dibuat.
    listing = models.ForeignKey("listings.Listing", on_delete=models.CASCADE, related_name="conversations")
    buyer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="buyer_conversations")
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="seller_conversations",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-id"]
        constraints = [models.UniqueConstraint(fields=["listing", "buyer"], name="unique_listing_buyer_conversation")]

    def __str__(self):
        return f"Conversation {self.pk} (listing={self.listing_id})"

    def has_participant(self, user):
        return user.pk in (self.buyer_id, self.seller_id)


class Message(models.Model):
    # Teks biasa: disimpan apa adanya dan klien menampilkannya tanpa HTML atau markdown.
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chat_messages")
    body = models.TextField(max_length=MAX_MESSAGE_LENGTH)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["id"]
        indexes = [models.Index(fields=["conversation", "id"])]

    def __str__(self):
        return f"Message {self.pk} (conversation={self.conversation_id})"
