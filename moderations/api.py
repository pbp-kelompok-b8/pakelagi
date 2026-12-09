"""REST API moderasi untuk aplikasi mobile (`/api/v1/moderation/`).

Hanya superuser, sama seperti halaman web `/moderation/`. `is_staff` saja tidak cukup.
"""

from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import BasePermission
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.authentication import TokenOrSessionAuthentication
from moderations import services
from moderations.serializers import ModerationReportSerializer


class IsModerator(BasePermission):
    message = "Hanya moderator yang bisa membuka halaman ini."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_superuser)


@method_decorator(never_cache, name="dispatch")
class ModerationAPIView(APIView):
    # Web memakai sesi; aplikasi mobile memakai header "Authorization: Token <key>".
    authentication_classes = [TokenOrSessionAuthentication, SessionAuthentication]
    renderer_classes = [JSONRenderer]
    permission_classes = [IsModerator]


class SummaryView(ModerationAPIView):
    def get(self, request):
        data = services.summary()
        data["latest_reports"] = ModerationReportSerializer(data["latest_reports"], many=True).data
        return Response(data)
