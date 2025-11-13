from django.urls import path
from . import views

urlpatterns = [
    # Homepage
    path('', views.home, name='home'),

    # Categories
    path('category/<int:pk>/', views.category_room, name='category_room'),

    # Cart
    path('cart/<int:pk>/', views.cart_basket, name='cart-basket'),
    path('add-to-cart/<int:product_id>/', views.add_to_cart, name='add-to-cart'),
    path('my-cart/', views.my_cart, name='cart'),
    path('del-cart/<int:pk>/', views.del_cart, name='del-cart'),

    # Orders
    path('orders/', views.order_list, name='order-list'),
    path('order/<int:order_id>/', views.order_detail, name='order-detail'),
    path('order/<int:order_id>/cancel/', views.cancel_order, name='cancel-order'),

    # Checkout & Payment Flow
    path('checkout/', views.checkout, name='checkout'),
    path('initiate-payment/<int:order_id>/', views.initiate_payment, name='initiate-payment'),
    # path('payment-success/<int:order_id>/', views.payment_success, name='payment-success'),
    # path('payment-failed/<int:order_id>/', views.payment_failed, name='payment-failed'),
    # profile
    path('profile/', views.user_profile, name="profile"),
    # search
    path('search/', views.search, name='search'),
    # about
    path('about', views.about_us, name = 'about-us'),
    
]
