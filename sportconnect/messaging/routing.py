from django.urls import path

from messaging import consumers as messaging_consumers
from videos import consumers as video_consumers

websocket_urlpatterns = [
    path(
        "ws/conversations/<uuid:public_id>/",
        messaging_consumers.ConversationConsumer.as_asgi(),
    ),
    path(
        "ws/streams/<slug:slug>/chat/",
        video_consumers.StreamChatConsumer.as_asgi(),
    ),
]
