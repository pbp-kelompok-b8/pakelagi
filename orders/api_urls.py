from django.urls import path

from orders.api import (CheckoutAPI, OrderCancelAPI, OrderCompleteAPI, OrderDetailAPI, OrderListAPI, OrderPayAPI,
                        SalesAPI)

app_name = "orders_api"

urlpatterns = [
    path("", OrderListAPI.as_view(), name="list"),
    path("checkout/", CheckoutAPI.as_view(), name="checkout"),
    path("sales/", SalesAPI.as_view(), name="sales"),
    path("<int:pk>/", OrderDetailAPI.as_view(), name="detail"),
    path("<int:pk>/pay/", OrderPayAPI.as_view(), name="pay"),
    path("<int:pk>/cancel/", OrderCancelAPI.as_view(), name="cancel"),
    path("<int:pk>/complete/", OrderCompleteAPI.as_view(), name="complete"),
]
