from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsSuperOrAdminOrReadOnly(BasePermission):
    message = "Akses ditolak. Pastikan akun memiliki izin untuk tindakan ini."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.method in SAFE_METHODS or request.method == "POST":
            return True
        if request.method in ("PUT", "PATCH", "DELETE"):
            return True
        return bool(request.user.is_staff or request.user.is_superuser)

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        if request.user.is_staff or request.user.is_superuser:
            return True
        return obj.reporter_id == request.user.id and obj.status == "Open"