# consumers.py
import json
import re
from datetime import datetime
from channels.generic.websocket import AsyncWebsocketConsumer
from asgiref.sync import sync_to_async
from django.contrib.auth.models import AnonymousUser

from .chatbot import get_chatbot
from store.models import Product, Order, OrderItem
from django.db import models

# Fetch all products asynchronously and cache within consumer instance
@sync_to_async
def get_all_products():
    return list(Product.objects.all())

@sync_to_async
def get_user_orders(user):
    """Get all orders for a user"""
    if user and not isinstance(user, AnonymousUser):
        return list(Order.objects.filter(user=user).order_by('-created_at'))
    return []

@sync_to_async
def get_user_order_stats(user):
    """Get order statistics for a user"""
    if user and not isinstance(user, AnonymousUser):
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
            'delivered_orders': orders.filter(status='delivered').count(),
            'cancelled_orders': orders.filter(status='cancelled').count(),
            'total_spent': total_spent,
            'recent_orders': list(orders[:5])  # Last 5 orders
        }
    return None

@sync_to_async
def get_user_order_by_id(user, order_id):
    """Get specific order by ID"""
    if user and not isinstance(user, AnonymousUser):
        try:
            return Order.objects.get(user=user, id=order_id)
        except Order.DoesNotExist:
            return None
    return None

@sync_to_async
def get_user_order_by_order_id(user, order_id_str):
    """Get specific order by order_id string (e.g., ORD-20240321-ABC123)"""
    if user and not isinstance(user, AnonymousUser):
        try:
            return Order.objects.get(user=user, order_id=order_id_str)
        except Order.DoesNotExist:
            return None
    return None

@sync_to_async
def get_user_order_items(order):
    """Get items for a specific order"""
    if order:
        return list(order.orderitem_set.all().select_related('product'))
    return []


class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.conversation_id = self.scope['url_route']['kwargs']['conversation_id']
        self.room_group_name = f'chat_{self.conversation_id}'
        
        # Get user from scope (requires authentication middleware)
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
        sender = text_data_json.get('sender', 'user')

        try:
            # Get chatbot instance (singleton)
            chatbot = await sync_to_async(get_chatbot)()
            print("Got chatbot instance")

            # Lowercase message for keyword matching
            message_lower = message.lower()

            # Define keyword categories
            price_keywords = ['price', 'cost', 'how much', 'rate']
            name_keywords = ["who am i", "what's my name", 'do you know me', 'who am i']
            product_keywords = ["do you have", "any ", "describe", "specifications"]
            list_products_keywords = ['what products do you have', 'list products', 'show products']
            
            # Order related keywords
            order_keywords = [
                'order', 'orders', 'my orders', 'how many orders', 
                'order status', 'track order', 'order history',
                'pending orders', 'delivered orders', 'cancelled orders',
                'last order', 'recent order', 'total spent', 'money spent',
                'order breakdown', 'order summary', 'my purchases'
            ]
            
            # Pattern to detect order numbers (both numeric ID and string order_id)
            # Matches patterns like: order #123, order 123, order #ORD-123, track ORD-123
            order_id_match = re.search(r'order\s*#?\s*(\d+)', message_lower)
            order_id_str_match = re.search(r'(?:order|track)\s*#?\s*([A-Z]{3}-\d{8}-[A-Z0-9]{6})', message_lower.upper())

            response = None

            # ---------- Handle Order Related Queries ----------
            if (any(keyword in message_lower for keyword in order_keywords) or 
                order_id_match or order_id_str_match):
                
                # Check if user is authenticated
                if not self.user or isinstance(self.user, AnonymousUser):
                    response = "🔒 Please log in to view your order information. You can sign in from the account page."
                
                else:
                    # Handle specific order ID query (numeric)
                    if order_id_match:
                        order_id = order_id_match.group(1)
                        order = await get_user_order_by_id(self.user, order_id)
                        if order:
                            order_items = await get_user_order_items(order)
                            items_list = "\n".join([
                                f"  • **{item.product.title}** x{item.quantity}: RWF {item.total_price:,.0f}"
                                for item in order_items
                            ])
                            response = f"""
📦 **Order #{order.id}**  
📅 **Date:** {order.created_at.strftime('%B %d, %Y at %I:%M %p')}  
📊 **Status:** {order.status.upper()}  
💰 **Total:** RWF {order.total_amount:,.0f}  

**Items:**  
{items_list}

📍 **Shipping Address:** {order.shipping_address or 'Not specified'}  
💳 **Payment Method:** {order.get_payment_method_display() if order.payment_method else 'Not specified'}
"""
                        else:
                            response = f"❌ I couldn't find order #{order_id}. Please check the order number and try again."
                    
                    # Handle specific order ID string (e.g., ORD-20240321-ABC123)
                    elif order_id_str_match:
                        order_id_str = order_id_str_match.group(1)
                        order = await get_user_order_by_order_id(self.user, order_id_str)
                        if order:
                            order_items = await get_user_order_items(order)
                            items_list = "\n".join([
                                f"  • **{item.product.title}** x{item.quantity}: RWF {item.total_price:,.0f}"
                                for item in order_items
                            ])
                            response = f"""
📦 **Order #{order.order_id}**  
📅 **Date:** {order.created_at.strftime('%B %d, %Y at %I:%M %p')}  
📊 **Status:** {order.status.upper()}  
💰 **Total:** RWF {order.total_amount:,.0f}  

**Items:**  
{items_list}

📍 **Shipping Address:** {order.shipping_address or 'Not specified'}  
💳 **Payment Method:** {order.get_payment_method_display() if order.payment_method else 'Not specified'}
"""
                        else:
                            response = f"❌ I couldn't find order #{order_id_str}. Please check the order number and try again."
                    
                    # Handle "how many orders" query
                    elif any(word in message_lower for word in ['how many', 'count', 'total orders', 'number of orders']):
                        stats = await get_user_order_stats(self.user)
                        if stats and stats['total_orders'] > 0:
                            response = f"""
📊 **Order Statistics**

You have placed **{stats['total_orders']}** orders in total:

📈 **Order Breakdown:**
• ✅ **Delivered:** {stats['delivered_orders']}
• 🚚 **Shipped:** {stats['shipped_orders']}
• ⚙️ **Processing:** {stats['processing_orders']}
• ✅ **Confirmed:** {stats['confirmed_orders']}
• ⏳ **Pending:** {stats['pending_orders']}
• ❌ **Cancelled:** {stats['cancelled_orders']}

💰 **Total Spent:** RWF {stats['total_spent']:,.0f}
"""
                        else:
                            response = "🛍️ You haven't placed any orders yet. Start shopping to see your orders here!"
                    
                    # Handle "last order" or "recent order"
                    elif any(word in message_lower for word in ['last', 'recent', 'latest', 'most recent']):
                        stats = await get_user_order_stats(self.user)
                        if stats and stats['recent_orders']:
                            latest = stats['recent_orders'][0]
                            response = f"""
🛒 **Your Most Recent Order**

📦 **Order #{latest.id}** ({latest.order_id})
📅 **Date:** {latest.created_at.strftime('%B %d, %Y')}
📊 **Status:** {latest.status.upper()}
💰 **Total:** RWF {latest.total_amount:,.0f}

Want more details? Ask me about order #{latest.id} or "{latest.order_id}"!
"""
                        else:
                            response = "📦 You don't have any orders yet. Start shopping to place your first order!"
                    
                    # Handle "order status" or "track order" (without specific ID)
                    elif any(word in message_lower for word in ['status', 'track', 'where is']):
                        stats = await get_user_order_stats(self.user)
                        if stats and stats['recent_orders']:
                            orders_status = "\n".join([
                                f"• **Order #{order.id}**: {order.status.upper()} - {order.created_at.strftime('%b %d, %Y')}"
                                for order in stats['recent_orders'][:5]
                            ])
                            response = f"""
📋 **Your Recent Orders**

{orders_status}

💡 **Tip:** To track a specific order, ask me:
• "Track order #123"
• "What's the status of order ORD-20240321-ABC123"
"""
                        else:
                            response = "📭 You don't have any orders to track yet."
                    
                    # Handle "total spent" or "money spent"
                    elif any(word in message_lower for word in ['spent', 'money', 'total amount', 'spending']):
                        stats = await get_user_order_stats(self.user)
                        if stats and stats['total_spent'] > 0:
                            response = f"💰 You have spent a total of **RWF {stats['total_spent']:,.0f}** on **{stats['total_orders']}** orders."
                        else:
                            response = "💸 You haven't spent anything yet. Start shopping to build your order history!"
                    
                    # Handle "order history" or "my orders"
                    elif any(word in message_lower for word in ['history', 'all orders', 'list orders']):
                        stats = await get_user_order_stats(self.user)
                        if stats and stats['recent_orders']:
                            orders_list = "\n".join([
                                f"• **Order #{order.id}** ({order.order_id}) - {order.status.upper()} - RWF {order.total_amount:,.0f} - {order.created_at.strftime('%b %d, %Y')}"
                                for order in stats['recent_orders'][:10]
                            ])
                            if stats['total_orders'] > 10:
                                orders_list += f"\n\n... and {stats['total_orders'] - 10} more orders."
                            response = f"""
📋 **Your Order History** ({stats['total_orders']} total orders)

{orders_list}

💡 Ask me about a specific order by saying "show order #123"!
"""
                        else:
                            response = "📭 You don't have any orders yet. Start shopping to see your history here!"
                    
                    # Default order summary
                    else:
                        stats = await get_user_order_stats(self.user)
                        if stats and stats['total_orders'] > 0:
                            response = f"""
📦 **Order Summary**

You have **{stats['total_orders']}** total orders:

📊 **Breakdown:**
• ✅ Delivered: {stats['delivered_orders']}
• 🚚 Shipped: {stats['shipped_orders']}
• ⚙️ Processing: {stats['processing_orders']}
• ⏳ Pending: {stats['pending_orders']}
• ❌ Cancelled: {stats['cancelled_orders']}

💰 **Total spent:** RWF {stats['total_spent']:,.0f}

💡 **Quick Commands:**
• "Show my last order"
• "Track order #123"
• "How many orders do I have?"
• "Order status"
"""
                        else:
                            response = "🛍️ You haven't placed any orders yet. Check out our products and start shopping!"

            # ---------- Price check ----------
            elif any(k in message_lower for k in price_keywords):
                products = await get_all_products()
                found = False
                for product in products:
                    if product.title.lower() in message_lower:
                        if product.discount and product.discount > 0:
                            response = f"💰 {product.title} is on sale! Original price: RWF {product.price:,.0f}, Now: RWF {product.discounted_price:,.0f} (Save {product.discount}%)"
                        else:
                            response = f"💰 The price of {product.title} is RWF {product.price:,.0f}."
                        found = True
                        break
                if not found:
                    response = "🔍 Sorry, I couldn't find that product. Please check the product page or try a different name."

            # ---------- Name check ----------
            elif any(k in message_lower for k in name_keywords):
                if self.user and not isinstance(self.user, AnonymousUser):
                    response = f"👤 Your username is **{self.user.username}**."
                else:
                    response = "👋 I don't know who you are. Please log in to your account."

            # ---------- Product details check ----------
            elif any(k in message_lower for k in product_keywords):
                products = await get_all_products()
                found = False
                for product in products:
                    if product.title.lower() in message_lower:
                        desc = product.description[:300] + "..." if len(product.description) > 300 else product.description
                        response = f"""
                            📦 **{product.title}**
                            📝 **Description:** {desc}
                            💰 **Price:** RWF {product.price:,.0f}
                            📊 **Stock:** {product.quantity} units available
                            📁 **Category:** {product.category.name if product.category else 'Uncategorized'}
                            💡 **Quick Actions:** 
                            • Add to cart: Ask "Add {product.title} to cart"
                            • Check price: "How much is {product.title}"
                            """
                        found = True
                        break
                if not found:
                    response = "🔍 Sorry, I couldn't find that product. Please check the product page."

            # ---------- List all products ----------
            elif any(k in message_lower for k in list_products_keywords):
                products = await get_all_products()
                if products:
                    product_list = "\n".join(
                        f"• **{p.title}** - RWF {p.price:,.0f} {'🔥' if p.discount else ''}"
                        for p in products[:15]
                    )
                    if len(products) > 15:
                        product_list += f"\n\n... and {len(products) - 15} more products."
                    response = f"🛍️ **Our Products**\n\n{product_list}\n\n💡 Ask me about any product for more details!"
                else:
                    response = "📦 We currently have no products available."

            # ---------- Fallback to chatbot ----------
            else:
                response = await sync_to_async(chatbot.get_response)(message)

            print(f"Chatbot/price response: {response}")

            # Send response to WebSocket group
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
            import traceback
            traceback.print_exc()
            await self.send(text_data=json.dumps({
                'message': "❌ Sorry, I encountered an error processing your message. Please try again.",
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

        await self.send(text_data=json.dumps({
            'message': message,
            'sender': sender,
            'timestamp': timestamp,
            'is_bot': is_bot
        }))