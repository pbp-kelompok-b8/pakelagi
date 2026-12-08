from django.urls import path

from accounts.token_api import TokenLoginView, TokenLogoutView, TokenRegisterView

app_name = "auth_api"
urlpatterns = [
    path("token/", TokenLoginView.as_view(), name="token"),
    path("register/", TokenRegisterView.as_view(), name="register"),
    path("logout/", TokenLogoutView.as_view(), name="logout"),
]
