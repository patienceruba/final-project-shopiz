from datetime import timedelta
import json
import os
import uuid
import logging
from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import get_user_model, login, logout, authenticate
from django.contrib import messages
from django.utils import timezone
from django.db import transaction, connection, models
from django.db.models import (
    Q, Min, Max, Count, Sum, F, Avg, Prefetch,
    Case, When, IntegerField, DecimalField, Value, OuterRef, Subquery
)
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.http import JsonResponse, HttpResponse
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.core.cache import cache
from django.template.loader import render_to_string
from django.core.mail import send_mail
from django.utils.html import strip_tags
from django.urls import reverse

from .models import (
    Category, UserProfile, Order, Product, Cart, OrderItem,
    ProductReview, Wishlist, SavedForLater, PromoCode, Notification,
    Address, ProductVariant, PromoCodeUsage, ReviewHelpful, UserProductView
)
from .forms import (
    PaymentForm, ReviewForm, AddressForm, PromoCodeForm, CheckoutForm,
    ContactForm, NewsletterForm, SearchForm, UserProfileForm,
    CustomPasswordChangeForm, OrderCancellationForm,
    CustomUserCreationForm, CustomLoginForm
)
from momoapi.models import Transaction as MomoTransaction

logger = logging.getLogger(__name__)

# ==================== HELPER FUNCTIONS ====================

def cleanup_expired_cart_items(user):
    """Remove expired cart items and release stock."""
    expired_items = Cart.objects.filter(
        user=user,
        reserved_until__lt=timezone.now()
    ).select_related('product', 'variant')

    count = 0
    with transaction.atomic():
        for item in expired_items:
            if item.variant:
                item.variant.quantity = F('quantity') + item.quantity
                item.variant.save(update_fields=['quantity'])
            else:
                Product.objects.filter(id=item.product.id).update(
                    quantity=F('quantity') + item.quantity,
                    reserved_quantity=Case(
                        When(reserved_quantity__gte=item.quantity,
                             then=F('reserved_quantity') - item.quantity),
                        default=0,
                        output_field=models.IntegerField()
                    )
                )
                item.product.refresh_from_db()
            count += 1
        expired_items.delete()
    return count

def calculate_shipping_cost(subtotal):
    """Return shipping cost based on subtotal."""
    free_threshold = getattr(settings, 'FREE_SHIPPING_THRESHOLD', 100000)
    if subtotal >= free_threshold:
        return Decimal('0.00')
    return Decimal('5000.00')

def calculate_cart_totals(cart_items, request):
    """Return cart totals as a dictionary with Decimal values."""
    subtotal = Decimal('0.00')
    discounted_total = Decimal('0.00')
    discount_amount = Decimal('0.00')
    total_savings = Decimal('0.00')
    cart_items_details = []

    promo_code = request.session.get('applied_promo')

    for item in cart_items:
        base_price = item.product.price * item.quantity
        subtotal += base_price

        item_savings = Decimal('0.00')
        discounted_price = base_price

        if getattr(item.product, 'discount', None):
            now = timezone.now()
            active = True
            if getattr(item.product, 'discount_start', None) and item.product.discount_start > now:
                active = False
            if getattr(item.product, 'discount_end', None) and item.product.discount_end < now:
                active = False
            if active:
                discount_fraction = Decimal(item.product.discount) / Decimal('100')
                discounted_price = base_price * (Decimal('1') - discount_fraction)
                item_savings = base_price - discounted_price
        elif getattr(item.product, 'discounted_price', None) and item.product.discounted_price < item.product.price:
            discounted_price = item.product.discounted_price * item.quantity
            item_savings = base_price - discounted_price

        discounted_total += discounted_price
        discount_amount += item_savings
        total_savings += item_savings

        cart_items_details.append({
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

    shipping_cost = calculate_shipping_cost(subtotal)
    tax_rate = Decimal(str(getattr(settings, 'TAX_RATE', '0.18')))
    tax_amount = discounted_total * tax_rate
    grand_total = discounted_total + shipping_cost + tax_amount
    savings_percentage = (total_savings / subtotal * Decimal('100')) if subtotal > 0 else Decimal('0')

    def quantize(value, precision='0.01'):
        return value.quantize(Decimal(precision), rounding=ROUND_HALF_UP)

    return {
        'subtotal': quantize(subtotal),
        'discounted_total': quantize(discounted_total),
        'discount_amount': quantize(discount_amount),
        'promo_discount': quantize(promo_discount),
        'total_savings': quantize(total_savings),
        'savings_percentage': quantize(savings_percentage, '0.1'),
        'shipping_cost': quantize(shipping_cost),
        'tax_amount': quantize(tax_amount),
        'grand_total': quantize(grand_total),
        'cart_items_details': cart_items_details,
    }

def check_price_drops(cart_items):
    """Return list of price drops for items in cart."""
    drops = []
    for item in cart_items:
        current_price = item.product.discounted_price
        if current_price < item.unit_price:
            drop_amount = item.unit_price - current_price
            drop_percent = (drop_amount / item.unit_price) * 100
            if drop_percent >= 5:
                drops.append({
                    'product': item.product,
                    'old_price': item.unit_price,
                    'new_price': current_price,
                    'drop_amount': drop_amount,
                    'drop_percentage': round(drop_percent, 1),
                    'savings': drop_amount * item.quantity
                })
    return drops

def get_recommended_products(user, cart_items):
    """Return recommended products based on cart or browsing history."""
    if cart_items:
        categories = cart_items.values_list('product__category_id', flat=True)
        return Product.objects.filter(
            category_id__in=categories,
            is_active=True,
            in_stock=True
        ).exclude(
            id__in=cart_items.values_list('product_id', flat=True)
        ).prefetch_related('images')[:4]

    viewed = UserProductView.objects.filter(user=user).values_list('product_id', flat=True)[:5]
    if viewed:
        return Product.objects.filter(id__in=viewed, is_active=True, in_stock=True)[:4]
    return Product.objects.filter(is_active=True, in_stock=True).order_by('-sales_count')[:4]

def send_order_confirmation_email(order):
    """Send order confirmation email."""
    subject = f'Order Confirmation - #{order.order_id}'
    html = render_to_string('emails/order_confirmation.html', {'order': order})
    plain = strip_tags(html)
    try:
        send_mail(subject, plain, settings.DEFAULT_FROM_EMAIL,
                  [order.user.email], html_message=html)
        logger.info(f"Confirmation email sent for order {order.order_id}")
    except Exception as e:
        logger.error(f"Failed to send email: {e}")

# ==================== AUTHENTICATION ====================

def register_view(request):
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            UserProfile.objects.create(user=user, phone=form.cleaned_data.get('phone'))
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
    if request.method == 'POST':
        form = CustomLoginForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)
            if user:
                login(request, user)
                if not form.cleaned_data.get('remember_me'):
                    request.session.set_expiry(0)
                messages.success(request, f"Welcome back, {user.username}!")
                next_url = request.GET.get('next')
                return redirect(next_url) if next_url else redirect('store:home')
        else:
            messages.error(request, "Invalid username or password.")
    else:
        form = CustomLoginForm()
    return render(request, 'store/auth/login.html', {'form': form})

def logout_view(request):
    logout(request)
    messages.success(request, "You have been logged out successfully.")
    return redirect('store:home')

# ==================== HOME ====================

def home(request):
    version = getattr(settings, 'PROJECT_VERSION', '1.0')
    categories = Category.objects.filter(is_active=True)
    featured_products = Product.objects.filter(is_active=True, in_stock=True, is_featured=True)[:8]
    thirty_days_ago = timezone.now() - timedelta(days=30)
    new_arrivals = Product.objects.filter(is_active=True, in_stock=True, created__gte=thirty_days_ago)[:8]
    best_sellers = Product.objects.filter(is_active=True, in_stock=True, sales_count__gt=0).order_by('-sales_count')[:8]
    discounted_products = Product.objects.filter(is_active=True, in_stock=True, discount__gt=0)[:8]
    
    recommended_products = []
    if request.user.is_authenticated:
        viewed_products = UserProductView.objects.filter(user=request.user).values_list('product_id', flat=True)[:10]
        if viewed_products:
            viewed_categories = Product.objects.filter(id__in=viewed_products).values_list('category_id', flat=True)
            recommended_products = Product.objects.filter(
                category_id__in=viewed_categories, is_active=True, in_stock=True
            ).exclude(id__in=viewed_products)[:4]

    profile = None
    masked_phone = None
    cart_count = wishlist_count = notification_count = 0
    if request.user.is_authenticated:
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        if profile.phone:
            phone_len = len(profile.phone)
            masked_phone = "*" * (phone_len - 2) + profile.phone[-2:] if phone_len > 2 else profile.phone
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

# ==================== CATEGORY ====================

def category_room(request, pk):
    version = getattr(settings, 'PROJECT_VERSION', '1.0')
    categories = Category.objects.filter(is_active=True)
    category = get_object_or_404(Category, id=pk, is_active=True)

    products = Product.objects.filter(category=category, is_active=True, in_stock=True).prefetch_related('images')

    sort_by = request.GET.get('sort', '-created')
    min_price = request.GET.get('min_price', '')
    max_price = request.GET.get('max_price', '')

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

    sort_options = {
        'newest': '-created', 'oldest': 'created', 'price_low': 'price',
        'price_high': '-price', 'name_asc': 'title', 'name_desc': '-title',
    }
    products = products.order_by(sort_options.get(sort_by, '-created'))

    paginator = Paginator(products, 12)
    page = request.GET.get('page', 1)
    try:
        products_page = paginator.page(page)
    except (PageNotAnInteger, EmptyPage):
        products_page = paginator.page(1) if page.isdigit() else paginator.page(paginator.num_pages)

    profile = request.user.userprofile if request.user.is_authenticated else None
    price_range = products.aggregate(min_price=Min('price'), max_price=Max('price'))

    context = {
        'category': category,
        'categories': categories,
        'products': products_page,
        'page_obj': products_page,
        'paginator': paginator,
        'price_range': price_range,
        'sort_by': sort_by,
        'current_filters': {'min_price': min_price, 'max_price': max_price},
        'version': version,
        'profile': profile,
    }
    return render(request, 'store/product_category.html', context)

def category_products(request, category_id):
    return category_room(request, category_id)

# ==================== CART ====================

@login_required
def cart_basket(request, pk):
    product = get_object_or_404(Product, id=pk)
    categories = Category.objects.filter(is_active=True)
    version = getattr(settings, 'PROJECT_VERSION', '1.0')
    profile = request.user.userprofile if request.user.is_authenticated else None
    return render(request, 'store/cart.html', {
        'product': product,
        'categories': categories,
        'version': version,
        'profile': profile
    })

@login_required
def add_to_cart(request, product_id):
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    if request.method != 'POST':
        if is_ajax:
            return JsonResponse({'error': 'Method not allowed'}, status=405)
        return redirect('store:home')

    with transaction.atomic():
        try:
            product = Product.objects.select_for_update().get(id=product_id, is_active=True)

            if request.content_type == 'application/json':
                data = json.loads(request.body)
                quantity = int(data.get('quantity', 1))
                variant_id = data.get('variant_id')
            else:
                quantity = int(request.POST.get('quantity', 1))
                variant_id = request.POST.get('variant_id')

            if quantity < 1:
                raise ValueError("Quantity must be at least 1")

            variant = None
            if variant_id:
                variant = ProductVariant.objects.get(id=variant_id, product=product, is_active=True)
                available_qty = variant.quantity
            else:
                available_qty = product.available_quantity

            if available_qty < quantity:
                msg = f"Not enough stock. Available: {available_qty}"
                if is_ajax:
                    return JsonResponse({'error': msg}, status=400)
                messages.error(request, msg)
                return redirect('store:product_detail', slug=product.slug)

            if variant:
                unit_price = product.price + variant.price_adjustment
                if product.is_discount_active():
                    unit_price *= (1 - (product.discount / 100))
            else:
                unit_price = product.discounted_price

            if variant:
                variant.quantity -= quantity
                variant.save()
            else:
                product.reserve_stock(quantity)

            cart_item, created = Cart.objects.get_or_create(
                product=product, user=request.user, variant=variant,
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

            Wishlist.objects.filter(user=request.user, product=product, variant=variant).delete()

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

        except (Product.DoesNotExist, ProductVariant.DoesNotExist) as e:
            msg = 'Product not found' if isinstance(e, Product.DoesNotExist) else 'Variant not found'
            if is_ajax:
                return JsonResponse({'error': msg}, status=404)
            messages.error(request, msg)
            return redirect('store:home')
        except ValueError as e:
            if is_ajax:
                return JsonResponse({'error': str(e)}, status=400)
            messages.error(request, str(e))
            return redirect('store:product_detail', slug=product.slug)
        except Exception as e:
            logger.error(f"Error adding to cart: {e}", exc_info=True)
            if is_ajax:
                return JsonResponse({'error': 'An error occurred'}, status=500)
            messages.error(request, "An error occurred")
            return redirect('store:home')

@login_required
def my_cart(request):
    version = getattr(settings, 'PROJECT_VERSION', '1.0')
    categories = Category.objects.filter(is_active=True)

    cart_items = Cart.objects.filter(user=request.user).select_related(
        'product', 'product__category', 'variant'
    ).prefetch_related('product__images').order_by('-added_at')

    expired_count = cleanup_expired_cart_items(request.user)
    if expired_count:
        messages.info(request, f'{expired_count} items were removed from your cart due to expiration.')

    cart_data = calculate_cart_totals(cart_items, request)

    price_drops = check_price_drops(cart_items)
    if price_drops:
        messages.success(request, f"Great news! {len(price_drops)} item{'s have' if len(price_drops) > 1 else ' has'} dropped in price!")

    recommended_products = get_recommended_products(request.user, cart_items)
    saved_items = SavedForLater.objects.filter(user=request.user).select_related('product', 'variant').prefetch_related('product__images')
    active_promos = PromoCode.objects.filter(
        is_active=True,
        valid_from__lte=timezone.now(),
        valid_to__gte=timezone.now()
    )[:3]

    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    free_shipping_threshold = getattr(settings, 'FREE_SHIPPING_THRESHOLD', 100000)
    shipping_progress = min(100, (cart_data['subtotal'] / free_shipping_threshold) * 100)

    context = {
        'cart_items': cart_items,
        'cart_items_details': cart_data.get('cart_items_details', []),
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
        'free_shipping_threshold': free_shipping_threshold,
        'shipping_progress': shipping_progress,
        'version': version,
        'profile': profile,
    }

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

@login_required
def del_cart(request, pk):
    cart_item = get_object_or_404(Cart, id=pk, user=request.user)
    if request.method == 'POST':
        with transaction.atomic():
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
    return render(request, 'store/cart_delete.html', {'cart_item': cart_item, 'version': getattr(settings, 'PROJECT_VERSION', '1.0')})

@login_required
@require_POST
def update_cart_item(request, item_id):
    try:
        data = json.loads(request.body)
        quantity = int(data.get('quantity', 1))
        if quantity < 1:
            return JsonResponse({'success': False, 'error': 'Quantity must be at least 1'})

        cart_item = Cart.objects.select_related('product', 'variant').get(id=item_id, user=request.user)

        if cart_item.variant:
            available_qty = cart_item.variant.quantity + cart_item.quantity
        else:
            available_qty = cart_item.product.available_quantity + cart_item.quantity

        if quantity > available_qty:
            return JsonResponse({'success': False, 'error': f'Only {available_qty} items available'})

        with transaction.atomic():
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

            cart_item.quantity = quantity
            cart_item.reserved_until = timezone.now() + timedelta(minutes=30)
            cart_item.save()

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
        logger.error(f"Error updating cart: {e}")
        return JsonResponse({'success': False, 'error': str(e)})

@login_required
@require_POST
def remove_cart_item(request, item_id):
    try:
        cart_item = Cart.objects.select_related('product', 'variant').get(id=item_id, user=request.user)
        with transaction.atomic():
            if cart_item.variant:
                cart_item.variant.quantity += cart_item.quantity
                cart_item.variant.save()
            else:
                cart_item.product.quantity += cart_item.quantity
                cart_item.product.reserved_quantity -= cart_item.quantity
                cart_item.product.save()
            cart_item.delete()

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
    cart_items = Cart.objects.filter(user=request.user).select_related('product', 'variant')
    with transaction.atomic():
        for item in cart_items:
            if item.variant:
                item.variant.quantity += item.quantity
                item.variant.save()
            else:
                item.product.quantity += item.quantity
                item.product.reserved_quantity -= item.quantity
                item.product.in_stock = True
                item.product.save()
        cart_items.delete()
    messages.success(request, "All items have been removed from your cart and stock restored.")
    return redirect('store:cart')

# ==================== PRODUCTS ====================

def all_products(request):
    version = getattr(settings, 'PROJECT_VERSION', '1.0')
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

    products = Product.objects.filter(is_active=True)

    if search_query:
        products = products.filter(
            Q(title__icontains=search_query) | Q(description__icontains=search_query) |
            Q(sku__icontains=search_query) | Q(brand__icontains=search_query)
        )
    if category_id:
        try:
            cat = Category.objects.get(id=category_id)
            cat_ids = [cat.id] + [c.id for c in cat.get_all_children()]
            products = products.filter(category_id__in=cat_ids)
        except Category.DoesNotExist:
            pass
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
    if in_stock == 'true':
        products = products.filter(in_stock=True, quantity__gt=0)
    if on_sale == 'true':
        products = products.filter(
            discount__gt=0,
            discount_start__lte=timezone.now(),
            discount_end__gte=timezone.now()
        )
    if new_products == 'true':
        products = products.filter(created__gte=timezone.now() - timedelta(days=30))
    if rating:
        try:
            rating_val = float(rating)
            products = products.annotate(avg_rating=Avg('reviews__rating')).filter(avg_rating__gte=rating_val)
        except ValueError:
            pass

    sort_options = {
        'newest': '-created', 'oldest': 'created', 'price_low': 'price',
        'price_high': '-price', 'name_asc': 'title', 'name_desc': '-title',
        'popular': '-sales_count', 'rated': '-avg_rating', 'discount': '-discount',
    }
    products = products.order_by(sort_options.get(sort_by, '-created'))

    categories = Category.objects.filter(is_active=True).annotate(
        product_count=Count('products', filter=Q(products__is_active=True))
    ).filter(product_count__gt=0)
    price_stats = products.aggregate(min_price=Min('price'), max_price=Max('price'))

    total_products = products.count()
    in_stock_count = products.filter(in_stock=True, quantity__gt=0).count()
    on_sale_count = products.filter(
        discount__gt=0,
        discount_start__lte=timezone.now(),
        discount_end__gte=timezone.now()
    ).count()
    new_count = products.filter(created__gte=timezone.now() - timedelta(days=30)).count()

    per_page = int(per_page) if per_page.isdigit() else 12
    paginator = Paginator(products.select_related('category').prefetch_related('images'), per_page)
    page = request.GET.get('page', 1)
    try:
        products_page = paginator.page(page)
    except (PageNotAnInteger, EmptyPage):
        products_page = paginator.page(1) if page.isdigit() else paginator.page(paginator.num_pages)

    profile = request.user.userprofile if request.user.is_authenticated else None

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
        'profile': profile,
    }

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
    product = get_object_or_404(Product, slug=slug, is_active=True)
    if request.user.is_authenticated:
        UserProductView.objects.create(user=request.user, product=product)
    product.views_count += 1
    product.save(update_fields=['views_count'])

    images = product.images.all()
    variants = product.variants.filter(is_active=True)
    reviews = product.reviews.filter(is_approved=True).select_related('user')
    avg_rating = reviews.aggregate(Avg('rating'))['rating__avg'] or 0
    related_products = Product.objects.filter(category=product.category, is_active=True).exclude(id=product.id)[:8]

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

# ==================== SEARCH ====================

def search(request):
    version = getattr(settings, 'PROJECT_VERSION', '1.0')
    categories = Category.objects.filter(is_active=True)
    if request.method == "GET":
        title = request.GET.get('q', '')
        products = Product.objects.filter(
            Q(title__icontains=title) | Q(description__icontains=title), is_active=True
        ).prefetch_related('images')
    else:
        products = Product.objects.none()
    context = {"products": products, 'categories': categories, 'version': version}
    return render(request, 'store/search.html', context)

def search_products(request):
    query = request.GET.get('q', '')
    categories = Category.objects.filter(is_active=True)
    if not query:
        return redirect('store:all_products')
    keywords = query.split()
    q_objects = Q()
    for kw in keywords:
        q_objects |= (
            Q(title__icontains=kw) | Q(description__icontains=kw) |
            Q(sku__icontains=kw) | Q(category__name__icontains=kw) |
            Q(brand__icontains=kw)
        )
    products = Product.objects.filter(q_objects, is_active=True).distinct()
    category_counts = Category.objects.filter(
        products__in=products
    ).annotate(result_count=Count('products', filter=Q(products__in=products))).order_by('-result_count')[:5]

    paginator = Paginator(products.prefetch_related('images'), 12)
    page_number = request.GET.get('page', 1)
    try:
        page_obj = paginator.page(page_number)
    except (PageNotAnInteger, EmptyPage):
        page_obj = paginator.page(1) if page_number.isdigit() else paginator.page(paginator.num_pages)

    context = {
        'query': query,
        'products': page_obj,
        'page_obj': page_obj,
        'paginator': paginator,
        'total_results': products.count(),
        'category_counts': category_counts,
        'keywords': keywords,
        'categories': categories,
    }
    return render(request, 'store/search_results.html', context)

@require_GET
def search_suggestions(request):
    query = request.GET.get('q', '').strip()
    if len(query) < 2:
        return JsonResponse({'suggestions': []})
    products = Product.objects.filter(
        Q(title__icontains=query) | Q(description__icontains=query), is_active=True
    ).prefetch_related('images')[:5]
    categories = Category.objects.filter(name__icontains=query, is_active=True)[:3]
    suggestions = []
    for p in products:
        image = p.images.first()
        suggestions.append({
            'type': 'product',
            'id': p.id,
            'title': p.title,
            'url': reverse('store:product_detail', args=[p.slug]),
            'price': float(p.price),
            'discounted_price': float(p.discounted_price) if p.discounted_price else None,
            'image': image.image.url if image else None
        })
    for c in categories:
        suggestions.append({
            'type': 'category',
            'id': c.id,
            'title': c.name,
            'url': reverse('store:category_room', args=[c.id])
        })
    return JsonResponse({'suggestions': suggestions})

@require_GET
def filter_products(request):
    return all_products(request)

# ==================== ORDER ====================

@login_required
def order_list(request):
    version = getattr(settings, 'PROJECT_VERSION', '1.0')
    categories = Category.objects.filter(is_active=True)
    status = request.GET.get('status', '')
    date_from = request.GET.get('date_from', '')
    date_to = request.GET.get('date_to', '')
    search = request.GET.get('search', '')

    orders = Order.objects.filter(user=request.user).prefetch_related(
        Prefetch('orderitem_set', queryset=OrderItem.objects.select_related('product'))
    ).order_by('-created_at')

    status_counts = {
        'pending': orders.filter(status='pending').count(),
        'processing': orders.filter(status='processing').count(),
        'shipped': orders.filter(status='shipped').count(),
        'delivered': orders.filter(status='delivered').count(),
        'completed': orders.filter(status='delivered').count(),
        'cancelled': orders.filter(status='cancelled').count(),
    }
    total_spent = orders.filter(status='delivered').aggregate(total=Sum('total_amount'))['total'] or 0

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
            Q(order_id__icontains=search) | Q(transaction_id__icontains=search) | Q(id__icontains=search)
        )

    paginator = Paginator(orders, 10)
    page = request.GET.get('page', 1)
    try:
        orders_page = paginator.page(page)
    except (PageNotAnInteger, EmptyPage):
        orders_page = paginator.page(1) if page.isdigit() else paginator.page(paginator.num_pages)

    for order in orders_page:
        order.status_display_class = order.get_status_display_class()

    profile, _ = UserProfile.objects.get_or_create(user=request.user)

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
    version = getattr(settings, 'PROJECT_VERSION', '1.0')
    categories = Category.objects.filter(is_active=True)
    order = get_object_or_404(
        Order.objects.prefetch_related('orderitem_set__product__images', 'tracking_history'),
        id=order_id, user=request.user
    )
    transaction = MomoTransaction.objects.filter(order=order).first()
    items = order.orderitem_set.all()
    subtotal = sum(item.price * item.quantity for item in items)
    tracking_history = order.tracking_history.all()
    can_cancel = order.status in ['pending', 'processing']
    profile, _ = UserProfile.objects.get_or_create(user=request.user)

    context = {
        'order': order,
        'order_items': items,
        'transaction': transaction,
        'subtotal': subtotal,
        'tracking_history': tracking_history,
        'can_cancel': can_cancel,
        'categories': categories,
        'version': version,
        'profile': profile,
    }
    return render(request, 'store/order_detail.html', context)

@login_required
def cancel_order(request, order_id):
    try:
        order = get_object_or_404(Order, id=order_id, user=request.user)
        if order.status not in ["pending", "processing"]:
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': False,
                    'message': 'This order cannot be cancelled because its status is ' + order.status
                }, status=400)
            messages.warning(request, "This order cannot be cancelled.")
            return redirect("store:order-list")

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
            for item in order.orderitem_set.select_related('product', 'variant'):
                if item.variant:
                    item.variant.quantity += item.quantity
                    item.variant.save()
                else:
                    item.product.quantity += item.quantity
                    item.product.save(update_fields=['quantity'])
            order.status = "cancelled"
            order.save(update_fields=['status'])
            Notification.objects.create(
                user=request.user,
                notification_type='order',
                title='Order Cancelled',
                message=f'Your order #{order.order_id} has been cancelled.',
                link=reverse('store:order-detail', args=[order.id])
            )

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
        logger.error(f"Error cancelling order {order_id}: {e}", exc_info=True)
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': False, 'message': str(e)}, status=500)
        messages.error(request, f"Error cancelling order: {str(e)}")
        return redirect("store:order-list")

@login_required
def order_confirmation(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    return render(request, 'store/order_confirmation.html', {'order': order})

@login_required
def order_details_json(request, order_id):
    try:
        order = get_object_or_404(Order, id=order_id, user=request.user)
        transaction = MomoTransaction.objects.filter(order=order).first()
        items = []
        for item in order.orderitem_set.all():
            images = [img.image.url for img in item.product.images.all()[:3] if img.image]
            items.append({
                'id': item.id,
                'title': item.product.title,
                'description': item.product.description or '',
                'price': float(item.price),
                'quantity': item.quantity,
                'total': float(item.price * item.quantity),
                'image': images[0] if images else None,
                'images': images,
                'sku': item.product.sku,
                'in_stock': item.product.in_stock,
            })
        subtotal = sum(float(i['total']) for i in items)
        tracking_history = [{
            'status': t.status,
            'location': t.location,
            'description': t.description,
            'created_at': t.created_at.strftime('%Y-%m-%d %H:%M:%S')
        } for t in order.tracking_history.all()]

        order_data = {
            'id': order.id,
            'order_id': order.order_id,
            'status': order.status,
            'status_display': order.get_status_display(),
            'date': order.created_at.strftime('%B %d, %Y at %I:%M %p'),
            'payment_method': order.get_payment_method_display() if order.payment_method else 'Mobile Money',
            'payment_status': order.get_payment_status_display() if order.payment_status else 'Paid',
            'items': items,
            'subtotal': float(order.subtotal) if order.subtotal else subtotal,
            'discount': float(order.discount_amount) if order.discount_amount else 0,
            'shipping': float(order.shipping_cost) if order.shipping_cost else 0,
            'tax': float(order.tax_amount) if order.tax_amount else 0,
            'total': float(order.total_amount) if order.total_amount else float(order.subtotal or subtotal),
            'customer': {
                'name': order.user.get_full_name() or order.user.username,
                'email': order.user.email,
                'phone': getattr(order.user.userprofile, 'phone', '') if hasattr(order.user, 'userprofile') else ''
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
        logger.error(f"Error in order_details_json: {e}", exc_info=True)
        return JsonResponse({'error': str(e)}, status=500)

# ==================== CHECKOUT & PAYMENT ====================

# @login_required
# def checkout(request):
#     cart_items = Cart.objects.filter(user=request.user).select_related('product')
#     if not cart_items.exists():
#         messages.error(request, "Your cart is empty.")
#         return redirect('cart')
    
#     total_amount = sum((item.product.discounted_price or item.product.price) * item.quantity for item in cart_items)

#     # Get user profile and default address
#     profile, _ = UserProfile.objects.get_or_create(user=request.user)
#     default_address = Address.objects.filter(user=request.user, is_default=True).first()
    
#     # Priority: 1. Address phone, 2. Profile phone, 3. Empty string
#     initial_phone = ''
#     if default_address and default_address.phone_number:
#         initial_phone = default_address.phone_number
#     elif profile.phone:
#         initial_phone = profile.phone

#     if request.method == "POST":
#         form = PaymentForm(request.POST)
#         if form.is_valid():
#             phone = form.cleaned_data['phone_number']
            
#             # Validate phone number
#             if not phone:
#                 messages.error(request, "Phone number is required.")
#                 return redirect('store:checkout')
            
#             # Clean phone number
#             import re
#             phone = re.sub(r'[\s\-\(\)]+', '', phone)
#             phone = re.sub(r'\D', '', phone)
            
#             # Format to local format (07XXXXXXXX)
#             if len(phone) == 9:
#                 phone = '0' + phone
#             elif len(phone) == 12 and phone.startswith('250'):
#                 phone = '0' + phone[3:]
#             elif len(phone) == 13 and phone.startswith('+250'):
#                 phone = '0' + phone[4:]
            
#             # Validate Rwandan format
#             if not re.match(r'^07[2-9][0-9]{7}$', phone):
#                 messages.error(request, "Please enter a valid Rwandan phone number (e.g., 0788888888)")
#                 return redirect('store:checkout')
            
#             with transaction.atomic():
#                 order = Order.objects.create(
#                     user=request.user,
#                     status='pending',
#                     subtotal=total_amount,
#                     total_amount=total_amount,
#                     notes=f"Phone: {phone}"
#                 )
                
#                 # If there's a default address, associate it with the order
#                 if default_address:
#                     order.shipping_address = f"{default_address.full_name}, {default_address.address_line1}, {default_address.city}, {default_address.country}"
#                     order.save()
                
#                 for item in cart_items:
#                     price = item.product.discounted_price or item.product.price
#                     OrderItem.objects.create(
#                         order=order, 
#                         product=item.product, 
#                         quantity=item.quantity, 
#                         price=price
#                     )
#                 cart_items.delete()
            
#             # Pass the phone number to initiate_payment
#             return redirect(f'{reverse("store:initiate-payment", args=[order.id])}?phone={phone}')
#         else:
#             for error in form.non_field_errors():
#                 messages.error(request, error)
#     else:
#         form = PaymentForm(initial={'phone_number': initial_phone, 'amount': total_amount})

#     # Get all addresses for the user to display
#     addresses = Address.objects.filter(user=request.user).order_by('-is_default', '-created_at')
    
#     return render(request, 'momoapi/payment_form.html', {
#         'form': form, 
#         'total_amount': total_amount,
#         'addresses': addresses,
#         'default_address': default_address
#     })
@login_required
def checkout(request):
    cart_items = Cart.objects.filter(user=request.user).select_related('product')
    if not cart_items.exists():
        messages.error(request, "Your cart is empty.")
        return redirect('cart')
    
    total_amount = sum((item.product.discounted_price or item.product.price) * item.quantity for item in cart_items)

    # Get user profile and default address
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    default_address = Address.objects.filter(user=request.user, is_default=True).first()
    
    # Priority: 1. Address phone, 2. Profile phone, 3. Empty string
    initial_phone = ''
    if default_address and default_address.phone_number:
        initial_phone = default_address.phone_number
    elif profile.phone:
        initial_phone = profile.phone

    if request.method == "POST":
        form = PaymentForm(request.POST)
        if form.is_valid():
            phone = form.cleaned_data['phone_number']
            
            # Validate phone number
            if not phone:
                messages.error(request, "Phone number is required.")
                return redirect('store:checkout')
            
            # Clean phone number
            import re
            phone = re.sub(r'[\s\-\(\)]+', '', phone)
            phone = re.sub(r'\D', '', phone)
            
            # Format to local format (07XXXXXXXX)
            if len(phone) == 9:
                phone = '0' + phone
            elif len(phone) == 12 and phone.startswith('250'):
                phone = '0' + phone[3:]
            elif len(phone) == 13 and phone.startswith('+250'):
                phone = '0' + phone[4:]
            
            # Validate Rwandan format
            if not re.match(r'^07[2-9][0-9]{7}$', phone):
                messages.error(request, "Please enter a valid Rwandan phone number (e.g., 0788888888)")
                return redirect('store:checkout')
            
            with transaction.atomic():
                order = Order.objects.create(
                    user=request.user,
                    status='pending',
                    subtotal=total_amount,
                    total_amount=total_amount,
                    notes=f"Phone: {phone}"
                )
                
                # Associate the default address with the order
                if default_address:
                    order.shipping_address = default_address  # Assign the Address object, not a string
                    order.save()
                
                for item in cart_items:
                    price = item.product.discounted_price or item.product.price
                    OrderItem.objects.create(
                        order=order, 
                        product=item.product, 
                        quantity=item.quantity, 
                        price=price
                    )
                cart_items.delete()
            
            # Pass the phone number to initiate_payment
            return redirect(f'{reverse("store:initiate-payment", args=[order.id])}?phone={phone}')
        else:
            for error in form.non_field_errors():
                messages.error(request, error)
    else:
        form = PaymentForm(initial={'phone_number': initial_phone, 'amount': total_amount})

    # Get all addresses for the user to display
    addresses = Address.objects.filter(user=request.user).order_by('-is_default', '-created_at')
    
    return render(request, 'momoapi/payment_form.html', {
        'form': form, 
        'total_amount': total_amount,
        'addresses': addresses,
        'default_address': default_address
    })
# ======================================================
@login_required
def initiate_payment(request, order_id=None):
    user = request.user
    order = None
    if order_id:
        order = get_object_or_404(Order, id=order_id, user=user)
        if order.status != 'pending':
            messages.error(request, "This order is no longer valid.")
            return redirect('store:order-list')
        if MomoTransaction.objects.filter(order=order, user=user).exists():
            messages.err@login_required
def initiate_payment(request, order_id=None):
    user = request.user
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
            total_amount = sum((item.product.discounted_price or item.product.price) * item.quantity for item in cart_items)
            order = Order.objects.create(
                user=user, 
                status='pending', 
                subtotal=total_amount, 
                total_amount=total_amount
            )
            for item in cart_items:
                price = item.product.discounted_price or item.product.price
                OrderItem.objects.create(
                    order=order, 
                    product=item.product, 
                    quantity=item.quantity, 
                    price=price
                )
            cart_items.delete()

    # Get phone number with priority: 1. URL parameter, 2. POST data, 3. Default address, 4. Profile, 5. Error
    phone_number = ''
    
    # First try from URL parameter (passed from checkout)
    phone_number = request.GET.get('phone', '').strip()
    
    # If not in URL, try from POST data
    if not phone_number and request.method == 'POST':
        phone_number = request.POST.get('phone_number', '').strip()
        
        # If still empty, try from JSON body
        if not phone_number and request.content_type == 'application/json':
            try:
                data = json.loads(request.body)
                phone_number = data.get('phone_number', '').strip()
            except:
                pass
    
    # If still no phone number, check user's default address
    if not phone_number:
        default_address = Address.objects.filter(user=user, is_default=True).first()
        if default_address and default_address.phone_number:
            phone_number = default_address.phone_number.strip()
            logger.info(f"Using phone from default address: {phone_number}")
    
    # If still no phone number, check user profile
    if not phone_number:
        profile = UserProfile.objects.filter(user=user).first()
        if profile and profile.phone:
            phone_number = profile.phone.strip()
            logger.info(f"Using phone from profile: {phone_number}")
    
    # Validate and clean phone number
    if phone_number:
        import re
        # Remove spaces and special characters
        phone_number = re.sub(r'[\s\-\(\)]+', '', phone_number)
        phone_number = re.sub(r'\D', '', phone_number)
        
        # Format to local format (07XXXXXXXX)
        if len(phone_number) == 9:
            phone_number = '0' + phone_number
        elif len(phone_number) == 12 and phone_number.startswith('250'):
            phone_number = '0' + phone_number[3:]
        elif len(phone_number) == 13 and phone_number.startswith('+250'):
            phone_number = '0' + phone_number[4:]
    
    # If phone number is still empty, show error
    if not phone_number:
        messages.error(request, "Phone number is required to complete payment. Please add a default address with a phone number or update your profile.")
        return redirect('store:checkout')
    
    # Create transaction with actual phone number
    with transaction.atomic():
        transaction_obj = MomoTransaction.objects.create(
            user=user,
            order=order,
            phone_number=phone_number,
            amount=order.total_amount,
            external_id=uuid.uuid4().hex[:20].upper(),
            status='pending'
        )
        order.transaction_id = transaction_obj.external_id
        order.save(update_fields=['transaction_id'])

    # Redirect to payment page with transaction ID
    return redirect(reverse('momoapi:momo_payment') + f'?transaction_id={transaction_obj.id}&amount={order.total_amount}')
# ============================================
@login_required
def payment_success(request):
    order_id = request.GET.get('order_id')
    try:
        order = Order.objects.get(id=order_id, user=request.user)
        order.status = 'processing'
        order.payment_status = 'completed'
        order.save()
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
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    try:
        data = json.loads(request.body)
        # Verify signature here (implement based on gateway)
        transaction_id = data.get('transaction_id')
        status = data.get('status')
        trans = MomoTransaction.objects.get(transaction_id=transaction_id)
        trans.status = status
        trans.provider_response = data
        trans.save()
        if status == 'successful':
            order = trans.order
            order.status = 'processing'
            order.payment_status = 'completed'
            order.save()
            send_order_confirmation_email(order)
        return JsonResponse({'success': True})
    except Exception as e:
        logger.error(f"Webhook error: {e}", exc_info=True)
        return JsonResponse({'error': str(e)}, status=400)

# ==================== PROFILE ====================

@login_required
def user_profile(request):
    version = getattr(settings, 'PROJECT_VERSION', '1.0')
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    categories = Category.objects.filter(is_active=True)
    order_stats = Order.objects.filter(user=request.user).aggregate(
        total_orders=Count('id'),
        total_spent=Sum('total_amount'),
        pending_orders=Count('id', filter=Q(status='pending')),
        completed_orders=Count('id', filter=Q(status='delivered'))
    )
    recent_orders = Order.objects.filter(user=request.user).order_by('-created_at')[:5]
    wishlist_count = Wishlist.objects.filter(user=request.user).count()
    notifications = Notification.objects.filter(user=request.user, is_read=False)[:5]

    masked_phone = None
    if profile.phone:
        phone_len = len(profile.phone)
        masked_phone = "*" * (phone_len - 2) + profile.phone[-2:] if phone_len > 2 else profile.phone

    context = {
        'user': request.user,
        'profile': profile,
        'categories': categories,
        'masked_phone': masked_phone,
        'order_stats': order_stats,
        'recent_orders': recent_orders,
        'wishlist_count': wishlist_count,
        'notifications': notifications,
        'version': version,
    }
    return render(request, 'store/profile.html', context)

@login_required
def edit_profile(request):
    try:
        user = request.user
        profile, _ = UserProfile.objects.get_or_create(user=user)

        user.first_name = request.POST.get('first_name', user.first_name)
        user.last_name = request.POST.get('last_name', user.last_name)
        user.email = request.POST.get('email', user.email)
        user.save()

        profile.phone = request.POST.get('phone', profile.phone)

        uploaded = request.FILES.get('profile_picture')
        if uploaded:
            if uploaded.size > 5 * 1024 * 1024:
                error = "File size exceeds 5 MB."
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse({'success': False, 'error': error}, status=400)
                messages.error(request, error)
                return redirect('store:profile')
            if not uploaded.content_type.startswith('image/'):
                error = "Only image files are allowed."
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse({'success': False, 'error': error}, status=400)
                messages.error(request, error)
                return redirect('store:profile')
            if profile.profile_picture:
                profile.profile_picture.delete(save=False)
            profile.profile_picture = uploaded

        if request.POST.get('remove_picture') == 'true':
            if profile.profile_picture:
                profile.profile_picture.delete(save=False)
                profile.profile_picture = None

        profile.save()

        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({
                'success': True,
                'message': 'Profile updated successfully',
                'profile_picture_url': profile.profile_picture.url if profile.profile_picture else None
            })
        messages.success(request, 'Profile updated successfully!')
        return redirect('store:address-list')
    except Exception as e:
        logger.error(f"Error in edit_profile: {e}", exc_info=True)
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': False, 'error': 'An unexpected error occurred.'}, status=500)
        messages.error(request, f'Error updating profile: {str(e)}')
        return redirect('store:profile')

# ==================== ADDRESS ====================

@login_required
def address_list(request):
    categories = Category.objects.filter(is_active=True)
    addresses = Address.objects.filter(user=request.user).order_by('-is_default', '-created_at')
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    print("AUTH USER:", request.user)
    print("AUTH USER ID:", request.user.id)
    print("TYPE:", type(request.user))
    order_stats = Order.objects.filter(user=request.user, status='delivered').aggregate(
        total_spent=Sum('total_amount'), order_count=Count('id')
    )
    total_spent = order_stats['total_spent'] or 0
    order_count = order_stats['order_count'] or 0

    context = {
        'addresses': addresses,
        'categories': categories,
        'default_address': next((a for a in addresses if a.is_default), None),
        'address_count': addresses.count(),
        'profile': profile,
        'order_count': order_count,
        'total_spent': total_spent,
        'profile_picture': profile.profile_picture or None,
    }
    return render(request, 'store/edit_profile.html', context)

@login_required
@require_http_methods(["GET"])
def get_address(request, address_id):
    try:
        address = Address.objects.get(id=address_id, user=request.user)
        return JsonResponse({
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
        })
    except Address.DoesNotExist:
        return JsonResponse({'error': 'Address not found'}, status=404)

@login_required
def add_address(request):
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Invalid request method'}, status=405)

    if request.content_type == 'application/json':
        data = json.loads(request.body)
        form = AddressForm(data)
    else:
        form = AddressForm(request.POST)

    if form.is_valid():
        address = form.save(commit=False)
        address.user = request.user
        if not Address.objects.filter(user=request.user).exists():
            address.is_default = True
        address.save()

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
    else:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            errors = {}
            field_map = {
                'full_name': 'full_name', 'phone_number': 'phone',
                'address_line1': 'line1', 'address_line2': 'line2',
                'city': 'city', 'state': 'state', 'postal_code': 'postal_code',
                'country': 'country', 'address_type': 'type', 'is_default': 'is_default',
                'delivery_instructions': 'instructions'
            }
            for field, err_list in form.errors.items():
                errors[field_map.get(field, field)] = err_list[0]
            return JsonResponse({'success': False, 'errors': errors}, status=400)
        # Fallback for non-AJAX
        for field, errors in form.errors.items():
            for error in errors:
                messages.error(request, f"{field}: {error}")
        return redirect('store:profile')

@login_required
def edit_address(request, address_id):
    address = get_object_or_404(Address, id=address_id, user=request.user)
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Invalid request method'}, status=405)

    form = AddressForm(request.POST, instance=address)
    if form.is_valid():
        form.save()
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': True, 'message': 'Address updated successfully!'})
        messages.success(request, 'Address updated successfully!')
        return redirect('store:profile')
    else:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            errors = {}
            field_map = {
                'full_name': 'full_name', 'phone_number': 'phone',
                'address_line1': 'line1', 'address_line2': 'line2',
                'city': 'city', 'state': 'state', 'postal_code': 'postal_code',
                'country': 'country', 'address_type': 'type', 'is_default': 'is_default',
                'delivery_instructions': 'instructions'
            }
            for field, err_list in form.errors.items():
                errors[field_map.get(field, field)] = err_list[0]
            return JsonResponse({'success': False, 'errors': errors}, status=400)
        # Fallback
        for field, errors in form.errors.items():
            for error in errors:
                messages.error(request, f"{field}: {error}")
        return redirect('store:profile')

@login_required
def delete_address(request, address_id):
    address = get_object_or_404(Address, id=address_id, user=request.user)
    if Address.objects.filter(user=request.user).count() <= 1:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': False, 'error': 'You must have at least one address'}, status=400)
        messages.error(request, 'You must have at least one address')
        return redirect('store:profile')

    if request.method == 'POST':
        was_default = address.is_default
        address.delete()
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
    address = get_object_or_404(Address, id=address_id, user=request.user)
    Address.objects.filter(user=request.user, is_default=True).update(is_default=False)
    address.is_default = True
    address.save()
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'success': True, 'message': 'Default address updated', 'address_id': address.id})
    messages.success(request, 'Default address updated successfully!')
    return redirect('store:profile')

# ==================== WISHLIST ====================

@login_required
def wishlist(request):
    wishlist_items = Wishlist.objects.filter(user=request.user).select_related(
        'product', 'variant'
    ).prefetch_related('product__images').order_by('-added_at')
    return render(request, 'store/wishlist.html', {'wishlist_items': wishlist_items})

@login_required
@require_POST
def add_to_wishlist(request, product_id):
    try:
        data = json.loads(request.body) if request.content_type == 'application/json' else {}
        variant_id = data.get('variant_id')
        product = get_object_or_404(Product, id=product_id, is_active=True)
        variant = None
        if variant_id:
            variant = get_object_or_404(ProductVariant, id=variant_id, product=product)
        _, created = Wishlist.objects.get_or_create(user=request.user, product=product, variant=variant)
        wishlist_count = Wishlist.objects.filter(user=request.user).count()
        message = f"{product.title} added to wishlist" if created else f"{product.title} is already in your wishlist"
        return JsonResponse({
            'success': True,
            'message': message,
            'in_wishlist': True,
            'wishlist_count': wishlist_count
        })
    except Product.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Product not found'}, status=404)
    except Exception as e:
        logger.error(f"Error adding to wishlist: {e}")
        return JsonResponse({'success': False, 'error': str(e)}, status=500)

@login_required
@require_POST
def remove_from_wishlist(request, product_id):
    try:
        data = json.loads(request.body) if request.content_type == 'application/json' else {}
        variant_id = data.get('variant_id')
        qs = Wishlist.objects.filter(user=request.user, product_id=product_id)
        if variant_id:
            qs = qs.filter(variant_id=variant_id)
        item = qs.first()
        if not item:
            return JsonResponse({'success': False, 'error': 'Item not in wishlist'}, status=404)
        item.delete()
        wishlist_count = Wishlist.objects.filter(user=request.user).count()
        return JsonResponse({'success': True, 'message': 'Removed from wishlist', 'wishlist_count': wishlist_count})
    except Exception as e:
        logger.error(f"Error removing from wishlist: {e}")
        return JsonResponse({'success': False, 'error': str(e)}, status=500)

@login_required
def get_wishlist_count(request):
    count = Wishlist.objects.filter(user=request.user).count()
    return JsonResponse({'count': count})

@login_required
@require_POST
def remove_from_wishlist_api(request, product_id):
    return remove_from_wishlist(request, product_id)

@login_required
@require_POST
def move_to_cart(request, item_id):
    try:
        wishlist_item = Wishlist.objects.select_related('product', 'variant').get(id=item_id, user=request.user)
        with transaction.atomic():
            if wishlist_item.variant:
                available_qty = wishlist_item.variant.quantity
                unit_price = wishlist_item.product.price + wishlist_item.variant.price_adjustment
                if wishlist_item.product.is_discount_active():
                    unit_price *= (1 - (wishlist_item.product.discount / 100))
            else:
                available_qty = wishlist_item.product.available_quantity
                unit_price = wishlist_item.product.discounted_price

            if available_qty < 1:
                return JsonResponse({'success': False, 'error': 'Item is out of stock'})

            cart_item, _ = Cart.objects.get_or_create(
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

            if wishlist_item.variant:
                wishlist_item.variant.quantity -= 1
                wishlist_item.variant.save()
            else:
                wishlist_item.product.reserve_stock(1)

            wishlist_item.delete()
        return JsonResponse({'success': True, 'message': 'Item moved to cart'})
    except Wishlist.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Item not found'})

@login_required
@require_POST
def batch_check_wishlist(request):
    try:
        data = json.loads(request.body)
        product_ids = data.get('product_ids', [])
        wishlist_status = {}
        if product_ids:
            wishlist_items = Wishlist.objects.filter(
                user=request.user, product_id__in=product_ids
            ).values_list('product_id', flat=True)
            wishlist_status = {str(pid): pid in wishlist_items for pid in product_ids}
        return JsonResponse({'success': True, 'wishlist_status': wishlist_status})
    except Exception as e:
        logger.error(f"Error in batch_check_wishlist: {e}")
        return JsonResponse({'error': str(e)}, status=500)

@login_required
@require_POST
def clear_all_wishlist(request):
    try:
        with transaction.atomic():
            count = Wishlist.objects.filter(user=request.user).count()
            Wishlist.objects.filter(user=request.user).delete()
            return JsonResponse({'success': True, 'message': f'Cleared {count} items', 'count': count})
    except Exception as e:
        logger.error(f"Error clearing wishlist: {e}")
        return JsonResponse({'success': False, 'error': 'Failed to clear wishlist'}, status=500)

# ==================== REVIEWS ====================

@login_required
def add_review(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    has_purchased = Order.objects.filter(
        user=request.user, status='delivered', orderitem__product=product
    ).exists()
    if not has_purchased:
        messages.error(request, "You can only review products you have purchased.")
        return redirect('store:product_detail', slug=product.slug)

    if ProductReview.objects.filter(user=request.user, product=product).exists():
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
    return render(request, 'store/add_review.html', {'form': form, 'product': product})

@login_required
def mark_review_helpful(request, review_id):
    try:
        data = json.loads(request.body) if request.content_type == 'application/json' else {}
        is_helpful = data.get('is_helpful', True)
        review = get_object_or_404(ProductReview, id=review_id)
        vote, created = ReviewHelpful.objects.get_or_create(
            review=review, user=request.user, defaults={'is_helpful': is_helpful}
        )
        if not created and vote.is_helpful != is_helpful:
            vote.is_helpful = is_helpful
            vote.save()
            if is_helpful:
                review.helpful_count += 1
                review.not_helpful_count -= 1
            else:
                review.helpful_count -= 1
                review.not_helpful_count += 1
        elif created:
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

# ==================== PROMO CODES ====================

@login_required
@require_POST
def apply_promo(request):
    try:
        data = json.loads(request.body)
        code = data.get('promo_code', '').strip().upper()
        promo = PromoCode.objects.get(code=code, is_active=True,
                                      valid_from__lte=timezone.now(),
                                      valid_to__gte=timezone.now())
        cart_items = Cart.objects.filter(user=request.user)
        if not cart_items.exists():
            return JsonResponse({'success': False, 'error': 'Your cart is empty'})
        subtotal = sum(item.unit_price * item.quantity for item in cart_items)
        if promo.minimum_order and subtotal < promo.minimum_order:
            return JsonResponse({'success': False, 'error': f'Minimum order of {promo.minimum_order} RWF required'})
        if promo.max_uses_per_user:
            used = PromoCodeUsage.objects.filter(promo_code=promo, user=request.user).count()
            if used >= promo.max_uses_per_user:
                return JsonResponse({'success': False, 'error': 'You have already used this promo code'})
        request.session['applied_promo'] = {
            'code': promo.code,
            'discount_type': promo.discount_type,
            'discount_value': str(promo.discount_value),
            'minimum_order': str(promo.minimum_order) if promo.minimum_order else None
        }
        cart_data = calculate_cart_totals(cart_items, request)
        return JsonResponse({
            'success': True,
            'message': f'Promo code {code} applied successfully!',
            'discount': str(cart_data['promo_discount']),
            'new_total': str(cart_data['grand_total'])
        })
    except PromoCode.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Invalid or expired promo code'})
    except Exception as e:
        logger.error(f"Error applying promo: {e}")
        return JsonResponse({'success': False, 'error': str(e)})

@login_required
def remove_promo(request):
    if 'applied_promo' in request.session:
        del request.session['applied_promo']
        cart_items = Cart.objects.filter(user=request.user)
        cart_data = calculate_cart_totals(cart_items, request)
        return JsonResponse({'success': True, 'message': 'Promo code removed', 'new_total': str(cart_data['grand_total'])})
    return JsonResponse({'success': False, 'error': 'No promo code applied'})

# ==================== NOTIFICATIONS ====================

@login_required
def notifications(request):
    notifications_list = Notification.objects.filter(user=request.user).order_by('-created_at')
    paginator = Paginator(notifications_list, 20)
    page = request.GET.get('page', 1)
    try:
        notifications_page = paginator.page(page)
    except (PageNotAnInteger, EmptyPage):
        notifications_page = paginator.page(1) if page.isdigit() else paginator.page(paginator.num_pages)

    if request.GET.get('mark_read'):
        Notification.objects.filter(user=request.user, is_read=False).update(is_read=True, read_at=timezone.now())
        return redirect('store:notifications')

    unread_count = notifications_list.filter(is_read=False).count()
    context = {'notifications': notifications_page, 'unread_count': unread_count}
    return render(request, 'store/notifications.html', context)

@login_required
def mark_notification_read(request, notification_id):
    notification = get_object_or_404(Notification, id=notification_id, user=request.user)
    notification.mark_as_read()
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'success': True})
    return redirect(notification.link or 'store:notifications')

@login_required
def mark_all_notifications_read(request):
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True, read_at=timezone.now())
    messages.success(request, 'All notifications marked as read')
    return redirect('store:notifications')

# ==================== API ENDPOINTS ====================

@login_required
def get_cart_count_api(request):
    return JsonResponse({'count': Cart.objects.filter(user=request.user).count()})

@login_required
def get_wishlist_count_api(request):
    return JsonResponse({'count': Wishlist.objects.filter(user=request.user).count()})

@login_required
def get_notification_count_api(request):
    return JsonResponse({'count': Notification.objects.filter(user=request.user, is_read=False).count()})

@login_required
def get_pending_orders(request):
    orders = Order.objects.filter(user=request.user, status__in=['pending', 'processing', 'confirmed']).order_by('-created_at')
    data = [{
        'id': o.id,
        'order_id': o.order_id,
        'status': o.status,
        'total_amount': float(o.total_amount),
        'created_at': o.created_at.isoformat(),
        'items_count': o.orderitem_set.count(),
        'status_display': o.get_status_display()
    } for o in orders]
    return JsonResponse({'orders': data, 'count': len(data)})

@login_required
def get_order_status_updates(request):
    recent = Order.objects.filter(
        user=request.user,
        updated_at__gte=timezone.now() - timedelta(hours=24)
    ).order_by('-updated_at')
    updates = [{
        'order_id': o.id,
        'order_number': o.order_id,
        'status': o.status,
        'status_display': o.get_status_display(),
        'updated_at': o.updated_at.isoformat(),
        'message': f"Order #{o.order_id} is now {o.get_status_display().lower()}"
    } for o in recent]
    return JsonResponse({'updates': updates})

@login_required
def get_cart_status(request):
    items = Cart.objects.filter(user=request.user)
    total = sum((item.product.discounted_price or item.product.price) * item.quantity for item in items)
    return JsonResponse({'cart_count': items.count(), 'cart_total': float(total)})

@login_required
def check_profile_completeness(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    missing = []
    if not profile.phone:
        missing.append('phone_number')
    if not profile.address:
        missing.append('address')
    if not profile.city:
        missing.append('city')
    if not profile.country:
        missing.append('country')
    if not profile.profile_picture:
        missing.append('profile_picture')
    if not request.user.email:
        missing.append('email')
    total = 6
    complete = len(missing) == 0
    percent = ((total - len(missing)) * 100) // total if total else 0
    return JsonResponse({
        'is_complete': complete,
        'missing_fields': missing,
        'completion_percentage': percent
    })

@login_required
def get_recent_orders(request):
    orders = Order.objects.filter(user=request.user).order_by('-created_at')[:10]
    data = [{
        'id': o.id,
        'order_id': o.order_id,
        'status': o.status,
        'total_amount': float(o.total_amount),
        'created_at': o.created_at.isoformat(),
        'updated_at': o.updated_at.isoformat(),
        'items_count': o.orderitem_set.count()
    } for o in orders]
    return JsonResponse(data, safe=False)

@login_required
def get_wishlist_price_changes(request):
    items = Wishlist.objects.filter(user=request.user).select_related('product')
    changes = []
    for item in items:
        product = item.product
        if product.is_discount_active():
            changes.append({
                'product_id': product.id,
                'product_title': product.title,
                'current_price': float(product.discounted_price),
                'original_price': float(product.price),
                'discount_percentage': product.discount,
                'image_url': product.images.first().image.url if product.images.first() else None
            })
    return JsonResponse(changes, safe=False)

@login_required
def get_active_flash_sales(request):
    now = timezone.now()
    products = Product.objects.filter(
        is_active=True, discount__gt=0,
        discount_start__lte=now, discount_end__gte=now
    )[:5]
    sales = [{
        'id': p.id,
        'title': p.title,
        'message': f"🔥 Flash Sale! {p.title} - {p.discount}% off!",
        'discount': p.discount,
        'start_time': p.discount_start.isoformat() if p.discount_start else now.isoformat(),
        'end_time': p.discount_end.isoformat() if p.discount_end else (now + timedelta(days=1)).isoformat(),
        'action': f'/product/{p.slug}/',
        'action_text': 'Shop Now'
    } for p in products]
    return JsonResponse(sales, safe=False)

@login_required
def get_notifications_api(request):
    notifs = Notification.objects.filter(user=request.user).order_by('-created_at')[:50]
    data = [{
        'id': n.id,
        'title': n.title,
        'message': n.message,
        'type': n.notification_type,
        'is_read': n.is_read,
        'time': n.created_at.isoformat(),
        'action': n.link,
        'action_text': 'View Details' if n.link else None
    } for n in notifs]
    return JsonResponse({'notifications': data})

@login_required
def mark_all_notifications_read_api(request):
    count = Notification.objects.filter(user=request.user, is_read=False).update(is_read=True, read_at=timezone.now())
    return JsonResponse({'success': True, 'message': f'Marked {count} notifications as read'})

@login_required
def mark_notification_read_api(request, notification_id):
    try:
        notif = Notification.objects.get(id=notification_id, user=request.user)
        notif.is_read = True
        notif.read_at = timezone.now()
        notif.save()
        return JsonResponse({'success': True, 'message': 'Notification marked as read'})
    except Notification.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Notification not found'}, status=404)

# ==================== QUICK ACTIONS ====================

@login_required
def quick_add_to_cart(request, product_id):
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Method not allowed'}, status=405)

    try:
        if request.content_type == 'application/json':
            data = json.loads(request.body)
            quantity = int(data.get('quantity', 1))
        else:
            quantity = int(request.POST.get('quantity', 1))

        product = get_object_or_404(Product, id=product_id, is_active=True)
        if not product.in_stock or product.quantity < quantity:
            return JsonResponse({'success': False, 'error': 'Out of stock or insufficient quantity'}, status=400)

        with transaction.atomic():
            if product.discount and product.discount > 0:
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
                if product.quantity < (cart_item.quantity + quantity):
                    return JsonResponse({'success': False, 'error': f'Not enough stock. Only {product.quantity} available'}, status=400)
                cart_item.quantity += quantity
                cart_item.unit_price = unit_price
                cart_item.reserved_until = timezone.now() + timedelta(minutes=30)
                cart_item.save()

            product.quantity -= quantity
            product.reserved_quantity = F('reserved_quantity') + quantity
            product.save()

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
        logger.error(f"Error in quick_add_to_cart: {e}", exc_info=True)
        return JsonResponse({'success': False, 'error': 'An error occurred'}, status=500)

@login_required
def quick_buy(request, product_id):
    try:
        product = get_object_or_404(Product, id=product_id, is_active=True)
        if not product.in_stock or product.quantity < 1:
            messages.error(request, f"{product.title} is out of stock.")
            return redirect('store:product_detail', slug=product.slug)

        with transaction.atomic():
            if product.discount and product.discount > 0:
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
                if product.quantity < (cart_item.quantity + 1):
                    messages.error(request, f"Not enough stock. Only {product.quantity} available.")
                    return redirect('store:product_detail', slug=product.slug)
                cart_item.quantity += 1
                cart_item.unit_price = unit_price
                cart_item.reserved_until = timezone.now() + timedelta(minutes=30)
                cart_item.save()
            product.quantity -= 1
            product.reserved_quantity = F('reserved_quantity') + 1
            product.save()
        return redirect('store:checkout')
    except Product.DoesNotExist:
        messages.error(request, 'Product not found')
        return redirect('store:home')
    except Exception as e:
        logger.error(f"Error in quick_buy: {e}", exc_info=True)
        messages.error(request, 'An error occurred. Please try again.')
        return redirect('store:product_detail', slug=product.slug)

@login_required
@require_http_methods(["POST"])
def update_preferences(request):
    try:
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        profile.email_notifications = request.POST.get('email_notifications') == 'on'
        profile.price_drop_alerts = request.POST.get('price_drop_alerts') == 'on'
        profile.newsletter_subscription = request.POST.get('newsletter') == 'on'
        profile.sms_notifications = request.POST.get('sms_notifications') == 'on'
        profile.save()
        return JsonResponse({'success': True, 'message': 'Preferences updated successfully'})
    except Exception as e:
        logger.error(f"Error updating preferences: {e}")
        return JsonResponse({'success': False, 'error': str(e)}, status=500)

@login_required
@require_http_methods(["POST"])
def remove_profile_picture(request):
    try:
        profile = request.user.userprofile
        if profile.profile_picture:
            profile.profile_picture.delete()
            profile.profile_picture = None
            profile.save()
        return JsonResponse({'success': True, 'message': 'Profile picture removed successfully'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)

@login_required
def save_for_later(request):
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
                saved, created = SavedForLater.objects.get_or_create(
                    user=request.user,
                    product=item.product,
                    variant=item.variant,
                    defaults={'quantity': item.quantity}
                )
                if not created:
                    saved.quantity += item.quantity
                    saved.save()
                if item.variant:
                    item.variant.quantity += item.quantity
                    item.variant.save()
                else:
                    item.product.quantity += item.quantity
                    item.product.reserved_quantity -= item.quantity
                    item.product.save()
                item.delete()
        return JsonResponse({'success': True, 'message': f'{len(cart_items)} item(s) saved for later'})
    except Exception as e:
        logger.error(f"Error saving items for later: {e}")
        return JsonResponse({'success': False, 'error': 'Failed to save items'})

@login_required
def move_to_wishlist(request, item_id):
    try:
        cart_item = Cart.objects.select_related('product', 'variant').get(id=item_id, user=request.user)
        with transaction.atomic():
            _, _ = Wishlist.objects.get_or_create(
                user=request.user,
                product=cart_item.product,
                variant=cart_item.variant
            )
            if cart_item.variant:
                cart_item.variant.quantity += cart_item.quantity
                cart_item.variant.save()
            else:
                cart_item.product.quantity += cart_item.quantity
                cart_item.product.reserved_quantity -= cart_item.quantity
                cart_item.product.save()
            cart_item.delete()
        return JsonResponse({'success': True, 'message': 'Item moved to wishlist'})
    except Cart.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Cart item not found'})

# ==================== MISC ====================

def about_us(request):
    return render(request, 'store/about-us-page.html', {
        'categories': Category.objects.filter(is_active=True),
        'version': getattr(settings, 'PROJECT_VERSION', '1.0')
    })

def system_status(request):
    try:
        connection.cursor()
        db_ok = True
        db_status = "Online"
    except:
        db_ok = False
        db_status = "Offline"
    try:
        stat = os.statvfs('/')
        free = stat.f_bavail * stat.f_frsize
        storage_ok = free > 500 * 1024 * 1024
        storage_status = "OK" if storage_ok else "Low"
        storage_free = f"{free / (1024**3):.2f} GB"
    except:
        storage_ok = False
        storage_status = "Error"
        storage_free = "Unknown"
    try:
        cache.set('health_check', 'ok', 5)
        cache.get('health_check')
        cache_ok = True
        cache_status = "Online"
    except:
        cache_ok = False
        cache_status = "Offline"
    return JsonResponse({
        "status": "healthy" if all([db_ok, storage_ok, cache_ok]) else "degraded",
        "timestamp": timezone.now().isoformat(),
        "services": {
            "database": {"status": db_status, "ok": db_ok},
            "storage": {"status": storage_status, "ok": storage_ok, "free": storage_free},
            "cache": {"status": cache_status, "ok": cache_ok},
            "payment": {"status": "Connected", "ok": True},
            "api": {"status": "Running", "ok": True}
        }
    })

def api_product_detail(request, product_id):
    try:
        product = Product.objects.prefetch_related('images').get(id=product_id, is_active=True)
        images = [{'image': img.image.url} for img in product.images.all()]
        discount = 0
        if product.discounted_price and product.discounted_price < product.price:
            discount = round(((product.price - product.discounted_price) / product.price) * 100)
        data = {
            'id': product.id,
            'title': product.title,
            'description': product.description or '',
            'price': float(product.price),
            'discounted_price': float(product.discounted_price) if product.discounted_price else None,
            'quantity': product.quantity,
            'sku': product.sku or f'SKU-{product.id}',
            'category_name': product.category.name if product.category else 'Uncategorized',
            'created_at': product.created.strftime('%Y-%m-%d') if hasattr(product, 'created') else None,
            'images': images,
            'discount_percentage': discount,
            'in_stock': product.in_stock,
            'rating': float(product.get_average_rating()),
        }
        return JsonResponse(data)
    except Product.DoesNotExist:
        return JsonResponse({'error': 'Product not found'}, status=404)
    except Exception as e:
        logger.error(f"Error in api_product_detail: {e}", exc_info=True)
        return JsonResponse({'error': str(e)}, status=500)

def test_api_product_detail(request, product_id):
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

def test_email(request):
    if not settings.DEBUG:
        return HttpResponse('Not available in production', status=404)
    try:
        send_mail('Test Email', 'This is a test email from your store.',
                  settings.DEFAULT_FROM_EMAIL,
                  [request.user.email if request.user.is_authenticated else 'test@example.com'],
                  fail_silently=False)
        return HttpResponse('Email sent successfully!')
    except Exception as e:
        return HttpResponse(f'Error: {str(e)}')

def test_payment(request):
    if settings.DEBUG:
        return render(request, 'store/test_payment.html')
    return HttpResponse('Not available in production', status=404)

def addresses(request):
    context = {
        'coming_soon': True,
        'addresses': [],
    }
    return render(request, 'store/addresses.html', context)

def ajax_add_to_cart(request):
    return add_to_cart(request, request.POST.get('product_id') or json.loads(request.body).get('product_id'))

# ==================== HELPER (already defined above) ====================

# Note: All helper functions (cleanup_expired_cart_items, calculate_cart_totals, etc.)
# are already defined at the top of this file.