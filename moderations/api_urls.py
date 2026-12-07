from django.urls import path

from moderations import api

app_name = "moderation_api"
urlpatterns = [
    path("summary/", api.SummaryView.as_view(), name="summary"),
]
