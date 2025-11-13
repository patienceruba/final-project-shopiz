from django.contrib import admin
from .models import Category, Product, Cart, ProductImage, OrderItem, Order, UserProfile


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'phone', 'profile_thumbnail']

    def profile_thumbnail(self, obj):
        if obj.profile_picture:
            return f'<img src="{obj.profile_picture.url}" width="50" height="50" style="object-fit: cover; border-radius:50%;" />'
        return "No Image"
    profile_thumbnail.allow_tags = True
    profile_thumbnail.short_description = "Profile Image"

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug']
    prepopulated_fields = {'slug': ('name',)}

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ['title', 'category', 'price', 'in_stock', 'created', 'updated']
    list_filter = ['in_stock', 'is_active']
    list_editable = ['price', 'in_stock']
    prepopulated_fields = {'slug': ('title',)}


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ['id', 'product']

@admin.register(ProductImage)
class CartAdmin(admin.ModelAdmin):
    list_display = ['id', 'image']



@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'created_at', 'status']
    # Optionally, show products inline (recommended)
    inlines = []

@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ['id', 'order', 'product', 'quantity']

