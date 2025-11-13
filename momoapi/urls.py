from django.urls import path
from . import views

app_name = 'momoapi'

urlpatterns = [
    path('', views.payment_view, name='payment'),
    path('payment-status/<str:external_id>/', views.payment_status_view, name='payment-status'),
    path('callback/', views.payment_callback, name='callback'),
]