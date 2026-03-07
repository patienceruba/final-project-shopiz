# consumers.py
import json
from datetime import datetime
from channels.generic.websocket import AsyncWebsocketConsumer
from asgiref.sync import sync_to_async

# Import chatbot and Product model
from .chatbot import get_chatbot
from store.models import Product

@sync_to_async
def get_all_products():
    return list(Product.objects.all())

class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.conversation_id = self.scope['url_route']['kwargs']['conversation_id']
        self.room_group_name = f'chat_{self.conversation_id}'

        # Join room group
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )

        await self.accept()
        print(f"WebSocket connected for conversation {self.conversation_id}")

    async def disconnect(self, close_code):
        # Leave room group
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )
        print(f"WebSocket disconnected for conversation {self.conversation_id}")

    async def receive(self, text_data):
        print(f"Received WebSocket message: {text_data}")
        text_data_json = json.loads(text_data)
        message = text_data_json['message']
        sender = text_data_json.get('sender', 'user')  # Get sender or default to 'user'
        
        try:
            # Get chatbot instance
            chatbot = await sync_to_async(get_chatbot)()
            print("Got chatbot instance")

            # ---------- Dynamic Price Lookup ----------

            message_lower = message.lower()
            price_keywords = ['price', 'cost', 'how much', 'rate']
            name_keyword = ["who am i", "what's my name", 'do you know me', 'who am i']
            product_keyword = ["do you have", "any ", "describe", "specifications"]
            list_products_keywords = ['what products do you have', 'list products', 'show products']

            # product_description = []
            response = None

            if any(keyword in message_lower for keyword in price_keywords):
                # Fetch products safely
                products = await get_all_products()
                for product in products:
                    if product.title.lower() in message_lower:
                        response = f"The price of {product.title} is ${product.price}."
                        break
                if not response:
                    response = "Sorry, I couldn't find that product. Please check the product page."

            elif any(keyword in message_lower for keyword in name_keyword):
                response = f"Your username is {sender}."

            elif any(keyword in message_lower for keyword in product_keyword):
                products = await get_all_products()
                for product in products:
                    if product.title.lower() in message_lower:
                        response = f" yes I, can see {product.title} with Specifications :\n{product.description}"
                        break
                else:  # only runs if no break (product not found)
                    response = "Sorry, I couldn't find that product. Please check the product page."

                # ---------- List all products ----------
            elif any(k in message_lower for k in list_products_keywords):
                if products:
                    product_list = "\n".join(
                        f"- {p.title} (${p.price})" for p in products
                    )
                    response = f"We currently offer the following products:\n{product_list}"
                else:
                    response = "We currently have no products available."

            else:
                # Fallback to chatbot
                response = await sync_to_async(chatbot.get_response)(message)



            print(f"Chatbot/price response: {response}")

            # Send response to room group
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'chat_message',
                    'message': response,
                    'sender': 'bot',
                    'timestamp': str(datetime.now()),
                    'is_bot': True
                }
            )
            print("Sent response to channel layer")

        except Exception as e:
            print(f"Error in receive method: {e}")
            # Send error message to WebSocket
            await self.send(text_data=json.dumps({
                'message': "Sorry, I encountered an error processing your message.",
                'sender': 'system',
                'timestamp': str(datetime.now()),
                'is_bot': False
            }))

    async def chat_message(self, event):
        message = event['message']
        sender = event.get('sender', 'bot')
        timestamp = event.get('timestamp', str(datetime.now()))
        is_bot = event.get('is_bot', True)
        
        print(f"Sending message to WebSocket: {message} from {sender}")

        # Send message to WebSocket
        await self.send(text_data=json.dumps({
            'message': message,
            'sender': sender,
            'timestamp': timestamp,
            'is_bot': is_bot
        }))
