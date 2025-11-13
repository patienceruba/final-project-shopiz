from django.test import TestCase
import asyncio
import django
import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'your_project.settings')
django.setup()

from channels.testing import WebsocketCommunicator
from bot.consumers import ChatConsumer  # Replace with your actual app name

async def test_websocket_connection():
    communicator = WebsocketCommunicator(ChatConsumer.as_asgi(), "/ws/chat/1/")
    connected, subprotocol = await communicator.connect()
    print(f"Connected: {connected}")
    if connected:
        await communicator.disconnect()

asyncio.run(test_websocket_connection())