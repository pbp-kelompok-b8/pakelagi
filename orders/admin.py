from django.contrib import admin

from orders.models import CartItem


@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ("member", "listing", "added_at")
    search_fields = ("member__username", "listing__title")
