from django.urls import path
from . import views

app_name = 'momoapi'

urlpatterns = [
    # Payment form / initiation (POST triggers MoMo request)
    path('', views.payment_view, name='momo_payment'),

    # Check the status of a MoMo payment
    path('payment-status/<str:external_id>/', views.payment_status_view, name='payment-status'),

    # Callback URL for MoMo notifications (sandbox ignores callback, production uses this)
    path('callback/', views.payment_callback, name='callback'),
]