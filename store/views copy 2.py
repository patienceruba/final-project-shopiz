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
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.db.models import Q, Min, Max, Count
import math
from django.http import JsonResponse, HttpResponse
import json
import shutil
from django.db import connection
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from django.http import JsonResponse
from django.db import connection
from momoapi.models import Transaction
import os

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

# def home(request):
#     nav_list = ['home', 'electronics', 'fashion', 'beauty']
#     categories = Category.objects.all()
#     products = Product.objects.filter(is_active=True, in_stock=True).prefetch_related('images')[:8]  # Limit to 8 for homepage

#     # Only get/create a profile if the user is logged in
#     profile = None
#     if request.user.is_authenticated:
#         profile, created = UserProfile.objects.get_or_create(user=request.user)

#     context = {
#         'products': products,
#         'categories': categories,
#         'navlist': nav_list,
#         'profile': profile,
#     }

#     return render(request, 'store/home.html', context)

def home(request):
    nav_list = ['home', 'electronics', 'fashion', 'beauty']
    categories = Category.objects.all()
    products = Product.objects.filter(is_active=True, in_stock=True).prefetch_related('images')[:8]  # Limit to 8 for homepage

    # Only get/create a profile if the user is logged in
    profile = None
    masked_phone = None
    if request.user.is_authenticated:
        profile, created = UserProfile.objects.get_or_create(user=request.user)
        if profile.phone:
            # Mask all digits except the last two
            phone_len = len(profile.phone)
            if phone_len > 2:
                masked_phone = "*" * (phone_len - 2) + profile.phone[-2:]
            else:
                masked_phone = profile.phone

    context = {
        'products': products,
        'categories': categories,
        'navlist': nav_list,
        'profile': profile,
        'masked_phone': masked_phone,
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

        if quantity < 1:
            messages.error(request, "Quantity must be at least 1.")
            return redirect('product_detail', product_id=product.id)

        if product.quantity < quantity:
            messages.error(request, f"Not enough stock for {product.title}. Available: {product.quantity}")
            return redirect('product_detail', product_id=product.id)

        # Calculate discounted unit price if applicable
        unit_price = product.price
        if product.discounted_price and (not product.discount_end or timezone.now() < product.discount_end):
            unit_price = product.discounted_price

        # Reduce stock
        product.quantity -= quantity
        product.in_stock = product.quantity > 0
        product.save()

        # Add to cart or update existing
        cart_item, created = Cart.objects.get_or_create(
            product=product,
            user=request.user,
            defaults={
                'quantity': 0,
                'unit_price': unit_price,
                'reserved_until': timezone.now() + timedelta(minutes=30)
            }
        )
        cart_item.quantity += quantity
        cart_item.unit_price = unit_price  # always keep the current discounted price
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

    # total_price = sum(item.unit_price * item.quantity for item in cart_items)
 
    # for item in cart_items:
    #     item.total = item.unit_price * item.quantity
        

    #     # Apply discount if exists
    #     if item.product.discount:
    #         discount_percent = item.product.discount
    #         discounted_price = item.unit_price * (100 - discount_percent) / 100
    #         discounted_total += discounted_price * item.quantity
    #     else:
    #         discounted_total += total_price
    total_price = 0
    discounted_total = 0
    discount_amount = 0
    for item in cart_items:
        # Calculate per-item total
        item_total = item.unit_price * item.quantity

        # Save for template
        item.total = item_total

        # Add to subtotal
        total_price += item_total

        # Apply discount if exists
        if item.product.discount:
            discount_percent = item.product.discount
            discounted_unit = item.unit_price * (100 - discount_percent) / 100
            discounted_total += discounted_unit * item.quantity
            
        else:
            discounted_total += item_total
        discount_amount = item_total - discounted_total
        
    pending_orders = Order.objects.filter(user=request.user, status='pending')
    transactions = Transaction.objects.filter(user=request.user, order__in=pending_orders)
    transaction_map = {t.order.id: t for t in transactions}

    context = {
        'cart_items': cart_items,
        'total_price': total_price,
        'categories': categories,
        'transaction_map': transaction_map,
        'discounted_total': discounted_total,
        'discount_amount':discount_amount,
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

    orders = (
        Order.objects
        .filter(user=request.user)
        .prefetch_related(
            'orderitem_set__product__images'
        )
        .order_by('-created_at')
    )

    for order in orders:
        total = 0
        items = order.orderitem_set.all()

        for item in items:
            total += item.product.price * item.quantity

            # Attach first image to product
            first_image = item.product.images.first()
            item.product.main_image = first_image.image.url if first_image else '/static/images/default-product.jpg'

        # Attach total_price as a temporary attribute for template use
        order._total_price = total
    if request.user.is_authenticated:
        profile, created = UserProfile.objects.get_or_create(user=request.user)
    context = {
        'orders': orders,
        'categories': categories,
        'profile':profile,
    }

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

# @login_required
# def checkout(request):
#     cart_items = Cart.objects.filter(user=request.user).select_related('product')
#     if not cart_items.exists():
#         messages.error(request, "Your cart is empty.")
#         return redirect('cart')

#     with transaction.atomic():
#         # Create pending order
#         order = Order.objects.create(user=request.user, status='pending')

#         # Create order items
#         for item in cart_items:
#             OrderItem.objects.create(
#                 order=order,
#                 product=item.product,
#                 quantity=item.quantity,
#                 price=item.product.price  # ← Save current price
#             )

#             # Reduce product stock if not already reduced
#             if item.product.quantity >= item.quantity:
#                 item.product.quantity -= item.quantity
#                 item.product.in_stock = item.product.quantity > 0
#                 item.product.save()
        
#         # Clear cart
#         cart_items.delete()

#     return redirect('initiate-payment', order_id=order.id)

# @login_required
# def checkout(request):
#     cart_items = Cart.objects.filter(user=request.user).select_related('product')

#     if not cart_items.exists():
#         messages.error(request, "Your cart is empty.")
#         return redirect('cart')

#     with transaction.atomic():
#         order = Order.objects.create(user=request.user, status='pending')

#         for item in cart_items:
#             product = item.product

#             # Always calculate price
#             price = product.discounted_price if product.discounted_price else product.price

#             OrderItem.objects.create(
#                 order=order,
#                 product=product,
#                 quantity=item.quantity,
#                 price=price  
#             )

#         # Clear cart
#         cart_items.delete()

#     return redirect('initiate-payment', order_id=order.id)


from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.db import transaction
from django.contrib.auth.decorators import login_required
from django.urls import reverse
from .models import Cart, Order, OrderItem
from .forms import PaymentForm

@login_required
def checkout(request):
    cart_items = Cart.objects.filter(user=request.user).select_related('product')

    if not cart_items.exists():
        messages.error(request, "Your cart is empty.")
        return redirect('cart')

    total_amount = sum(
        (item.product.discounted_price or item.product.price) * item.quantity
        for item in cart_items
    )

    # Autofill phone from user or profile
    initial_phone = (
        getattr(request.user, 'phone', None)
        or getattr(getattr(request.user, 'profile', None), 'phone', '')
    )

    if request.method == "POST":
        form = PaymentForm(request.POST)
        if form.is_valid():
            phone = form.cleaned_data['phone_number']

            with transaction.atomic():
                order = Order.objects.create(
                    user=request.user,
                    status='pending',
                    subtotal=total_amount,          # subtotal of cart
                    total_amount=total_amount,      # total amount (no shipping/tax here)
                    # Optionally, store phone in notes or shipping_address
                    notes=f"Phone: {phone}"         # if you want to save it
                )
                
                for item in cart_items:
                    product = item.product
                    price = product.discounted_price or product.price
                    OrderItem.objects.create(
                        order=order,
                        product=product,
                        quantity=item.quantity,
                        price=price
                    )
                
                cart_items.delete()

            return redirect('initiate-payment', order_id=order.id)
        else:
            for errors in form.errors.values():
                for error in errors:
                    messages.error(request, error)
    else:
        form = PaymentForm(initial={
            'phone_number': initial_phone,
            'amount': total_amount,
        })

    return render(request, 'momoapi/payment_form.html', {
        'form': form,
        'total_amount': total_amount
    })


# @login_required
# def initiate_payment(request, order_id):
#     order = get_object_or_404(Order, id=order_id, user=request.user)

#     if order.status != 'pending':
#         messages.error(request, "This order is no longer valid.")
#         return redirect('order-list')

#     total_price = sum(
#         item.price * item.quantity
#         for item in order.orderitem_set.all()
#     )

#     return redirect(
#         reverse('momoapi:payment') +
#         f'?order_id={order.id}&amount={total_price}'
#     )
# ------------------------
# init payment
# ------------------------
# @login_required
# def initiate_payment(request, order_id):
#     order = get_object_or_404(Order, id=order_id, user=request.user)

#     if order.status != 'pending':
#         messages.error(request, "This order is no longer valid.")
#         return redirect('order-list')

#     # Calculate total amount from order items if not already stored
#     total_amount = order.total_amount or sum(
#         item.price * item.quantity
#         for item in order.orderitem_set.all()
#     )

#     # Use the phone from POST or some other source
#     phone_number = request.POST.get('phone_number')
#     if not phone_number:
#         messages.error(request, "Phone number is required for payment.")
#         return redirect('payment', order_id=order.id)

#     # Create transaction atomically
#     with db_transaction.atomic():
#         transaction_obj = Transaction.objects.create(
#             user=request.user,
#             order=order,
#             phone_number=phone_number,
#             amount=total_amount,
#             external_id=str(uuid.uuid4()).replace('-', '')  # unique external reference
#         )

#     # Redirect to MoMo API payment URL
#     payment_url = reverse('momoapi:payment') + f'?transaction_id={transaction_obj.id}&amount={total_amount}'
#     return redirect(payment_url)

from django.shortcuts import redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction as db_transaction
from django.urls import reverse
import uuid

from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from decimal import Decimal
import uuid
import logging

logger = logging.getLogger(__name__)

@login_required
def initiate_payment(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)

    if order.status != 'pending':
        messages.error(request, "This order is no longer valid.")
        return redirect('order-list')

    if hasattr(order, 'payment_transaction'):
        messages.error(request, "Payment already initiated for this order.")
        return redirect('order-list')

    if request.method != 'POST':
        return redirect(reverse('momoapi:momo_payment') + f'?order_id={order.id}')

    phone_number = request.POST.get('phone_number', '').strip()

    if not phone_number or not phone_number.isdigit():
        messages.error(request, "Valid phone number is required.")
        return redirect(reverse('momoapi:momo_payment') + f'?order_id={order.id}')

    total_amount = order.total_amount or sum(
        item.price * item.quantity for item in order.orderitem_set.all()
    )
    total_amount = Decimal(total_amount)

    transaction = Transaction.objects.create(
        user=request.user,
        order=order,
        phone_number=phone_number,
        amount=total_amount,
        external_id=uuid.uuid4().hex,
    )

    logger.info(f"Transaction created: {transaction.id}")

    return redirect(
        reverse('momoapi:momo_payment') +
        f'?transaction_id={transaction.id}&amount={total_amount}'
    )
# ------------------------
# search
# ------------------------
def search(request):
    category = Category.objects.all()
    if request.method == "GET":
        title = request.GET.get('q', '')
        product = Product.objects.filter(title__icontains = title)
        for p in product:
            print(p)
    else:
        product = Product.objects.none()
    context = {"products":product, 'category':category}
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



# ==================== ALL PRODUCTS VIEW (FIXED - REMOVE DUPLICATE) ====================
# views.py
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.shortcuts import render
from django.db.models import Q, Count, Min, Max
from .models import Product, Category
from django.utils import timezone
from datetime import timedelta

def all_products(request):
    # Get all filter parameters from request
    search_query = request.GET.get('q', '').strip()
    category_id = request.GET.get('category', '')
    min_price = request.GET.get('min_price', '')
    max_price = request.GET.get('max_price', '')
    in_stock = request.GET.get('in_stock', '')
    new_products = request.GET.get('new', '')
    sort_by = request.GET.get('sort', 'newest')
    per_page = request.GET.get('per_page', '12')
    
    # Get current page
    page = request.GET.get('page', 1)
    
    # Start with all products
    products = Product.objects.all()
    
    # Apply search filter
    if search_query:
        products = products.filter(
            Q(title__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(sku__icontains=search_query)
        )
    
    # Apply category filter
    if category_id:
        try:
            products = products.filter(category_id=int(category_id))
        except ValueError:
            pass
    
    # Apply price filter
    if min_price:
        try:
            products = products.filter(price__gte=float(min_price))
        except ValueError:
            pass
    
    if max_price:
        try:
            products = products.filter(price__lte=float(max_price))
        except ValueError:
            pass
    
    # Apply stock filter
    if in_stock == 'true':
        products = products.filter(in_stock=True, quantity__gt=0)
    
    # Apply new arrivals filter
    if new_products == 'true':
        thirty_days_ago = timezone.now() - timedelta(days=30)
        products = products.filter(created__gte=thirty_days_ago)
    
    # Apply sorting
    if sort_by == 'price_low':
        products = products.order_by('price')
    elif sort_by == 'price_high':
        products = products.order_by('-price')
    elif sort_by == 'name':
        products = products.order_by('title')
    elif sort_by == 'popular':
        # You might have a views_count field or similar
        products = products.order_by('-views_count')
    else:  # newest (default)
        products = products.order_by('-created')
    
    # Get categories with product counts
    from django.db.models import Count

    categories = Category.objects.annotate(
        product_count=Count('products')  # <--- use the related_name 'products'
    ).filter(product_count__gt=0)  # Example: only categories with products

    
    # Get price statistics
    price_stats = products.aggregate(
        min_price=Min('price'),
        max_price=Max('price')
    )
    
    # Get counts for filters
    total_products = products.count()
    in_stock_count = Product.objects.filter(in_stock=True, quantity__gt=0).count()
    new_count = Product.objects.filter(
        created__gte=timezone.now() - timedelta(days=30)
    ).count()
    
    # Setup pagination
    try:
        per_page = int(per_page)
    except ValueError:
        per_page = 12
    
    paginator = Paginator(products, per_page)
    
    try:
        products_page = paginator.page(page)
    except PageNotAnInteger:
        products_page = paginator.page(1)
    except EmptyPage:
        products_page = paginator.page(paginator.num_pages)
    
    # Build query string for pagination
    query_params = request.GET.copy()
    if 'page' in query_params:
        del query_params['page']
    query_string = '&' + query_params.urlencode() if query_params else ''
    
    # Sort options
    sort_options = [
        {'value': 'newest', 'label': 'Newest First'},
        {'value': 'price_low', 'label': 'Price: Low to High'},
        {'value': 'price_high', 'label': 'Price: High to Low'},
        {'value': 'name', 'label': 'Name: A to Z'},
        {'value': 'popular', 'label': 'Most Popular'},
    ]
    
    # Items per page options
    per_page_options = [12, 24, 36, 48]
    
    context = {
        'products': products_page,
        'page_obj': products_page,
        'paginator': paginator,
        'total_products': total_products,
        'categories': categories,
        'current_category': category_id,
        'search_query': search_query,
        'price_stats': price_stats,
        'in_stock_count': in_stock_count,
        'new_count': new_count,
        'sort_options': sort_options,
        'sort_by': sort_by,
        'per_page_options': per_page_options,
        'items_per_page': per_page,
        'current_filters': {
            'min_price': min_price,
            'max_price': max_price,
            'in_stock': in_stock,
            'new': new_products,
        },
        'query_string': query_string,
    }
    
    # Check if it's an AJAX request
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return render(request, 'store/products_partial.html', context)
    
    return render(request, 'store/all_products.html', context)

def get_page_range(current_page, total_pages, delta=2):
    """
    Generate a smart page range with ellipsis
    """
    if total_pages <= 10:
        return list(range(1, total_pages + 1))
    
    range_list = []
    
    # Left side
    if current_page > delta + 3:
        range_list.extend([1, '...'])
        start = current_page - delta
    else:
        start = 1
    
    # Middle
    end = min(current_page + delta + 1, total_pages + 1)
    range_list.extend(range(start, end))
    
    # Right side
    if current_page + delta < total_pages - 2:
        range_list.append('...')
        range_list.append(total_pages)
    
    return range_list


def category_products(request, category_id):
    """
    Display products filtered by specific category
    """
    category = get_object_or_404(Category, id=category_id)
    
    # Start with base query
    products = Product.objects.filter(
        category=category,
        is_active=True
    ).select_related('category')
    
    # Apply sorting
    sort_by = request.GET.get('sort', '-created')
    sort_options = {
        'newest': '-created',
        'oldest': 'created',
        'price_low': 'price',
        'price_high': '-price',
        'name_asc': 'title',
        'name_desc': '-title',
    }
    
    if sort_by in sort_options:
        products = products.order_by(sort_options[sort_by])
    
    # Pagination
    paginator = Paginator(products, 12)
    page_number = request.GET.get('page', 1)
    
    try:
        page_obj = paginator.page(page_number)
    except PageNotAnInteger:
        page_obj = paginator.page(1)
    except EmptyPage:
        page_obj = paginator.page(paginator.num_pages)
    
    # Get subcategories if any (you can expand this later)
    subcategories = Category.objects.filter(parent=category) if hasattr(category, 'parent') else None
    
    context = {
        'category': category,
        'products': page_obj,
        'subcategories': subcategories,
        'total_products': products.count(),
        'sort_by': sort_by,
    }
    
    return render(request, 'store/product_category.html', context)


def search_products(request):
    """
    Dedicated search view with advanced search options
    """
    query = request.GET.get('q', '')
    
    if not query:
        return redirect('all_products')
    
    # Split query into keywords
    keywords = query.split()
    
    # Start with base query
    products = Product.objects.filter(is_active=True)
    
    # Build Q objects for each keyword
    q_objects = Q()
    for keyword in keywords:
        q_objects |= (
            Q(title__icontains=keyword) |
            Q(description__icontains=keyword) |
            Q(sku__icontains=keyword) |
            Q(category__name__icontains=keyword)
        )
    
    products = products.filter(q_objects).distinct()

    # Get the IDs of categories that have products in your current queryset
    category_counts = Category.objects.filter(
        products__in=products  
    ).annotate(
        result_count=Count('products', filter=Q(products__in=products))
    ).order_by('-result_count')[:5]

    # Pagination
    paginator = Paginator(products, 12)
    page_number = request.GET.get('page', 1)
    
    try:
        page_obj = paginator.page(page_number)
    except PageNotAnInteger:
        page_obj = paginator.page(1)
    except EmptyPage:
        page_obj = paginator.page(paginator.num_pages)
    
    context = {
        'query': query,
        'products': page_obj,
        'total_results': products.count(),
        'category_counts': category_counts,
        'keywords': keywords,
    }
    
    return render(request, 'store/search_results.html', context)


# ==================== PRODUCT DETAIL VIEW ====================
def product_detail(request, slug):
    """
    Display detailed information about a single product
    """
    product = get_object_or_404(Product, slug=slug, is_active=True)
    
    # Get product images
    images = product.images.all()
    
    # Get related products (same category)
    related_products = Product.objects.filter(
        category=product.category,
        is_active=True
    ).exclude(id=product.id)[:4]
    
    # Check if product is in user's cart
    in_cart = False
    cart_quantity = 0
    if request.user.is_authenticated:
        cart_item = Cart.objects.filter(user=request.user, product=product).first()
        if cart_item:
            in_cart = True
            cart_quantity = cart_item.quantity
    
    context = {
        'product': product,
        'images': images,
        'related_products': related_products,
        'in_cart': in_cart,
        'cart_quantity': cart_quantity,
        'main_image': images.first() if images.exists() else None,
    }
    
    return render(request, 'store/product_detail.html', context)


# ==================== QUICK VIEW AJAX ====================
def quick_view(request, product_id):
    """
    AJAX view for quick product preview
    """
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        product = get_object_or_404(Product, id=product_id, is_active=True)
        images = product.images.all()
        
        html = f"""
        <div class="quick-view-modal">
            <div class="quick-view-content">
                <div class="row">
                    <div class="col-md-6">
                        <div class="product-images">
                            <img src="{images.first().image.url if images.exists() else '/static/images/default-product.jpg'}" 
                                 alt="{product.title}" class="main-image">
                        </div>
                    </div>
                    <div class="col-md-6">
                        <div class="product-info">
                            <h3>{product.title}</h3>
                            <div class="price">RWF {product.price:,.2f}</div>
                            <div class="category">{product.category.name}</div>
                            <div class="stock-status">
                                {'In Stock' if product.in_stock else 'Out of Stock'}
                            </div>
                            <div class="description">
                                {product.description[:200]}...
                            </div>
                            <div class="actions">
                                <a href="{reverse('product_detail', args=[product.slug])}" class="btn btn-primary">
                                    View Details
                                </a>
                                <button onclick="addToCart({product.id})" class="btn btn-secondary">
                                    Add to Cart
                                </button>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
        """
        
        return JsonResponse({'success': True, 'html': html})
    
    return JsonResponse({'success': False, 'error': 'Invalid request'})


from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
import json

# Example promo codes (in real app, store in DB)
PROMO_CODES = {
    "DISCOUNT10": 10,   # 10% off
    "SAVE500": 500,     # 500 RWF off
}

@csrf_exempt  # Needed if using JS fetch without form submit
def apply_promo(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            code = data.get("promo_code", "").upper()

            if code in PROMO_CODES:
                discount = PROMO_CODES[code]
                return JsonResponse({"success": True, "discount": discount})
            else:
                return JsonResponse({"success": False, "error": "Invalid promo code"})
        except json.JSONDecodeError:
            return JsonResponse({"success": False, "error": "Invalid data"})

    return JsonResponse({"success": False, "error": "Invalid request method"})

@login_required
def clear_cart(request):
    # Get all cart items for the user
    cart_items = Cart.objects.filter(user=request.user).select_related('product')

    # Return quantities back to stock
    for item in cart_items:
        product = item.product
        product.quantity += item.quantity
        product.in_stock = True
        product.save()

    # Delete cart items
    cart_items.delete()

    messages.success(request, "All items have been removed from your cart and stock restored.")
    return redirect('cart')




def system_status(request):

    # Check Database
    try:
        connection.cursor()
        db_status = "Online"
        db_ok = True
    except:
        db_status = "Offline"
        db_ok = False

    # Check Storage
    try:
        stat = os.statvfs('/')
        free = stat.f_bavail * stat.f_frsize
        storage_ok = free > 500 * 1024 * 1024  # 500MB
        storage_status = "OK" if storage_ok else "Low"
    except:
        storage_ok = False
        storage_status = "Error"

    # Payment Gateway (simulate / replace later)
    payment_ok = True
    payment_status = "Connected"

    # API (your backend)
    api_ok = True
    api_status = "Running"

    return JsonResponse({
        "database": {
            "status": db_status,
            "ok": db_ok
        },
        "storage": {
            "status": storage_status,
            "ok": storage_ok
        },
        "payment": {
            "status": payment_status,
            "ok": payment_ok
        },
        "api": {
            "status": api_status,
            "ok": api_ok
        }
    })



# api for ajx

from django.http import JsonResponse
from django.views.decorators.http import require_GET
from django.views.decorators.csrf import csrf_exempt
from .models import Product

@require_GET
@csrf_exempt
def api_product_detail(request, product_id):
    try:
        product = Product.objects.prefetch_related('images').get(id=product_id)
        
        # Get product images
        images = []
        for img in product.images.all():
            images.append({
                'image': img.image.url
            })
        
        # Calculate discount percentage if applicable
        discount_percentage = 0
        if product.discounted_price and product.discounted_price < product.price:
            discount_percentage = round(((product.price - product.discounted_price) / product.price) * 100)
        
        data = {
            'id': product.id,
            'title': product.title,
            'description': product.description or 'No description available.',
            'price': float(product.price),
            'discounted_price': float(product.discounted_price) if product.discounted_price and product.discounted_price < product.price else None,
            'quantity': product.quantity,
            'sku': product.sku or f'SKU-{product.id}',
            'category_name': product.category.name if product.category else 'Uncategorized',
            'created_at': product.created_at.strftime('%Y-%m-%d') if hasattr(product, 'created_at') and product.created_at else None,
            'images': images,
            'discount_percentage': discount_percentage
        }
        return JsonResponse(data)
    except Product.DoesNotExist:
        return JsonResponse({'error': 'Product not found'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)
    
    
    
# add to cart ajx

from django.http import JsonResponse
from django.contrib import messages
from django.db import transaction
from django.utils import timezone
from datetime import timedelta
import json

@login_required
def add_to_cart(request, product_id):
    # Check if it's an AJAX request
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    
    if request.method != 'POST':
        if is_ajax:
            return JsonResponse({'error': 'Method not allowed'}, status=405)
        return redirect('home')

    with transaction.atomic():
        product = Product.objects.select_for_update().get(id=product_id)
        try:
            # Handle both form data and JSON
            if request.content_type == 'application/json':
                data = json.loads(request.body)
                quantity = int(data.get('quantity', 1))
            else:
                quantity = int(request.POST.get('quantity', 1))
        except (ValueError, KeyError, json.JSONDecodeError):
            quantity = 1

        if quantity < 1:
            if is_ajax:
                return JsonResponse({'error': "Quantity must be at least 1."}, status=400)
            messages.error(request, "Quantity must be at least 1.")
            return redirect('product_detail', product_id=product.id)

        if product.quantity < quantity:
            error_msg = f"Not enough stock for {product.title}. Available: {product.quantity}"
            if is_ajax:
                return JsonResponse({'error': error_msg}, status=400)
            messages.error(request, error_msg)
            return redirect('product_detail', product_id=product.id)

        # Calculate discounted unit price if applicable
        unit_price = product.price
        if product.discounted_price and (not product.discount_end or timezone.now() < product.discount_end):
            unit_price = product.discounted_price

        # Reduce stock
        product.quantity -= quantity
        product.in_stock = product.quantity > 0
        product.save()

        # Add to cart or update existing
        cart_item, created = Cart.objects.get_or_create(
            product=product,
            user=request.user,
            defaults={
                'quantity': 0,
                'unit_price': unit_price,
                'reserved_until': timezone.now() + timedelta(minutes=30)
            }
        )
        cart_item.quantity += quantity
        cart_item.unit_price = unit_price  # always keep the current discounted price
        cart_item.reserved_until = timezone.now() + timedelta(minutes=30)
        cart_item.save()

        # Get total cart count
        cart_count = Cart.objects.filter(user=request.user).count()

        if is_ajax:
            return JsonResponse({
                'success': True,
                'message': f"{product.title} reserved for 30 minutes!",
                'cart_count': cart_count,
                'product_title': product.title,
                'quantity': quantity
            })

        messages.success(request, f"{product.title} reserved for 30 minutes!")
        return redirect('cart')  
    
# In views.py
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt
import json

@login_required
@require_POST
def ajax_add_to_cart(request):
    try:
        data = json.loads(request.body)
        product_id = data.get('product_id')
        quantity = int(data.get('quantity', 1))
        
        if not product_id:
            return JsonResponse({'error': 'Product ID required'}, status=400)
        
        # Reuse your existing logic but return JSON
        with transaction.atomic():
            product = Product.objects.select_for_update().get(id=product_id)
            
            if quantity < 1:
                return JsonResponse({'error': 'Quantity must be at least 1'}, status=400)
            
            if product.quantity < quantity:
                return JsonResponse({
                    'error': f"Not enough stock. Available: {product.quantity}"
                }, status=400)
            
            # Calculate discounted unit price if applicable
            unit_price = product.price
            if product.discounted_price and (not product.discount_end or timezone.now() < product.discount_end):
                unit_price = product.discounted_price
            
            # Reduce stock
            product.quantity -= quantity
            product.in_stock = product.quantity > 0
            product.save()
            
            # Add to cart
            cart_item, created = Cart.objects.get_or_create(
                product=product,
                user=request.user,
                defaults={
                    'quantity': 0,
                    'unit_price': unit_price,
                    'reserved_until': timezone.now() + timedelta(minutes=30)
                }
            )
            cart_item.quantity += quantity
            cart_item.unit_price = unit_price
            cart_item.reserved_until = timezone.now() + timedelta(minutes=30)
            cart_item.save()
            
            # Get cart count
            cart_count = Cart.objects.filter(user=request.user).count()
            
            return JsonResponse({
                'success': True,
                'message': f"{product.title} added to cart!",
                'cart_count': cart_count
            })
            
    except Product.DoesNotExist:
        return JsonResponse({'error': 'Product not found'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)