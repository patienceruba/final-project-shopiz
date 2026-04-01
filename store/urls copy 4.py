from django.urls import path
from . import views

app_name = 'store'  # Add app_name for namespacing

urlpatterns = [
    # Homepage
    path('', views.home, name='home'),

    # Categories
    path('category/<int:pk>/', views.category_room, name='category_room'),
    path('category/<str:category_id>/products/', views.category_products, name='category_products'),

    # Cart Management
    path('cart/<int:pk>/', views.cart_basket, name='cart-basket'),
    path('add-to-cart/<int:product_id>/', views.add_to_cart, name='add-to-cart'),
    path('my-cart/', views.my_cart, name='cart'),
    path('del-cart/<int:pk>/', views.del_cart, name='del-cart'),
    path('clear-cart/', views.clear_cart, name='clear-cart'),
    
    # Advanced Cart Operations (AJAX)
    path('cart/update/<int:item_id>/', views.update_cart_item, name='update-cart-item'),
    path('cart/remove/<int:item_id>/', views.remove_cart_item, name='remove-cart-item'),
    path('cart/move-to-wishlist/<int:item_id>/', views.move_to_wishlist, name='move-to-wishlist'),
    path('cart/save-for-later/', views.save_for_later, name='save-for-later'),

    # Products
    path('products/', views.all_products, name='all_products'),
    path('products/search/', views.search_products, name='search_products'),
    path('product/<str:slug>/', views.product_detail, name='product_detail'),
    path('product/<int:product_id>/quick-view/', views.quick_view, name='quick_view'),
    
    # Product Reviews
    path('product/<int:product_id>/review/', views.add_review, name='add-review'),
    path('review/<int:review_id>/helpful/', views.mark_review_helpful, name='mark-review-helpful'),

    # Search & Filtering
    path('search/', views.search, name='search'),
    path('search/suggestions/', views.search_suggestions, name='search-suggestions'),
    path('products/filter/', views.filter_products, name='filter-products'),
    # addresses
    path('addresses/', views.addresses, name='addresses'),
    # Wishlist
    # path('wishlist/batch-check/', views.batch_check_wishlist, name='batch-check-wishlist'),
    # path('wishlist/', views.wishlist, name='wishlist'),
    # path('wishlist/add/<int:product_id>/', views.add_to_wishlist, name='add-to-wishlist'),
    # path('wishlist/remove/<int:item_id>/', views.remove_from_wishlist_api, name='remove-from-wishlist'),
    # path('wishlist/move-to-cart/<int:item_id>/', views.move_to_cart, name='move-to-cart'),
    # path('api/wishlist/count/', views.get_wishlist_count, name='wishlist-count'),
    # Wishlist
    path('wishlist/batch-check/', views.batch_check_wishlist, name='batch-check-wishlist'),
    path('wishlist/', views.wishlist, name='wishlist'),
    path('wishlist/add/<int:product_id>/', views.add_to_wishlist, name='add-to-wishlist'),
    path('wishlist/remove/<int:product_id>/', views.remove_from_wishlist_api, name='remove-from-wishlist'),
    path('wishlist/move-to-cart/<int:item_id>/', views.move_to_cart, name='move-to-cart'),
    path('wishlist/clear-all/', views.clear_all_wishlist, name='clear-all-wishlist'), 
    path('api/wishlist/count/', views.get_wishlist_count, name='wishlist-count'),

    # Orders
    path('orders/', views.order_list, name='order-list'),
    path('order/<int:order_id>/', views.order_detail, name='order-detail'),
    path('orders/<int:order_id>/cancel/', views.cancel_order, name='cancel-order'),
    path('order/<int:order_id>/confirmation/', views.order_confirmation, name='order-confirmation'),

    # Checkout & Payment Flow
    path('checkout/', views.checkout, name='checkout'),
    path('initiate-payment/<int:order_id>/', views.initiate_payment, name='initiate-payment'),
    path('payment/success/', views.payment_success, name='payment-success'),
    path('payment/cancel/', views.payment_cancel, name='payment-cancel'),
    path('payment/webhook/', views.payment_webhook, name='payment-webhook'),

    # Promo Codes
    path('apply-promo/', views.apply_promo, name='apply-promo'),
    path('remove-promo/', views.remove_promo, name='remove-promo'),

    # Profile & Account
    path('profile/', views.user_profile, name="profile"),
    path('profile/edit/', views.edit_profile, name='edit-profile'),
    path('profile/addresses/', views.address_list, name='address-list'),
    path('profile/address/add/', views.add_address, name='add-address'),
    path('profile/address/<int:address_id>/edit/', views.edit_address, name='edit-address'),
    path('profile/address/<int:address_id>/delete/', views.delete_address, name='delete-address'),
    path('profile/address/<int:address_id>/set-default/', views.set_default_address, name='set-default-address'),

    # Notifications
    path('notifications/', views.notifications, name='notifications'),
    path('notifications/<int:notification_id>/read/', views.mark_notification_read, name='mark-notification-read'),
    path('notifications/read-all/', views.mark_all_notifications_read, name='mark-all-notifications-read'),

    # About & Info
    path('about/', views.about_us, name='about-us'),

    # System Status
    path("system-status/", views.system_status, name="system-status"),

    # API Endpoints
    # path('api/product/<int:product_id>/', views.api_product_detail, name='api_product_detail'),
    path('api/cart/add/', views.ajax_add_to_cart, name='ajax_add_to_cart'),
    path('orders/<int:order_id>/details/', views.order_details_json, name='order-details-json'),
    path('api/product-detail/<int:product_id>/', views.api_product_detail, name='api-product-detail'),
    # Cart Count API (for header updates)
    path('api/cart/count/', views.get_cart_count_api, name='cart-count-api'),
    path('api/wishlist/count/', views.get_wishlist_count_api, name='wishlist-count-api'),
    path('api/notifications/count/', views.get_notification_count_api, name='notification-count-api'),

    # Quick Actions
    path('quick-add/<int:product_id>/', views.quick_add_to_cart, name='quick-add-to-cart'),
    path('quick-buy/<int:product_id>/', views.quick_buy, name='quick-buy'),
    # Notification and Pending Orders API endpoints
 
    path('api/profile/check-completeness/', views.check_profile_completeness, name='check_profile_completeness'),
    path('api/orders/pending/', views.get_pending_orders, name='get_pending_orders'),
    path('api/orders/recent/', views.get_recent_orders, name='get_recent_orders'),
    path('api/orders/status-updates/', views.get_order_status_updates, name='order_status_updates'),
    path('api/cart/status/', views.get_cart_status, name='cart_status'),
    path('api/notifications/', views.get_notifications_api, name='get_notifications_api'),
    path('api/notifications/mark-all-read/', views.mark_all_notifications_read_api, name='mark_all_read_api'),
    path('api/notifications/<int:notification_id>/read/', views.mark_notification_read_api, name='mark_read_api'),
    
    # Address URLs
    path('profile/addresses/', views.address_list, name='address-list'),
    path('profile/address/add/', views.add_address, name='add-address'),
    path('profile/address/<int:address_id>/edit/', views.edit_address, name='edit-address'),
    path('profile/address/<int:address_id>/delete/', views.delete_address, name='delete-address'),
    path('profile/address/<int:address_id>/set-default/', views.set_default_address, name='set-default-address'),
    path('profile/address/<int:address_id>/get/', views.get_address, name='get-address'),
]

# URL patterns that should only be available in development
from django.conf import settings
if settings.DEBUG:
    urlpatterns += [
        path('test-email/', views.test_email, name='test-email'),
        path('test-payment/', views.test_payment, name='test-payment'),
    ]