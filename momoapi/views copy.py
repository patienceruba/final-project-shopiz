import os, json, uuid, base64, requests, certifi
from dotenv import load_dotenv
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse, HttpResponseBadRequest
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import Transaction
from .forms import PaymentForm
from store.models import Order, Cart
from django.db import transaction
from store.models import Product


load_dotenv()

MOMO_API_USER_ID = os.getenv("MOMO_API_USER_ID")
MOMO_API_KEY = os.getenv("MOMO_API_KEY")
MOMO_PRIMARY_KEY = os.getenv("MOMO_PRIMARY_KEY")
MOMO_CALLBACK_URL = os.getenv("MOMO_CALLBACK_URL")
MOMO_BASE_URL = os.getenv("MOMO_BASE_URL")


# ---------------------- Helpers ----------------------
def normalize_rwanda_number(number: str) -> str:
    number = number.replace(" ", "").replace("-", "")
    if number.startswith("0"):
        return "250" + number[1:]
    elif number.startswith("250"):
        return number
    else:
        raise ValueError("Invalid phone number format. Must start with 0 or 250.")


def generate_access_token() -> str:
    credentials = f"{MOMO_API_USER_ID}:{MOMO_API_KEY}"
    encoded_credentials = base64.b64encode(credentials.encode()).decode()
    headers = {
        "Authorization": f"Basic {encoded_credentials}",
        "Ocp-Apim-Subscription-Key": MOMO_PRIMARY_KEY,
    }
    response = requests.post(
        f"{MOMO_BASE_URL}/token/",
        headers=headers,
        verify=certifi.where(),
    )
    response.raise_for_status()
    return response.json()["access_token"]


def initiate_payment_request(phone_number: str, amount: float, external_id: str) -> dict:
    token = generate_access_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "X-Reference-Id": external_id,
        "X-Target-Environment": "sandbox",
        "Ocp-Apim-Subscription-Key": MOMO_PRIMARY_KEY,
        "Content-Type": "application/json",
    }
    payload = {
        "amount": str(amount),
        "currency": "EUR",
        "externalId": external_id,
        "payer": {"partyIdType": "MSISDN", "partyId": phone_number},
        "payerMessage": "Payment for goods",
        "payeeNote": "Payment for goods",
        "callbackUrl": MOMO_CALLBACK_URL,
    }
    response = requests.post(
        f"{MOMO_BASE_URL}/v1_0/requesttopay",
        json=payload,
        headers=headers,
        verify=certifi.where(),
    )
    response.raise_for_status()
    return response.json() if response.text else {"status": "Request Sent"}


# ---------------------- Views ----------------------
@login_required
def payment_view(request):
    order_id = request.GET.get('order_id')
    if not order_id:
        messages.error(request, "No order specified for payment.")
        return redirect('store:cart')

    order = get_object_or_404(Order, id=order_id, user=request.user)
    cart_items = order.orderitem_set.all()
    total_amount = sum(item.product.price * item.quantity for item in cart_items)

    if request.method == "POST":
        form = PaymentForm(request.POST)
        if form.is_valid():
            phone = normalize_rwanda_number(form.cleaned_data["phone_number"])
            external_id = str(uuid.uuid4())

            Transaction.objects.create(
                phone_number=phone,
                amount=total_amount,
                status="pending",
                external_id=external_id,
                user=request.user,
                order=order
            )

            initiate_payment_request(phone, total_amount, external_id)

            return render(request, "momoapi/pending.html", {
                "external_id": external_id,
                "amount": total_amount
            })
    else:
        form = PaymentForm(initial={"amount": total_amount})

    return render(request, "momoapi/payment_form.html", {
        "form": form,
        "amount": total_amount,
        "order": order
    })


def payment_status_view(request, external_id):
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
        )
        response.raise_for_status()
        return JsonResponse(response.json())
    except requests.HTTPError as he:
        return JsonResponse({"error": f"API Error: {he}"}, status=400)
    except Exception as e:
        return JsonResponse({"error": f"Unexpected Error: {e}"}, status=400)


@csrf_exempt
@login_required
def payment_callback(request):
    order_id = request.GET.get('order_id')
    status = request.GET.get('status')  # "successful", "failed", "canceled"

    order = get_object_or_404(Order, id=order_id, user=request.user)
    order_items = order.orderitem_set.select_related('product').all()

    with transaction.atomic():  # Ensure atomic updates
        if status == "successful":
            order.status = "completed"
            order.save()

            # Remove any related cart items
            Cart.objects.filter(user=request.user, product__in=[item.product for item in order_items]).delete()

        elif status in ["failed", "canceled"]:
            order.status = "canceled"
            order.save()

            # Restore stock safely
            for item in order_items:
                product = Product.objects.select_for_update().get(id=item.product.id)
                product.quantity += item.quantity
                product.in_stock = product.quantity > 0
                product.save()

            # Remove any related cart items (optional)
            Cart.objects.filter(user=request.user, product__in=[item.product for item in order_items]).delete()

    return redirect("order-detail", order_id=order.id)
