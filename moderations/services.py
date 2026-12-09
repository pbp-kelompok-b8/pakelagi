"""Aturan moderasi untuk API mobile.

Aturannya sama dengan view web di `moderations/views.py` (yang sengaja tidak diubah):
laporan yang sudah selesai tidak bisa dibuka lagi, penolakan wajib disertai catatan,
dan hanya panduan berstatus Disetujui yang bisa diterbitkan.
"""

from django.db.models import Count, Q
from django.utils import timezone

from reports.models import Report
from sustainableguides.models import Guide

REPORT_STATUSES = tuple(value for value, _ in Report.STATUS)
GUIDE_TABS = ("pending", "approved", "published", "rejected")


class ModerationError(Exception):
    """Aturan moderasi dilanggar. `fields` diisi bila kesalahan milik satu field input."""

    def __init__(self, message, status=400, field=None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.field = field


def report_queryset():
    return Report.objects.select_related(
        "reporter__profile", "listing__seller__profile",
    ).annotate(notes_total=Count("report_id", distinct=True))


def waiting_publish_guides(guides=None):
    # Disetujui tetapi belum tampil: belum diterbitkan atau jadwal terbitnya di masa depan.
    guides = Guide.objects.all() if guides is None else guides
    return guides.filter(status="DISETUJUI").filter(
        Q(is_published=False) | Q(date_published__isnull=True) | Q(date_published__gt=timezone.now())
    )


def guides_for_tab(tab):
    guides = Guide.objects.select_related("author__profile", "approved_by__profile").order_by("-date_submitted")
    if tab == "approved":
        return waiting_publish_guides(guides)
    if tab == "published":
        return guides.published()
    if tab == "rejected":
        return guides.filter(status="DITOLAK")
    return guides.filter(status="PENDING")


def summary():
    # order_by() kosong supaya ordering bawaan model tidak ikut masuk GROUP BY.
    report_counts = dict(
        Report.objects.order_by().values("status").annotate(total=Count("pk")).values_list("status", "total")
    )
    guides = Guide.objects.all()
    return {
        "reports": {status: report_counts.get(status, 0) for status in REPORT_STATUSES},
        "guides": {
            "pending": guides.filter(status="PENDING").count(),
            "approved": waiting_publish_guides(guides).count(),
            "published": guides.published().count(),
            "rejected": guides.filter(status="DITOLAK").count(),
        },
        "latest_reports": list(report_queryset().filter(status="open").order_by("-created_at")[:3]),
    }
