# chat/consumers_dashboard.py
import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from .models import Conversation

class DashboardConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.user = self.scope['user']
        if not self.user.is_authenticated:
            await self.close()
        else:
            self.group_name = f"dashboard_{self.user.id}"
            await self.channel_layer.group_add(self.group_name, self.channel_name)
            await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive(self, text_data):
        # Not expecting any messages from client
        pass

    async def conversation_update(self, event):
        await self.send(text_data=json.dumps(event['data']))

    @database_sync_to_async
    def get_user_conversations(self):
        if self.user.role == 'support':
            conversations = Conversation.objects.filter(support=self.user)
        else:
            conversations = Conversation.objects.filter(client=self.user)
        data = []
        for conv in conversations:
            last_msg = conv.last_message
            data.append({
                'conversation_id': conv.id,
                'client': conv.client.username,
                'support': conv.support.username,
                'last_message': last_msg.content if last_msg else '',
                'last_sender': last_msg.sender.username if last_msg else '',
                'last_time': str(last_msg.timestamp) if last_msg else '',
            })
        return data
