from django.urls import path

from orders.cart import CartAPI, CartItemAPI

app_name = "cart_api"

urlpatterns = [
    path("", CartAPI.as_view(), name="cart"),
    path("<int:pk>/", CartItemAPI.as_view(), name="item"),
]
