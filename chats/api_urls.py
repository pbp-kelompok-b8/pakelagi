from django.urls import path

from chats.api import ConversationListAPI, MarkReadAPI, MessageListAPI, UnreadCountAPI

app_name = "chats_api"

urlpatterns = [
    path("", ConversationListAPI.as_view(), name="list"),
    path("unread/", UnreadCountAPI.as_view(), name="unread"),
    path("<int:pk>/messages/", MessageListAPI.as_view(), name="messages"),
    path("<int:pk>/read/", MarkReadAPI.as_view(), name="read"),
]
