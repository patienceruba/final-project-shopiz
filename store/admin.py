from django.contrib import admin
from django.utils.html import format_html
from .models import (
    Category, Product, Cart, ProductImage,
    OrderItem, Order, UserProfile, Address,
    ProductVariant, ProductReview, ReviewHelpful,
    Wishlist, SavedForLater, PromoCode, PromoCodeUsage,
    OrderTracking, Transaction, UserSearch, Notification,
    WishlistShare
)

# ---------------------------
# UserProfile Admin
# ---------------------------
@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'phone', 'profile_thumbnail']

    def profile_thumbnail(self, obj):
        if obj.profile_picture:
            return format_html(
                '<img src="{}" width="50" height="50" style="object-fit: cover; border-radius:50%;" />',
                obj.profile_picture.url
            )
        return "No Image"
    profile_thumbnail.short_description = "Profile Image"

# ---------------------------
# Category Admin
# ---------------------------
@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug']
    prepopulated_fields = {'slug': ('name',)}

# ---------------------------
# Product Admin
# ---------------------------
@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ['title', 'category', 'price', 'in_stock', 'created', 'updated']
    list_filter = ['in_stock', 'is_active']
    list_editable = ['price', 'in_stock']
    prepopulated_fields = {'slug': ('title',)}

# ---------------------------
# Cart Admin
# ---------------------------
@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'product', 'quantity']

# ---------------------------
# ProductImage Admin
# ---------------------------
@admin.register(ProductImage)
class ProductImageAdmin(admin.ModelAdmin):
    list_display = ['id', 'product', 'image']

# ---------------------------
# Order and OrderItem Admin
# ---------------------------
class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'created_at', 'status']
    inlines = [OrderItemInline]

@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ['id', 'order', 'product', 'quantity']

# ---------------------------
# Address Admin
# ---------------------------
@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ['user', 'address_line1', 'city', 'postal_code', 'country']

# ---------------------------
# ProductVariant Admin
# ---------------------------
@admin.register(ProductVariant)
class ProductVariantAdmin(admin.ModelAdmin):
    list_display = ['product', 'price_adjustment', 'quantity']

# ---------------------------
# ProductReview Admin
# ---------------------------
@admin.register(ProductReview)
class ProductReviewAdmin(admin.ModelAdmin):
    list_display = ['product', 'user', 'rating', 'created_at']

# ---------------------------
# ReviewHelpful Admin
# ---------------------------
@admin.register(ReviewHelpful)
class ReviewHelpfulAdmin(admin.ModelAdmin):
    list_display = ['review', 'user', 'is_helpful']

# ---------------------------
# Wishlist Admin
# ---------------------------
@admin.register(Wishlist)
class WishlistAdmin(admin.ModelAdmin):
    list_display = ['user', 'product', 'added_at']

# ---------------------------
# SavedForLater Admin
# ---------------------------
@admin.register(SavedForLater)
class SavedForLaterAdmin(admin.ModelAdmin):
    list_display = ['user', 'product', 'saved_at']

# ---------------------------
# PromoCode Admin
# ---------------------------
@admin.register(PromoCode)
class PromoCodeAdmin(admin.ModelAdmin):
    list_display = ['code', 'description', 'valid_from', 'valid_to']

# ---------------------------
# PromoCodeUsage Admin
# ---------------------------
@admin.register(PromoCodeUsage)
class PromoCodeUsageAdmin(admin.ModelAdmin):
    list_display = ['promo_code', 'user', 'used_at']

# ---------------------------
# OrderTracking Admin
# ---------------------------
@admin.register(OrderTracking)
class OrderTrackingAdmin(admin.ModelAdmin):
    list_display = ['order', 'status', 'updated_at']

# ---------------------------
# Transaction Admin
# ---------------------------
@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ['order', 'transaction_id', 'amount', 'status', 'created_at']

# ---------------------------
# UserSearch Admin
# ---------------------------
@admin.register(UserSearch)
class UserSearchAdmin(admin.ModelAdmin):
    list_display = ['user', 'query', 'created_at']

# ---------------------------
# Notification Admin
# ---------------------------
@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ['user', 'title', 'is_read', 'created_at']

# ---------------------------
# WishlistShare Admin
# ---------------------------
@admin.register(WishlistShare)
class WishlistShareAdmin(admin.ModelAdmin):
    list_display = ['wishlist', 'shared_with_user', 'created_at']