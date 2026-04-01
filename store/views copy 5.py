from datetime import timedelta
import json
import math
import os
import uuid
import logging
import shutil
from decimal import Decimal
from django.conf import settings
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import get_user_model, login, logout, authenticate
from django.contrib.auth.forms import AuthenticationForm
from django.contrib import messages
from django.utils import timezone
from django.db import transaction, connection
from django.urls import reverse
from django.db import transaction, connection, models
from django.db.models import (
    Q, Min, Max, Count, Sum, F, Avg, Prefetch, 
    Case, When, IntegerField, DecimalField, Value, OuterRef, Subquery
)
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.http import JsonResponse, HttpResponse
from django.views.decorators.http import require_GET, require_POST
from django.views.decorators.csrf import csrf_exempt
from django.core.cache import cache
from django.template.loader import render_to_string
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from django.views.decorators.http import require_http_methods
from django.contrib.auth import update_session_auth_hash
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.db import models
from .models import Category, UserProfile, Order
from .models import (
    Product, Category, Cart, Order, OrderItem, UserProfile,
    ProductReview, Wishlist, SavedForLater, PromoCode, Notification,
    Address, ProductVariant, PromoCodeUsage, ReviewHelpful, UserProductView,Address
)
from .forms import (
    PaymentForm, ReviewForm, AddressForm, PromoCodeForm, 
    CheckoutForm, ContactForm, NewsletterForm, SearchForm,
    UserProfileForm, CustomPasswordChangeForm, OrderCancellationForm,
    CustomUserCreationForm, CustomLoginForm
)
from momoapi.models import Transaction as MomoTransaction

logger = logging.getLogger(__name__)

# ==================== AUTHENTICATION VIEWS ====================

def register_view(request):
    """User registration view"""
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            # Create user profile
            UserProfile.objects.create(
                user=user,
                phone=form.cleaned_data.get('phone')
            )
            login(request, user)
            messages.success(request, f"Welcome {user.username}! Your account has been created.")
            return redirect('store:home')
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f"{field}: {error}")
    else:
        form = CustomUserCreationForm()
    
    return render(request, 'store/auth/register.html', {'form': form})

def login_view(request):
    """User login view"""
    if request.method == 'POST':
        form = CustomLoginForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)
            if user is not None:
                login(request, user)
                
                # Check if user wants to be remembered
                if not form.cleaned_data.get('remember_me'):
                    request.session.set_expiry(0)
                
                messages.success(request, f"Welcome back, {user.username}!")
                
                # Redirect to next page if specified
                next_url = request.GET.get('next')
                if next_url:
                    return redirect(next_url)
                return redirect('store:home')
        else:
            messages.error(request, "Invalid username or password.")
    else:
        form = CustomLoginForm()
    
    return render(request, 'store/auth/login.html', {'form': form})

def logout_view(request):
    """User logout view"""
    logout(request)
    messages.success(request, "You have been logged out successfully.")
    return redirect('store:home')

# ==================== HOME VIEW ====================

def home(request):
    """Enhanced home page with personalized recommendations"""
    version = getattr(settings, 'PROJECT_VERSION', '1.0')
    
    # Get categories
    categories = Category.objects.filter(is_active=True)
    
    # Get featured products
    featured_products = Product.objects.filter(
        is_active=True, 
        in_stock=True,
        is_featured=True
    ).prefetch_related('images')[:8]
    
    # Get new arrivals
    thirty_days_ago = timezone.now() - timedelta(days=30)
    new_arrivals = Product.objects.filter(
        is_active=True,
        in_stock=True,
        created__gte=thirty_days_ago
    ).prefetch_related('images')[:8]
    
    # Get best sellers
    best_sellers = Product.objects.filter(
        is_active=True,
        in_stock=True,
        sales_count__gt=0
    ).order_by('-sales_count')[:8]
    
    # Get discounted products
    discounted_products = Product.objects.filter(
        is_active=True,
        in_stock=True,
        discount__gt=0
    ).prefetch_related('images')[:8]
    
    # Personalized recommendations for logged in users
    recommended_products = []
    if request.user.is_authenticated:
        # Get products from user's browsing history
        viewed_products = UserProductView.objects.filter(
            user=request.user
        ).values_list('product_id', flat=True)[:10]
        
        if viewed_products:
            # Get similar products from same categories
            viewed_categories = Product.objects.filter(
                id__in=viewed_products
            ).values_list('category_id', flat=True)
            
            recommended_products = Product.objects.filter(
                category_id__in=viewed_categories,
                is_active=True,
                in_stock=True
            ).exclude(
                id__in=viewed_products
            ).prefetch_related('images')[:4]
    
    # Profile handling
    profile = None
    masked_phone = None
    cart_count = 0
    wishlist_count = 0
    notification_count = 0
    
    if request.user.is_authenticated:
        profile, created = UserProfile.objects.get_or_create(user=request.user)
        if profile.phone:
            phone_len = len(profile.phone)
            if phone_len > 2:
                masked_phone = "*" * (phone_len - 2) + profile.phone[-2:]
            else:
                masked_phone = profile.phone
        
        cart_count = Cart.objects.filter(user=request.user).count()
        wishlist_count = Wishlist.objects.filter(user=request.user).count()
        notification_count = Notification.objects.filter(user=request.user, is_read=False).count()

    context = {
        'featured_products': featured_products,
        'new_arrivals': new_arrivals,
        'best_sellers': best_sellers,
        'discounted_products': discounted_products,
        'recommended_products': recommended_products,
        'categories': categories,
        'profile': profile,
        'masked_phone': masked_phone,
        'cart_count': cart_count,
        'wishlist_count': wishlist_count,
        'notification_count': notification_count,
        'version': version,
    }

    return render(request, 'store/home.html', context)

# ==================== CATEGORY VIEWS ====================

# def category_room(request, pk):
#     """Display products in a specific category"""
#     version = getattr(settings, 'PROJECT_VERSION', '1.0')
#     categories = Category.objects.filter(is_active=True)
#     category = get_object_or_404(Category, id=pk, is_active=True)

#     products = Product.objects.filter(
#         category=category, 
#         is_active=True, 
#         in_stock=True
#     ).prefetch_related('images')

#     # Get filter parameters
#     sort_by = request.GET.get('sort', '-created')
#     min_price = request.GET.get('min_price', '')
#     max_price = request.GET.get('max_price', '')
    
#     # Apply price filter
#     if min_price:
#         try:
#             products = products.filter(price__gte=float(min_price))
#         except ValueError:
#             pass
    
#     if max_price:
#         try:
#             products = products.filter(price__lte=float(max_price))
#         except ValueError:
#             pass
    
#     # Apply sorting
#     sort_options = {
#         'newest': '-created',
#         'oldest': 'created',
#         'price_low': 'price',
#         'price_high': '-price',
#         'name_asc': 'title',
#         'name_desc': '-title',
#     }
    
#     if sort_by in sort_options:
#         products = products.order_by(sort_options[sort_by])
#     else:
#         products = products.order_by('-created')
    
#     # Pagination
#     paginator = Paginator(products, 12)
#     page = request.GET.get('page', 1)
    
#     try:
#         products_page = paginator.page(page)
#     except PageNotAnInteger:
#         products_page = paginator.page(1)
#     except EmptyPage:
#         products_page = paginator.page(paginator.num_pages)
#     if request.user.is_authenticated:
#         profile, created = UserProfile.objects.get_or_create(user=request.user)
        
#     # Get price range for filtering
#     price_range = products.aggregate(
#         min_price=Min('price'),
#         max_price=Max('price')
#     )

#     context = {
#         'category': category,
#         'categories': categories,
#         'products': products_page,
#         'page_obj': products_page,
#         'paginator': paginator,
#         'price_range': price_range,
#         'sort_by': sort_by,
#         'current_filters': {
#             'min_price': min_price,
#             'max_price': max_price,
#         },
#         'version': version,
#         'profile':profile
#     }

#     return render(request, 'store/product_category.html', context)
def category_room(request, pk):
    """Display products in a specific category"""
    version = getattr(settings, 'PROJECT_VERSION', '1.0')
    categories = Category.objects.filter(is_active=True)
    category = get_object_or_404(Category, id=pk, is_active=True)

    products = Product.objects.filter(
        category=category, 
        is_active=True, 
        in_stock=True
    ).prefetch_related('images')

    # Get filter parameters
    sort_by = request.GET.get('sort', '-created')
    min_price = request.GET.get('min_price', '')
    max_price = request.GET.get('max_price', '')
    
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
    
    # Apply sorting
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
    else:
        products = products.order_by('-created')
    
    # Pagination
    paginator = Paginator(products, 12)
    page = request.GET.get('page', 1)
    
    try:
        products_page = paginator.page(page)
    except PageNotAnInteger:
        products_page = paginator.page(1)
    except EmptyPage:
        products_page = paginator.page(paginator.num_pages)

    # Ensure profile is always defined
    profile = None
    if request.user.is_authenticated:
        profile, created = UserProfile.objects.get_or_create(user=request.user)
        
    # Get price range for filtering
    price_range = products.aggregate(
        min_price=Min('price'),
        max_price=Max('price')
    )

    context = {
        'category': category,
        'categories': categories,
        'products': products_page,
        'page_obj': products_page,
        'paginator': paginator,
        'price_range': price_range,
        'sort_by': sort_by,
        'current_filters': {
            'min_price': min_price,
            'max_price': max_price,
        },
        'version': version,
        'profile': profile  # now safe even for anonymous users
    }

    return render(request, 'store/product_category.html', context)

def category_products(request, category_id):
    """Alias for category_room - for URL consistency"""
    return category_room(request, category_id)

# ==================== CART VIEWS ====================

@login_required
def cart_basket(request, pk):
    """Legacy cart view - redirects to product detail"""
    product = get_object_or_404(Product, id=pk)
    categories = Category.objects.filter(is_active=True)
    version = getattr(settings, 'PROJECT_VERSION', '1.0')
    if request.user.is_authenticated:
        profile, created = UserProfile.objects.get_or_create(user=request.user)
    return render(request, 'store/cart.html', {
        'product': product, 
        'categories': categories,
        'version': version,
        'profile':profile
    })

@login_required
def add_to_cart(request, product_id):
    """Enhanced add to cart with AJAX support and variant handling"""
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    
    if request.method != 'POST':
        if is_ajax:
            return JsonResponse({'error': 'Method not allowed'}, status=405)
        return redirect('store:home')
    
    with transaction.atomic():
        try:
            # Get product with lock
            product = Product.objects.select_for_update().get(id=product_id, is_active=True)
            
            # Parse request data
            if request.content_type == 'application/json':
                data = json.loads(request.body)
                quantity = int(data.get('quantity', 1))
                variant_id = data.get('variant_id')
            else:
                quantity = int(request.POST.get('quantity', 1))
                variant_id = request.POST.get('variant_id')
            
            # Validate quantity
            if quantity < 1:
                raise ValueError("Quantity must be at least 1")
            
            # Check variant
            variant = None
            if variant_id:
                variant = ProductVariant.objects.get(id=variant_id, product=product, is_active=True)
                available_qty = variant.quantity
            else:
                available_qty = product.available_quantity
            
            if available_qty < quantity:
                error_msg = f"Not enough stock. Available: {available_qty}"
                if is_ajax:
                    return JsonResponse({'error': error_msg}, status=400)
                messages.error(request, error_msg)
                return redirect('store:product_detail', slug=product.slug)
            
            # Calculate price
            if variant:
                unit_price = product.price + variant.price_adjustment
                if product.is_discount_active():
                    unit_price = unit_price * (1 - (product.discount / 100))
            else:
                unit_price = product.discounted_price
            
            # Reserve stock
            if variant:
                variant.quantity -= quantity
                variant.save()
            else:
                product.reserve_stock(quantity)
            
            # Add to cart or update existing
            cart_item, created = Cart.objects.get_or_create(
                product=product,
                user=request.user,
                variant=variant,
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
            
            # Remove from wishlist if present
            Wishlist.objects.filter(user=request.user, product=product, variant=variant).delete()
            
            # Get cart count
            cart_count = Cart.objects.filter(user=request.user).count()
            
            if is_ajax:
                return JsonResponse({
                    'success': True,
                    'message': f"{product.title} added to cart!",
                    'cart_count': cart_count,
                    'item_total': str(cart_item.total),
                    'cart_total': str(sum(c.total for c in Cart.objects.filter(user=request.user)))
                })
            
            messages.success(request, f"{product.title} added to cart!")
            return redirect('store:cart')
            
        except Product.DoesNotExist:
            if is_ajax:
                return JsonResponse({'error': 'Product not found'}, status=404)
            messages.error(request, "Product not found")
            return redirect('store:home')
        except ProductVariant.DoesNotExist:
            if is_ajax:
                return JsonResponse({'error': 'Variant not found'}, status=404)
            messages.error(request, "Product variant not found")
            return redirect('store:product_detail', slug=product.slug)
        except ValueError as e:
            if is_ajax:
                return JsonResponse({'error': str(e)}, status=400)
            messages.error(request, str(e))
            return redirect('store:product_detail', slug=product.slug)
        except Exception as e:
            logger.error(f"Error adding to cart: {str(e)}")
            if is_ajax:
                return JsonResponse({'error': 'An error occurred'}, status=500)
            messages.error(request, "An error occurred")
            return redirect('store:home')

# @login_required
# def my_cart(request):
#     """Enhanced cart view with advanced features"""
#     version = getattr(settings, 'PROJECT_VERSION', '1.0')
#     categories = Category.objects.filter(is_active=True)
    
#     # Get cart items with optimized queries
#     cart_items = Cart.objects.filter(
#         user=request.user
#     ).select_related(
#         'product',
#         'product__category',
#         'variant'
#     ).prefetch_related(
#         'product__images'
#     ).order_by('-added_at')

#     # Clean up expired reservations
#     expired_count = cleanup_expired_cart_items(request.user)
    
#     if expired_count > 0:
#         messages.info(request, f'{expired_count} items were removed from your cart due to expiration.')

#     # Calculate cart totals
#     cart_data = calculate_cart_totals(cart_items, request)

#     # Check for price drops
#     price_drops = check_price_drops(cart_items)
#     if price_drops:
#         messages.success(request, 
#             f"Great news! {len(price_drops)} item{'s have' if len(price_drops)>1 else ' has'} dropped in price!")

#     # Get recommended products
#     recommended_products = get_recommended_products(request.user, cart_items)

#     # Get saved for later items
#     saved_items = SavedForLater.objects.filter(
#         user=request.user
#     ).select_related('product', 'variant').prefetch_related('product__images')

#     # Get available promo codes
#     active_promos = PromoCode.objects.filter(
#         is_active=True,
#         valid_from__lte=timezone.now(),
#         valid_to__gte=timezone.now()
#     )[:3]
#     if request.user.is_authenticated:
#         profile, created = UserProfile.objects.get_or_create(user=request.user)
#     context = {
#         'cart_items': cart_items,
#         'saved_items': saved_items,
#         'subtotal': cart_data['subtotal'],
#         'discounted_total': cart_data['discounted_total'],
#         'discount_amount': cart_data['discount_amount'],
#         'shipping_cost': cart_data['shipping_cost'],
#         'tax_amount': cart_data['tax_amount'],
#         'grand_total': cart_data['grand_total'],
#         'total_savings': cart_data['total_savings'],
#         'savings_percentage': cart_data['savings_percentage'],
#         'categories': categories,
#         'recommended_products': recommended_products,
#         'price_drops': price_drops,
#         'active_promos': active_promos,
#         'free_shipping_threshold': getattr(settings, 'FREE_SHIPPING_THRESHOLD', 100000),
#         'shipping_progress': min(100, (cart_data['subtotal'] / getattr(settings, 'FREE_SHIPPING_THRESHOLD', 100000)) * 100),
#         'version': version,
#         'profile':profile,
#     }

#     # Handle AJAX requests
#     if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
#         html = render_to_string('store/partials/cart_content.html', context, request=request)
#         return JsonResponse({
#             'success': True,
#             'html': html,
#             'cart_count': cart_items.count(),
#             'subtotal': str(cart_data['subtotal']),
#             'grand_total': str(cart_data['grand_total']),
#             'savings': str(cart_data['total_savings'])
#         })

#     return render(request, 'store/cart_basket.html', context)


@login_required
def my_cart(request):
    """Enhanced cart view with advanced features"""
    version = getattr(settings, 'PROJECT_VERSION', '1.0')
    categories = Category.objects.filter(is_active=True)
    
    # Get cart items with optimized queries
    cart_items = Cart.objects.filter(
        user=request.user
    ).select_related(
        'product',
        'product__category',
        'variant'
    ).prefetch_related(
        'product__images'
    ).order_by('-added_at')

    # Clean up expired reservations
    expired_count = cleanup_expired_cart_items(request.user)
    
    if expired_count > 0:
        messages.info(request, f'{expired_count} items were removed from your cart due to expiration.')

    # Calculate cart totals
    cart_data = calculate_cart_totals(cart_items, request)

    # Check for price drops
    price_drops = check_price_drops(cart_items)
    if price_drops:
        messages.success(request, 
            f"Great news! {len(price_drops)} item{'s have' if len(price_drops)>1 else ' has'} dropped in price!")

    # Get recommended products
    recommended_products = get_recommended_products(request.user, cart_items)

    # Get saved for later items
    saved_items = SavedForLater.objects.filter(
        user=request.user
    ).select_related('product', 'variant').prefetch_related('product__images')

    # Get available promo codes
    active_promos = PromoCode.objects.filter(
        is_active=True,
        valid_from__lte=timezone.now(),
        valid_to__gte=timezone.now()
    )[:3]
    
    if request.user.is_authenticated:
        profile, created = UserProfile.objects.get_or_create(user=request.user)
    
    context = {
        'cart_items': cart_items,
        'cart_items_details': cart_data.get('cart_items_details', []),  # Add this
        'saved_items': saved_items,
        'subtotal': cart_data['subtotal'],
        'discounted_total': cart_data['discounted_total'],
        'discount_amount': cart_data['discount_amount'],
        'shipping_cost': cart_data['shipping_cost'],
        'tax_amount': cart_data['tax_amount'],
        'grand_total': cart_data['grand_total'],
        'total_savings': cart_data['total_savings'],
        'savings_percentage': cart_data['savings_percentage'],
        'categories': categories,
        'recommended_products': recommended_products,
        'price_drops': price_drops,
        'active_promos': active_promos,
        'free_shipping_threshold': getattr(settings, 'FREE_SHIPPING_THRESHOLD', 100000),
        'shipping_progress': min(100, (cart_data['subtotal'] / getattr(settings, 'FREE_SHIPPING_THRESHOLD', 100000)) * 100),
        'version': version,
        'profile': profile,
    }

    # Handle AJAX requests
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        html = render_to_string('store/partials/cart_content.html', context, request=request)
        return JsonResponse({
            'success': True,
            'html': html,
            'cart_count': cart_items.count(),
            'subtotal': str(cart_data['subtotal']),
            'grand_total': str(cart_data['grand_total']),
            'savings': str(cart_data['total_savings'])
        })

    return render(request, 'store/cart_basket.html', context)

def cleanup_expired_cart_items(user):
    """Clean up expired cart items and release stock safely"""
    expired_items = Cart.objects.filter(
        user=user,
        reserved_until__lt=timezone.now()
    ).select_related('product', 'variant')

    count = 0
    with transaction.atomic():
        for item in expired_items:
            # Release stock with safety checks
            if item.variant:
                # For variants
                item.variant.quantity = F('quantity') + item.quantity
                item.variant.save(update_fields=['quantity'])
            else:
                # For regular products - ensure reserved_quantity doesn't go negative
                product = item.product
                
                # Use F() expressions to avoid race conditions
                Product.objects.filter(id=product.id).update(
                    quantity=F('quantity') + item.quantity,
                    reserved_quantity=models.Case(
                        models.When(
                            reserved_quantity__gte=item.quantity,
                            then=models.F('reserved_quantity') - item.quantity
                        ),
                        default=0,
                        output_field=models.IntegerField()
                    )
                )
                
                # Refresh the product instance
                product.refresh_from_db()
                
            count += 1
        
        # Delete expired items
        expired_items.delete()
    
    return count

# def calculate_cart_totals(cart_items, request):
#     """Calculate comprehensive cart totals"""
#     subtotal = Decimal('0.00')
#     discounted_total = Decimal('0.00')
#     discount_amount = Decimal('0.00')
#     total_savings = Decimal('0.00')
    
#     # Check for applied promo code
#     promo_code = request.session.get('applied_promo')
    
#     for item in cart_items:
#         # Calculate base price
#         base_price = item.unit_price * item.quantity
#         subtotal += base_price
        
#         # Apply product-specific discounts
#         if item.product.is_discount_active():
#             discounted_price = base_price * (1 - (item.product.discount / 100))
#             item_savings = base_price - discounted_price
#         else:
#             discounted_price = base_price
#             item_savings = 0
        
#         discounted_total += discounted_price
#         discount_amount += item_savings
#         total_savings += item_savings
        
#         # Store per-item totals
#         item.total = base_price
#         item.discounted_total = discounted_price
#         item.savings = item_savings
    
#     # Apply promo code discount
#     promo_discount = Decimal('0.00')
#     if promo_code:
#         try:
#             promo = PromoCode.objects.get(code=promo_code['code'])
#             promo_discount = promo.calculate_discount(discounted_total)
#             discounted_total -= promo_discount
#             total_savings += promo_discount
#         except PromoCode.DoesNotExist:
#             del request.session['applied_promo']
    
#     # Calculate shipping
#     shipping_cost = calculate_shipping_cost(subtotal)
    
#     # Calculate tax
#     tax_rate = Decimal(str(getattr(settings, 'TAX_RATE', '0.18')))
#     tax_amount = discounted_total * tax_rate
    
#     # Calculate grand total
#     grand_total = discounted_total + shipping_cost + tax_amount
    
#     # Calculate savings percentage
#     savings_percentage = (total_savings / subtotal * 100) if subtotal > 0 else 0
    
#     return {
#         'subtotal': round(subtotal, 2),
#         'discounted_total': round(discounted_total, 2),
#         'discount_amount': round(discount_amount, 2),
#         'promo_discount': round(promo_discount, 2),
#         'total_savings': round(total_savings, 2),
#         'savings_percentage': round(savings_percentage, 1),
#         'shipping_cost': round(shipping_cost, 2),
#         'tax_amount': round(tax_amount, 2),
#         'grand_total': round(grand_total, 2)
#     }

# def calculate_cart_totals(cart_items, request):
#     """Calculate comprehensive cart totals"""
#     subtotal = Decimal('0.00')
#     discounted_total = Decimal('0.00')
#     discount_amount = Decimal('0.00')
#     total_savings = Decimal('0.00')
    
#     # Create a list to store item details without modifying the original objects
#     cart_items_with_details = []
    
#     # Check for applied promo code
#     promo_code = request.session.get('applied_promo')
    
#     for item in cart_items:
#         # Calculate base price
#         base_price = item.unit_price * item.quantity
#         subtotal += base_price
        
#         # Calculate discounted price and savings
#         item_savings = 0
#         discounted_price = base_price
        
#         # Check if product has a discount
#         if hasattr(item.product, 'discount') and item.product.discount:
#             # Check if discount has date range
#             now = timezone.now()
#             discount_active = True
            
#             # Check discount start/end dates if they exist
#             if hasattr(item.product, 'discount_start') and item.product.discount_start:
#                 if item.product.discount_start > now:
#                     discount_active = False
            
#             if hasattr(item.product, 'discount_end') and item.product.discount_end:
#                 if item.product.discount_end < now:
#                     discount_active = False
            
#             if discount_active:
#                 discounted_price = base_price * (1 - (item.product.discount / 100))
#                 item_savings = base_price - discounted_price
        
#         # Alternative: Check if discounted_price is set and lower than regular price
#         elif hasattr(item.product, 'discounted_price') and item.product.discounted_price:
#             if item.product.discounted_price < item.product.price:
#                 discounted_price = item.product.discounted_price * item.quantity
#                 item_savings = base_price - discounted_price
        
#         discounted_total += discounted_price
#         discount_amount += item_savings
#         total_savings += item_savings
        
#         # Store item details in a dictionary instead of modifying the object
#         cart_items_with_details.append({
#             'item': item,
#             'base_price': base_price,
#             'discounted_price': discounted_price,
#             'savings': item_savings
#         })
    
#     # Apply promo code discount
#     promo_discount = Decimal('0.00')
#     if promo_code:
#         try:
#             promo = PromoCode.objects.get(code=promo_code['code'])
#             promo_discount = promo.calculate_discount(discounted_total)
#             discounted_total -= promo_discount
#             total_savings += promo_discount
#         except PromoCode.DoesNotExist:
#             del request.session['applied_promo']
    
#     # Calculate shipping
#     shipping_cost = calculate_shipping_cost(subtotal)
    
#     # Calculate tax
#     tax_rate = Decimal(str(getattr(settings, 'TAX_RATE', '0.18')))
#     tax_amount = discounted_total * tax_rate
    
#     # Calculate grand total
#     grand_total = discounted_total + shipping_cost + tax_amount
    
#     # Calculate savings percentage
#     savings_percentage = (total_savings / subtotal * 100) if subtotal > 0 else 0
    
#     return {
#         'subtotal': round(subtotal, 2),
#         'discounted_total': round(discounted_total, 2),
#         'discount_amount': round(discount_amount, 2),
#         'promo_discount': round(promo_discount, 2),
#         'total_savings': round(total_savings, 2),
#         'savings_percentage': round(savings_percentage, 1),
#         'shipping_cost': round(shipping_cost, 2),
#         'tax_amount': round(tax_amount, 2),
#         'grand_total': round(grand_total, 2),
#         'cart_items_details': cart_items_with_details  # Return the details
#     }

from decimal import Decimal
from django.utils import timezone
from decimal import Decimal, ROUND_HALF_UP

# def calculate_cart_totals(cart_items, request):
#     """Calculate comprehensive cart totals safely using Decimal"""
#     subtotal = Decimal('0.00')
#     discounted_total = Decimal('0.00')
#     discount_amount = Decimal('0.00')
#     total_savings = Decimal('0.00')
    
#     cart_items_with_details = []
#     promo_code = request.session.get('applied_promo')
    
#     for item in cart_items:
#         base_price = item.unit_price * item.quantity
#         subtotal += base_price
        
#         item_savings = Decimal('0.00')
#         discounted_price = base_price
        
#         if getattr(item.product, 'discount', None):
#             now = timezone.now()
#             discount_active = True
            
#             if getattr(item.product, 'discount_start', None) and item.product.discount_start > now:
#                 discount_active = False
#             if getattr(item.product, 'discount_end', None) and item.product.discount_end < now:
#                 discount_active = False
            
#             if discount_active:
#                 discount_fraction = Decimal(item.product.discount) / Decimal('100')
#                 discounted_price = base_price * (Decimal('1') - discount_fraction)
#                 item_savings = base_price - discounted_price
        
#         elif getattr(item.product, 'discounted_price', None) and item.product.discounted_price < item.product.price:
#             discounted_price = item.product.discounted_price * item.quantity
#             item_savings = base_price - discounted_price
        
#         discounted_total += discounted_price
#         discount_amount += item_savings
#         total_savings += item_savings
        
#         cart_items_with_details.append({
#             'item': item,
#             'base_price': base_price,
#             'discounted_price': discounted_price,
#             'savings': item_savings
#         })
    
#     promo_discount = Decimal('0.00')
#     if promo_code:
#         try:
#             promo = PromoCode.objects.get(code=promo_code['code'])
#             promo_discount = Decimal(promo.calculate_discount(discounted_total))
#             discounted_total -= promo_discount
#             total_savings += promo_discount
#         except PromoCode.DoesNotExist:
#             del request.session['applied_promo']
    
#     shipping_cost = Decimal(calculate_shipping_cost(subtotal))
#     tax_rate = Decimal(str(getattr(settings, 'TAX_RATE', '0.18')))
#     tax_amount = discounted_total * tax_rate
#     grand_total = discounted_total + shipping_cost + tax_amount
#     savings_percentage = (total_savings / subtotal * Decimal('100')) if subtotal > 0 else Decimal('0')
    
#     # Use Decimal.quantize() to keep values as Decimal
#     def q(value, precision='0.01'):
#         return value.quantize(Decimal(precision), rounding=ROUND_HALF_UP)
    
#     return {
#         'subtotal': q(subtotal),
#         'discounted_total': q(discounted_total),
#         'discount_amount': q(discount_amount),
#         'promo_discount': q(promo_discount),
#         'total_savings': q(total_savings),
#         'savings_percentage': q(savings_percentage, '0.1'),
#         'shipping_cost': q(shipping_cost),
#         'tax_amount': q(tax_amount),
#         'grand_total': q(grand_total),
#         'cart_items_details': cart_items_with_details
#     }

from decimal import Decimal, ROUND_HALF_UP
from django.utils import timezone

def calculate_cart_totals(cart_items, request):
    """Calculate comprehensive cart totals safely using Decimal"""
    subtotal = Decimal('0.00')
    discounted_total = Decimal('0.00')
    discount_amount = Decimal('0.00')
    total_savings = Decimal('0.00')
    
    cart_items_with_details = []
    promo_code = request.session.get('applied_promo')
    
    for item in cart_items:
        # ✅ Use original product price for discount calculation
        base_price = item.product.price * item.quantity
        subtotal += base_price
        
        item_savings = Decimal('0.00')
        discounted_price = base_price
        
        if getattr(item.product, 'discount', None):
            now = timezone.now()
            discount_active = True
            
            if getattr(item.product, 'discount_start', None) and item.product.discount_start > now:
                discount_active = False
            if getattr(item.product, 'discount_end', None) and item.product.discount_end < now:
                discount_active = False
            
            if discount_active:
                discount_fraction = Decimal(item.product.discount) / Decimal('100')
                discounted_price = base_price * (Decimal('1') - discount_fraction)
                item_savings = base_price - discounted_price
        
        elif getattr(item.product, 'discounted_price', None) and item.product.discounted_price < item.product.price:
            discounted_price = item.product.discounted_price * item.quantity
            item_savings = base_price - discounted_price
        
        discounted_total += discounted_price
        discount_amount += item_savings
        total_savings += item_savings
        
        cart_items_with_details.append({
            'item': item,
            'base_price': base_price,
            'discounted_price': discounted_price,
            'savings': item_savings
        })
    
    promo_discount = Decimal('0.00')
    if promo_code:
        try:
            promo = PromoCode.objects.get(code=promo_code['code'])
            promo_discount = Decimal(promo.calculate_discount(discounted_total))
            discounted_total -= promo_discount
            total_savings += promo_discount
        except PromoCode.DoesNotExist:
            del request.session['applied_promo']
    
    shipping_cost = Decimal(calculate_shipping_cost(subtotal))
    tax_rate = Decimal(str(getattr(settings, 'TAX_RATE', '0.18')))
    tax_amount = discounted_total * tax_rate
    grand_total = discounted_total + shipping_cost + tax_amount
    savings_percentage = (total_savings / subtotal * Decimal('100')) if subtotal > 0 else Decimal('0')
    
    # Use Decimal.quantize() to keep values as Decimal
    def q(value, precision='0.01'):
        return value.quantize(Decimal(precision), rounding=ROUND_HALF_UP)
    
    return {
        'subtotal': q(subtotal),
        'discounted_total': q(discounted_total),
        'discount_amount': q(discount_amount),
        'promo_discount': q(promo_discount),
        'total_savings': q(total_savings),
        'savings_percentage': q(savings_percentage, '0.1'),
        'shipping_cost': q(shipping_cost),
        'tax_amount': q(tax_amount),
        'grand_total': q(grand_total),
        'cart_items_details': cart_items_with_details
    }

def calculate_shipping_cost(subtotal):
    """Calculate shipping cost based on subtotal"""
    free_shipping_threshold = getattr(settings, 'FREE_SHIPPING_THRESHOLD', 100000)
    
    if subtotal >= free_shipping_threshold:
        return Decimal('0.00')
    
    # Base shipping cost
    base_shipping = Decimal('5000.00')
    return base_shipping

def check_price_drops(cart_items):
    """Check for price drops on cart items"""
    price_drops = []
    
    for item in cart_items:
        current_price = item.product.discount
        
        if current_price < item.unit_price:
            drop_amount = item.unit_price - current_price
            drop_percentage = (drop_amount / item.unit_price) * 100
            
            if drop_percentage >= 5:  # Only notify if drop is significant
                price_drops.append({
                    'product': item.product,
                    'old_price': item.unit_price,
                    'new_price': current_price,
                    'drop_amount': drop_amount,
                    'drop_percentage': round(drop_percentage, 1),
                    'savings': drop_amount * item.quantity
                })
    
    return price_drops

def get_recommended_products(user, cart_items):
    """Get personalized product recommendations"""
    if not cart_items:
        # Get products from user's browsing history
        viewed_products = UserProductView.objects.filter(
            user=user
        ).values_list('product_id', flat=True)[:5]
        
        if viewed_products:
            return Product.objects.filter(
                id__in=viewed_products,
                is_active=True,
                in_stock=True
            ).prefetch_related('images')[:4]
        else:
            # Return popular products
            return Product.objects.filter(
                is_active=True,
                in_stock=True
            ).order_by('-sales_count')[:4]
    
    # Get categories from cart
    cart_categories = cart_items.values_list('product__category_id', flat=True)
    
    # Get similar products
    similar = Product.objects.filter(
        category_id__in=cart_categories,
        is_active=True,
        in_stock=True
    ).exclude(
        id__in=cart_items.values_list('product_id', flat=True)
    ).prefetch_related('images')[:4]
    
    return similar

@login_required
def del_cart(request, pk):
    """Delete cart item"""
    version = getattr(settings, 'PROJECT_VERSION', '1.0')
    cart_item = get_object_or_404(Cart, id=pk, user=request.user)

    if request.method == 'POST':
        with transaction.atomic():
            # Return stock
            if cart_item.variant:
                cart_item.variant.quantity += cart_item.quantity
                cart_item.variant.save()
            else:
                cart_item.product.quantity += cart_item.quantity
                cart_item.product.reserved_quantity -= cart_item.quantity
                cart_item.product.in_stock = True
                cart_item.product.save()
            
            cart_item.delete()
            
        messages.success(request, "Item removed from cart.")
        return redirect('store:cart')

    return render(request, 'store/cart_delete.html', {'cart_item': cart_item, 'version': version})

@login_required
@require_POST
def update_cart_item(request, item_id):
    """Update cart item quantity via AJAX"""
    
    try:
        data = json.loads(request.body)
        quantity = int(data.get('quantity', 1))
        
        cart_item = Cart.objects.select_related('product', 'variant').get(
            id=item_id, 
            user=request.user
        )
        
        if quantity < 1:
            return JsonResponse({'success': False, 'error': 'Quantity must be at least 1'})
        
        # Check stock availability
        if cart_item.variant:
            available_qty = cart_item.variant.quantity + cart_item.quantity
        else:
            available_qty = cart_item.product.available_quantity + cart_item.quantity
        
        if quantity > available_qty:
            return JsonResponse({
                'success': False, 
                'error': f'Only {available_qty} items available'
            })
        
        with transaction.atomic():
            # Update stock reservation
            quantity_diff = quantity - cart_item.quantity
            
            if cart_item.variant:
                cart_item.variant.quantity -= quantity_diff
                cart_item.variant.save()
            else:
                if quantity_diff > 0:
                    cart_item.product.quantity -= quantity_diff
                    cart_item.product.reserved_quantity += quantity_diff
                else:
                    cart_item.product.quantity += abs(quantity_diff)
                    cart_item.product.reserved_quantity -= abs(quantity_diff)
                cart_item.product.save()
            
            # Update cart item
            cart_item.quantity = quantity
            cart_item.reserved_until = timezone.now() + timedelta(minutes=30)
            cart_item.save()
        
        # Recalculate totals
        cart_items = Cart.objects.filter(user=request.user)
        cart_data = calculate_cart_totals(cart_items, request)
        
        return JsonResponse({
            'success': True,
            'item_total': str(cart_item.unit_price * quantity),
            'subtotal': str(cart_data['subtotal']),
            'discounted_total': str(cart_data['discounted_total']),
            'shipping_cost': str(cart_data['shipping_cost']),
            'grand_total': str(cart_data['grand_total']),
            'savings': str(cart_data['total_savings']),
            'cart_count': cart_items.count()
        })
        
    except Cart.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Cart item not found'})
    except Exception as e:
        logger.error(f"Error updating cart: {str(e)}")
        return JsonResponse({'success': False, 'error': str(e)})

@login_required
@require_POST
def remove_cart_item(request, item_id):
    """Remove item from cart via AJAX"""
    try:
        cart_item = Cart.objects.select_related('product', 'variant').get(
            id=item_id, 
            user=request.user
        )
        
        with transaction.atomic():
            # Release stock
            if cart_item.variant:
                cart_item.variant.quantity += cart_item.quantity
                cart_item.variant.save()
            else:
                cart_item.product.quantity += cart_item.quantity
                cart_item.product.reserved_quantity -= cart_item.quantity
                cart_item.product.save()
            
            cart_item.delete()
        
        # Recalculate totals
        cart_items = Cart.objects.filter(user=request.user)
        cart_data = calculate_cart_totals(cart_items, request)
        
        return JsonResponse({
            'success': True,
            'subtotal': str(cart_data['subtotal']),
            'grand_total': str(cart_data['grand_total']),
            'cart_count': cart_items.count(),
            'is_empty': cart_items.count() == 0
        })
        
    except Cart.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Cart item not found'})

@login_required
def clear_cart(request):
    """Clear all items from cart"""
    cart_items = Cart.objects.filter(user=request.user).select_related('product', 'variant')

    with transaction.atomic():
        for item in cart_items:
            # Return stock
            if item.variant:
                item.variant.quantity += item.quantity
                item.variant.save()
            else:
                product = item.product
                product.quantity += item.quantity
                product.reserved_quantity -= item.quantity
                product.in_stock = True
                product.save()

    cart_items.delete()
    messages.success(request, "All items have been removed from your cart and stock restored.")
    return redirect('store:cart')

# ==================== PRODUCT VIEWS ====================

def all_products(request):
    """Enhanced all products view with advanced filtering"""
    version = getattr(settings, 'PROJECT_VERSION', '1.0')
    
    # Get filter parameters
    search_query = request.GET.get('q', '').strip()
    category_id = request.GET.get('category', '')
    min_price = request.GET.get('min_price', '')
    max_price = request.GET.get('max_price', '')
    in_stock = request.GET.get('in_stock', '')
    on_sale = request.GET.get('on_sale', '')
    new_products = request.GET.get('new', '')
    sort_by = request.GET.get('sort', '-created')
    per_page = request.GET.get('per_page', '12')
    rating = request.GET.get('rating', '')
    
    # Start with base queryset
    products = Product.objects.filter(is_active=True)
    
    # Apply search filter
    if search_query:
        products = products.filter(
            Q(title__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(sku__icontains=search_query) |
            Q(brand__icontains=search_query)
        )
    
    # Apply category filter
    if category_id:
        try:
            category = Category.objects.get(id=category_id)
            # Include subcategories
            category_ids = [category.id] + [c.id for c in category.get_all_children()]
            products = products.filter(category_id__in=category_ids)
        except Category.DoesNotExist:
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
    
    # Apply sale filter
    if on_sale == 'true':
        products = products.filter(
            discount__gt=0,
            discount_start__lte=timezone.now(),
            discount_end__gte=timezone.now()
        )
    
    # Apply new products filter
    if new_products == 'true':
        thirty_days_ago = timezone.now() - timedelta(days=30)
        products = products.filter(created__gte=thirty_days_ago)
    
    # Apply rating filter
    if rating:
        try:
            rating_val = float(rating)
            products = products.annotate(
                avg_rating=Avg('reviews__rating')
            ).filter(avg_rating__gte=rating_val)
        except ValueError:
            pass
    
    # Apply sorting
    sort_options = {
        'newest': '-created',
        'oldest': 'created',
        'price_low': 'price',
        'price_high': '-price',
        'name_asc': 'title',
        'name_desc': '-title',
        'popular': '-sales_count',
        'rated': '-avg_rating',
        'discount': '-discount',
    }
    
    if sort_by in sort_options:
        products = products.order_by(sort_options[sort_by])
    else:
        products = products.order_by('-created')
    
    # Get filter options
    categories = Category.objects.filter(
        is_active=True
    ).annotate(
        product_count=Count('products', filter=Q(products__is_active=True))
    ).filter(product_count__gt=0)
    
    # Price range for filter
    price_stats = products.aggregate(
        min_price=Min('price'),
        max_price=Max('price')
    )
    
    # Get counts
    total_products = products.count()
    in_stock_count = products.filter(in_stock=True, quantity__gt=0).count()
    on_sale_count = products.filter(
        discount__gt=0,
        discount_start__lte=timezone.now(),
        discount_end__gte=timezone.now()
    ).count()
    new_count = products.filter(
        created__gte=timezone.now() - timedelta(days=30)
    ).count()
    
    # Pagination
    try:
        per_page = int(per_page)
    except ValueError:
        per_page = 12
    
    paginator = Paginator(products.select_related('category').prefetch_related('images'), per_page)
    page = request.GET.get('page', 1)
    
    try:
        products_page = paginator.page(page)
    except PageNotAnInteger:
        products_page = paginator.page(1)
    except EmptyPage:
        products_page = paginator.page(paginator.num_pages)
    # if request.user.is_authenticated:
    #     profile, created = UserProfile.objects.get_or_create(user=request.user)
    profile = None

    if request.user.is_authenticated:
        profile, created = UserProfile.objects.get_or_create(user=request.user)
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
        'on_sale_count': on_sale_count,
        'new_count': new_count,
        'sort_by': sort_by,
        'items_per_page': per_page,
        'current_filters': {
            'min_price': min_price,
            'max_price': max_price,
            'in_stock': in_stock,
            'on_sale': on_sale,
            'new': new_products,
            'rating': rating,
        },
        'version': version,
        'profile':profile
    }
    
    # Handle AJAX request
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        html = render_to_string('store/partials/products_grid.html', context, request=request)
        pagination_html = render_to_string('store/partials/pagination.html', context, request=request)
        
        return JsonResponse({
            'success': True,
            'html': html,
            'pagination': pagination_html,
            'count': total_products,
            'filters_applied': any(context['current_filters'].values())
        })
    
    return render(request, 'store/all_products.html', context)

def product_detail(request, slug):
    """Enhanced product detail page"""
    product = get_object_or_404(Product, slug=slug, is_active=True)
    
    # Track product view
    if request.user.is_authenticated:
        UserProductView.objects.create(user=request.user, product=product)
    
    # Update view count
    product.views_count += 1
    product.save(update_fields=['views_count'])
    
    # Get product images
    images = product.images.all()
    
    # Get product variants
    variants = product.variants.filter(is_active=True)
    
    # Get reviews
    reviews = product.reviews.filter(is_approved=True).select_related('user')
    avg_rating = reviews.aggregate(Avg('rating'))['rating__avg'] or 0
    
    # Get related products
    related_products = Product.objects.filter(
        category=product.category,
        is_active=True
    ).exclude(id=product.id)[:8]
    
    # Check if in cart/wishlist
    in_cart = False
    in_wishlist = False
    cart_quantity = 0
    
    if request.user.is_authenticated:
        cart_item = Cart.objects.filter(user=request.user, product=product).first()
        if cart_item:
            in_cart = True
            cart_quantity = cart_item.quantity
        
        in_wishlist = Wishlist.objects.filter(user=request.user, product=product).exists()
    
    context = {
        'product': product,
        'images': images,
        'variants': variants,
        'reviews': reviews,
        'avg_rating': avg_rating,
        'review_count': reviews.count(),
        'related_products': related_products,
        'in_cart': in_cart,
        'in_wishlist': in_wishlist,
        'cart_quantity': cart_quantity,
        'main_image': images.first() if images.exists() else None,
    }
    
    return render(request, 'store/product_detail.html', context)

def quick_view(request, product_id):
    """AJAX view for quick product preview"""
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        product = get_object_or_404(Product, id=product_id, is_active=True)
        images = product.images.all()
        
        html = render_to_string('store/partials/quick_view.html', {
            'product': product,
            'images': images,
            'main_image': images.first() if images.exists() else None
        }, request=request)
        
        return JsonResponse({'success': True, 'html': html})
    
    return JsonResponse({'success': False, 'error': 'Invalid request'})

# ==================== SEARCH VIEWS ====================

def search(request):
    """Basic search view"""
    version = getattr(settings, 'PROJECT_VERSION', '1.0')
    categories = Category.objects.filter(is_active=True)
    
    if request.method == "GET":
        title = request.GET.get('q', '')
        products = Product.objects.filter(
            Q(title__icontains=title) |
            Q(description__icontains=title),
            is_active=True
        ).prefetch_related('images')
    else:
        products = Product.objects.none()
        
    context = {
        "products": products, 
        'categories': categories,
        'version': version
    }
    return render(request, 'store/search.html', context)

def search_products(request):
    """Advanced search with filters"""
    query = request.GET.get('q', '')
    categories = Category.objects.filter(is_active=True)
    if not query:
        return redirect('store:all_products')
    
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
            Q(category__name__icontains=keyword) |
            Q(brand__icontains=keyword)
        )
    
    products = products.filter(q_objects).distinct()

    # Get category counts
    category_counts = Category.objects.filter(
        products__in=products  
    ).annotate(
        result_count=Count('products', filter=Q(products__in=products))
    ).order_by('-result_count')[:5]

    # Pagination
    paginator = Paginator(products.prefetch_related('images'), 12)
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
        'page_obj': page_obj,
        'paginator': paginator,
        'total_results': products.count(),
        'category_counts': category_counts,
        'keywords': keywords,
        'categories':categories,
    }
    
    return render(request, 'store/search_results.html', context)

@require_GET
def search_suggestions(request):
    """AJAX endpoint for search suggestions"""
    query = request.GET.get('q', '').strip()
    
    if len(query) < 2:
        return JsonResponse({'suggestions': []})
    
    # Search products
    products = Product.objects.filter(
        Q(title__icontains=query) |
        Q(description__icontains=query),
        is_active=True
    ).prefetch_related('images')[:5]
    
    # Search categories
    categories = Category.objects.filter(
        name__icontains=query,
        is_active=True
    )[:3]
    
    suggestions = []
    
    # Add product suggestions
    for product in products:
        image = product.images.first()
        suggestions.append({
            'type': 'product',
            'id': product.id,
            'title': product.title,
            'url': reverse('store:product_detail', args=[product.slug]),
            'price': float(product.price),
            'discounted_price': float(product.discounted_price) if product.discounted_price else None,
            'image': image.image.url if image else None
        })
    
    # Add category suggestions
    for category in categories:
        suggestions.append({
            'type': 'category',
            'id': category.id,
            'title': category.name,
            'url': reverse('store:category_room', args=[category.id])
        })
    
    return JsonResponse({'suggestions': suggestions})

@require_GET
def filter_products(request):
    """AJAX endpoint for product filtering"""
    return all_products(request)

# ==================== ORDER VIEWS ====================

# @login_required
# def order_list(request):
#     """Enhanced order list with filtering and search"""
#     version = getattr(settings, 'PROJECT_VERSION', '1.0')
#     categories = Category.objects.filter(is_active=True)
    
#     # Get filter parameters
#     status = request.GET.get('status', '')
#     date_from = request.GET.get('date_from', '')
#     date_to = request.GET.get('date_to', '')
#     search = request.GET.get('search', '')
    
#     # Base queryset
#     orders = Order.objects.filter(
#         user=request.user
#     ).prefetch_related(
#         Prefetch('orderitem_set', queryset=OrderItem.objects.select_related('product'))
#     ).order_by('-created_at')
    
#     # Get counts for badges
#     status_counts = {
#         'pending': Order.objects.filter(user=request.user, status='pending').count(),
#         'processing': Order.objects.filter(user=request.user, status='processing').count(),
#         'shipped': Order.objects.filter(user=request.user, status='shipped').count(),
#         'delivered': Order.objects.filter(user=request.user, status='delivered').count(),
#         'cancelled': Order.objects.filter(user=request.user, status='cancelled').count(),
#     }
    
#     # Apply filters
#     if status:
#         orders = orders.filter(status=status)
    
#     if date_from:
#         try:
#             orders = orders.filter(created_at__date__gte=date_from)
#         except:
#             pass
    
#     if date_to:
#         try:
#             orders = orders.filter(created_at__date__lte=date_to)
#         except:
#             pass
    
#     if search:
#         orders = orders.filter(
#             Q(order_id__icontains=search) |
#             Q(transaction_id__icontains=search)
#         )
    
#     # Pagination
#     paginator = Paginator(orders, 10)
#     page = request.GET.get('page', 1)
    
#     try:
#         orders_page = paginator.page(page)
#     except PageNotAnInteger:
#         orders_page = paginator.page(1)
#     except EmptyPage:
#         orders_page = paginator.page(paginator.num_pages)
    
#     # Calculate totals for each order
#     # for order in orders_page:
#     #     order.item_count = order.orderitem_set.count()
#     #     order.status_display_class = order.get_status_display_class()
#     for order in orders_page:
#         order._item_count = order.orderitem_set.count()  # temporary attribute
#         order.status_display_class = order.get_status_display_class()
#     if request.user.is_authenticated:
#         profile, created = UserProfile.objects.get_or_create(user=request.user)
#     context = {
#         'orders': orders_page,
#         'page_obj': orders_page,
#         'paginator': paginator,
#         'status_counts': status_counts,
#         'current_status': status,
#         'search': search,
#         'categories': categories,
#         'pending_count': status_counts['pending'],
#         'cancelled_count': status_counts['cancelled'],
#         'version': version,
#         'profile':profile,
#     }
    
#     return render(request, 'store/orders.html', context)


@login_required
def order_list(request):
    """Enhanced order list with filtering and search"""
    version = getattr(settings, 'PROJECT_VERSION', '1.0')
    categories = Category.objects.filter(is_active=True)
    
    # Get filter parameters
    status = request.GET.get('status', '')
    date_from = request.GET.get('date_from', '')
    date_to = request.GET.get('date_to', '')
    search = request.GET.get('search', '')
    
    # Base queryset
    orders = Order.objects.filter(
        user=request.user
    ).prefetch_related(
        Prefetch('orderitem_set', queryset=OrderItem.objects.select_related('product'))
    ).order_by('-created_at')
    
    # Get counts for stats
    status_counts = {
        'pending': orders.filter(status='pending').count(),
        'processing': orders.filter(status='processing').count(),
        'shipped': orders.filter(status='shipped').count(),
        'delivered': orders.filter(status='delivered').count(),
        'completed': orders.filter(status='delivered').count(),  # Delivered is considered completed
        'cancelled': orders.filter(status='cancelled').count(),
    }
    
    # Calculate total spent on delivered (completed) orders
    total_spent = orders.filter(
        status='delivered'
    ).aggregate(
        total=Sum('total_amount')
    )['total'] or 0
    
    # Apply filters
    if status:
        orders = orders.filter(status=status)
    
    if date_from:
        try:
            orders = orders.filter(created_at__date__gte=date_from)
        except:
            pass
    
    if date_to:
        try:
            orders = orders.filter(created_at__date__lte=date_to)
        except:
            pass
    
    if search:
        orders = orders.filter(
            Q(order_id__icontains=search) |
            Q(transaction_id__icontains=search) |
            Q(id__icontains=search)
        )
    
    # Pagination
    paginator = Paginator(orders, 10)
    page = request.GET.get('page', 1)
    
    try:
        orders_page = paginator.page(page)
    except PageNotAnInteger:
        orders_page = paginator.page(1)
    except EmptyPage:
        orders_page = paginator.page(paginator.num_pages)
    
    # Add helper attributes for template
    for order in orders_page:
        order.status_display_class = order.get_status_display_class()
    
    # Get or create user profile
    if request.user.is_authenticated:
        profile, created = UserProfile.objects.get_or_create(user=request.user)
    
    context = {
        'orders': orders_page,
        'page_obj': orders_page,
        'paginator': paginator,
        'status_counts': status_counts,
        'current_status': status,
        'search': search,
        'categories': categories,
        'pending_count': status_counts['pending'],
        'cancelled_count': status_counts['cancelled'],
        'completed_count': status_counts['completed'],
        'total_spent': total_spent,
        'version': version,
        'profile': profile,
    }
    
    return render(request, 'store/orders.html', context)

@login_required
def order_detail(request, order_id):
    """Enhanced order detail with tracking"""
    version = getattr(settings, 'PROJECT_VERSION', '1.0')
    categories = Category.objects.filter(is_active=True)
    
    order = get_object_or_404(
        Order.objects.prefetch_related(
            'orderitem_set__product__images',
            'tracking_history'
        ),
        id=order_id, 
        user=request.user
    )
    
    # Get transaction if exists
    transaction = MomoTransaction.objects.filter(order=order).first()
    
    # Calculate order totals
    items = order.orderitem_set.all()
    subtotal = sum(item.price * item.quantity for item in items)
    
    # Get tracking history
    tracking_history = order.tracking_history.all()
    
    # Check if order can be cancelled
    can_cancel = order.status in ['pending', 'processing']
    if request.user.is_authenticated:
        profile, created = UserProfile.objects.get_or_create(user=request.user)
    context = {
        'order': order,
        'order_items': items,
        'transaction': transaction,
        'subtotal': subtotal,
        'tracking_history': tracking_history,
        'can_cancel': can_cancel,
        'categories': categories,
        'version': version,
        'profile':profile
    }
    
    return render(request, 'store/order_detail.html', context)

@login_required
def cancel_order(request, order_id):
    """
    Cancel an order - returns JSON for AJAX requests, redirects for regular forms
    """
    version = getattr(settings, 'PROJECT_VERSION', '1.0')
    try:
        order = get_object_or_404(Order, id=order_id, user=request.user)
        
        # Check if order can be cancelled
        if order.status not in ["pending", "processing"]:
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': False,
                    'message': 'This order cannot be cancelled because its status is ' + order.status
                }, status=400)
            messages.warning(request, "This order cannot be cancelled.")
            return redirect("store:order-list")
        
        # Get reason from request (supports both JSON and form data)
        reason = None
        if request.headers.get('Content-Type') == 'application/json':
            try:
                data = json.loads(request.body)
                reason = data.get('reason', '')
            except json.JSONDecodeError:
                pass
        else:
            form = OrderCancellationForm(request.POST)
            if form.is_valid():
                reason = form.cleaned_data.get('reason') + ": " + form.cleaned_data.get('details', '')
        
        logger.info(f"Cancelling order {order_id} for user {request.user.username}. Reason: {reason}")
        
        with transaction.atomic():
            # Return products to stock
            for item in order.orderitem_set.select_related('product', 'variant'):
                if item.variant:
                    item.variant.quantity += item.quantity
                    item.variant.save()
                else:
                    product = item.product
                    product.quantity += item.quantity
                    product.save(update_fields=['quantity'])
                logger.info(f"Returned {item.quantity} of product {item.product.id} to stock")
            
            # Update order status
            order.status = "cancelled"
            order.save(update_fields=['status'])
            
            # Create cancellation notification
            Notification.objects.create(
                user=request.user,
                notification_type='order',
                title='Order Cancelled',
                message=f'Your order #{order.order_id} has been cancelled.',
                link=reverse('store:order-detail', args=[order.id])
            )
        
        # Return JSON response for AJAX requests
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({
                'success': True,
                'message': 'Order cancelled successfully',
                'order_id': order.id,
                'new_status': 'cancelled'
            })
        
        messages.success(request, "Your order has been canceled and items returned to stock.")
        return redirect("store:order-list")
        
    except Order.DoesNotExist:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': False, 'message': 'Order not found'}, status=404)
        messages.error(request, "Order not found.")
        return redirect("store:order-list")
        
    except Exception as e:
        logger.error(f"Error cancelling order {order_id}: {str(e)}", exc_info=True)
        
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({
                'success': False,
                'message': str(e)
            }, status=500)
        
        messages.error(request, f"Error cancelling order: {str(e)}")
        return redirect("store:order-list")

@login_required
def order_confirmation(request, order_id):
    """Order confirmation page after successful order"""
    order = get_object_or_404(Order, id=order_id, user=request.user)
    
    context = {
        'order': order,
    }
    
    return render(request, 'store/order_confirmation.html', context)

# ==================== ORDER DETAILS JSON API ====================

@login_required
def order_details_json(request, order_id):
    """
    AJAX endpoint to get order details in JSON format
    """
    try:
        order = get_object_or_404(Order, id=order_id, user=request.user)
        transaction = MomoTransaction.objects.filter(order=order).first()
        
        items = []
        for item in order.orderitem_set.all():
            # Get all product images
            images = []
            for product_image in item.product.images.all()[:3]:
                if product_image.image:
                    images.append(product_image.image.url)
            
            # Get first image as main image
            first_image = item.product.images.first()
            image_url = first_image.image.url if first_image and first_image.image else None
            
            item_data = {
                'id': item.id,
                'title': item.product.title,
                'description': item.product.description or '',
                'price': float(item.price),
                'quantity': item.quantity,
                'total': float(item.price * item.quantity),
                'image': image_url,
                'images': images,
                'sku': item.product.sku,
                'in_stock': item.product.in_stock,
            }
            items.append(item_data)
        
        # Calculate subtotal from items
        subtotal = sum(float(item.price * item.quantity) for item in order.orderitem_set.all())
        
        # Get tracking history if available
        tracking_history = []
        if hasattr(order, 'tracking_history'):
            for track in order.tracking_history.all():
                tracking_history.append({
                    'status': track.status,
                    'location': track.location,
                    'description': track.description,
                    'created_at': track.created_at.strftime('%Y-%m-%d %H:%M:%S'),
                })
        
        order_data = {
            'id': order.id,
            'order_id': order.order_id,
            'status': order.status,
            'status_display': order.get_status_display(),
            'date': order.created_at.strftime('%B %d, %Y at %I:%M %p'),
            'payment_method': order.get_payment_method_display() if order.payment_method else 'Mobile Money',
            'payment_status': order.get_payment_status_display() if order.payment_status else 'Paid',
            'items': items,
            'subtotal': float(order.subtotal) if order.subtotal else float(subtotal),
            'discount': float(order.discount_amount) if order.discount_amount else 0,
            'shipping': float(order.shipping_cost) if order.shipping_cost else 0,
            'tax': float(order.tax_amount) if order.tax_amount else 0,
            'total': float(order.total_amount) if order.total_amount else float(order.subtotal or subtotal),
            'customer': {
                'name': order.user.get_full_name() or order.user.username,
                'email': order.user.email,
                'phone': getattr(order.user, 'userprofile', {}).get('phone', '') if hasattr(order.user, 'userprofile') else ''
            },
            'shipping_address': order.shipping_address or '',
            'billing_address': getattr(order, 'billing_address', ''),
            'notes': order.notes or '',
            'tracking_number': order.tracking_number or '',
            'transaction_id': order.transaction_id or (transaction.external_id if transaction else ''),
            'tracking_history': tracking_history,
            'created_at': order.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'updated_at': order.updated_at.strftime('%Y-%m-%d %H:%M:%S'),
        }
        
        return JsonResponse(order_data)
        
    except Order.DoesNotExist:
        return JsonResponse({'error': 'Order not found'}, status=404)
    except Exception as e:
        import traceback
        print(f"Error in order_details_json: {traceback.format_exc()}")
        return JsonResponse({'error': str(e)}, status=500)

# ==================== CHECKOUT VIEWS ====================

# @login_required
# def checkout(request):
#     """Enhanced checkout with address selection and order summary"""
#     cart_items = Cart.objects.filter(user=request.user).select_related(
#         'product', 'variant'
#     )
    
#     if not cart_items.exists():
#         messages.error(request, "Your cart is empty.")
#         return redirect('store:cart')
    
#     # Calculate totals
#     cart_data = calculate_cart_totals(cart_items, request)
    
#     # Get user addresses
#     addresses = Address.objects.filter(user=request.user)
    
#     # Get default addresses
#     default_shipping = addresses.filter(is_default=True, address_type__in=['shipping', 'both']).first()
#     default_billing = addresses.filter(is_default=True, address_type__in=['billing', 'both']).first()
    
#     # Get user's phone
#     profile, created = UserProfile.objects.get_or_create(user=request.user)
#     phone = profile.phone or ''
    
#     if request.method == "POST":
#         form = PaymentForm(request.POST)
#         address_form = AddressForm(request.POST)
        
#         if form.is_valid():
#             with transaction.atomic():
#                 # Create or get shipping address
#                 shipping_address = None
#                 address_id = request.POST.get('shipping_address')
                
#                 if address_id and address_id != 'new':
#                     shipping_address = Address.objects.get(id=address_id, user=request.user)
#                 elif request.POST.get('save_address') and address_form.is_valid():
#                     shipping_address = address_form.save(commit=False)
#                     shipping_address.user = request.user
#                     shipping_address.save()
                
#                 # Create order
#                 order = Order.objects.create(
#                     user=request.user,
#                     status='pending',
#                     payment_method=form.cleaned_data['payment_method'],
#                     subtotal=cart_data['subtotal'],
#                     shipping_cost=cart_data['shipping_cost'],
#                     tax_amount=cart_data['tax_amount'],
#                     discount_amount=cart_data['discount_amount'],
#                     total_amount=cart_data['grand_total'],
#                     shipping_address=str(shipping_address) if shipping_address else '',
#                     notes=form.cleaned_data.get('notes', '')
#                 )
                
#                 # Apply promo code if any
#                 if 'applied_promo' in request.session:
#                     promo_data = request.session['applied_promo']
#                     try:
#                         promo = PromoCode.objects.get(code=promo_data['code'])
#                         order.promo_code = promo
#                         order.save()
                        
#                         # Record usage
#                         PromoCodeUsage.objects.create(
#                             promo_code=promo,
#                             user=request.user,
#                             order=order,
#                             discount_amount=cart_data['promo_discount']
#                         )
#                     except PromoCode.DoesNotExist:
#                         pass
                
#                 # Create order items
#                 for item in cart_items:
#                     OrderItem.objects.create(
#                         order=order,
#                         product=item.product,
#                         variant=item.variant,
#                         quantity=item.quantity,
#                         price=item.unit_price,
#                         discount_applied=item.savings if hasattr(item, 'savings') else 0
#                     )
                
#                 # Clear cart
#                 cart_items.delete()
                
#                 # Clear promo from session
#                 if 'applied_promo' in request.session:
#                     del request.session['applied_promo']
                
#                 # Create notification
#                 Notification.objects.create(
#                     user=request.user,
#                     notification_type='order',
#                     title='Order Placed Successfully',
#                     message=f'Your order #{order.order_id} has been placed successfully.',
#                     link=reverse('store:order-detail', args=[order.id])
#                 )
                
#                 # Redirect to payment
#                 if order.payment_method == 'momo':
#                     return redirect('store:initiate-payment', order_id=order.id)
#                 elif order.payment_method == 'card':
#                     messages.info(request, "Card payment integration coming soon.")
#                     return redirect('store:order-confirmation', order_id=order.id)
#                 else:
#                     messages.success(request, f"Order #{order.order_id} placed successfully!")
#                     return redirect('store:order-confirmation', order_id=order.id)
                    
#         else:
#             for errors in form.errors.values():
#                 for error in errors:
#                     messages.error(request, error)
#     else:
#         form = PaymentForm(initial={
#             'phone_number': phone,
#             'amount': cart_data['grand_total'],
#         })
#         address_form = AddressForm()
    
#     context = {
#         'form': form,
#         'address_form': address_form,
#         'addresses': addresses,
#         'default_shipping': default_shipping,
#         'default_billing': default_billing,
#         'cart_items': cart_items,
#         'cart_data': cart_data,
#         'subtotal': cart_data['subtotal'],
#         'shipping_cost': cart_data['shipping_cost'],
#         'tax_amount': cart_data['tax_amount'],
#         'discount_amount': cart_data['discount_amount'],
#         'grand_total': cart_data['grand_total'],
#         'total_savings': cart_data['total_savings'],
#     }
    
#     return render(request, 'store/checkout.html', context)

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

            return redirect('store:initiate-payment', order_id=order.id)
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


@login_required
def initiate_payment(request, order_id=None):
    """
    Create a pending order and transaction when payment is initialized.
    Works for both GET and POST.
    """
    user = request.user

    # Get or create pending order
    order = None
    if order_id:
        order = get_object_or_404(Order, id=order_id, user=user)
        if order.status != 'pending':
            messages.error(request, "This order is no longer valid.")
            return redirect('store:order-list')
        if MomoTransaction.objects.filter(order=order, user=user).exists():
            messages.error(request, "Payment already initiated for this order.")
            return redirect('store:order-list')
    else:
        cart_items = Cart.objects.filter(user=user).select_related('product')
        if not cart_items.exists():
            messages.error(request, "Your cart is empty.")
            return redirect('store:cart')

        with transaction.atomic():
            total_amount = sum(
                (item.product.discounted_price or item.product.price) * item.quantity
                for item in cart_items
            )
            order = Order.objects.create(
                user=user,
                status='pending',
                subtotal=total_amount,
                total_amount=total_amount
            )
            for item in cart_items:
                OrderItem.objects.create(
                    order=order,
                    product=item.product,
                    quantity=item.quantity,
                    price=item.product.discounted_price or item.product.price
                )
            cart_items.delete()

    # Get phone number
    phone_number = ''
    if request.method == 'POST':
        phone_number = request.POST.get('phone_number', '').strip()
    if not phone_number:
        profile = UserProfile.objects.filter(user=user).first()
        phone_number = getattr(user, 'phone', '') or (profile.phone if profile else '')
    if not phone_number or not phone_number.isdigit():
        messages.warning(request, "Valid phone number will be required at payment.")
        phone_number = '0000000000'  # placeholder

    # Create transaction
    with transaction.atomic():
        transaction_obj = MomoTransaction.objects.create(
            user=user,
            order=order,
            phone_number=phone_number,
            amount=order.total_amount,
            external_id=uuid.uuid4().hex[:20].upper()
        )
        # Update order transaction_id
        order.transaction_id = transaction_obj.external_id
        order.save(update_fields=['transaction_id'])

    # Redirect to MoMo payment
    return redirect(
        reverse('momoapi:momo_payment') +
        f'?transaction_id={transaction_obj.id}&amount={order.total_amount}'
    )

# ==================== PAYMENT VIEWS ====================

@login_required
def payment_success(request):
    """Payment success callback"""
    order_id = request.GET.get('order_id')
    transaction_id = request.GET.get('transaction_id')
    
    try:
        order = Order.objects.get(id=order_id, user=request.user)
        order.status = 'processing'
        order.payment_status = 'completed'
        order.save()
        
        # Create notification
        Notification.objects.create(
            user=request.user,
            notification_type='order',
            title='Payment Successful',
            message=f'Your payment for order #{order.order_id} was successful!',
            link=reverse('store:order-detail', args=[order.id])
        )
        
        messages.success(request, 'Payment completed successfully!')
        return redirect('store:order-confirmation', order_id=order.id)
        
    except Order.DoesNotExist:
        messages.error(request, 'Order not found')
        return redirect('store:home')

@login_required
def payment_cancel(request):
    """Payment cancel callback"""
    order_id = request.GET.get('order_id')
    
    try:
        order = Order.objects.get(id=order_id, user=request.user)
        order.status = 'cancelled'
        order.payment_status = 'failed'
        order.save()
        
        messages.warning(request, 'Payment was cancelled. You can try again.')
        return redirect('store:checkout')
        
    except Order.DoesNotExist:
        return redirect('store:home')

@csrf_exempt
def payment_webhook(request):
    """Payment gateway webhook"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            
            # Verify webhook signature (implement based on your payment gateway)
            # if not verify_signature(request):
            #     return JsonResponse({'error': 'Invalid signature'}, status=400)
            
            transaction_id = data.get('transaction_id')
            status = data.get('status')
            
            transaction = MomoTransaction.objects.get(transaction_id=transaction_id)
            transaction.status = status
            transaction.provider_response = data
            transaction.save()
            
            if status == 'successful':
                order = transaction.order
                order.status = 'processing'
                order.payment_status = 'completed'
                order.save()
                
                # Send confirmation email
                send_order_confirmation_email(order)
            
            return JsonResponse({'success': True})
            
        except Exception as e:
            logger.error(f"Webhook error: {str(e)}")
            return JsonResponse({'error': str(e)}, status=400)
    
    return JsonResponse({'error': 'Method not allowed'}, status=405)

# ==================== PROFILE VIEWS ====================

@login_required
def user_profile(request):
    """Enhanced user profile with dashboard"""
    version = getattr(settings, 'PROJECT_VERSION', '1.0')
    profile, created = UserProfile.objects.get_or_create(user=request.user)
    categories = Category.objects.filter(is_active=True)
    # Get user statistics
    order_stats = Order.objects.filter(user=request.user).aggregate(
        total_orders=Count('id'),
        total_spent=Sum('total_amount'),
        pending_orders=Count('id', filter=Q(status='pending')),
        completed_orders=Count('id', filter=Q(status='delivered'))
    )
    
    # Get recent orders
    recent_orders = Order.objects.filter(
        user=request.user
    ).order_by('-created_at')[:5]
    
    # Get wishlist count
    wishlist_count = Wishlist.objects.filter(user=request.user).count()
    
    # Get notifications
    notifications = Notification.objects.filter(
        user=request.user,
        is_read=False
    )[:5]

    # Mask phone number
    masked_phone = None
    if profile.phone:
        phone_len = len(profile.phone)
        if phone_len > 2:
            masked_phone = "*" * (phone_len - 2) + profile.phone[-2:]
        else:
            masked_phone = profile.phone

    context = {
        'user': request.user,
        'profile': profile,
        'categories':categories,
        'masked_phone': masked_phone,
        'order_stats': order_stats,
        'recent_orders': recent_orders,
        'wishlist_count': wishlist_count,
        'notifications': notifications,
        'version': version,
    }
    return render(request, 'store/profile.html', context)

# @login_required
# def edit_profile(request):
#     """Edit user profile"""
#     categories = Category.objects.filter(is_active=True)
#     profile, created = UserProfile.objects.get_or_create(user=request.user)
    
#     if request.method == 'POST':
#         form = UserProfileForm(request.POST, request.FILES, instance=profile, user=request.user)
#         if form.is_valid():
#             form.save()
#             messages.success(request, 'Profile updated successfully!')
#             return redirect('store:profile')
#     else:
#         form = UserProfileForm(instance=profile, user=request.user)
    
#     return render(request, 'store/edit_profile.html', {'form': form, 'categories':categories})
import logging
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.contrib import messages
from .models import UserProfile

logger = logging.getLogger(__name__)

@login_required
def edit_profile(request):
    """Handle profile editing (main form submission) with robust file handling."""
    try:
        user = request.user
        profile, created = UserProfile.objects.get_or_create(user=user)

        # ========== DEBUG: Log incoming data ==========
        logger.debug("=== edit_profile called ===")
        logger.debug("POST keys: %s", request.POST.keys())
        logger.debug("FILES keys: %s", request.FILES.keys())

        # Update user fields
        user.first_name = request.POST.get('first_name', user.first_name)
        user.last_name = request.POST.get('last_name', user.last_name)
        user.email = request.POST.get('email', user.email)
        user.save()
        logger.debug("User fields updated")

        # Update profile fields
        profile.phone = request.POST.get('phone', profile.phone)
        logger.debug("Profile phone set to: %s", profile.phone)

        # ========== Handle profile picture ==========
        uploaded_file = request.FILES.get('profile_picture')
        if uploaded_file:
            logger.info("File received: %s, size: %d, type: %s",
                        uploaded_file.name, uploaded_file.size, uploaded_file.content_type)

            # Validate file size (max 5 MB)
            if uploaded_file.size > 5 * 1024 * 1024:
                error_msg = "File size exceeds 5 MB. Please choose a smaller image."
                logger.warning("File too large: %s", uploaded_file.size)
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse({'success': False, 'error': error_msg}, status=400)
                messages.error(request, error_msg)
                return redirect('store:profile')

            # Validate file type
            if not uploaded_file.content_type.startswith('image/'):
                error_msg = "Only image files are allowed (JPEG, PNG, GIF, etc.)."
                logger.warning("Invalid file type: %s", uploaded_file.content_type)
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse({'success': False, 'error': error_msg}, status=400)
                messages.error(request, error_msg)
                return redirect('store:profile')

            # Delete old picture if exists
            if profile.profile_picture:
                try:
                    profile.profile_picture.delete(save=False)
                    logger.debug("Deleted old profile picture")
                except Exception as e:
                    logger.warning("Could not delete old picture: %s", e)

            # Assign new picture
            profile.profile_picture = uploaded_file
            logger.info("New profile picture assigned: %s", uploaded_file.name)

        # ========== Handle picture removal ==========
        if request.POST.get('remove_picture') == 'true':
            if profile.profile_picture:
                try:
                    profile.profile_picture.delete(save=False)
                    profile.profile_picture = None
                    logger.info("Profile picture removed by user")
                except Exception as e:
                    logger.warning("Error removing picture: %s", e)

        # ========== Save profile ==========
        try:
            profile.save()
            logger.debug("Profile saved successfully")
        except Exception as e:
            logger.error("Error saving profile: %s", e, exc_info=True)
            raise  # Re-raise to be caught by outer except

        # ========== AJAX response ==========
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            response_data = {
                'success': True,
                'message': 'Profile updated successfully',
                'profile_picture_url': profile.profile_picture.url if profile.profile_picture else None
            }
            return JsonResponse(response_data)

        messages.success(request, 'Profile updated successfully!')
        return redirect('store:address-list')

    except Exception as e:
        logger.error("Unexpected error in edit_profile: %s", e, exc_info=True)
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': False, 'error': 'An unexpected error occurred. Please try again.'}, status=500)
        messages.error(request, f'Error updating profile: {str(e)}')
        return redirect('store:profile')
# ==================== ADDRESS VIEWS ====================

# @login_required
# def address_list(request):
#     """List user's addresses"""
#     addresses = Address.objects.filter(user=request.user).order_by('-is_default')
#     return render(request, 'store/address_list.html', {'addresses': addresses})

# @login_required
# def add_address(request):
#     """Add a new address"""
#     if request.method == 'POST':
#         form = AddressForm(request.POST)
#         if form.is_valid():
#             address = form.save(commit=False)
#             address.user = request.user
#             address.save()
#             messages.success(request, 'Address added successfully!')
#             return redirect('store:address-list')
#     else:
#         form = AddressForm()
    
#     return render(request, 'store/address_form.html', {'form': form, 'title': 'Add Address'})

# @login_required
# def edit_address(request, address_id):
#     """Edit an existing address"""
#     address = get_object_or_404(Address, id=address_id, user=request.user)
    
#     if request.method == 'POST':
#         form = AddressForm(request.POST, instance=address)
#         if form.is_valid():
#             form.save()
#             messages.success(request, 'Address updated successfully!')
#             return redirect('store:address-list')
#     else:
#         form = AddressForm(instance=address)
    
#     return render(request, 'store/address_form.html', {'form': form, 'title': 'Edit Address'})

# @login_required
# def delete_address(request, address_id):
#     """Delete an address"""
#     address = get_object_or_404(Address, id=address_id, user=request.user)
    
#     if request.method == 'POST':
#         address.delete()
#         messages.success(request, 'Address deleted successfully!')
#         return JsonResponse({'success': True})
    
#     return render(request, 'store/address_confirm_delete.html', {'address': address})

# @login_required
# def set_default_address(request, address_id):
#     """Set an address as default"""
#     address = get_object_or_404(Address, id=address_id, user=request.user)
    
#     address.is_default = True
#     address.save()
    
#     messages.success(request, 'Default address updated!')
#     return redirect('store:address-list')


# @login_required
# def address_list(request):
#     """List user's addresses with enhanced features"""
#     categories = Category.objects.filter(is_active=True)
#     addresses = Address.objects.filter(user=request.user).order_by('-is_default', '-created_at')
#     print(f'addresses is{addresses}')
#     # Get or create profile
#     profile, created = UserProfile.objects.get_or_create(user=request.user)
    
#     # Calculate order statistics for the sidebar
#     orders = Order.objects.filter(user=request.user, status='delivered')  # Only completed orders
#     order_count = orders.count()
#     total_spent = orders.aggregate(total=models.Sum('total_amount'))['total'] or 0
    
#     # Get default address for quick reference
#     default_address = addresses.filter(is_default=True).first()
    
#     # Prepare context with all required fields for the template
#     context = {
#         'addresses': addresses,
#         'categories': categories,
#         'default_address': default_address,
#         'address_count': addresses.count(),
#         'profile': profile,
#         'user': request.user,
#         'order_count': order_count,
#         'total_spent': total_spent,
#         'profile_picture': profile.profile_picture if profile.profile_picture else None,
#     }
#     return render(request, 'store/edit_profile.html', context)
#

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.db.models import Sum, Count
import logging

logger = logging.getLogger(__name__)


@login_required
def address_list(request):
    """
    Display the user's address list along with profile and order statistics.
    Optimized for performance and readability.
    """

    user = request.user

    # --- Categories (for navigation/sidebar) ---
    categories = Category.objects.filter(is_active=True)

    # --- Addresses ---
    address_qs = Address.objects.filter(user=user).order_by('-is_default', '-created_at')
    addresses = list(address_qs)  # Evaluate once to avoid multiple DB hits

    address_count = len(addresses)
    default_address = next((addr for addr in addresses if addr.is_default), None)

    # --- User Profile ---
    profile, _ = UserProfile.objects.get_or_create(user=user)

    # --- Orders Statistics (only delivered orders) ---
    order_stats = (
        Order.objects
        .filter(user=user, status='delivered')
        .aggregate(
            total_spent=Sum('total_amount'),
            order_count=Count('id')
        )
    )

    total_spent = order_stats.get('total_spent') or 0
    order_count = order_stats.get('order_count') or 0

    # --- Logging (safe for production) ---
    logger.debug(
        "User %s | Addresses: %s | Orders: %s | Total Spent: %s",
        user.id,
        address_count,
        order_count,
        total_spent
    )

    # --- Context ---
    context = {
        'addresses': addresses,
        'categories': categories,
        'default_address': default_address,
        'address_count': address_count,
        'profile': profile,
        'order_count': order_count,
        'total_spent': total_spent,
        'profile_picture': profile.profile_picture or None,
    }

    return render(request, 'store/edit_profile.html', context)
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.contrib.auth.decorators import login_required
from .models import Address

@login_required
@require_http_methods(["GET"])
def get_address(request, address_id):
    """Get address data for editing"""
    try:
        address = Address.objects.get(id=address_id, user=request.user)
        data = {
            'id': address.id,
            'full_name': address.full_name,
            'phone_number': address.phone_number,
            'address_line1': address.address_line1,
            'address_line2': address.address_line2 or '',
            'city': address.city,
            'state': address.state or '',
            'postal_code': address.postal_code or '',
            'country': address.country,
            'address_type': address.address_type,
            'delivery_instructions': address.delivery_instructions or '',
            'is_default': address.is_default,
        }
        return JsonResponse(data)
    except Address.DoesNotExist:
        return JsonResponse({'error': 'Address not found'}, status=404)

# @login_required
# def add_address(request):
#     """Add a new address with enhanced UX"""
#     if request.method == 'POST':
#         form = AddressForm(request.POST)
#         if form.is_valid():
#             address = form.save(commit=False)
#             address.user = request.user
            
#             # If this is the first address, make it default
#             if not Address.objects.filter(user=request.user).exists():
#                 address.is_default = True
            
#             address.save()
            
#             messages.success(request, 'Address added successfully!')
#             return redirect('store:address-list')
#         else:
#             for field, errors in form.errors.items():
#                 for error in errors:
#                     messages.error(request, f"{field}: {error}")
#     else:
#         # Pre-fill with user's profile data if available
#         initial_data = {}
#         if hasattr(request.user, 'profile'):
#             profile = request.user.profile
#             if profile.phone:
#                 initial_data['phone_number'] = profile.phone
#             if profile.full_name:
#                 initial_data['full_name'] = profile.full_name
        
#         form = AddressForm(initial=initial_data)
    
#     return render(request, 'store/edit_profile.html', {
#         'form': form, 
#         'title': 'Add New Address',
#         'is_edit': False
#     })

# @login_required
# def edit_address(request, address_id):
#     """Edit an existing address"""
#     address = get_object_or_404(Address, id=address_id, user=request.user)
    
#     if request.method == 'POST':
#         form = AddressForm(request.POST, instance=address)
#         if form.is_valid():
#             form.save()
#             messages.success(request, 'Address updated successfully!')
#             return redirect('store:address-list')
#         else:
#             for field, errors in form.errors.items():
#                 for error in errors:
#                     messages.error(request, f"{field}: {error}")
#     else:
#         form = AddressForm(instance=address)
    
#     return render(request, 'store/edit_profile.html', {
#         'form': form, 
#         'title': 'Edit Address',
#         'address': address,
#         'is_edit': True
#     })

# @login_required
# def delete_address(request, address_id):
#     """Delete an address with AJAX support"""
#     address = get_object_or_404(Address, id=address_id, user=request.user)
    
#     # Prevent deletion of the last address
#     if Address.objects.filter(user=request.user).count() <= 1:
#         if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
#             return JsonResponse({
#                 'success': False, 
#                 'error': 'You must have at least one address'
#             }, status=400)
#         messages.error(request, 'You must have at least one address')
#         return redirect('store:address-list')
    
#     # Store address info for message
#     address_info = f"{address.full_name}, {address.address_line1}"
    
#     if request.method == 'POST':
#         was_default = address.is_default
#         address.delete()
        
#         # If deleted address was default, set another as default
#         if was_default:
#             new_default = Address.objects.filter(user=request.user).first()
#             if new_default:
#                 new_default.is_default = True
#                 new_default.save()
        
#         if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
#             return JsonResponse({'success': True, 'message': 'Address deleted successfully'})
        
#         messages.success(request, f'Address "{address_info}" deleted successfully!')
#         return redirect('store:address-list')
    
#     return render(request, 'store/edit_profile.html', {'address': address})

@login_required
# def add_address(request):
#     """Add a new address"""
#     if request.method == 'POST':
#         form = AddressForm(request.POST)
#         if form.is_valid():
#             address = form.save(commit=False)
#             address.user = request.user
            
#             # If this is the first address, make it default
#             if not Address.objects.filter(user=request.user).exists():
#                 address.is_default = True
            
#             address.save()
            
#             # For AJAX requests
#             if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
#                 return JsonResponse({
#                     'success': True, 
#                     'message': 'Address added successfully!',
#                     'address': {
#                         'id': address.id,
#                         'full_name': address.full_name,
#                         'address_line1': address.address_line1,
#                         'city': address.city,
#                         'is_default': address.is_default
#                     }
#                 })
            
#             messages.success(request, 'Address added successfully!')
#             return redirect('store:profile')
#         else:
#             # Return form errors for AJAX requests
#             if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
#                 errors = {}
#                 for field, error_list in form.errors.items():
#                     # Map form field names to HTML field IDs
#                     field_map = {
#                         'full_name': 'full_name',
#                         'phone_number': 'phone',
#                         'address_line1': 'line1',
#                         'address_line2': 'line2',
#                         'city': 'city',
#                         'state': 'state',
#                         'postal_code': 'postal_code',
#                         'country': 'country',
#                         'address_type': 'type',
#                         'is_default': 'is_default',
#                         'delivery_instructions': 'instructions'
#                     }
#                     html_field = field_map.get(field, field)
#                     errors[html_field] = error_list[0]
#                 return JsonResponse({'success': False, 'errors': errors}, status=400)
    
#     return JsonResponse({'success': False, 'error': 'Invalid request'}, status=400)

@login_required
def add_address(request):
    """Add a new address"""
    if request.method == 'POST':
        print("=" * 50)
        print("ADDRESS FORM SUBMISSION")
        print("=" * 50)
        print("POST data:", dict(request.POST))
        
        # Check if it's a form submission or JSON
        if request.content_type == 'application/json':
            import json
            data = json.loads(request.body)
            print("JSON data:", data)
            form = AddressForm(data)
        else:
            form = AddressForm(request.POST)
        
        print("Form is valid:", form.is_valid())
        if not form.is_valid():
            print("Form errors:", form.errors)
            for field, errors in form.errors.items():
                print(f"  - {field}: {errors}")
            
            # Return form errors for AJAX requests
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                errors = {}
                for field, error_list in form.errors.items():
                    # Map form field names to HTML field IDs
                    field_map = {
                        'full_name': 'full_name',
                        'phone_number': 'phone',
                        'address_line1': 'line1',
                        'address_line2': 'line2',
                        'city': 'city',
                        'state': 'state',
                        'postal_code': 'postal_code',
                        'country': 'country',
                        'address_type': 'type',
                        'is_default': 'is_default',
                        'delivery_instructions': 'instructions'
                    }
                    html_field = field_map.get(field, field)
                    errors[html_field] = error_list[0]
                
                return JsonResponse({'success': False, 'errors': errors}, status=400)
        
        if form.is_valid():
            address = form.save(commit=False)
            address.user = request.user
            
            # If this is the first address, make it default
            if not Address.objects.filter(user=request.user).exists():
                address.is_default = True
            
            address.save()
            
            # For AJAX requests
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': True, 
                    'message': 'Address added successfully!',
                    'address': {
                        'id': address.id,
                        'full_name': address.full_name,
                        'address_line1': address.address_line1,
                        'city': address.city,
                        'is_default': address.is_default
                    }
                })
            
            messages.success(request, 'Address added successfully!')
            return redirect('store:profile')
    
    return JsonResponse({'success': False, 'error': 'Invalid request method'}, status=405)

@login_required
def edit_address(request, address_id):
    """Edit an existing address"""
    address = get_object_or_404(Address, id=address_id, user=request.user)
    
    if request.method == 'POST':
        form = AddressForm(request.POST, instance=address)
        if form.is_valid():
            form.save()
            
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': True, 
                    'message': 'Address updated successfully!'
                })
            
            messages.success(request, 'Address updated successfully!')
            return redirect('store:profile')
        else:
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                errors = {}
                for field, error_list in form.errors.items():
                    field_map = {
                        'full_name': 'full_name',
                        'phone_number': 'phone',
                        'address_line1': 'line1',
                        'address_line2': 'line2',
                        'city': 'city',
                        'state': 'state',
                        'postal_code': 'postal_code',
                        'country': 'country',
                        'address_type': 'type',
                        'is_default': 'is_default',
                        'delivery_instructions': 'instructions'
                    }
                    html_field = field_map.get(field, field)
                    errors[html_field] = error_list[0]
                return JsonResponse({'success': False, 'errors': errors}, status=400)
    
    return JsonResponse({'success': False, 'error': 'Invalid request'}, status=400)


@login_required
def get_address(request, address_id):
    """Get address details for editing"""
    address = get_object_or_404(Address, id=address_id, user=request.user)
    
    return JsonResponse({
        'id': address.id,
        'full_name': address.full_name,
        'phone_number': address.phone_number,
        'address_line1': address.address_line1,
        'address_line2': address.address_line2 or '',
        'city': address.city,
        'state': address.state,
        'postal_code': address.postal_code,
        'country': address.country,
        'address_type': address.address_type,
        'is_default': address.is_default,
        'delivery_instructions': address.delivery_instructions or ''
    })


@login_required
def delete_address(request, address_id):
    """Delete an address"""
    address = get_object_or_404(Address, id=address_id, user=request.user)
    
    # Prevent deletion of the last address
    if Address.objects.filter(user=request.user).count() <= 1:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({
                'success': False, 
                'error': 'You must have at least one address'
            }, status=400)
        messages.error(request, 'You must have at least one address')
        return redirect('store:profile')
    
    if request.method == 'POST':
        was_default = address.is_default
        address.delete()
        
        # If deleted address was default, set another as default
        if was_default:
            new_default = Address.objects.filter(user=request.user).first()
            if new_default:
                new_default.is_default = True
                new_default.save()
        
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': True, 'message': 'Address deleted successfully'})
        
        messages.success(request, 'Address deleted successfully!')
        return redirect('store:profile')
    
    return redirect('store:profile')


@login_required
def set_default_address(request, address_id):
    """Set an address as default"""
    address = get_object_or_404(Address, id=address_id, user=request.user)
    
    # Remove default from all other addresses
    Address.objects.filter(user=request.user, is_default=True).update(is_default=False)
    
    # Set this address as default
    address.is_default = True
    address.save()
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({
            'success': True, 
            'message': 'Default address updated successfully',
            'address_id': address.id
        })
    
    messages.success(request, 'Default address updated successfully!')
    return redirect('store:profile')

# ==================== WISHLIST VIEWS ====================

@login_required
def wishlist(request):
    """Display user's wishlist"""
    wishlist_items = Wishlist.objects.filter(
        user=request.user
    ).select_related(
        'product', 'variant'
    ).prefetch_related(
        'product__images'
    ).order_by('-added_at')
    
    context = {
        'wishlist_items': wishlist_items,
    }
    return render(request, 'store/wishlist.html', context)

@login_required
@require_POST
def add_to_wishlist(request, product_id):
    """Add product to wishlist"""
    try:
        data = json.loads(request.body) if request.content_type == 'application/json' else {}
        variant_id = data.get('variant_id')
        
        product = get_object_or_404(Product, id=product_id, is_active=True)
        
        variant = None
        if variant_id:
            variant = get_object_or_404(ProductVariant, id=variant_id, product=product)
        
        wishlist_item, created = Wishlist.objects.get_or_create(
            user=request.user,
            product=product,
            variant=variant
        )
        
        # Get updated wishlist count
        wishlist_count = Wishlist.objects.filter(user=request.user).count()
        
        if created:
            message = f"{product.title} added to wishlist"
        else:
            message = f"{product.title} is already in your wishlist"
        
        return JsonResponse({
            'success': True,
            'message': message,
            'in_wishlist': True,
            'wishlist_count': wishlist_count
        })
        
    except Product.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Product not found'}, status=404)
    except Exception as e:
        logger.error(f"Error adding to wishlist: {str(e)}")
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
@require_POST
def remove_from_wishlist(request, product_id):
    """Remove product from wishlist"""
    try:
        data = json.loads(request.body) if request.content_type == 'application/json' else {}
        variant_id = data.get('variant_id')
        
        # Try to get the wishlist item
        wishlist_query = Wishlist.objects.filter(
            user=request.user,
            product_id=product_id
        )
        
        if variant_id:
            wishlist_query = wishlist_query.filter(variant_id=variant_id)
        
        wishlist_item = wishlist_query.first()
        
        if not wishlist_item:
            return JsonResponse({
                'success': False,
                'error': 'Item not in wishlist'
            }, status=404)
        
        wishlist_item.delete()
        
        # Get updated wishlist count
        wishlist_count = Wishlist.objects.filter(user=request.user).count()
        
        return JsonResponse({
            'success': True,
            'message': 'Removed from wishlist',
            'wishlist_count': wishlist_count
        })
        
    except Exception as e:
        logger.error(f"Error removing from wishlist: {str(e)}")
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
def get_wishlist_count(request):
    """Get wishlist count for current user"""
    count = Wishlist.objects.filter(user=request.user).count()
    return JsonResponse({'count': count})

@login_required
@require_POST
def remove_from_wishlist_api(request, product_id):
    """Remove product from wishlist via API"""
    try:
        # Try to get the wishlist item
        wishlist_item = Wishlist.objects.get(
            user=request.user,
            product_id=product_id
        )
        
        # Get variant if specified
        variant_id = None
        if request.content_type == 'application/json':
            try:
                data = json.loads(request.body)
                variant_id = data.get('variant_id')
            except:
                pass
        
        if variant_id:
            wishlist_item = Wishlist.objects.get(
                user=request.user,
                product_id=product_id,
                variant_id=variant_id
            )
        
        wishlist_item.delete()
        
        # Get updated wishlist count
        wishlist_count = Wishlist.objects.filter(user=request.user).count()
        
        return JsonResponse({
            'success': True,
            'message': 'Removed from wishlist',
            'wishlist_count': wishlist_count
        })
        
    except Wishlist.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Item not in wishlist'
        }, status=404)
    except Exception as e:
        logger.error(f"Error removing from wishlist: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)

@login_required
@require_POST
def move_to_cart(request, item_id):
    """Move wishlist item to cart"""
    try:
        wishlist_item = Wishlist.objects.select_related(
            'product', 'variant'
        ).get(id=item_id, user=request.user)
        
        with transaction.atomic():
            # Check stock
            if wishlist_item.variant:
                available_qty = wishlist_item.variant.quantity
            else:
                available_qty = wishlist_item.product.available_quantity
            
            if available_qty < 1:
                return JsonResponse({
                    'success': False,
                    'error': 'Item is out of stock'
                })
            
            # Calculate price
            if wishlist_item.variant:
                unit_price = wishlist_item.product.price + wishlist_item.variant.price_adjustment
                if wishlist_item.product.is_discount_active():
                    unit_price = unit_price * (1 - (wishlist_item.product.discount / 100))
            else:
                unit_price = wishlist_item.product.discounted_price
            
            # Add to cart
            cart_item, created = Cart.objects.get_or_create(
                user=request.user,
                product=wishlist_item.product,
                variant=wishlist_item.variant,
                defaults={
                    'quantity': 0,
                    'unit_price': unit_price,
                    'reserved_until': timezone.now() + timedelta(minutes=30)
                }
            )
            
            cart_item.quantity += 1
            cart_item.save()
            
            # Reserve stock
            if wishlist_item.variant:
                wishlist_item.variant.quantity -= 1
                wishlist_item.variant.save()
            else:
                wishlist_item.product.reserve_stock(1)
            
            # Remove from wishlist
            wishlist_item.delete()
        
        return JsonResponse({
            'success': True,
            'message': 'Item moved to cart'
        })
        
    except Wishlist.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Item not found'})

# ==================== REVIEW VIEWS ====================

@login_required
def add_review(request, product_id):
    """Add a product review"""
    product = get_object_or_404(Product, id=product_id)
    
    # Check if user has purchased this product
    has_purchased = Order.objects.filter(
        user=request.user,
        status='delivered',
        orderitem__product=product
    ).exists()
    
    if not has_purchased:
        messages.error(request, "You can only review products you have purchased.")
        return redirect('store:product_detail', slug=product.slug)
    
    # Check if already reviewed
    existing_review = ProductReview.objects.filter(
        user=request.user,
        product=product
    ).first()
    
    if existing_review:
        messages.info(request, "You have already reviewed this product.")
        return redirect('store:product_detail', slug=product.slug)
    
    if request.method == "POST":
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.user = request.user
            review.product = product
            review.save()
            
            messages.success(request, "Your review has been submitted and is pending approval.")
            return redirect('store:product_detail', slug=product.slug)
    else:
        form = ReviewForm()
    
    context = {
        'form': form,
        'product': product,
    }
    
    return render(request, 'store/add_review.html', context)

@login_required
def mark_review_helpful(request, review_id):
    """Mark a review as helpful"""
    try:
        data = json.loads(request.body) if request.content_type == 'application/json' else {}
        is_helpful = data.get('is_helpful', True)
        
        review = get_object_or_404(ProductReview, id=review_id)
        
        # Check if user already voted
        vote, created = ReviewHelpful.objects.get_or_create(
            review=review,
            user=request.user,
            defaults={'is_helpful': is_helpful}
        )
        
        if not created:
            # Update existing vote
            if vote.is_helpful != is_helpful:
                vote.is_helpful = is_helpful
                vote.save()
                
                # Update counts
                if is_helpful:
                    review.helpful_count += 1
                    review.not_helpful_count -= 1
                else:
                    review.helpful_count -= 1
                    review.not_helpful_count += 1
        else:
            # New vote
            if is_helpful:
                review.helpful_count += 1
            else:
                review.not_helpful_count += 1
        
        review.save()
        
        return JsonResponse({
            'success': True,
            'helpful_count': review.helpful_count,
            'not_helpful_count': review.not_helpful_count
        })
        
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})

# ==================== PROMO CODE VIEWS ====================

@login_required
@require_POST
def apply_promo(request):
    """Apply promo code to cart"""
    try:
        data = json.loads(request.body)
        code = data.get('promo_code', '').strip().upper()
        
        # Validate promo code
        try:
            promo = PromoCode.objects.get(
                code=code,
                is_active=True,
                valid_from__lte=timezone.now(),
                valid_to__gte=timezone.now()
            )
        except PromoCode.DoesNotExist:
            return JsonResponse({
                'success': False,
                'error': 'Invalid or expired promo code'
            })
        
        # Get cart total
        cart_items = Cart.objects.filter(user=request.user)
        if not cart_items.exists():
            return JsonResponse({
                'success': False,
                'error': 'Your cart is empty'
            })
        
        subtotal = sum(item.unit_price * item.quantity for item in cart_items)
        
        # Validate minimum order
        if promo.minimum_order and subtotal < promo.minimum_order:
            return JsonResponse({
                'success': False,
                'error': f'Minimum order of {promo.minimum_order} RWF required'
            })
        
        # Check per-user usage
        if promo.max_uses_per_user:
            user_usage = PromoCodeUsage.objects.filter(
                promo_code=promo,
                user=request.user
            ).count()
            
            if user_usage >= promo.max_uses_per_user:
                return JsonResponse({
                    'success': False,
                    'error': 'You have already used this promo code'
                })
        
        # Store in session
        request.session['applied_promo'] = {
            'code': promo.code,
            'discount_type': promo.discount_type,
            'discount_value': str(promo.discount_value),
            'minimum_order': str(promo.minimum_order) if promo.minimum_order else None
        }
        
        # Calculate new totals
        cart_data = calculate_cart_totals(cart_items, request)
        
        return JsonResponse({
            'success': True,
            'message': f'Promo code {code} applied successfully!',
            'discount': str(cart_data['promo_discount']),
            'new_total': str(cart_data['grand_total'])
        })
        
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid data'})
    except Exception as e:
        logger.error(f"Error applying promo: {str(e)}")
        return JsonResponse({'success': False, 'error': str(e)})

@login_required
def remove_promo(request):
    """Remove applied promo code"""
    if 'applied_promo' in request.session:
        del request.session['applied_promo']
        
        # Recalculate totals
        cart_items = Cart.objects.filter(user=request.user)
        cart_data = calculate_cart_totals(cart_items, request)
        
        return JsonResponse({
            'success': True,
            'message': 'Promo code removed',
            'new_total': str(cart_data['grand_total'])
        })
    
    return JsonResponse({'success': False, 'error': 'No promo code applied'})

# ==================== NOTIFICATION VIEWS ====================

@login_required
def notifications(request):
    """View user notifications"""
    notifications_list = Notification.objects.filter(
        user=request.user
    ).order_by('-created_at')
    
    # Pagination
    paginator = Paginator(notifications_list, 20)
    page = request.GET.get('page', 1)
    
    try:
        notifications = paginator.page(page)
    except PageNotAnInteger:
        notifications = paginator.page(1)
    except EmptyPage:
        notifications = paginator.page(paginator.num_pages)
    
    # Mark as read when viewed
    if request.GET.get('mark_read'):
        unread = notifications_list.filter(is_read=False)
        unread.update(is_read=True, read_at=timezone.now())
        return redirect('store:notifications')
    
    unread_count = notifications_list.filter(is_read=False).count()
    
    context = {
        'notifications': notifications,
        'unread_count': unread_count,
    }
    return render(request, 'store/notifications.html', context)

@login_required
def mark_notification_read(request, notification_id):
    """Mark a single notification as read"""
    notification = get_object_or_404(Notification, id=notification_id, user=request.user)
    notification.mark_as_read()
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'success': True})
    
    return redirect(notification.link or 'store:notifications')

@login_required
def mark_all_notifications_read(request):
    """Mark all notifications as read"""
    Notification.objects.filter(user=request.user, is_read=False).update(
        is_read=True,
        read_at=timezone.now()
    )
    
    messages.success(request, 'All notifications marked as read')
    return redirect('store:notifications')

# ==================== API COUNTS ====================

@login_required
def get_cart_count_api(request):
    """API endpoint to get cart count"""
    count = Cart.objects.filter(user=request.user).count()
    return JsonResponse({'count': count})

@login_required
def get_wishlist_count_api(request):
    """API endpoint to get wishlist count"""
    count = Wishlist.objects.filter(user=request.user).count()
    return JsonResponse({'count': count})

@login_required
def get_notification_count_api(request):
    """API endpoint to get unread notification count"""
    count = Notification.objects.filter(user=request.user, is_read=False).count()
    return JsonResponse({'count': count})

# ==================== QUICK ACTIONS ====================


@login_required
def quick_add_to_cart(request, product_id):
    """Quick add to cart with default quantity"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Method not allowed'}, status=405)
    
    try:
        # Get quantity from request
        if request.content_type == 'application/json':
            data = json.loads(request.body)
            quantity = int(data.get('quantity', 1))
        else:
            quantity = int(request.POST.get('quantity', 1))
        
        product = get_object_or_404(Product, id=product_id, is_active=True)
        
        # Check stock
        if not product.in_stock or product.quantity < quantity:
            return JsonResponse({
                'success': False, 
                'error': 'Out of stock or insufficient quantity'
            }, status=400)
        
        with transaction.atomic():
            # Calculate the correct unit price (discounted or original)
            if product.discount and product.discount > 0:
                # Check if discount is active based on dates
                now = timezone.now()
                discount_active = True
                
                if product.discount_start and product.discount_start > now:
                    discount_active = False
                if product.discount_end and product.discount_end < now:
                    discount_active = False
                
                if discount_active:
                    unit_price = product.price * (Decimal('1') - (Decimal(str(product.discount)) / Decimal('100')))
                else:
                    unit_price = product.price
            else:
                unit_price = product.price
            
            # Check if item already in cart
            cart_item, created = Cart.objects.get_or_create(
                user=request.user,
                product=product,
                defaults={
                    'quantity': quantity,
                    'unit_price': unit_price,
                    'reserved_until': timezone.now() + timedelta(minutes=30)
                }
            )
            
            if not created:
                # Check if adding more would exceed stock
                if product.quantity < (cart_item.quantity + quantity):
                    return JsonResponse({
                        'success': False,
                        'error': f'Not enough stock. Only {product.quantity} available'
                    }, status=400)
                
                cart_item.quantity += quantity
                cart_item.unit_price = unit_price  # Update price in case it changed
                cart_item.reserved_until = timezone.now() + timedelta(minutes=30)
                cart_item.save()
            
            # Reserve stock
            product.quantity -= quantity
            product.reserved_quantity = F('reserved_quantity') + quantity
            product.save()
        
        # Get updated cart count
        cart_count = Cart.objects.filter(user=request.user).count()
        
        return JsonResponse({
            'success': True,
            'message': f'{product.title} added to cart!',
            'cart_count': cart_count,
            'item_quantity': cart_item.quantity if 'cart_item' in locals() else quantity
        })
        
    except Product.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Product not found'}, status=404)
    except ValueError as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)
    except Exception as e:
        logger.error(f"Error in quick_add_to_cart: {str(e)}", exc_info=True)
        return JsonResponse({'success': False, 'error': 'An error occurred'}, status=500)
# ==================== SAVE FOR LATER ====================

@login_required
def save_for_later(request):
    """Save cart items for later"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    
    try:
        data = json.loads(request.body)
        item_ids = data.get('items', [])
        
        if not item_ids:
            return JsonResponse({'success': False, 'error': 'No items selected'})
        
        cart_items = Cart.objects.filter(id__in=item_ids, user=request.user)
        
        with transaction.atomic():
            for item in cart_items:
                # Create saved item
                saved, created = SavedForLater.objects.get_or_create(
                    user=request.user,
                    product=item.product,
                    variant=item.variant,
                    defaults={'quantity': item.quantity}
                )
                
                if not created:
                    saved.quantity += item.quantity
                    saved.save()
                
                # Release stock and remove from cart
                if item.variant:
                    item.variant.quantity += item.quantity
                    item.variant.save()
                else:
                    item.product.quantity += item.quantity
                    item.product.reserved_quantity -= item.quantity
                    item.product.save()
                
                item.delete()
        
        return JsonResponse({
            'success': True,
            'message': f'{len(cart_items)} item(s) saved for later'
        })
        
    except Exception as e:
        logger.error(f"Error saving items for later: {str(e)}")
        return JsonResponse({'success': False, 'error': 'Failed to save items'})

# ==================== MOVE TO WISHLIST ====================

@login_required
def move_to_wishlist(request, item_id):
    """Move cart item to wishlist"""
    try:
        cart_item = Cart.objects.select_related('product', 'variant').get(
            id=item_id, 
            user=request.user
        )
        
        with transaction.atomic():
            # Add to wishlist
            wishlist_item, created = Wishlist.objects.get_or_create(
                user=request.user,
                product=cart_item.product,
                variant=cart_item.variant
            )
            
            # Release stock
            if cart_item.variant:
                cart_item.variant.quantity += cart_item.quantity
                cart_item.variant.save()
            else:
                cart_item.product.quantity += cart_item.quantity
                cart_item.product.reserved_quantity -= cart_item.quantity
                cart_item.product.save()
            
            cart_item.delete()
        
        return JsonResponse({
            'success': True,
            'message': 'Item moved to wishlist'
        })
        
    except Cart.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Cart item not found'})

# ==================== ABOUT US ====================

def about_us(request):
    """About us page"""
    version = getattr(settings, 'PROJECT_VERSION', '1.0')
    categories = Category.objects.filter(is_active=True)
    context = {
        'categories': categories,
        'version': version
    }
    return render(request, 'store/about-us-page.html', context)

# ==================== SYSTEM STATUS ====================

def system_status(request):
    """System health check endpoint"""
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
        storage_free = f"{free / (1024**3):.2f} GB"
    except:
        storage_ok = False
        storage_status = "Error"
        storage_free = "Unknown"

    # Check Cache
    try:
        cache.set('health_check', 'ok', 5)
        cache.get('health_check')
        cache_ok = True
        cache_status = "Online"
    except:
        cache_ok = False
        cache_status = "Offline"

    # Check Payment Gateway (simulated)
    payment_ok = True
    payment_status = "Connected"

    # Check API
    api_ok = True
    api_status = "Running"

    return JsonResponse({
        "status": "healthy" if all([db_ok, storage_ok, cache_ok, payment_ok, api_ok]) else "degraded",
        "timestamp": timezone.now().isoformat(),
        "services": {
            "database": {
                "status": db_status,
                "ok": db_ok
            },
            "storage": {
                "status": storage_status,
                "ok": storage_ok,
                "free": storage_free
            },
            "cache": {
                "status": cache_status,
                "ok": cache_ok
            },
            "payment": {
                "status": payment_status,
                "ok": payment_ok
            },
            "api": {
                "status": api_status,
                "ok": api_ok
            }
        }
    })

# ==================== API PRODUCT DETAIL ====================

# def api_product_detail(request, product_id):
#     """API endpoint for product details"""
#     try:
#         product = Product.objects.prefetch_related('images').get(id=product_id, is_active=True)
        
#         # Get product images
#         images = []
#         for img in product.images.all():
#             images.append({
#                 'image': img.image.url
#             })
        
#         # Calculate discount percentage if applicable
#         discount_percentage = 0
#         if product.discounted_price and product.discounted_price < product.price:
#             discount_percentage = round(((product.price - product.discounted_price) / product.price) * 100)
        
#         data = {
#             'id': product.id,
#             'title': product.title,
#             'description': product.description or 'No description available.',
#             'price': float(product.price),
#             'discounted_price': float(product.discounted_price) if product.discounted_price and product.discounted_price < product.price else None,
#             'quantity': product.quantity,
#             'available_quantity': product.available_quantity,
#             'sku': product.sku or f'SKU-{product.id}',
#             'category_name': product.category.name if product.category else 'Uncategorized',
#             'created_at': product.created.strftime('%Y-%m-%d') if hasattr(product, 'created') and product.created else None,
#             'images': images,
#             'discount_percentage': discount_percentage,
#             'in_stock': product.in_stock,
#             'rating': float(product.get_average_rating()),
#         }
#         return JsonResponse(data)
#     except Product.DoesNotExist:
#         return JsonResponse({'error': 'Product not found'}, status=404)
#     except Exception as e:
#         return JsonResponse({'error': str(e)}, status=500)
def api_product_detail(request, product_id):
    """API endpoint for product details"""
    print(f"\n{'='*50}")
    print(f"API CALL RECEIVED for product ID: {product_id}")
    print(f"Request method: {request.method}")
    print(f"Request path: {request.path}")
    print(f"{'='*50}\n")
    
    try:
        # Try to get the product
        print(f"Attempting to fetch product with ID: {product_id}")
        product = Product.objects.prefetch_related('images').get(id=product_id, is_active=True)
        print(f"✓ Product found: {product.title} (ID: {product.id})")
        
        # Check product attributes
        print(f"  - Price: {product.price}")
        print(f"  - Quantity: {product.quantity}")
        print(f"  - Has discount: {hasattr(product, 'discounted_price')}")
        
        # Get product images
        images = []
        print(f"Fetching images for product...")
        try:
            image_count = product.images.count()
            print(f"  - Total images in database: {image_count}")
            
            for idx, img in enumerate(product.images.all()):
                print(f"  Processing image {idx+1}: ID={img.id}")
                if img.image:
                    try:
                        url = img.image.url
                        print(f"    ✓ Image URL: {url}")
                        images.append({'image': url})
                    except Exception as e:
                        print(f"    ✗ Error getting image URL: {str(e)}")
                else:
                    print(f"    ✗ Image {img.id} has no file")
        except Exception as e:
            print(f"✗ Error accessing images: {str(e)}")
        
        print(f"✓ Total images processed: {len(images)}")
        
        # Calculate discount
        discount_percentage = 0
        try:
            if hasattr(product, 'discounted_price') and product.discounted_price:
                print(f"  Discounted price: {product.discounted_price}")
                if float(product.discounted_price) < float(product.price):
                    discount_percentage = round(((float(product.price) - float(product.discounted_price)) / float(product.price)) * 100)
                    print(f"  ✓ Discount percentage: {discount_percentage}%")
                else:
                    print(f"  Discounted price not less than original")
            else:
                print(f"  No discount applied")
        except Exception as e:
            print(f"✗ Error calculating discount: {str(e)}")
        
        # Get rating
        rating = 0
        try:
            from django.db.models import Avg
            if hasattr(product, 'reviews'):
                avg_rating = product.reviews.filter(is_approved=True).aggregate(Avg('rating'))['rating__avg']
                if avg_rating:
                    rating = float(avg_rating)
                    print(f"  ✓ Average rating: {rating}")
                else:
                    print(f"  No reviews found")
            else:
                print(f"  Product has no reviews relation")
        except Exception as e:
            print(f"✗ Error getting rating: {str(e)}")
        
        # Get created date
        created_at = None
        date_fields = ['created', 'created_at', 'date_added', 'added_date']
        for field in date_fields:
            if hasattr(product, field):
                value = getattr(product, field)
                if value:
                    try:
                        created_at = value.strftime('%Y-%m-%d')
                        print(f"  ✓ Found date in '{field}': {created_at}")
                        break
                    except:
                        pass
        
        # Build the response data
        print(f"\nBuilding response data...")
        
        # Safely get each value
        try:
            title = str(product.title) if product.title else ''
            print(f"  ✓ Title: {title[:30]}...")
        except:
            title = ''
            print(f"  ✗ Error getting title")
        
        try:
            description = str(product.description) if product.description else 'No description available.'
            print(f"  ✓ Description length: {len(description)}")
        except:
            description = 'No description available.'
            print(f"  ✗ Error getting description")
        
        try:
            price = float(product.price) if product.price else 0
            print(f"  ✓ Price: {price}")
        except:
            price = 0
            print(f"  ✗ Error getting price")
        
        try:
            discounted_price = None
            if hasattr(product, 'discounted_price') and product.discounted_price:
                disc_price = float(product.discounted_price)
                if disc_price < price:
                    discounted_price = disc_price
                    print(f"  ✓ Discounted price: {discounted_price}")
        except:
            discounted_price = None
            print(f"  ✗ Error getting discounted price")
        
        try:
            quantity = int(product.quantity) if product.quantity else 0
            print(f"  ✓ Quantity: {quantity}")
        except:
            quantity = 0
            print(f"  ✗ Error getting quantity")
        
        try:
            sku = str(product.sku) if hasattr(product, 'sku') and product.sku else f'SKU-{product.id}'
            print(f"  ✓ SKU: {sku}")
        except:
            sku = f'SKU-{product.id}'
            print(f"  ✗ Error getting SKU")
        
        try:
            category_name = str(product.category.name) if hasattr(product, 'category') and product.category else 'Uncategorized'
            print(f"  ✓ Category: {category_name}")
        except:
            category_name = 'Uncategorized'
            print(f"  ✗ Error getting category")
        
        data = {
            'id': product.id,
            'title': title,
            'description': description,
            'price': price,
            'discounted_price': discounted_price,
            'quantity': quantity,
            'sku': sku,
            'category_name': category_name,
            'created_at': created_at,
            'images': images,
            'discount_percentage': discount_percentage,
            'in_stock': quantity > 0,
            'rating': rating,
        }
        
        print(f"\n✓ Data prepared successfully")
        print(f"Returning JSON response with {len(images)} images")
        return JsonResponse(data)
        
    except Product.DoesNotExist:
        print(f"\n✗ Product {product_id} not found")
        return JsonResponse({'error': 'Product not found'}, status=404)
    except Exception as e:
        import traceback
        print(f"\n✗ UNEXPECTED ERROR: {str(e)}")
        print(traceback.format_exc())
        return JsonResponse({'error': str(e)}, status=500)

# ==================== AJAX ADD TO CART ====================

@login_required
def ajax_add_to_cart(request):
    """AJAX endpoint for adding to cart"""
    return add_to_cart(request, request.POST.get('product_id') or json.loads(request.body).get('product_id'))

# ==================== TEST VIEWS ====================

def test_email(request):
    """Test email functionality"""
    if settings.DEBUG:
        try:
            send_mail(
                'Test Email',
                'This is a test email from your store.',
                settings.DEFAULT_FROM_EMAIL,
                [request.user.email if request.user.is_authenticated else 'test@example.com'],
                fail_silently=False,
            )
            return HttpResponse('Email sent successfully!')
        except Exception as e:
            return HttpResponse(f'Error: {str(e)}')
    return HttpResponse('Not available in production', status=404)

def test_payment(request):
    """Test payment page"""
    if settings.DEBUG:
        return render(request, 'store/test_payment.html')
    return HttpResponse('Not available in production', status=404)

# ==================== HELPER FUNCTIONS ====================

def send_order_confirmation_email(order):
    """Send order confirmation email"""
    subject = f'Order Confirmation - #{order.order_id}'
    html_message = render_to_string('emails/order_confirmation.html', {'order': order})
    plain_message = strip_tags(html_message)
    
    try:
        send_mail(
            subject,
            plain_message,
            settings.DEFAULT_FROM_EMAIL,
            [order.user.email],
            html_message=html_message,
            fail_silently=False,
        )
        logger.info(f"Order confirmation email sent for order #{order.order_id}")
    except Exception as e:
        logger.error(f"Failed to send order confirmation email: {str(e)}")
        
        
        
# Add this after your other wishlist views
@login_required
@require_POST
def batch_check_wishlist(request):
    """Check which products are in user's wishlist"""
    try:
        data = json.loads(request.body)
        product_ids = data.get('product_ids', [])
        
        if not product_ids:
            return JsonResponse({'success': True, 'wishlist_status': {}})
        
        # Get wishlist items for these products
        wishlist_items = Wishlist.objects.filter(
            user=request.user,
            product_id__in=product_ids
        ).values_list('product_id', flat=True)
        
        # Create status dictionary
        wishlist_status = {str(pid): pid in wishlist_items for pid in product_ids}
        
        return JsonResponse({
            'success': True,
            'wishlist_status': wishlist_status
        })
        
    except Exception as e:
        logger.error(f"Error in batch_check_wishlist: {str(e)}")
        return JsonResponse({'error': str(e)}, status=500)
    
    
# temporary debug view to test the API
def test_api_product_detail(request, product_id):
    """Test endpoint for product details"""
    try:
        product = Product.objects.get(id=product_id, is_active=True)
        return JsonResponse({
            'success': True,
            'product_id': product.id,
            'title': product.title,
            'message': 'API is working'
        })
    except Product.DoesNotExist:
        return JsonResponse({'error': 'Product not found'}, status=404)
    
    
    
@login_required
@require_POST
def clear_all_wishlist(request):
    """Clear all items from user's wishlist"""
    try:
        with transaction.atomic():
            # Get all wishlist items
            wishlist_items = Wishlist.objects.filter(user=request.user)
            count = wishlist_items.count()
            
            # Delete all items
            wishlist_items.delete()
            
            return JsonResponse({
                'success': True,
                'message': f'Successfully cleared {count} items from wishlist',
                'count': count
            })
            
    except Exception as e:
        logger.error(f"Error clearing wishlist: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': 'Failed to clear wishlist'
        }, status=500)
        
        
# store/views.py
from django.shortcuts import render
from django.contrib.auth.decorators import login_required

@login_required
def addresses(request):
    """User addresses page"""
    # This is a placeholder until the Address model is created
    context = {
        'coming_soon': True,  # Set to False when Address model is ready
        'addresses': [],
    }
    return render(request, 'store/addresses.html', context)


# Add these functions to your store/views.py file (add them after your existing views)

# ==================== PENDING ORDERS & NOTIFICATION API VIEWS ====================

@login_required
def get_pending_orders(request):
    """Get all pending orders for the user"""
    try:
        # Get orders that are in pending, processing, or confirmed status
        pending_orders = Order.objects.filter(
            user=request.user,
            status__in=['pending', 'processing', 'confirmed']
        ).order_by('-created_at')
        
        orders_data = []
        for order in pending_orders:
            # Calculate items count
            items_count = order.orderitem_set.count()
            
            orders_data.append({
                'id': order.id,
                'order_id': order.order_id,
                'status': order.status,
                'total_amount': float(order.total_amount),
                'created_at': order.created_at.isoformat(),
                'items_count': items_count,
                'status_display': order.get_status_display()
            })
        
        return JsonResponse({
            'orders': orders_data,
            'count': len(orders_data)
        })
    except Exception as e:
        logger.error(f"Error in get_pending_orders: {str(e)}")
        return JsonResponse({
            'orders': [], 
            'count': 0, 
            'error': str(e)
        }, status=500)

@login_required
def get_order_status_updates(request):
    """Get recent order status updates"""
    try:
        # Get orders updated in the last 24 hours
        recent_orders = Order.objects.filter(
            user=request.user,
            updated_at__gte=timezone.now() - timedelta(hours=24)
        ).order_by('-updated_at')
        
        updates = []
        for order in recent_orders:
            updates.append({
                'order_id': order.id,
                'order_number': order.order_id,
                'status': order.status,
                'status_display': order.get_status_display(),
                'updated_at': order.updated_at.isoformat(),
                'message': f"Order #{order.order_id} is now {order.get_status_display().lower()}"
            })
        
        return JsonResponse({'updates': updates})
    except Exception as e:
        logger.error(f"Error in get_order_status_updates: {str(e)}")
        return JsonResponse({'updates': [], 'error': str(e)}, status=500)

@login_required
def get_cart_status(request):
    """Get current cart status"""
    try:
        # Get cart items
        cart_items = Cart.objects.filter(user=request.user)
        cart_count = cart_items.count()
        
        # Calculate cart total
        cart_total = 0
        for item in cart_items:
            price = item.product.discounted_price or item.product.price
            cart_total += price * item.quantity
        
        return JsonResponse({
            'cart_count': cart_count,
            'cart_total': float(cart_total)
        })
    except Exception as e:
        logger.error(f"Error in get_cart_status: {str(e)}")
        return JsonResponse({
            'cart_count': 0, 
            'cart_total': 0, 
            'error': str(e)
        }, status=500)

@login_required
def check_profile_completeness(request):
    """Check if user profile is complete"""
    try:
        # Get or create profile
        profile, created = UserProfile.objects.get_or_create(user=request.user)
        
        missing_fields = []
        
        # Define required fields and check them
        required_fields = {
            'phone_number': profile.phone,
            'address': profile.address,
            'city': profile.city,
            'country': profile.country,
            'profile_picture': profile.profile_picture
        }
        
        for field, value in required_fields.items():
            if not value or value == '':
                missing_fields.append(field)
        
        # Also check if user has email
        if not request.user.email:
            missing_fields.append('email')
        
        is_complete = len(missing_fields) == 0
        total_fields = 6  # 5 profile fields + email
        completion_percentage = ((total_fields - len(missing_fields)) * 100) // total_fields if total_fields > 0 else 0
        
        return JsonResponse({
            'is_complete': is_complete,
            'missing_fields': missing_fields,
            'completion_percentage': completion_percentage
        })
    except Exception as e:
        logger.error(f"Error in check_profile_completeness: {str(e)}")
        return JsonResponse({
            'is_complete': False,
            'missing_fields': ['profile_error'],
            'completion_percentage': 0,
            'error': str(e)
        }, status=500)

@login_required
def get_recent_orders(request):
    """Get recent orders for the user"""
    try:
        recent_orders = Order.objects.filter(
            user=request.user
        ).order_by('-created_at')[:10]
        
        orders_data = []
        for order in recent_orders:
            orders_data.append({
                'id': order.id,
                'order_id': order.order_id,
                'status': order.status,
                'total_amount': float(order.total_amount),
                'created_at': order.created_at.isoformat(),
                'updated_at': order.updated_at.isoformat(),
                'items_count': order.orderitem_set.count()
            })
        
        return JsonResponse(orders_data, safe=False)
    except Exception as e:
        logger.error(f"Error in get_recent_orders: {str(e)}")
        return JsonResponse([], safe=False, status=500)

@login_required
def get_wishlist_price_changes(request):
    """Check for price drops in wishlist items"""
    try:
        wishlist_items = Wishlist.objects.filter(user=request.user).select_related('product')
        changes = []
        
        for item in wishlist_items:
            product = item.product
            # Check if product has discount
            if product.is_discount_active():
                discount_percentage = product.discount
                changes.append({
                    'product_id': product.id,
                    'product_title': product.title,
                    'current_price': float(product.discounted_price),
                    'original_price': float(product.price),
                    'discount_percentage': discount_percentage,
                    'image_url': product.images.first().image.url if product.images.first() else None
                })
        
        return JsonResponse(changes, safe=False)
    except Exception as e:
        logger.error(f"Error in get_wishlist_price_changes: {str(e)}")
        return JsonResponse([], safe=False, status=500)

@login_required
def get_active_flash_sales(request):
    """Get active flash sales"""
    try:
        # Check if there are any products with active discounts
        now = timezone.now()
        discounted_products = Product.objects.filter(
            is_active=True,
            discount__gt=0,
            discount_start__lte=now,
            discount_end__gte=now
        )[:5]
        
        sales_data = []
        for product in discounted_products:
            sales_data.append({
                'id': product.id,
                'title': product.title,
                'message': f"🔥 Flash Sale! {product.title} - {product.discount}% off!",
                'discount': product.discount,
                'start_time': product.discount_start.isoformat() if product.discount_start else now.isoformat(),
                'end_time': product.discount_end.isoformat() if product.discount_end else (now + timedelta(days=1)).isoformat(),
                'action': f'/product/{product.slug}/',
                'action_text': 'Shop Now'
            })
        
        return JsonResponse(sales_data, safe=False)
    except Exception as e:
        logger.error(f"Error in get_active_flash_sales: {str(e)}")
        return JsonResponse([], safe=False, status=500)

@login_required
def get_notifications_api(request):
    """Get all notifications for the user"""
    try:
        user_notifications = Notification.objects.filter(
            user=request.user
        ).order_by('-created_at')[:50]
        
        notifications_data = []
        for notif in user_notifications:
            notifications_data.append({
                'id': notif.id,
                'title': notif.title,
                'message': notif.message,
                'type': notif.notification_type,
                'is_read': notif.is_read,
                'time': notif.created_at.isoformat(),
                'action': notif.link,
                'action_text': 'View Details' if notif.link else None
            })
        
        return JsonResponse({'notifications': notifications_data})
    except Exception as e:
        logger.error(f"Error in get_notifications_api: {str(e)}")
        return JsonResponse({'notifications': [], 'error': str(e)}, status=500)

@login_required
def mark_all_notifications_read_api(request):
    """Mark all notifications as read for the user"""
    try:
        # Update all unread notifications
        updated_count = Notification.objects.filter(
            user=request.user,
            is_read=False
        ).update(is_read=True, read_at=timezone.now())
        
        return JsonResponse({
            'success': True,
            'message': f'Marked {updated_count} notifications as read'
        })
    except Exception as e:
        logger.error(f"Error in mark_all_notifications_read_api: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)

@login_required
def mark_notification_read_api(request, notification_id):
    """Mark a specific notification as read"""
    try:
        notification = Notification.objects.get(
            id=notification_id,
            user=request.user
        )
        notification.is_read = True
        notification.read_at = timezone.now()
        notification.save()
        
        return JsonResponse({
            'success': True,
            'message': 'Notification marked as read'
        })
    except Notification.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Notification not found'
        }, status=404)
    except Exception as e:
        logger.error(f"Error in mark_notification_read_api: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)

@login_required
def get_cart_count_api(request):
    """Get cart count for the user"""
    try:
        count = Cart.objects.filter(user=request.user).count()
        return JsonResponse({'count': count})
    except Exception as e:
        logger.error(f"Error in get_cart_count_api: {str(e)}")
        return JsonResponse({'count': 0, 'error': str(e)}, status=500)

@login_required
def get_wishlist_count_api(request):
    """Get wishlist count for the user"""
    try:
        count = Wishlist.objects.filter(user=request.user).count()
        return JsonResponse({'count': count})
    except Exception as e:
        logger.error(f"Error in get_wishlist_count_api: {str(e)}")
        return JsonResponse({'count': 0, 'error': str(e)}, status=500)

@login_required
def get_notification_count_api(request):
    """Get unread notification count for the user"""
    try:
        count = Notification.objects.filter(user=request.user, is_read=False).count()
        return JsonResponse({'count': count})
    except Exception as e:
        logger.error(f"Error in get_notification_count_api: {str(e)}")
        return JsonResponse({'count': 0, 'error': str(e)}, status=500)
    
    
@login_required
def quick_buy(request, product_id):
    """Quick buy - add to cart and go to checkout"""
    try:
        product = get_object_or_404(Product, id=product_id, is_active=True)
        
        # Check if product is in stock
        if not product.in_stock or product.quantity < 1:
            messages.error(request, f"{product.title} is out of stock.")
            return redirect('store:product_detail', slug=product.slug)
        
        with transaction.atomic():
            # Calculate the correct unit price (discounted or original)
            if product.discount and product.discount > 0:
                # Check if discount is active based on dates
                now = timezone.now()
                discount_active = True
                
                if product.discount_start and product.discount_start > now:
                    discount_active = False
                if product.discount_end and product.discount_end < now:
                    discount_active = False
                
                if discount_active:
                    unit_price = product.price * (Decimal('1') - (Decimal(str(product.discount)) / Decimal('100')))
                else:
                    unit_price = product.price
            else:
                unit_price = product.price
            
            # Add to cart
            cart_item, created = Cart.objects.get_or_create(
                user=request.user,
                product=product,
                defaults={
                    'quantity': 1,
                    'unit_price': unit_price,
                    'reserved_until': timezone.now() + timedelta(minutes=30)
                }
            )
            
            if not created:
                # Check if adding more would exceed stock
                if product.quantity < (cart_item.quantity + 1):
                    messages.error(request, f"Not enough stock. Only {product.quantity} available.")
                    return redirect('store:product_detail', slug=product.slug)
                
                cart_item.quantity += 1
                cart_item.unit_price = unit_price
                cart_item.reserved_until = timezone.now() + timedelta(minutes=30)
                cart_item.save()
            
            # Reserve stock
            product.quantity -= 1
            product.reserved_quantity = F('reserved_quantity') + 1
            product.save()
        
        # Redirect to checkout
        return redirect('store:checkout')
        
    except Product.DoesNotExist:
        messages.error(request, 'Product not found')
        return redirect('store:home')
    except Exception as e:
        logger.error(f"Error in quick_buy: {str(e)}", exc_info=True)
        messages.error(request, 'An error occurred. Please try again.')
        return redirect('store:product_detail', slug=product.slug)

@login_required
@require_http_methods(["POST"])
def update_preferences(request):
    """Update user preferences via AJAX"""
    try:
        profile, created = UserProfile.objects.get_or_create(user=request.user)
        
        # Update preferences - using the field names from the form
        profile.email_notifications = request.POST.get('email_notifications') == 'on'
        profile.price_drop_alerts = request.POST.get('price_drop_alerts') == 'on'
        profile.newsletter_subscription = request.POST.get('newsletter') == 'on'  # Note: field is 'newsletter' in template
        profile.sms_notifications = request.POST.get('sms_notifications') == 'on'
        profile.save()
        
        return JsonResponse({
            'success': True,
            'message': 'Preferences updated successfully'
        })
    except Exception as e:
        logger.error(f"Error updating preferences: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@login_required
@require_http_methods(["POST"])
def remove_profile_picture(request):
    """Remove user's profile picture"""
    try:
        profile = request.user.userprofile
        if profile.profile_picture:
            profile.profile_picture.delete()
            profile.profile_picture = None
            profile.save()
            
        return JsonResponse({
            'success': True,
            'message': 'Profile picture removed successfully'
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)