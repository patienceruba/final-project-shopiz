# Create context_processors.py in your app
from store.models import Order

def order_context(request):
    """Add order statistics to context"""
    if request.user.is_authenticated:
        return {
            'pending_order_count': Order.objects.filter(
                user=request.user, status='pending'
            ).count(),
        }
    return {}