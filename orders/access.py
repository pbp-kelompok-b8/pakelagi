from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import BasePermission
from rest_framework.renderers import JSONRenderer
from rest_framework.views import APIView

from accounts.authentication import TokenOrSessionAuthentication
from profiles.access import has_complete_profile


class HasCompleteProfile(BasePermission):
    # Pesan diawali "Lengkapi profil" supaya klien mobile bisa membedakannya dari sesi yang habis.
    message = "Lengkapi profil untuk memakai keranjang dan pesanan."

    def has_permission(self, request, view):
        return has_complete_profile(request.user)


@method_decorator(never_cache, name="dispatch")
class MemberAPIView(APIView):
    # Dasar endpoint keranjang, pesanan, dan chat: sesi Django (web) atau token (mobile), JSON,
    # dan hanya member berprofil lengkap.
    authentication_classes = [TokenOrSessionAuthentication, SessionAuthentication]
    permission_classes = [HasCompleteProfile]
    renderer_classes = [JSONRenderer]


def display_name(user):
    if user is None:
        return "Akun Pakelagi"
    profile = getattr(user, "profile", None)
    name = profile.display_name.strip() if profile else ""
    return name or user.username
