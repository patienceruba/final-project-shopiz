# bot/management/commands/populate_knowledge_base.py
from django.core.management.base import BaseCommand
from bot.models import KnowledgeBase
from django.db import models

class Command(BaseCommand):
    help = 'Populate knowledge base with initial training data'
    
    def handle(self, *args, **options):
        knowledge_data = [
            {
                'question': 'How do I place an order?',
                'answer': 'To place an order, simply browse our products, add items to your cart, and proceed to checkout. You\'ll need to provide shipping information and payment details to complete your purchase.',
                'category': 'ordering',
                'keywords': ['order', 'place order', 'buy', 'purchase', 'checkout', 'how to buy']
            },
            {
                'question': 'What payment methods do you accept?',
                'answer': 'We accept various payment methods including credit/debit cards (Visa, MasterCard), mobile money (MTN Mobile Money, Airtel Money), and bank transfers.',
                'category': 'payment',
                'keywords': ['payment', 'pay', 'credit card', 'debit card', 'mobile money', 'bank transfer', 'how to pay']
            },
            {
                'question': 'How long does shipping take?',
                'answer': 'Shipping times vary by location. Standard delivery takes 3-5 business days within the city, and 5-7 business days for other areas. Express delivery is available for faster shipping.',
                'category': 'shipping',
                'keywords': ['shipping', 'delivery', 'shipping time', 'delivery time', 'how long', 'delivery duration']
            },
            {
                'question': 'What is your return policy?',
                'answer': 'We offer a 30-day return policy for unused items in original packaging. To initiate a return, please contact our customer support with your order number and reason for return.',
                'category': 'returns',
                'keywords': ['return', 'refund', 'exchange', 'return policy', 'cancel order', 'return item']
            },
            {
                'question': 'How can I track my order?',
                'answer': 'You can track your order by logging into your account and viewing your order history. A tracking number will be provided once your order is shipped.',
                'category': 'tracking',
                'keywords': ['track', 'tracking', 'where is my order', 'order status', 'track order', 'order tracking']
            },
            {
                'question': 'Do you offer international shipping?',
                'answer': 'Currently, we only ship within the country. We\'re working on expanding to international shipping in the future.',
                'category': 'shipping',
                'keywords': ['international', 'worldwide', 'outside country', 'abroad', 'overseas']
            },
            {
                'question': 'How do I create an account?',
                'answer': 'Click on the "Sign In" button at the top right corner, then select "Create New Account". Fill in your details and you\'ll be ready to shop!',
                'category': 'account',
                'keywords': ['account', 'register', 'sign up', 'create account', 'new account']
            },
            {
                'question': 'How do I reset my password?',
                'answer': 'On the login page, click "Forgot Password?" and enter your email address. You\'ll receive instructions to reset your password.',
                'category': 'account',
                'keywords': ['password', 'reset password', 'forgot password', 'change password']
            },
            {
                'question': 'Are there discounts for bulk orders?',
                'answer': 'Yes! For bulk orders of 10 or more items, please contact our sales team for special pricing and discounts.',
                'category': 'pricing',
                'keywords': ['bulk', 'wholesale', 'bulk order', 'volume discount', 'large order']
            },
            {
                'question': 'How do I contact customer support?',
                'answer': 'You can reach our customer support team via email at support@shopiz.com, through the contact form on our website, or by calling +250 788 123 456 during business hours.',
                'category': 'support',
                'keywords': ['contact', 'support', 'help', 'customer service', 'reach out', 'customer support']
            },
            {
                'question': 'What products do you sell?',
                'answer': 'We sell a wide range of products including electronics, clothing, accessories, and more! You can browse our categories to see our full collection.',
                'category': 'products',
                'keywords': ['products', 'sell', 'items', 'merchandise', 'what do you sell', 'product range']
            },
            {
                'question': 'Do you have laptops?',
                'answer': 'Yes! We have a variety of laptops from top brands. Check our Electronics category to see our latest laptop collection with detailed specifications.',
                'category': 'products',
                'keywords': ['laptop', 'computer', 'macbook', 'notebook', 'laptops', 'pc']
            },
            {
                'question': 'Do you have jackets?',
                'answer': 'Yes, we offer a variety of jackets for all seasons! Browse our Clothing category to find jackets, coats, and outerwear for men and women.',
                'category': 'products',
                'keywords': ['jacket', 'coat', 'outerwear', 'jackets', 'winter jacket']
            },
            {
                'question': 'How do I use a discount code?',
                'answer': 'During checkout, you\'ll see a field labeled "Discount Code" or "Promo Code". Enter your code there and click "Apply" to see the discount reflected in your total.',
                'category': 'discounts',
                'keywords': ['discount', 'coupon', 'promo code', 'voucher', 'discount code', 'promotion']
            },
            {
                'question': 'Can I cancel my order?',
                'answer': 'Orders can be cancelled within 1 hour of placement or before they are processed. Contact our customer support immediately if you need to cancel an order.',
                'category': 'orders',
                'keywords': ['cancel', 'cancellation', 'cancel order', 'stop order', 'order cancel']
            },
            {
                'question': 'What are your business hours?',
                'answer': 'Our business hours are Monday to Friday, 9:00 AM to 6:00 PM. Customer support is available 24/7 via email.',
                'category': 'general',
                'keywords': ['hours', 'business hours', 'open', 'working hours', 'timing']
            },
            {
                'question': 'Do you have a mobile app?',
                'answer': 'Yes! We have a mobile app available for both iOS and Android. Download it from the App Store or Google Play Store for a better shopping experience.',
                'category': 'app',
                'keywords': ['app', 'mobile app', 'ios app', 'android app', 'application']
            },
            {
                'question': 'How do I leave a product review?',
                'answer': 'After purchasing a product, you can leave a review by going to your order history, clicking on the product, and selecting "Write a Review".',
                'category': 'reviews',
                'keywords': ['review', 'rating', 'feedback', 'product review', 'write review']
            },
            {
                'question': 'What is your privacy policy?',
                'answer': 'We take your privacy seriously. All your personal information is encrypted and never shared with third parties. Read our full privacy policy on our website.',
                'category': 'privacy',
                'keywords': ['privacy', 'data', 'information', 'personal data', 'privacy policy']
            },
            {
                'question': 'Do you have gift cards?',
                'answer': 'Yes! We offer digital gift cards in various denominations. Perfect for gifting! You can purchase them from our Gift Cards section.',
                'category': 'gifts',
                'keywords': ['gift card', 'gift', 'gift voucher', 'e-gift', 'gift certificate']
            }
        ]
        
        added_count = 0
        updated_count = 0
        
        self.stdout.write('🚀 Starting knowledge base population...\n')
        
        for data in knowledge_data:
            # Check if question already exists (case insensitive)
            existing = KnowledgeBase.objects.filter(question__iexact=data['question']).first()
            
            if existing:
                # Update existing
                existing.answer = data['answer']
                existing.category = data['category']
                existing.keywords = data['keywords']
                existing.is_active = True
                existing.save()
                updated_count += 1
                self.stdout.write(f'📝 Updated: {data["question"]}')
            else:
                # Create new
                KnowledgeBase.objects.create(
                    question=data['question'],
                    answer=data['answer'],
                    category=data['category'],
                    keywords=data['keywords'],
                    is_active=True
                )
                added_count += 1
                self.stdout.write(self.style.SUCCESS(f'✅ Added: {data["question"]}'))
        
        self.stdout.write(self.style.SUCCESS(f'\n🎉 Knowledge base populated successfully!'))
        self.stdout.write(f'   📊 Statistics:')
        self.stdout.write(f'   • Added: {added_count} new items')
        self.stdout.write(f'   • Updated: {updated_count} existing items')
        self.stdout.write(f'   • Total: {KnowledgeBase.objects.count()} items in knowledge base')
        
        # Show category breakdown
        categories = KnowledgeBase.objects.values('category').annotate(count=models.Count('id')).order_by('-count')
        self.stdout.write(f'\n   📂 Category Breakdown:')
        for cat in categories:
            if cat['category']:
                self.stdout.write(f'   • {cat["category"].title()}: {cat["count"]} items')