"""Credential exchange for non-session API clients."""

from rest_framework.authentication import TokenAuthentication
from rest_framework.authtoken.models import Token
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.api import AccountsAPIView, RegisterView, account_session, error
from accounts.forms import LoginForm


def token_session(user):
    token, _ = Token.objects.get_or_create(user=user)
    return {"token": token.key, **account_session(user)}


class PublicTokenCredentials:
    # These endpoints authenticate credentials in their body, never cookies.
    # Do not establish a Django session: they are intentionally CSRF-free.
    authentication_classes = []

    def initial(self, request, *args, **kwargs):
        APIView.initial(self, request, *args, **kwargs)


class TokenLoginView(PublicTokenCredentials, AccountsAPIView):
    def post(self, request):
        data = request.data
        if not isinstance(data, dict) or any(
            not isinstance(data.get(field), str) for field in ("username", "password")
        ):
            return error("invalid_credentials", "Username atau kata sandi salah.", 401)
        form = LoginForm(request, data=data)
        if not form.is_valid():
            return error("invalid_credentials", "Username atau kata sandi salah.", 401)
        return Response(token_session(form.get_user()))


class TokenRegisterView(PublicTokenCredentials, RegisterView):
    def registration_response(self, request, user):
        return Response(token_session(user), status=201)


class TokenLogoutView(AccountsAPIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def initial(self, request, *args, **kwargs):
        # Token-only endpoint: reject missing credentials as 401, not CSRF 403.
        APIView.initial(self, request, *args, **kwargs)

    def post(self, request):
        # Only the token validated by DRF may be revoked, never a body parameter
        # or another user's token, and session-only requests cannot revoke one.
        request.auth.delete()
        return Response(status=204)
