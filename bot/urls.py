# urls.py
from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('start/<int:user_id>/', views.start_chat, name='start_chat'), 
    path('bot/', views.start_bot_chat, name='start_bot_chat'),
    path('room/<int:conversation_id>/', views.chat_room, name='chat_room'),
    path('api/messages/<int:conversation_id>/', views.get_conversation_messages, name='get_messages'),
    path('api/send/<int:conversation_id>/', views.send_message_api, name='send_message_api'),
    path('api/websocket-status/<int:conversation_id>/', views.websocket_status, name='websocket_status'),
]