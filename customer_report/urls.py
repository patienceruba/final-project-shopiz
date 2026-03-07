from django.urls import path
from . import views

urlpatterns = [
    path('order-history/', views.order_history, name='order_history'),
    path('track-order/<int:order_id>/', views.track_order, name='track_order'),
    path('orders/<int:order_id>/cancel/', views.cancel_order, name='cancel_order'),
    path('orders/<int:order_id>/invoice/', views.download_invoice, name='download_invoice'),
    path('orders/<int:order_id>/details/', views.order_details_json, name='order_details_json'),
    path('create-order/', views.create_order_from_cart, name='create_order'),
]