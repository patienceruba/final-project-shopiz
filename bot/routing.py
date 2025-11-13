# routing.py
from django.urls import re_path
from . import consumers, consumers_dashboard

websocket_urlpatterns = [
    re_path(r"ws/chat/(?P<conversation_id>\d+)/$", consumers.ChatConsumer.as_asgi()),
    re_path(r"ws/dashboard/$", consumers_dashboard.DashboardConsumer.as_asgi()),
]