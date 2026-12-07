"""API keranjang: GET/POST /api/v1/cart/ dan DELETE /api/v1/cart/<id>/."""

from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from listings.models import Listing
from orders.access import MemberAPIView, display_name
from orders.models import CartItem


def listing_summary(listing):
    return {
        "id": listing.pk,
        "title": listing.title,
        "price": listing.price,
        "image_url": listing.image_url,
        "size": listing.size,
        "condition": listing.condition,
        "city": listing.city,
        "status": listing.status,
        "seller": {"id": listing.seller_id, "display_name": display_name(listing.seller)},
    }


def unavailable_reason(item, member):
    listing = item.listing
    if listing.status == Listing.Status.SOLD:
        return "sold"
    if listing.status == Listing.Status.HIDDEN:
        return "hidden"
    if listing.seller_id == member.pk:
        return "own"  # misalnya listing berpindah pemilik lewat admin
    return None


def cart_item_data(item, member):
    reason = unavailable_reason(item, member)
    return {
        "id": item.pk,
        "added_at": item.added_at,
        "available": reason is None,
        "unavailable_reason": reason,
        "listing": listing_summary(item.listing),
    }


def cart_items(member):
    return CartItem.objects.filter(member=member).select_related("listing__seller__profile")


class CartAPI(MemberAPIView):
    def get(self, request):
        items = [cart_item_data(item, request.user) for item in cart_items(request.user)]
        total = sum(item["listing"]["price"] for item in items if item["available"])
        return Response({"items": items, "count": len(items), "total_available": total})

    def post(self, request):
        listing_id = request.data.get("listing_id") if isinstance(request.data, dict) else None
        if isinstance(listing_id, bool) or not isinstance(listing_id, (int, str)) or not str(listing_id).isdigit():
            raise ValidationError({"listing_id": ["Pilih listing yang valid."]})

        # Hidden diperlakukan seperti tidak ada (404), sama dengan halaman detail untuk orang lain.
        listing = get_object_or_404(
            Listing.objects.select_related("seller__profile").exclude(status=Listing.Status.HIDDEN),
            pk=int(listing_id),
        )
        if listing.seller_id == request.user.pk:
            raise ValidationError({"listing_id": ["Tidak bisa memasukkan listing milikmu sendiri."]})

        existing = cart_items(request.user).filter(listing=listing).first()
        if existing:
            return Response(cart_item_data(existing, request.user), status=status.HTTP_200_OK)
        if listing.status != Listing.Status.AVAILABLE:
            return Response({"detail": "Listing ini sudah terjual."}, status=status.HTTP_409_CONFLICT)

        try:
            with transaction.atomic():
                item = CartItem.objects.create(member=request.user, listing=listing)
        except IntegrityError:
            # Dua request bersamaan untuk listing yang sama: kembalikan item yang sudah ada.
            item = cart_items(request.user).get(listing=listing)
            return Response(cart_item_data(item, request.user), status=status.HTTP_200_OK)
        item = cart_items(request.user).get(pk=item.pk)
        return Response(cart_item_data(item, request.user), status=status.HTTP_201_CREATED)


class CartItemAPI(MemberAPIView):
    def delete(self, request, pk):
        item = get_object_or_404(CartItem, pk=pk, member=request.user)
        item.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
