from .models import Cart, OrderItem,Order
def cart_count(request):
    if request.user.is_authenticated:
        count = Cart.objects.filter(user=request.user).count()
    else:
        count = 0
    return {'cart_count': count}


def order_count(request):
    if request.user.is_authenticated:
        # Count OrderItems for Orders belonging to this user
        count = OrderItem.objects.filter(order__user=request.user).count()
    else:
        count = 0
    return {'order_count': count}




def order_count(request):
    if request.user.is_authenticated:
        # Count only the orders for this user
        count = Order.objects.filter(user=request.user).count()
    else:
        count = 0
    return {'order_count': count}
