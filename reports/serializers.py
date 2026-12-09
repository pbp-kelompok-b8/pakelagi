from rest_framework import serializers

from reports.models import Report

class ReportSerializer(serializers.ModelSerializer):
    reporter_username = serializers.CharField(source="reporter.username", read_only=True)

    class Meta:
        model = Report
        fields = [
            "id",
            "reporter",
            "reporter_username",
            "listing",
            "listing_title",
            "reason",
            "description",
            "status",
            "moderation_note",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "reporter", "reporter_username", "created_at", "updated_at"]

    def validate(self, attrs):
        request = self.context.get("request")
        is_staff = bool(request and request.user and (request.user.is_staff or request.user.is_superuser))
        if not is_staff:
            attrs.pop("status", None)
            attrs.pop("moderation_note", None)
        return attrs