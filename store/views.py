from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth import get_user_model
from django.contrib import messages
from django.utils import timezone
from datetime import timedelta
from django.db import transaction
from django.urls import reverse
from .models import Product, Category, Cart, OrderItem, Order, UserProfile
from momoapi.models import Transaction
from django.contrib.auth.decorators import login_required
from .models import UserProfile


# ---------------------------
# user profile
# ---------------------------

@login_required
def user_profile(request):
    # Automatically create a profile if it doesn't exist
    profile, created = UserProfile.objects.get_or_create(user=request.user)

    context = {
        'user': request.user,
        'profile': profile,
    }
    return render(request, 'store/profile.html', context)


# ------------------------
# Home View
# ------------------------


def home(request):
    nav_list = ['home', 'electronics', 'fashion', 'beauty']
    categories = Category.objects.all()
    products = Product.objects.filter(is_active=True, in_stock=True).prefetch_related('images')

    # Only get/create a profile if the user is logged in
    profile = None
    if request.user.is_authenticated:
        profile, created = UserProfile.objects.get_or_create(user=request.user)

    context = {
        'products': products,
        'categories': categories,
        'navlist': nav_list,
        'profile': profile,
    }

    return render(request, 'store/home.html', context)


# ------------------------
# Category Products
# ------------------------
def category_room(request, pk):
    categories = Category.objects.all()

    category = get_object_or_404(Category, id=pk)

    products = (
        Product.objects.filter(category=category, is_active=True, in_stock=True)
        .prefetch_related('images')
    )

    context = {
        'category': category,
        'categories': categories,
        'products': products,
    }

    return render(request, 'store/product_category.html', context)
# ------------------------
# Cart Basket View
# ------------------------
@login_required
def cart_basket(request, pk):
    product = get_object_or_404(Product, id=pk)
    categories = Category.objects.all()
    return render(request, 'store/cart.html', {'product': product, 'categories': categories})


# ------------------------
# Add to Cart
# ------------------------
@login_required
def add_to_cart(request, product_id):
    if request.method != 'POST':
        return redirect('home')

    with transaction.atomic():
        product = Product.objects.select_for_update().get(id=product_id)
        try:
            quantity = int(request.POST.get('quantity', 1))
        except ValueError:
            quantity = 1

        if product.quantity < quantity:
            messages.error(request, f"Not enough stock for {product.title}. Available: {product.quantity}")
            return redirect('cart-basket', pk=product.id)

        product.quantity -= quantity
        product.in_stock = product.quantity > 0
        product.save()

        cart_item, created = Cart.objects.get_or_create(
            product=product,
            user=request.user,
            defaults={'quantity': 0}
        )
        cart_item.quantity += quantity
        cart_item.reserved_until = timezone.now() + timedelta(minutes=30)
        cart_item.save()

        messages.success(request, f"{product.title} reserved for 30 minutes!")

    return redirect('cart')

# ----------------------
# My Order
# ----------------------

@login_required
def cancel_order(request, order_id):
    """
    Allow user to cancel their own order if it's still pending.
    """
    order = get_object_or_404(Order, id=order_id, user=request.user)

    if order.status in ["pending", "created"]:
        # Return products to stock
        order_items = order.orderitem_set.all()
        for item in order_items:
            product = item.product
            product.quantity += item.quantity
            product.in_stock = True
            product.save()

        # Update order status
        order.status = "canceled"
        order.save()

        # Optional: remove from cart if needed
        Cart.objects.filter(user=request.user, product__in=[item.product for item in order_items]).delete()

        messages.success(request, "Your order has been canceled and items returned to stock.")
    else:
        messages.warning(request, "This order cannot be cancelled.")

    return redirect("order-list")


# ------------------------
# My Cart
# ------------------------
from django.utils import timezone

@login_required
def my_cart(request):
    categories = Category.objects.all()
    cart_items = Cart.objects.filter(user=request.user).select_related('product')

    # Cleanup expired reservations
    for item in cart_items:
        if item.reserved_until:
            reserved_until = item.reserved_until
            # Make sure it's timezone-aware before comparison
            if timezone.is_naive(reserved_until):
                reserved_until = timezone.make_aware(reserved_until)

            if timezone.now() > reserved_until:
                item.product.quantity += item.quantity
                item.product.in_stock = True
                item.product.save()
                item.delete()

    total_price = sum(item.product.price * item.quantity for item in cart_items)
    for item in cart_items:
        item.total = item.product.price * item.quantity

    pending_orders = Order.objects.filter(user=request.user, status='pending')
    transactions = Transaction.objects.filter(user=request.user, order__in=pending_orders)
    transaction_map = {t.order.id: t for t in transactions}

    context = {
        'cart_items': cart_items,
        'total_price': total_price,
        'categories': categories,
        'transaction_map': transaction_map
    }
    return render(request, 'store/cart_basket.html', context)

# ------------------------
# Delete Cart Item
# ------------------------
@login_required
def del_cart(request, pk):
    cart_item = get_object_or_404(Cart, id=pk)

    if request.method == 'POST':
        cart_item.product.quantity += cart_item.quantity
        cart_item.product.in_stock = True
        cart_item.product.save()
        cart_item.delete()
        return redirect('cart')

    return render(request, 'store/cart_delete.html', {'cart_item': cart_item})


# ------------------------
# Order List
# ------------------------
@login_required
def order_list(request):
    categories = Category.objects.all()
    orders = Order.objects.filter(user=request.user).order_by('-created_at')

    for order in orders:
        order_items = order.orderitem_set.all()
        order.total_price = sum(item.product.price * item.quantity for item in order_items)

    context = {'orders': orders, 'categories':categories}
    return render(request, 'store/orders.html', context)


# ------------------------
# Order Detail
# ------------------------
@login_required
def order_detail(request, order_id):
    categories = Category.objects.all()
    order = get_object_or_404(Order, id=order_id, user=request.user)
    order_items = OrderItem.objects.filter(order=order)

    total_price = sum(item.product.price * item.quantity for item in order_items)

    context = {
        'order': order,
        'order_items': order_items,
        'total_price': total_price,
        'categories':categories
    }
    return render(request, 'store/order_detail.html', context)


# ------------------------
# Checkout to creates pending order
# ------------------------
@login_required
def checkout(request):
    cart_items = Cart.objects.filter(user=request.user).select_related('product')
    if not cart_items.exists():
        messages.error(request, "Your cart is empty.")
        return redirect('cart')

    with transaction.atomic():
        order = Order.objects.create(user=request.user, status='pending')
        for item in cart_items:
            OrderItem.objects.create(
                order=order,
                product=item.product,
                quantity=item.quantity
            )
        # Clear the cart after creating order
        cart_items.delete()  # <- Add this line

    return redirect('initiate-payment', order_id=order.id)



# ------------------------
# Initiate Payment to redirect to momoapi
# ------------------------
@login_required
def initiate_payment(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)

    if order.status != 'pending':
        messages.error(request, "This order is no longer valid.")
        return redirect('order-list')

    total_price = sum(
        item.product.price * item.quantity for item in order.orderitem_set.all()
    )

    return redirect(reverse('momoapi:payment') + f'?order_id={order.id}&amount={total_price}')



# ------------------------
# search
# ------------------------
def search(request):
    if request.method == "GET":
        title = request.GET.get('q', '')
        product = Product.objects.filter(title__icontains = title)
        for p in product:
            print(p)
    else:
        product = Product.objects.none()
    context = {"products":product}
    return render(request, 'store/search.html', context)



# --------------------------
# about-us page
# --------------------------

def about_us(request):
    categories = Category.objects.all()
    context = {
        'categories':categories
    }
    return render(request, 'store/about-us-page.html', context)

