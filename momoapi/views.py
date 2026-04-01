import os, json, uuid, base64, requests, certifi, re
from dotenv import load_dotenv
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse, HttpResponseBadRequest
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from .models import Transaction
from .forms import PaymentForm
from store.models import Order, Cart, OrderItem
from store.models import Product
from django.db import transaction
from django.views.decorators.http import require_POST

load_dotenv()

MOMO_API_USER_ID = os.getenv("MOMO_API_USER_ID")
MOMO_API_KEY = os.getenv("MOMO_API_KEY")
MOMO_PRIMARY_KEY = os.getenv("MOMO_PRIMARY_KEY")
MOMO_CALLBACK_URL = os.getenv("MOMO_CALLBACK_URL")
MOMO_BASE_URL = os.getenv("MOMO_BASE_URL")

# ---------------------- Helpers ----------------------

def normalize_rwanda_number(number: str) -> str:
    """Normalize Rwandan phone number to international format"""
    if not number:
        return ''
    
    # Remove spaces, dashes, and other separators
    number = re.sub(r'[\s\-\(\)]+', '', number.strip())
    # Remove any non-digit characters
    number = re.sub(r'\D', '', number)
    
    if not number:
        return ''
    
    # Handle different formats
    if number.startswith('0') and len(number) == 10:
        # Local format: 0788888888 -> 250788888888
        return '250' + number[1:]
    elif number.startswith('250') and len(number) == 12:
        # Already in international format: 250788888888
        return number
    elif number.startswith('+250') and len(number) == 13:
        # Format with plus: +250788888888 -> 250788888888
        return number[1:]
    elif len(number) == 9:
        # Short format: 788888888 -> 250788888888
        return '250' + number
    else:
        return number


def generate_access_token() -> str:
    """Generate access token for MTN Momo API"""
    credentials = f"{MOMO_API_USER_ID}:{MOMO_API_KEY}"
    encoded_credentials = base64.b64encode(credentials.encode()).decode()
    headers = {
        "Authorization": f"Basic {encoded_credentials}",
        "Ocp-Apim-Subscription-Key": MOMO_PRIMARY_KEY,
    }
    try:
        response = requests.post(
            f"{MOMO_BASE_URL}/token/",
            headers=headers,
            verify=certifi.where(),
            timeout=30
        )
        response.raise_for_status()
        return response.json()["access_token"]
    except requests.exceptions.RequestException as e:
        print(f"Error generating token: {e}")
        raise


def initiate_payment_request(phone_number: str, amount: float, external_id: str, order_id: int) -> dict:
    """Initiate payment request to MTN Momo API"""
    token = generate_access_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "X-Reference-Id": external_id,
        "X-Target-Environment": "sandbox",
        "Ocp-Apim-Subscription-Key": MOMO_PRIMARY_KEY,
        "Content-Type": "application/json",
    }
    
    # Create callback URL with order ID
    callback_url = f"{MOMO_CALLBACK_URL}?order_id={order_id}"
    
    payload = {
        "amount": str(amount),
        "currency": "EUR",
        "externalId": external_id,
        "payer": {"partyIdType": "MSISDN", "partyId": phone_number},
        "payerMessage": f"Payment for Order #{order_id}",
        "payeeNote": "ShopiZ Payment",
        "callbackUrl": callback_url,
    }
    
    try:
        response = requests.post(
            f"{MOMO_BASE_URL}/v1_0/requesttopay",
            json=payload,
            headers=headers,
            verify=certifi.where(),
            timeout=30
        )
        response.raise_for_status()
        return {"status": "pending", "message": "Payment request sent"}
    except requests.exceptions.RequestException as e:
        print(f"Payment initiation error: {e}")
        raise


def check_payment_status(external_id: str) -> dict:
    """Check payment status from MTN Momo API"""
    try:
        token = generate_access_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "Ocp-Apim-Subscription-Key": MOMO_PRIMARY_KEY,
            "X-Target-Environment": "sandbox",
        }
        response = requests.get(
            f"{MOMO_BASE_URL}/v1_0/requesttopay/{external_id}",
            headers=headers,
            verify=certifi.where(),
            timeout=30
        )
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"Error checking payment status: {e}")
        return {"status": "error", "message": str(e)}


# ---------------------- Views ----------------------

@login_required
def payment_view(request):
    """Main payment view - handles payment form and initiation"""
    order_id = request.GET.get('order_id') or request.POST.get('order_id')
    
    if not order_id:
        messages.error(request, "No order specified for payment.")
        return redirect('store:cart')
    
    order = get_object_or_404(Order, id=order_id, user=request.user)
    
    # Calculate total amount
    order_items = order.orderitem_set.all()
    total_amount = sum(item.product.price * item.quantity for item in order_items)
    
    if request.method == "POST":
        form = PaymentForm(request.POST)
        
        if form.is_valid():
            try:
                # Get and normalize phone number
                raw_phone = form.cleaned_data["phone_number"]
                
                if not raw_phone:
                    messages.error(request, "Phone number is required.")
                    return redirect('payment_view', order_id=order.id)
                
                normalized_phone = normalize_rwanda_number(raw_phone)
                
                if not normalized_phone:
                    messages.error(request, "Invalid phone number format. Please use a valid Rwandan number.")
                    return redirect('payment_view', order_id=order.id)
                
                # Generate unique external ID
                external_id = str(uuid.uuid4()).replace('-', '')
                
                # Create transaction record with the actual phone number
                transaction_obj = Transaction.objects.create(
                    order=order,
                    user=request.user,
                    amount=total_amount,
                    phone_number=normalized_phone,  # Save the normalized phone number
                    status="pending",
                    external_id=external_id,
                )
                
                # Initiate payment with MTN Momo API
                try:
                    initiate_payment_request(
                        phone_number=normalized_phone,
                        amount=float(total_amount),
                        external_id=external_id,
                        order_id=order.id
                    )
                    
                    return render(request, "momoapi/pending.html", {
                        "transaction": transaction_obj,
                        "external_id": external_id,
                        "amount": total_amount,
                        "order": order,
                        "phone_number": normalized_phone
                    })
                    
                except Exception as api_error:
                    print(f"API Error: {api_error}")
                    transaction_obj.status = "failed"
                    transaction_obj.save()
                    messages.error(request, "Failed to initiate payment. Please try again.")
                    return redirect('payment_view', order_id=order.id)
                    
            except ValueError as ve:
                messages.error(request, str(ve))
                return redirect('payment_view', order_id=order.id)
            except Exception as e:
                print(f"Unexpected error: {e}")
                messages.error(request, "An error occurred. Please try again.")
                return redirect('payment_view', order_id=order.id)
        else:
            # Form has errors
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f"{field}: {error}")
    else:
        # Pre-fill phone number from user profile if available
        initial_data = {}
        if hasattr(request.user, 'userprofile') and request.user.userprofile.phone:
            initial_data["phone_number"] = request.user.userprofile.phone
        form = PaymentForm(initial=initial_data)
    
    return render(request, "momoapi/payment_form.html", {
        "form": form,
        "amount": total_amount,
        "order": order,
        "order_items": order_items
    })


@login_required
def payment_status_view(request, external_id):
    """Check payment status via API"""
    try:
        # Get transaction
        transaction_obj = get_object_or_404(Transaction, external_id=external_id, user=request.user)
        
        # Check status from API
        api_status = check_payment_status(external_id)
        
        # Update transaction status if needed
        if api_status.get('status') == 'SUCCESSFUL':
            transaction_obj.status = "successful"
            transaction_obj.save()
            
            # Update order status
            order = transaction_obj.order
            if order:
                order.status = "paid"
                order.save()
                
                # Clear cart
                Cart.objects.filter(user=request.user).delete()
            
        elif api_status.get('status') in ['FAILED', 'CANCELLED']:
            transaction_obj.status = "failed"
            transaction_obj.save()
        
        return JsonResponse({
            "status": transaction_obj.status,
            "api_response": api_status,
            "transaction_id": transaction_obj.id,
            "phone_number": transaction_obj.phone_number,
            "amount": str(transaction_obj.amount)
        })
        
    except Transaction.DoesNotExist:
        return JsonResponse({"error": "Transaction not found"}, status=404)
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=400)


@csrf_exempt
def payment_callback(request):
    """
    Handle callback from MTN Momo API
    This is called by MTN after payment is processed
    """
    if request.method == 'POST':
        try:
            # Get callback data
            callback_data = json.loads(request.body)
            print(f"Callback received: {callback_data}")
            
            # Extract data from callback
            external_id = callback_data.get('externalId')
            status = callback_data.get('status')
            
            if not external_id:
                return JsonResponse({"error": "No externalId in callback"}, status=400)
            
            # Get transaction
            try:
                transaction_obj = Transaction.objects.get(external_id=external_id)
            except Transaction.DoesNotExist:
                print(f"Transaction not found for external_id: {external_id}")
                return JsonResponse({"error": "Transaction not found"}, status=404)
            
            # Process based on status
            with transaction.atomic():
                if status == 'SUCCESSFUL':
                    # Update transaction
                    transaction_obj.status = "successful"
                    transaction_obj.save()
                    
                    # Update order
                    if transaction_obj.order:
                        order = transaction_obj.order
                        order.status = "paid"
                        order.save()
                        
                        # Clear cart
                        Cart.objects.filter(user=transaction_obj.user).delete()
                        
                        print(f"Payment successful for order #{order.id}")
                    
                elif status in ['FAILED', 'CANCELLED']:
                    # Update transaction
                    transaction_obj.status = "failed"
                    transaction_obj.save()
                    
                    # Update order
                    if transaction_obj.order:
                        order = transaction_obj.order
                        order.status = "cancelled"
                        order.save()
                        
                        # Restore stock
                        order_items = order.orderitem_set.select_related('product').all()
                        for item in order_items:
                            product = Product.objects.select_for_update().get(id=item.product.id)
                            product.quantity += item.quantity
                            product.in_stock = product.quantity > 0
                            product.save()
                        
                        print(f"Payment failed for order #{order.id}")
            
            return JsonResponse({"status": "ok", "transaction_status": transaction_obj.status})
            
        except json.JSONDecodeError:
            print("Invalid JSON in callback")
            return JsonResponse({"error": "Invalid JSON"}, status=400)
        except Exception as e:
            print(f"Error processing callback: {e}")
            return JsonResponse({"error": str(e)}, status=500)
    
    # Handle GET requests (for debugging/simulated callbacks)
    order_id = request.GET.get('order_id')
    status = request.GET.get('status')
    
    if order_id and status:
        try:
            order = Order.objects.get(id=order_id)
            with transaction.atomic():
                # Find the transaction for this order
                transaction_obj = Transaction.objects.filter(order=order).first()
                
                if status == "successful":
                    if transaction_obj:
                        transaction_obj.status = "successful"
                        transaction_obj.save()
                    
                    order.status = "paid"
                    order.save()
                    
                    # Clear cart
                    Cart.objects.filter(user=order.user).delete()
                    
                    messages.success(request, "Payment completed successfully!")
                    
                elif status in ["failed", "canceled"]:
                    if transaction_obj:
                        transaction_obj.status = "failed"
                        transaction_obj.save()
                    
                    order.status = "cancelled"
                    order.save()
                    
                    # Restore stock
                    order_items = order.orderitem_set.select_related('product').all()
                    for item in order_items:
                        product = Product.objects.select_for_update().get(id=item.product.id)
                        product.quantity += item.quantity
                        product.in_stock = product.quantity > 0
                        product.save()
                    
                    messages.error(request, "Payment failed. Please try again.")
            
            return redirect('order-detail', order_id=order.id)
            
        except Order.DoesNotExist:
            return JsonResponse({"error": "Order not found"}, status=404)
    
    return JsonResponse({"error": "Invalid request"}, status=400)


@login_required
def payment_retry(request, transaction_id):
    """Retry a failed payment"""
    transaction_obj = get_object_or_404(Transaction, id=transaction_id, user=request.user)
    
    if transaction_obj.status != 'failed':
        messages.info(request, "This transaction cannot be retried.")
        return redirect('order-detail', order_id=transaction_obj.order.id)
    
    try:
        # Re-initiate payment
        initiate_payment_request(
            phone_number=transaction_obj.phone_number,
            amount=float(transaction_obj.amount),
            external_id=transaction_obj.external_id,
            order_id=transaction_obj.order.id
        )
        
        transaction_obj.status = "pending"
        transaction_obj.save()
        
        messages.success(request, f"Payment retry initiated. Please check your phone {transaction_obj.phone_number}.")
        
    except Exception as e:
        messages.error(request, f"Failed to retry payment: {str(e)}")
    
    return redirect('payment_status', external_id=transaction_obj.external_id)


@login_required
def payment_pending(request, transaction_id):
    """Show pending payment page with auto-refresh"""
    transaction_obj = get_object_or_404(Transaction, id=transaction_id, user=request.user)
    
    context = {
        'transaction': transaction_obj,
        'order': transaction_obj.order,
        'phone_number': transaction_obj.phone_number,
        'amount': transaction_obj.amount,
        'external_id': transaction_obj.external_id
    }
    
    return render(request, "momoapi/pending.html", context)