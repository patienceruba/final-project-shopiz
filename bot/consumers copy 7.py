# consumers.py
import json
import re
from datetime import datetime
from channels.generic.websocket import AsyncWebsocketConsumer
from asgiref.sync import sync_to_async
from django.contrib.auth.models import AnonymousUser

from .chatbot import get_chatbot
from store.models import Product, Order, OrderItem, Category
from django.db import models
import logging

logger = logging.getLogger(__name__)


# ==================== DATABASE HELPER FUNCTIONS ====================

@sync_to_async
def get_all_products():
    """Get all active products"""
    try:
        return list(Product.objects.filter(is_active=True, in_stock=True))
    except Exception as e:
        print(f"Error getting products: {e}")
        return []

@sync_to_async
def get_products_by_category(category_name):
    """Get products filtered by category"""
    try:
        return list(Product.objects.filter(
            category__name__icontains=category_name,
            is_active=True,
            in_stock=True
        )[:15])
    except Exception as e:
        print(f"Error getting products by category: {e}")
        return []

@sync_to_async
def get_featured_products():
    """Get featured or new products"""
    try:
        return list(Product.objects.filter(
            is_active=True,
            in_stock=True
        ).filter(
            models.Q(is_featured=True) | models.Q(is_new=True)
        )[:10])
    except Exception as e:
        print(f"Error getting featured products: {e}")
        return []

@sync_to_async
def get_popular_products():
    """Get products with highest sales"""
    try:
        return list(Product.objects.filter(
            is_active=True,
            in_stock=True
        ).order_by('-sales_count')[:10])
    except Exception as e:
        print(f"Error getting popular products: {e}")
        return []

@sync_to_async
def search_products_by_name(search_term):
    """Search products by name"""
    try:
        return list(Product.objects.filter(
            title__icontains=search_term,
            is_active=True,
            in_stock=True
        )[:10])
    except Exception as e:
        print(f"Error searching products: {e}")
        return []

@sync_to_async
def get_product_categories():
    """Get all categories with product counts"""
    try:
        categories = Category.objects.filter(is_active=True) if hasattr(Category, 'is_active') else Category.objects.all()
        result = []
        for cat in categories:
            count = Product.objects.filter(category=cat, is_active=True, in_stock=True).count()
            result.append({'id': cat.id, 'name': cat.name, 'count': count})
        return result
    except Exception as e:
        print(f"Error getting categories: {e}")
        return []

@sync_to_async
def get_product_by_name(product_name):
    """Get specific product by name"""
    try:
        return Product.objects.get(
            title__icontains=product_name,
            is_active=True,
            in_stock=True
        )
    except Product.DoesNotExist:
        return None
    except Product.MultipleObjectsReturned:
        return Product.objects.filter(
            title__icontains=product_name,
            is_active=True,
            in_stock=True
        ).first()
    except Exception as e:
        print(f"Error getting product by name: {e}")
        return None


# ==================== ORDER HELPER FUNCTIONS ====================

@sync_to_async
def get_user_orders(user):
    if user and not isinstance(user, AnonymousUser):
        try:
            return list(Order.objects.filter(user=user).order_by('-created_at'))
        except:
            return []
    return []

@sync_to_async
def get_user_order_stats(user):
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
        except:
            return None
    return None

@sync_to_async
def get_user_order_by_id(user, order_id):
    if user and not isinstance(user, AnonymousUser):
        try:
            return Order.objects.get(user=user, id=order_id)
        except:
            return None
    return None

@sync_to_async
def get_user_order_by_order_id(user, order_id_str):
    if user and not isinstance(user, AnonymousUser):
        try:
            return Order.objects.get(user=user, order_id=order_id_str)
        except:
            return None
    return None

@sync_to_async
def search_orders_by_keyword(user, keyword):
    if user and not isinstance(user, AnonymousUser):
        try:
            return list(Order.objects.filter(
                user=user
            ).filter(
                models.Q(order_id__icontains=keyword) |
                models.Q(transaction_id__icontains=keyword) |
                models.Q(id__icontains=keyword)
            ).order_by('-created_at')[:5])
        except:
            return []
    return []

@sync_to_async
def get_user_order_items(order):
    if order:
        try:
            return list(order.orderitem_set.all().select_related('product'))
        except:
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

            # Get chatbot instance
            chatbot = await sync_to_async(get_chatbot)()
            print("Got chatbot instance")

            # ==================== KEYWORD CATEGORIES ====================
            
            # Product discovery keywords
            product_discovery_keywords = [
                'what products', 'any product', 'show products', 'list products',
                'what do you sell', 'what do you have', 'available products',
                'product catalog', 'browse products', 'all products', 'products',
                'products that you have', 'what products do you have', 'product list',
                'i need to know products', 'tell me products'
            ]
            
            # Category keywords
            category_keywords = [
                'categories', 'what categories', 'product categories',
                'show categories', 'list categories'
            ]
            
            # Sale/Discount keywords
            sale_keywords = [
                'sale', 'discount', 'on sale', 'special offer', 'deals',
                'discounted', 'offer', 'promotion', 'bargain', 'cheap'
            ]
            
            # Popular/Best selling keywords
            popular_keywords = [
                'popular', 'best selling', 'top products', 'trending',
                'most popular', 'bestseller', 'hot', 'recommended'
            ]
            
            # Search keywords
            search_keywords = [
                'search', 'find', 'looking for', 'find me', 'search for',
                'i want', 'need a', 'looking'
            ]
            
            # Price keywords
            price_keywords = ['price', 'cost', 'how much', 'rate']
            
            # Name keywords
            name_keywords = ["who am i", "what's my name", 'do you know me', 'who am i']
            
            # Product details keywords
            product_details_keywords = ["tell me about", "describe", "specifications", "details about", "info about"]
            
            # Order tracking keywords (only for existing orders)
            order_tracking_keywords = [
                'track my order', 'where is my order', 'order status', 
                'track order', 'my orders', 'order history', 'pending orders',
                'delivered orders', 'cancelled orders', 'last order', 
                'recent order', 'total spent', 'money spent', 'order breakdown',
                'order summary', 'my purchases', 'how many orders'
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

            # ==================== PRODUCT DISCOVERY (ALL PRODUCTS) ====================
            if any(k in message_lower for k in product_discovery_keywords):
                products = await get_all_products()
                categories = await get_product_categories()
                
                if products:
                    # Format product list
                    product_list = []
                    for p in products[:15]:
                        price_display = f"RWF {p.price:,.0f}"
                        if p.discount and p.discount > 0:
                            price_display = f"RWF {p.discounted_price:,.0f} (was RWF {p.price:,.0f}) 🔥"
                        stock_status = "✅ In stock" if p.in_stock else "❌ Out of stock"
                        product_list.append(f"• **{p.title}** - {price_display} - {stock_status}")
                    
                    product_preview = "\n".join(product_list)
                    
                    category_list = ", ".join([f"**{cat['name']}**" for cat in categories[:5]])
                    
                    response = f"""
🛍️ **Welcome to Our Store!**

We have **{len(products)}** amazing products in stock across **{len(categories)}** categories.

**Popular Categories:** {category_list}

**Available Products:**
{product_preview}
{f"\n... and {len(products) - 15} more products!" if len(products) > 15 else ""}

💡 **How to explore:**
• "Show me [category]" - Browse by category
• "Tell me about [product]" - Get product details
• "What's on sale?" - See discounted items
• "Find [product]" - Search for specific items
"""
                else:
                    response = "📦 We're currently updating our inventory. Please check back soon for new products!"

            # ==================== CATEGORY LISTING ====================
            elif any(k in message_lower for k in category_keywords):
                categories = await get_product_categories()
                if categories:
                    cat_list = "\n".join([
                        f"• **{cat['name']}** ({cat['count']} products)"
                        for cat in categories
                    ])
                    response = f"""
📁 **Product Categories**

{cat_list}

💡 To see products in a category, ask:
• "Show me [category name]"
• "What products in [category]"
"""
                else:
                    response = "📁 No categories available at the moment."

            # ==================== SALE/DISCOUNTED PRODUCTS ====================
            elif any(k in message_lower for k in sale_keywords):
                sale_products = await get_featured_products()
                if sale_products:
                    product_list = []
                    for p in sale_products[:10]:
                        if p.discount and p.discount > 0:
                            product_list.append(f"• **{p.title}** - RWF {p.discounted_price:,.0f} 🔥 ({p.discount}% OFF)")
                        elif p.is_new:
                            product_list.append(f"• **{p.title}** - RWF {p.price:,.0f} 🆕 (New Arrival)")
                        else:
                            product_list.append(f"• **{p.title}** - RWF {p.price:,.0f}")
                    
                    response = f"""
🔥 **Special Offers & New Arrivals**

{chr(10).join(product_list)}

💡 These products are popular! Ask me about any product to learn more.
"""
                else:
                    response = "🛍️ No special offers at the moment. Check out our products page for great deals!"

            # ==================== POPULAR PRODUCTS ====================
            elif any(k in message_lower for k in popular_keywords):
                popular_products = await get_popular_products()
                if popular_products:
                    product_list = []
                    for p in popular_products[:10]:
                        product_list.append(f"• **{p.title}** - RWF {p.price:,.0f} ⭐️ (Sold: {p.sales_count or 0})")
                    
                    response = f"""
⭐️ **Popular Products**

{chr(10).join(product_list)}

💡 These are our most popular items! Ask me about any product for details.
"""
                else:
                    response = "📊 No popularity data available yet. Check out our products page!"

            # ==================== PRODUCT SEARCH ====================
            elif any(k in message_lower for k in search_keywords):
                search_patterns = [
                    r'(?:search for|find|looking for|find me|i want|need a)\s+(.+)',
                    r'(?:search)\s+(.+)'
                ]
                
                search_term = None
                for pattern in search_patterns:
                    match = re.search(pattern, message_lower)
                    if match:
                        search_term = match.group(1).strip()
                        break
                
                if search_term and len(search_term) > 2:
                    products = await search_products_by_name(search_term)
                    if products:
                        product_list = []
                        for p in products[:10]:
                            product_list.append(f"• **{p.title}** - RWF {p.price:,.0f}")
                        
                        response = f"""
🔍 **Found {len(products)} products matching "{search_term}"**

{chr(10).join(product_list)}

💡 Ask me about any product for details, or try a different search term.
"""
                    else:
                        response = f"🔍 No products found matching '{search_term}'. Try browsing our categories instead!"
                else:
                    response = "🔍 Please provide a more specific search term (at least 3 characters)."

            # ==================== CATEGORY-SPECIFIC PRODUCTS ====================
            elif any(k in message_lower for k in ['show me', 'products in', 'in category', 'category']) and \
                 not any(k in message_lower for k in ['categories', 'list categories']):
                
                category_patterns = [
                    r'(?:show me|products in|in)\s+(\w+)',
                    r'(\w+)\s+products',
                    r'(\w+)\s+category'
                ]
                
                category_name = None
                for pattern in category_patterns:
                    match = re.search(pattern, message_lower)
                    if match:
                        category_name = match.group(1)
                        break
                
                if category_name:
                    products = await get_products_by_category(category_name)
                    if products:
                        product_list = []
                        for p in products[:10]:
                            product_list.append(f"• **{p.title}** - RWF {p.price:,.0f}")
                        
                        response = f"""
📁 **{category_name.title()} Category** ({len(products)} products)

{chr(10).join(product_list)}
{f"\n... and {len(products) - 10} more products in this category." if len(products) > 10 else ""}

💡 Ask me about any product for more details!
"""
                    else:
                        categories = await get_product_categories()
                        similar = [c['name'] for c in categories if category_name.lower() in c['name'].lower()]
                        if similar:
                            response = f"🔍 I couldn't find '{category_name}' category. Did you mean: {', '.join(similar)}?"
                        else:
                            response = f"🔍 I couldn't find the '{category_name}' category. Try asking about: {', '.join([c['name'] for c in categories[:5]])}"
                else:
                    products = await get_all_products()
                    if products:
                        product_list = []
                        for p in products[:15]:
                            product_list.append(f"• **{p.title}** - RWF {p.price:,.0f}")
                        
                        response = f"🛍️ **Our Products**\n\n{chr(10).join(product_list)}\n\n💡 Ask me about any product for more details!"
                    else:
                        response = "📦 We currently have no products available."

            # ==================== PRICE CHECK ====================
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

            # ==================== PRODUCT DETAILS ====================
            elif any(k in message_lower for k in product_details_keywords) or \
                 (any(k in message_lower for k in ['tell me', 'info', 'details']) and 
                  not any(k in message_lower for k in ['order', 'category'])):
                
                product_patterns = [
                    r'(?:tell me about|describe|details about|info about|what is)\s+(.+)',
                    r'(?:tell me|info)\s+about\s+(.+)',
                    r'(?:what is)\s+(.+)'
                ]
                
                product_name = None
                for pattern in product_patterns:
                    match = re.search(pattern, message_lower)
                    if match:
                        product_name = match.group(1).strip()
                        break
                
                if product_name:
                    product = await get_product_by_name(product_name)
                    if product:
                        response = await self.format_product_details(product)
                    else:
                        response = f"🔍 I couldn't find a product called '{product_name}'. Try searching for something else or browse our categories!"
                else:
                    products = await get_all_products()
                    if products:
                        product_list = []
                        for p in products[:15]:
                            product_list.append(f"• **{p.title}** - RWF {p.price:,.0f}")
                        
                        response = f"🛍️ **Our Products**\n\n{chr(10).join(product_list)}\n\n💡 Ask me about a specific product for details!"
                    else:
                        response = "📦 We currently have no products available."

            # ==================== NAME CHECK ====================
            elif any(k in message_lower for k in name_keywords):
                if self.user and not isinstance(self.user, AnonymousUser):
                    response = f"👤 Your username is **{self.user.username}**."
                else:
                    response = "👋 I don't know who you are. Please log in to your account."

            # ==================== ORDER TRACKING ====================
            elif (any(keyword in message_lower for keyword in order_tracking_keywords) or 
                  order_id_match or order_id_str_match or short_order_match):
                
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
• "Where is my order #456"
"""
                        else:
                            response = "📭 You don't have any orders to track yet."

            # ==================== FALLBACK TO CHATBOT ====================
            else:
                response = await sync_to_async(chatbot.get_response)(message)

            print(f"Chatbot response: {response[:200] if response else 'None'}...")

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
            traceback.print_exc()
            await self.send(text_data=json.dumps({
                'message': f"❌ Sorry, I encountered an error processing your message: {str(e)}",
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

    async def format_product_details(self, product):
        """Format product details for display"""
        stock_status = "✅ In Stock" if product.in_stock else "❌ Out of Stock"
        stock_count = f"({product.quantity} units available)" if product.in_stock and product.quantity > 0 else ""
        
        price_display = f"RWF {product.price:,.0f}"
        if hasattr(product, 'discount') and product.discount and product.discount > 0:
            discounted_price = product.price - (product.price * product.discount / 100)
            price_display = f"~~RWF {product.price:,.0f}~~ → **RWF {discounted_price:,.0f}** (Save {product.discount}%)"
        
        description = product.description[:300] + "..." if len(product.description) > 300 else product.description
        
        return f"""
📦 **{product.title}**

📝 **Description:** {description}

💰 **Price:** {price_display}
📊 **Stock:** {stock_status} {stock_count}
📁 **Category:** {product.category.name if product.category else 'Uncategorized'}

💡 **Quick Actions:** 
• Add to cart: Ask "Add {product.title} to cart"
• Check price: "How much is {product.title}"
• See details: "Tell me more about {product.title}"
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