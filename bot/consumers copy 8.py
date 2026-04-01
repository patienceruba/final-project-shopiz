# bot/consumers.py
import json
import re
import logging
from datetime import datetime
from channels.generic.websocket import AsyncWebsocketConsumer
from asgiref.sync import sync_to_async
from django.contrib.auth.models import AnonymousUser

# Import your existing chatbot
from .chatbot import get_chatbot
from store.models import Order, OrderItem
from django.db import models

logger = logging.getLogger(__name__)


# ==================== ORDER HELPER FUNCTIONS ====================

@sync_to_async
def get_user_orders(user):
    """Get all orders for a user"""
    if user and not isinstance(user, AnonymousUser):
        try:
            return list(Order.objects.filter(user=user).order_by('-created_at'))
        except Exception as e:
            print(f"Error getting user orders: {e}")
            return []
    return []


@sync_to_async
def get_user_order_stats(user):
    """Get order statistics for a user"""
    if user and not isinstance(user, AnonymousUser):
        try:
            orders = Order.objects.filter(user=user)
            total_spent = orders.filter(status='delivered').aggregate(
                total=models.Sum('total_amount')
            )['total'] or 0
            
            return {
                'total_orders': orders.count(),
                'pending_orders': orders.filter(status='pending').count(),
                'processing_orders': orders.filter(status='processing').count(),
                'confirmed_orders': orders.filter(status='confirmed').count(),
                'shipped_orders': orders.filter(status='shipped').count(),
                'out_for_delivery_orders': orders.filter(status='out_for_delivery').count(),
                'delivered_orders': orders.filter(status='delivered').count(),
                'cancelled_orders': orders.filter(status='cancelled').count(),
                'total_spent': total_spent,
                'recent_orders': list(orders[:5])
            }
        except Exception as e:
            print(f"Error getting order stats: {e}")
            return None
    return None


@sync_to_async
def get_user_order_by_id(user, order_id):
    """Get specific order by numeric ID"""
    if user and not isinstance(user, AnonymousUser):
        try:
            return Order.objects.get(user=user, id=order_id)
        except Exception:
            return None
    return None


@sync_to_async
def get_user_order_by_order_id(user, order_id_str):
    """Get specific order by order_id string (e.g., ORD-20240321-ABC123)"""
    if user and not isinstance(user, AnonymousUser):
        try:
            return Order.objects.get(user=user, order_id=order_id_str)
        except Exception:
            return None
    return None


@sync_to_async
def search_orders_by_keyword(user, keyword):
    """Search orders by keyword"""
    if user and not isinstance(user, AnonymousUser):
        try:
            return list(Order.objects.filter(
                user=user
            ).filter(
                models.Q(order_id__icontains=keyword) |
                models.Q(transaction_id__icontains=keyword) |
                models.Q(id__icontains=keyword)
            ).order_by('-created_at')[:5])
        except Exception:
            return []
    return []


@sync_to_async
def get_user_order_items(order):
    """Get items for a specific order"""
    if order:
        try:
            return list(order.orderitem_set.all().select_related('product'))
        except Exception:
            return []
    return []


class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.conversation_id = self.scope['url_route']['kwargs']['conversation_id']
        self.room_group_name = f'chat_{self.conversation_id}'
        
        # Get user from scope
        self.user = self.scope.get('user', None)

        # Join room group
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )

        await self.accept()
        print(f"WebSocket connected for conversation {self.conversation_id}")
        print(f"User: {self.user.username if self.user and not isinstance(self.user, AnonymousUser) else 'Anonymous'}")

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )
        print(f"WebSocket disconnected for conversation {self.conversation_id}")

    async def receive(self, text_data):
        print(f"Received WebSocket message: {text_data}")
        text_data_json = json.loads(text_data)
        message = text_data_json['message']
        sender = text_data_json.get('sender', 'user')

        try:
            message_lower = message.lower().strip()

            # ==================== CLEAR COMMAND HANDLING ====================
            clear_keywords = ['clear', 'clear chat', 'clear conversation', 'reset chat', 'delete chat', 'new chat', 'start over']
            
            if any(keyword in message_lower for keyword in clear_keywords):
                await self.channel_layer.group_send(
                    self.room_group_name,
                    {
                        'type': 'clear_chat',
                        'message': 'Chat cleared successfully!',
                        'sender': 'system',
                        'timestamp': str(datetime.now()),
                        'is_bot': True,
                        'action': 'clear'
                    }
                )
                return

            # ==================== ORDER TRACKING ====================
            # Order tracking keywords
            order_tracking_keywords = [
                'track my order', 'where is my order', 'order status', 
                'track order', 'my orders', 'order history', 'pending orders',
                'delivered orders', 'cancelled orders', 'last order', 
                'recent order', 'total spent', 'money spent', 'order breakdown',
                'order summary', 'my purchases', 'how many orders',
                'track order #', 'order #'
            ]
            
            # Pattern detection for order IDs
            order_id_match = re.search(r'(?:order|track|#)\s*#?\s*(\d+)', message_lower)
            order_id_str_match = re.search(
                r'(?:order|track|#)\s*#?\s*([A-Z]{3}-\d{8}-[A-Z0-9]{6})', 
                message_lower.upper()
            )
            short_order_match = re.search(
                r'(?:order|track|#)\s*#?\s*([A-Z]{3}-\d+)',
                message_lower.upper()
            )

            response = None

            # Check if this is an order tracking query
            is_order_tracking = (
                any(keyword in message_lower for keyword in order_tracking_keywords) or 
                order_id_match or order_id_str_match or short_order_match
            )

            if is_order_tracking:
                # Handle order tracking
                if not self.user or isinstance(self.user, AnonymousUser):
                    response = "🔒 Please log in to view your order information. You can sign in from the account page."
                else:
                    if order_id_match:
                        order_id = order_id_match.group(1)
                        order = await get_user_order_by_id(self.user, order_id)
                        if order:
                            response = await self.format_order_details(order)
                        else:
                            response = f"❌ I couldn't find order #{order_id}. Please check the order number and try again."
                    
                    elif order_id_str_match:
                        order_id_str = order_id_str_match.group(1)
                        order = await get_user_order_by_order_id(self.user, order_id_str)
                        if order:
                            response = await self.format_order_details(order)
                        else:
                            response = f"❌ I couldn't find order #{order_id_str}. Please check the order number and try again."
                    
                    elif short_order_match:
                        short_id = short_order_match.group(1)
                        orders = await search_orders_by_keyword(self.user, short_id)
                        if orders:
                            if len(orders) == 1:
                                response = await self.format_order_details(orders[0])
                            else:
                                order_list = "\n".join([
                                    f"• **Order #{order.id}** ({order.order_id}) - {order.status.upper()} - {order.created_at.strftime('%b %d, %Y')}"
                                    for order in orders[:5]
                                ])
                                response = f"🔍 Found {len(orders)} orders matching '{short_id}':\n\n{order_list}\n\nPlease specify which order you'd like to track."
                        else:
                            response = f"❌ I couldn't find any orders matching '{short_id}'. Please check the order number and try again."
                    
                    elif any(word in message_lower for word in ['how many', 'count', 'total orders', 'number of orders']):
                        stats = await get_user_order_stats(self.user)
                        if stats and stats['total_orders'] > 0:
                            response = f"""
📊 **Order Statistics**

You have placed **{stats['total_orders']}** orders in total:

📈 **Order Breakdown:**
• ✅ **Delivered:** {stats['delivered_orders']}
• 🚚 **Out for Delivery:** {stats.get('out_for_delivery_orders', 0)}
• 🚚 **Shipped:** {stats['shipped_orders']}
• ⚙️ **Processing:** {stats['processing_orders']}
• ✅ **Confirmed:** {stats['confirmed_orders']}
• ⏳ **Pending:** {stats['pending_orders']}
• ❌ **Cancelled:** {stats['cancelled_orders']}

💰 **Total Spent:** RWF {stats['total_spent']:,.0f}
"""
                        else:
                            response = "🛍️ You haven't placed any orders yet. Start shopping to see your orders here!"
                    
                    elif any(word in message_lower for word in ['last', 'recent', 'latest', 'most recent']):
                        stats = await get_user_order_stats(self.user)
                        if stats and stats['recent_orders']:
                            latest = stats['recent_orders'][0]
                            response = await self.format_order_details(latest, brief=True)
                        else:
                            response = "📦 You don't have any orders yet. Start shopping to place your first order!"
                    
                    elif any(word in message_lower for word in ['spent', 'money', 'total amount', 'spending']):
                        stats = await get_user_order_stats(self.user)
                        if stats and stats['total_spent'] > 0:
                            response = f"💰 You have spent a total of **RWF {stats['total_spent']:,.0f}** on **{stats['total_orders']}** orders."
                        else:
                            response = "💸 You haven't spent anything yet. Start shopping to build your order history!"
                    
                    else:
                        stats = await get_user_order_stats(self.user)
                        if stats and stats['total_orders'] > 0:
                            orders_status = "\n".join([
                                f"• **Order #{order.id}**: {order.status.upper()} - {order.created_at.strftime('%b %d, %Y')}"
                                for order in stats['recent_orders'][:5]
                            ])
                            response = f"""
📋 **Your Recent Orders**

{orders_status}

💡 **To track a specific order:**
• "Track order #123"
• "What's the status of order ORD-20240321-ABC123"
"""
                        else:
                            response = "📭 You don't have any orders to track yet."

            # ==================== FALLBACK TO CHATBOT ====================
            else:
                # Use your existing chatbot
                try:
                    # Get the chatbot instance
                    chatbot = await sync_to_async(get_chatbot)()
                    response = await sync_to_async(chatbot.get_response)(message)
                    print(f"Chatbot response: {response[:100] if response else 'None'}...")
                except Exception as e:
                    print(f"Error getting chatbot response: {e}")
                    import traceback
                    traceback.print_exc()
                    response = "I'm having trouble processing your request right now. Please try again in a moment."

            # Send response to WebSocket group
            if response:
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
            else:
                # Fallback if no response
                await self.channel_layer.group_send(
                    self.room_group_name,
                    {
                        'type': 'chat_message',
                        'message': "I'm not sure how to help with that. Could you please rephrase your question?",
                        'sender': 'bot',
                        'timestamp': str(datetime.now()),
                        'is_bot': True
                    }
                )

        except Exception as e:
            print(f"Error in receive method: {e}")
            import traceback
            traceback.print_exc()
            await self.send(text_data=json.dumps({
                'message': "❌ Sorry, I encountered an error processing your message. Please try again.",
                'sender': 'system',
                'timestamp': str(datetime.now()),
                'is_bot': False
            }))

    # ==================== CLEAR CHAT HANDLER ====================
    async def clear_chat(self, event):
        """Send clear command to frontend"""
        message = event.get('message', 'Chat cleared!')
        sender = event.get('sender', 'system')
        timestamp = event.get('timestamp', str(datetime.now()))
        
        await self.send(text_data=json.dumps({
            'type': 'clear',
            'message': message,
            'sender': sender,
            'timestamp': timestamp,
            'is_bot': True
        }))

    # ==================== HELPER METHODS ====================
    
    async def format_order_details(self, order, brief=False):
        """Format order details for display"""
        order_items = await get_user_order_items(order)
        
        if brief:
            return f"""
🛒 **Order #{order.id}** ({order.order_id})
📅 **Date:** {order.created_at.strftime('%B %d, %Y')}
📊 **Status:** {order.status.upper()}
💰 **Total:** RWF {order.total_amount:,.0f}

Want more details? Ask me about order #{order.id}!
"""
        
        items_list = "\n".join([
            f"  • **{item.product.title}** x{item.quantity}: RWF {item.total_price:,.0f}"
            for item in order_items
        ])
        
        status_icons = {
            'pending': '⏳',
            'processing': '⚙️',
            'confirmed': '✅',
            'shipped': '🚚',
            'out_for_delivery': '🚚',
            'delivered': '📦✅',
            'cancelled': '❌'
        }
        status_icon = status_icons.get(order.status, '📋')
        
        return f"""
{status_icon} **Order #{order.id}** ({order.order_id})
📅 **Date:** {order.created_at.strftime('%B %d, %Y at %I:%M %p')}
📊 **Status:** {order.status.upper()}
💰 **Total:** RWF {order.total_amount:,.0f}

**Items:**
{items_list}

📍 **Shipping Address:** {order.shipping_address or 'Not specified'}
💳 **Payment Method:** {order.get_payment_method_display() if order.payment_method else 'Not specified'}
"""

    async def chat_message(self, event):
        message = event['message']
        sender = event.get('sender', 'bot')
        timestamp = event.get('timestamp', str(datetime.now()))
        is_bot = event.get('is_bot', True)

        print(f"Sending message to WebSocket: {message[:100]} from {sender}")

        await self.send(text_data=json.dumps({
            'type': 'message',
            'message': message,
            'sender': sender,
            'timestamp': timestamp,
            'is_bot': is_bot
        }))