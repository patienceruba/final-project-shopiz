from .models import Cart, OrderItem, Order

def cart_count(request):
    """Context processor for cart count"""
    if request.user.is_authenticated:
        count = Cart.objects.filter(user=request.user).count()
    else:
        count = 0
    return {'cart_count': count}

def order_count(request):
    """Context processor for order count - counts ONLY non-cancelled orders"""
    if request.user.is_authenticated:
        # Count only the orders for this user, excluding cancelled ones
        count = Order.objects.filter(
            user=request.user
        ).exclude(
            status='cancelled'  # Exclude cancelled orders
        ).count()
    else:
        count = 0
    return {'order_count': count}