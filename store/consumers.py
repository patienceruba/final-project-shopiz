# store/consumers.py
import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async

class NotificationConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        # Accept the connection
        await self.accept()
        
        # Send a welcome message
        await self.send(text_data=json.dumps({
            'type': 'connected',
            'message': 'Connected to notification service'
        }))
        
    async def disconnect(self, close_code):
        pass
        
    async def receive(self, text_data):
        # Handle incoming messages
        try:
            data = json.loads(text_data)
            # Echo back or process as needed
            await self.send(text_data=json.dumps({
                'type': 'received',
                'data': data
            }))
        except json.JSONDecodeError:
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': 'Invalid JSON'
            }))