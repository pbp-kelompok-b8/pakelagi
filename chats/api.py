"""API chat pembeli–penjual (`/api/v1/chats/`). Pesan baru diambil klien dengan polling `?after=<id>`."""

from django.db import IntegrityError, transaction
from django.db.models import Count, OuterRef, Q, Subquery
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle

from chats.models import MAX_MESSAGE_LENGTH, Conversation, Message
from listings.models import Listing
from orders.access import MemberAPIView, display_name

PAGE_SIZE = 30


class ConversationPagination(PageNumberPagination):
    page_size = 20


def conversations_for(user):
    last = Message.objects.filter(conversation=OuterRef("pk")).order_by("-id")
    return (
        Conversation.objects.filter(Q(buyer=user) | Q(seller=user))
        .select_related("listing", "buyer__profile", "seller__profile")
        .annotate(
            unread=Count("messages", filter=Q(messages__read_at__isnull=True) & ~Q(messages__sender=user)),
            last_body=Subquery(last.values("body")[:1]),
            last_sender=Subquery(last.values("sender_id")[:1]),
            last_created=Subquery(last.values("created_at")[:1]),
        )
    )


def conversation_data(conversation, user):
    is_buyer = conversation.buyer_id == user.pk
    other = conversation.seller if is_buyer else conversation.buyer
    listing = conversation.listing
    last_body = getattr(conversation, "last_body", None)
    return {
        "id": conversation.pk,
        "role": "buyer" if is_buyer else "seller",
        "listing": {
            "id": listing.pk, "title": listing.title, "image_url": listing.image_url,
            "price": listing.price, "status": listing.status,
        },
        "other": {"id": other.pk, "display_name": display_name(other)},
        "last_message": None if last_body is None else {
            "body": last_body,
            "sender_id": conversation.last_sender,
            "created_at": conversation.last_created,
        },
        "unread_count": getattr(conversation, "unread", 0),
        "updated_at": conversation.updated_at,
    }


def message_data(message):
    return {
        "id": message.pk,
        "sender_id": message.sender_id,
        "body": message.body,
        "created_at": message.created_at,
        "read_at": message.read_at,
    }


def participant_conversation(user, pk):
    # Bukan peserta → 404, supaya keberadaan percakapan orang lain tidak bisa ditebak.
    return get_object_or_404(conversations_for(user), pk=pk)


class ConversationListAPI(MemberAPIView):
    def get(self, request):
        paginator = ConversationPagination()
        page = paginator.paginate_queryset(conversations_for(request.user), request, view=self)
        return paginator.get_paginated_response([conversation_data(c, request.user) for c in page])

    def post(self, request):
        listing_id = request.data.get("listing_id") if isinstance(request.data, dict) else None
        if isinstance(listing_id, bool) or not isinstance(listing_id, (int, str)) or not str(listing_id).isdigit():
            raise ValidationError({"listing_id": ["Pilih listing yang valid."]})
        listing = get_object_or_404(Listing, pk=int(listing_id))

        existing = Conversation.objects.filter(listing=listing, buyer=request.user).first()
        if existing:
            return Response(
                conversation_data(conversations_for(request.user).get(pk=existing.pk), request.user),
                status=status.HTTP_200_OK,
            )
        if listing.status == Listing.Status.HIDDEN:
            return Response({"detail": "Listing tidak ditemukan."}, status=status.HTTP_404_NOT_FOUND)
        if listing.seller_id == request.user.pk:
            raise ValidationError({"listing_id": ["Tidak bisa chat untuk listing milikmu sendiri."]})
        if listing.status != Listing.Status.AVAILABLE:
            return Response({"detail": "Listing ini sudah terjual."}, status=status.HTTP_409_CONFLICT)

        try:
            with transaction.atomic():
                conversation = Conversation.objects.create(
                    listing=listing, buyer=request.user, seller_id=listing.seller_id,
                )
            code = status.HTTP_201_CREATED
        except IntegrityError:
            conversation = Conversation.objects.get(listing=listing, buyer=request.user)
            code = status.HTTP_200_OK
        return Response(
            conversation_data(conversations_for(request.user).get(pk=conversation.pk), request.user), status=code,
        )


def _positive_int(value):
    return int(value) if isinstance(value, str) and value.isdigit() else None


class ChatSendThrottle(UserRateThrottle):
    # Batas kirim pesan per akun, mencegah spam ke penjual.
    scope = "chat_send"
    rate = "30/min"


class MessageListAPI(MemberAPIView):
    def get_throttles(self):
        # Hanya kirim pesan yang dibatasi; polling GET tetap bebas.
        return [ChatSendThrottle()] if self.request.method == "POST" else []

    def get(self, request, pk):
        conversation = participant_conversation(request.user, pk)
        messages = Message.objects.filter(conversation=conversation)
        after = _positive_int(request.query_params.get("after"))
        before = _positive_int(request.query_params.get("before"))

        if after is not None:
            # Polling: pesan setelah id terakhir yang dimiliki klien, urut lama → baru.
            rows = list(messages.filter(id__gt=after).order_by("id")[:PAGE_SIZE + 1])
            has_more = len(rows) > PAGE_SIZE
            rows = rows[:PAGE_SIZE]
        else:
            if before is not None:
                messages = messages.filter(id__lt=before)
            rows = list(messages.order_by("-id")[:PAGE_SIZE + 1])
            has_more = len(rows) > PAGE_SIZE
            rows = list(reversed(rows[:PAGE_SIZE]))
        return Response({"results": [message_data(m) for m in rows], "has_more": has_more})

    def post(self, request, pk):
        conversation = participant_conversation(request.user, pk)
        body = request.data.get("body") if isinstance(request.data, dict) else None
        if not isinstance(body, str) or not body.strip():
            raise ValidationError({"body": ["Pesan tidak boleh kosong."]})
        body = body.strip()
        if len(body) > MAX_MESSAGE_LENGTH:
            raise ValidationError({"body": [f"Pesan maksimal {MAX_MESSAGE_LENGTH} karakter."]})
        with transaction.atomic():
            message = Message.objects.create(conversation=conversation, sender=request.user, body=body)
            Conversation.objects.filter(pk=conversation.pk).update(updated_at=timezone.now())
        return Response(message_data(message), status=status.HTTP_201_CREATED)


class MarkReadAPI(MemberAPIView):
    def post(self, request, pk):
        conversation = participant_conversation(request.user, pk)
        Message.objects.filter(conversation=conversation, read_at__isnull=True).exclude(
            sender=request.user,
        ).update(read_at=timezone.now())
        return Response({"unread_count": 0})


class UnreadCountAPI(MemberAPIView):
    def get(self, request):
        unread = Message.objects.filter(
            Q(conversation__buyer=request.user) | Q(conversation__seller=request.user),
            read_at__isnull=True,
        ).exclude(sender=request.user).count()
        return Response({"unread": unread})
