"""Login, registrasi, dan logout berbasis token untuk aplikasi mobile (`/api/v1/auth/`).

Aplikasi mengirim `Authorization: Token <key>` di setiap request, tanpa cookie dan tanpa CSRF.
Situs web tetap memakai sesi Django lewat `/api/v1/accounts/` dan halaman HTML.
"""

from django.db import DatabaseError, transaction
from rest_framework.authentication import TokenAuthentication
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import APIException
from rest_framework.parsers import JSONParser
from rest_framework.permissions import AllowAny
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from accounts.api import account_session, error
from accounts.forms import LoginForm, RegistrationForm

INVALID_CREDENTIALS = "Username atau kata sandi salah."


class AuthAttemptThrottle(AnonRateThrottle):
    # Batasi percobaan login/registrasi per IP untuk menahan tebak-tebakan kata sandi.
    scope = "auth_attempt"
    rate = "10/min"


def token_session(user, status):
    # Token lama dicabut setiap login: satu token aktif per akun, dan token yang bocor tidak berlaku lagi.
    with transaction.atomic():
        Token.objects.filter(user=user).delete()
        token = Token.objects.create(user=user)
    body = account_session(user)
    body["is_moderator"] = user.is_superuser
    body["token"] = token.key
    return Response(body, status=status)


def credential_strings(data, fields):
    # True bila semua field ada dan berupa string (bukan angka, list, atau objek).
    return isinstance(data, dict) and all(isinstance(data.get(field), str) for field in fields)


class AuthTokenAPIView(APIView):
    # Hanya token: tidak membaca cookie sesi, jadi tidak perlu dan tidak memakai CSRF.
    authentication_classes = [TokenAuthentication]
    permission_classes = [AllowAny]
    parser_classes = [JSONParser]
    renderer_classes = [JSONRenderer]
    http_method_names = ["post", "options"]

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response

    def handle_exception(self, exc):
        # Bentuk error sama dengan API akun: {"error": {"code": ..., "message": ...}}.
        if isinstance(exc, DatabaseError):
            return error("server_error", "Operasi gagal. Silakan coba lagi.", 500)
        if isinstance(exc, APIException):
            messages = {
                "throttled": "Terlalu banyak percobaan. Coba lagi sebentar lagi.",
                "authentication_failed": "Sesi login tidak valid. Silakan masuk kembali.",
                "parse_error": "JSON tidak valid.",
                "method_not_allowed": "Method tidak didukung.",
                "unsupported_media_type": "Gunakan Content-Type application/json.",
            }
            code = exc.default_code
            response = error(code, messages.get(code, "Request tidak dapat diproses."), exc.status_code)
            if code == "authentication_failed":
                response["WWW-Authenticate"] = "Token"
            return response
        return super().handle_exception(exc)


class TokenLoginView(AuthTokenAPIView):
    # POST /api/v1/auth/token/  {"username", "password"}
    throttle_classes = [AuthAttemptThrottle]

    def post(self, request):
        data = request.data
        if not credential_strings(data, ("username", "password")):
            return error("invalid_credentials", INVALID_CREDENTIALS, 401)
        form = LoginForm(request, data={"username": data["username"], "password": data["password"]})
        if not form.is_valid():
            # Pesan sama untuk username tidak ada dan kata sandi salah (tidak membocorkan akun).
            return error("invalid_credentials", INVALID_CREDENTIALS, 401)
        return token_session(form.get_user(), 200)


class TokenRegisterView(AuthTokenAPIView):
    # POST /api/v1/auth/register/  {"username", "password", "password_confirmation", "email"?}
    throttle_classes = [AuthAttemptThrottle]

    def post(self, request):
        data = request.data
        if not isinstance(data, dict):
            return error("validation_error", "Periksa kembali data yang dikirim.", 400)
        invalid = {
            name: ["Field harus berupa string."]
            for name in ("username", "email", "password", "password_confirmation")
            if name in data and not isinstance(data[name], str)
        }
        if invalid:
            return error("validation_error", "Periksa kembali data yang dikirim.", 400, invalid)
        # Validasi memakai form web yang sama (username unik, aturan kata sandi Django).
        form = RegistrationForm({
            "username": data.get("username", ""), "email": data.get("email", ""),
            "password1": data.get("password", ""), "password2": data.get("password_confirmation", ""),
        })
        if not form.is_valid():
            names = {"password1": "password", "password2": "password_confirmation"}
            fields = {names.get(key, key): list(value) for key, value in form.errors.items()}
            return error("validation_error", "Periksa kembali data yang dikirim.", 400, fields)
        return token_session(form.save(), 201)


class TokenLogoutView(AuthTokenAPIView):
    # POST /api/v1/auth/logout/  dengan header token; token dihapus sehingga tidak bisa dipakai lagi.
    def post(self, request):
        if request.auth is not None:
            request.auth.delete()
        return Response(status=204)
