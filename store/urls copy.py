from django.urls import path
from . import views

urlpatterns = [
    # Homepage
    path('', views.home, name='home'),

    # Categories
    path('category/<int:pk>/', views.category_room, name='category_room'),
    path('category/<str:category_id>/products/', views.category_products, name='category_products'),

    # Cart
    path('cart/<int:pk>/', views.cart_basket, name='cart-basket'),
    path('add-to-cart/<int:product_id>/', views.add_to_cart, name='add-to-cart'),
    path('my-cart/', views.my_cart, name='cart'),
    path('del-cart/<int:pk>/', views.del_cart, name='del-cart'),

    # Products
    path('products/', views.all_products, name='all_products'),
    path('products/search/', views.search_products, name='search_products'),
    path('product/<str:slug>/', views.product_detail, name='product_detail'),
    # path('product/<int:product_id>/quick-view/', views.quick_view, name='quick_view'),

    # Orders
    path('orders/', views.order_list, name='order-list'),
    path('order/<int:order_id>/', views.order_detail, name='order-detail'),
    # path('order/<int:order_id>/cancel/', views.cancel_order, name='cancel-order'),
    path('orders/<int:order_id>/cancel/', views.cancel_order, name='cancel-order'),

    # Checkout & Payment Flow
    path('checkout/', views.checkout, name='checkout'),
    path('initiate-payment/<int:order_id>/', views.initiate_payment, name='initiate-payment'),

    # Profile
    path('profile/', views.user_profile, name="profile"),
    
    # Search
    path('search/', views.search, name='search'),
    
    # About
    path('about/', views.about_us, name='about-us'),
    #promo 
    path('apply-promo/', views.apply_promo, name='apply-promo'),
    # clean cart
    # Cart
    path('clear-cart/', views.clear_cart, name='clear-cart'),
    path("system-status/", views.system_status, name="system-status"),
    # api's
    path('api/product/<int:product_id>/', views.api_product_detail, name='api_product_detail'),
    path('cart/add/<int:product_id>/', views.add_to_cart, name='add_to_cart'),
    path('api/cart/add/', views.ajax_add_to_cart, name='ajax_add_to_cart'),
    path('orders/<int:order_id>/details/', views.order_details_json, name='order-details-json'),
    path('quick-view/<int:product_id>/', views.quick_view, name='quick_view'),
    
   ]