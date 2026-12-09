from django.contrib import admin

from orders.models import CartItem, Order, OrderItem


@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ("member", "listing", "added_at")
    search_fields = ("member__username", "listing__title")


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("listing", "seller", "title", "price", "image_url")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "buyer", "status", "total", "payment_result", "created_at", "paid_at")
    list_filter = ("status", "payment_method", "payment_result")
    search_fields = ("buyer__username", "payment_reference")
    readonly_fields = ("payment_reference", "created_at", "updated_at", "paid_at")
    inlines = [OrderItemInline]
