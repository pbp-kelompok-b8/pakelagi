"""API pesanan: checkout, bayar (simulasi), batal, selesai, riwayat pembeli, dan penjualan."""

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from orders.access import MemberAPIView, display_name
from orders.models import Order, OrderItem
from orders.services import OrderError, change_status, checkout, pay


class OrderPagination(PageNumberPagination):
    page_size = 12


def item_data(item):
    return {
        "id": item.pk,
        "listing_id": item.listing_id,
        "title": item.title,
        "price": item.price,
        "image_url": item.image_url,
        "seller": {"id": item.seller_id, "display_name": display_name(item.seller)},
    }


def order_data(order):
    return {
        "id": order.pk,
        "status": order.status,
        "status_label": order.get_status_display(),
        "payment_method": order.payment_method or None,
        "payment_result": order.payment_result or None,
        "payment_reference": order.payment_reference or None,
        "total": order.total,
        "created_at": order.created_at,
        "paid_at": order.paid_at,
        "items": [item_data(item) for item in order.items.all()],
    }


def buyer_orders(user):
    return Order.objects.filter(buyer=user).prefetch_related("items__seller__profile")


def error_response(error):
    body = {"detail": error.message}
    if error.unavailable:
        body["unavailable"] = error.unavailable
    return Response(body, status=error.status)


class CheckoutAPI(MemberAPIView):
    # POST /api/v1/orders/checkout/  opsional {"cart_item_ids": [..]}
    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        ids = data.get("cart_item_ids")
        if ids is not None:
            if not isinstance(ids, list) or not ids or not all(
                isinstance(pk, int) and not isinstance(pk, bool) for pk in ids
            ):
                raise ValidationError({"cart_item_ids": ["Kirim daftar id item keranjang."]})
        try:
            order = checkout(request.user, ids)
        except OrderError as error:
            return error_response(error)
        return Response(order_data(buyer_orders(request.user).get(pk=order.pk)), status=status.HTTP_201_CREATED)


class OrderListAPI(MemberAPIView):
    # GET /api/v1/orders/?status=...  riwayat pesanan pembeli
    def get(self, request):
        orders = buyer_orders(request.user)
        status_filter = request.query_params.get("status", "")
        if status_filter in Order.Status.values:
            orders = orders.filter(status=status_filter)
        paginator = OrderPagination()
        page = paginator.paginate_queryset(orders, request, view=self)
        return paginator.get_paginated_response([order_data(order) for order in page])


class OrderDetailAPI(MemberAPIView):
    def get(self, request, pk):
        return Response(order_data(get_object_or_404(buyer_orders(request.user), pk=pk)))


class OrderPayAPI(MemberAPIView):
    # POST /api/v1/orders/<id>/pay/  {"method": "bank_transfer"|"e_wallet", "simulate": "success"|"failure"}
    def post(self, request, pk):
        order = get_object_or_404(Order, pk=pk, buyer=request.user)
        data = request.data if isinstance(request.data, dict) else {}
        errors = {}
        if data.get("method") not in Order.PaymentMethod.values:
            errors["method"] = ["Pilih metode pembayaran: bank_transfer atau e_wallet."]
        if data.get("simulate", "success") not in ("success", "failure"):
            errors["simulate"] = ["Nilai simulasi harus success atau failure."]
        if errors:
            raise ValidationError(errors)
        try:
            pay(order, data["method"], data.get("simulate", "success"))
        except OrderError as error:
            return error_response(error)
        return Response(order_data(buyer_orders(request.user).get(pk=pk)))


class OrderCancelAPI(MemberAPIView):
    def post(self, request, pk):
        order = get_object_or_404(Order, pk=pk, buyer=request.user)
        try:
            change_status(order, Order.Status.PENDING_PAYMENT, Order.Status.CANCELLED,
                          "Hanya pesanan yang menunggu pembayaran yang bisa dibatalkan.")
        except OrderError as error:
            return error_response(error)
        return Response(order_data(buyer_orders(request.user).get(pk=pk)))


class OrderCompleteAPI(MemberAPIView):
    def post(self, request, pk):
        order = get_object_or_404(Order, pk=pk, buyer=request.user)
        try:
            change_status(order, Order.Status.PAID, Order.Status.COMPLETED,
                          "Hanya pesanan yang sudah dibayar yang bisa diselesaikan.")
        except OrderError as error:
            return error_response(error)
        return Response(order_data(buyer_orders(request.user).get(pk=pk)))


class SalesAPI(MemberAPIView):
    # GET /api/v1/orders/sales/  barang milikku yang terjual lewat aplikasi
    def get(self, request):
        items = (
            OrderItem.objects.filter(
                seller=request.user, order__status__in=[Order.Status.PAID, Order.Status.COMPLETED],
            )
            .select_related("order__buyer__profile")
            .order_by("-order__paid_at", "-id")
        )
        paginator = OrderPagination()
        page = paginator.paginate_queryset(items, request, view=self)
        return paginator.get_paginated_response([
            {
                "order_id": item.order_id,
                "order_status": item.order.status,
                "order_status_label": item.order.get_status_display(),
                "paid_at": item.order.paid_at,
                "buyer": {"id": item.order.buyer_id, "display_name": display_name(item.order.buyer)},
                "listing_id": item.listing_id,
                "title": item.title,
                "price": item.price,
                "image_url": item.image_url,
            }
            for item in page
        ])
