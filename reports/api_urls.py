from django.urls import path
from reports import api_views

app_name = "reports_api"
urlpatterns = [
    path("", api_views.report_list, name="report-list"),
    path("<uuid:report_id>/", api_views.report_detail, name="report-detail"),
    path("moderation/reports/", api_views.moderation_report_list, name="api_moderation_report_list"),
    path("moderation/reports/<uuid:report_id>/", api_views.moderation_report_detail, name="api_moderation_report_detail"),
]