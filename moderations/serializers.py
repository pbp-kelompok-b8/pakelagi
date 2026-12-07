"""Bentuk JSON API moderasi. Hanya dipakai superuser lewat `/api/v1/moderation/`."""

from rest_framework import serializers

from reports.models import Report, ReportModeratorNote


def display_name(user):
    # Nama tampilan dari profil; kosong bila akun belum melengkapi profil.
    profile = getattr(user, "profile", None) if user is not None else None
    return profile.display_name.strip() if profile else ""


class ModerationReportSerializer(serializers.ModelSerializer):
    reporter = serializers.SerializerMethodField()
    listing = serializers.SerializerMethodField()
    notes_count = serializers.SerializerMethodField()

    class Meta:
        model = Report
        fields = (
            "id", "reason", "description", "status", "created_at", "updated_at",
            "listing_title", "notes_count", "reporter", "listing",
        )
        read_only_fields = fields

    def get_reporter(self, report):
        user = report.reporter
        return {"id": user.pk, "username": user.username, "display_name": display_name(user)}

    def get_listing(self, report):
        listing = report.listing
        if listing is None:
            return None
        return {
            "id": listing.pk,
            "title": listing.title,
            "price": listing.price,
            "image_url": listing.image_url,
            "status": listing.status,
            "city": listing.city,
            "seller_name": display_name(listing.seller) or "Penjual Pakelagi",
        }

    def get_notes_count(self, report):
        annotated = getattr(report, "notes_total", None)
        if annotated is not None:
            return annotated
        return ReportModeratorNote.objects.filter(report_id=report).count()


class ModerationNoteSerializer(serializers.ModelSerializer):
    moderator_name = serializers.SerializerMethodField()

    class Meta:
        model = ReportModeratorNote
        fields = ("id", "note", "moderator_name", "created_at")
        read_only_fields = fields

    def get_moderator_name(self, note):
        return display_name(note.moderator_id) or note.moderator_id.username


class ModerationReportDetailSerializer(ModerationReportSerializer):
    notes = serializers.SerializerMethodField()

    class Meta(ModerationReportSerializer.Meta):
        fields = ModerationReportSerializer.Meta.fields + ("notes",)
        read_only_fields = fields

    def get_notes(self, report):
        notes = (
            ReportModeratorNote.objects.filter(report_id=report)
            .select_related("moderator_id__profile")
            .order_by("-created_at")
        )
        return ModerationNoteSerializer(notes, many=True).data
