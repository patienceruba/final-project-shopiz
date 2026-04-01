from django.db import models
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils.text import slugify
from django.utils import timezone
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db.models import Q, Sum
from django.db.models import Case, When, F, Value, IntegerField
import uuid
import hashlib
from decimal import Decimal
from django.conf import settings
from decimal import Decimal
import uuid
from django.conf import settings
from datetime import timedelta

User = get_user_model()

# ------------------------
# User Profile Enhancements
# ------------------------
class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    phone = models.CharField(max_length=15, blank=True, null=True)
    profile_picture = models.ImageField(upload_to='profile_pics/', blank=True, null=True)
    
    # New fields for enhanced user experience
    date_of_birth = models.DateField(null=True, blank=True)
    preferred_payment_method = models.CharField(max_length=20, blank=True, null=True)
    newsletter_subscription = models.BooleanField(default=False)
    loyalty_points = models.IntegerField(default=0)
    total_spent = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    last_active = models.DateTimeField(default=timezone.now)
    
    # Notification preferences
    email_notifications = models.BooleanField(default=True)
    sms_notifications = models.BooleanField(default=False)
    price_drop_alerts = models.BooleanField(default=True)
    back_in_stock_alerts = models.BooleanField(default=True)
    
    class Meta:
        indexes = [
            models.Index(fields=['user', 'loyalty_points']),
        ]

    def __str__(self):
        return f"{self.user.username}'s Profile"
    
    def add_loyalty_points(self, amount):
        """Add loyalty points based on purchase amount"""
        points_earned = int(amount * 0.01)  # 1 point per 100 spent
        self.loyalty_points += points_earned
        self.save(update_fields=['loyalty_points'])
        return points_earned
    
    def get_wishlist_count(self):
        return self.user.wishlist_items.count()

# ------------------------
# Address Management
# ------------------------
class Address(models.Model):
    ADDRESS_TYPE_CHOICES = [
        ('shipping', 'Shipping'),
        ('billing', 'Billing'),
        ('both', 'Both'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='addresses')
    address_type = models.CharField(max_length=20, choices=ADDRESS_TYPE_CHOICES, default='both')
    
    # Address fields
    full_name = models.CharField(max_length=100)
    phone_number = models.CharField(max_length=15)
    address_line1 = models.CharField(max_length=255)
    address_line2 = models.CharField(max_length=255, blank=True, null=True)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    postal_code = models.CharField(max_length=20)
    country = models.CharField(max_length=100, default='Rwanda')
    
    # Additional info
    is_default = models.BooleanField(default=False)
    delivery_instructions = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name_plural = "Addresses"
        ordering = ['-is_default', '-created_at']
        indexes = [
            models.Index(fields=['user', 'is_default']),
        ]
    
    def __str__(self):
        return f"{self.full_name} - {self.city}"
    
    def save(self, *args, **kwargs):
        # If this address is set as default, unset other default addresses of same type
        if self.is_default:
            Address.objects.filter(
                user=self.user,
                address_type=self.address_type,
                is_default=True
            ).exclude(pk=self.pk).update(is_default=False)
        super().save(*args, **kwargs)

# ------------------------
# Enhanced Category Model
# ------------------------
class Category(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=100, unique=True)
    image = models.ImageField(upload_to='categories/', blank=True, null=True)
    
    # New fields for enhanced categorization
    parent = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='children')
    description = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
    display_order = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name_plural = "Categories"
        ordering = ['display_order', 'name']
        indexes = [
            models.Index(fields=['slug']),
            models.Index(fields=['parent', 'is_active']),
        ]

    def __str__(self):
        if self.parent:
            return f"{self.parent.name} > {self.name}"
        return self.name

    def get_absolute_url(self):
        return reverse('store:product_list_by_category', args=[self.slug])
    
    def get_product_count(self):
        return self.products.filter(is_active=True).count()
    
    def get_all_children(self):
        """Get all child categories"""
        children = []
        for child in self.children.filter(is_active=True):
            children.append(child)
            children.extend(child.get_all_children())
        return children

# ------------------------
# Enhanced Product Model
# ------------------------
# class Product(models.Model):
#     # Basic Information
#     title = models.CharField(max_length=200, db_index=True)
#     slug = models.SlugField(max_length=200, unique=True, blank=True)
#     sku = models.CharField(max_length=50, unique=True, blank=True, null=True, db_index=True)
#     barcode = models.CharField(max_length=100, blank=True, null=True)
#     description = models.TextField(blank=True)
#     short_description = models.CharField(max_length=500, blank=True, null=True)
    
#     # Pricing
#     price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
#     cost_price = models.DecimalField(max_digits=10, decimal_places=2, default=0, help_text="Cost price for profit calculation")
#     discount = models.IntegerField(default=0, validators=[MinValueValidator(0), MaxValueValidator(100)])
#     discount_start = models.DateTimeField(null=True, blank=True, default=timezone.now)
#     discount_end = models.DateTimeField(null=True, blank=True)
    
#     # Stock Management
#     quantity = models.PositiveIntegerField(default=0)
#     reserved_quantity = models.PositiveIntegerField(default=0, help_text="Quantity reserved in carts")
#     low_stock_threshold = models.PositiveIntegerField(default=5)
#     in_stock = models.BooleanField(default=True)
#     allow_backorder = models.BooleanField(default=False)
    
#     # Product Details
#     brand = models.CharField(max_length=100, blank=True, null=True)
#     manufacturer = models.CharField(max_length=200, blank=True, null=True)
#     weight = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, help_text="Weight in kg")
#     dimensions = models.CharField(max_length=100, blank=True, null=True, help_text="LxWxH in cm")
    
#     # Attributes (JSON field for flexible attributes)
#     attributes = models.JSONField(default=dict, blank=True, help_text="Product attributes like color, size, material")
    
#     # Relationships
#     category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="products", db_index=True)
#     created_by = models.ForeignKey(
#         settings.AUTH_USER_MODEL,
#         on_delete=models.CASCADE,
#         related_name="products"
#     )
    
#     # Metadata
#     is_active = models.BooleanField(default=True, db_index=True)
#     is_featured = models.BooleanField(default=False)
#     is_new = models.BooleanField(default=True)
#     views_count = models.PositiveIntegerField(default=0)
#     sales_count = models.PositiveIntegerField(default=0)
    
#     # SEO
#     meta_title = models.CharField(max_length=200, blank=True, null=True)
#     meta_description = models.TextField(blank=True, null=True)
#     meta_keywords = models.CharField(max_length=255, blank=True, null=True)
    
#     # Timestamps
#     created = models.DateTimeField(auto_now_add=True, db_index=True)
#     updated = models.DateTimeField(auto_now=True)
    
#     class Meta:
#         ordering = ['-created']
#         indexes = [
#             models.Index(fields=['sku', 'is_active']),
#             models.Index(fields=['category', 'is_active', 'is_featured']),
#             models.Index(fields=['-sales_count']),
#             models.Index(fields=['-views_count']),
#             models.Index(fields=['discount', 'discount_end']),
#         ]

#     def __str__(self):
#         return self.title
    
#     def reserve_stock(self, quantity):
#         """Reserve stock for cart items"""
#         # FIXED: Use quantity directly instead of available_quantity
#         if quantity <= self.quantity:
#             self.quantity -= quantity
#             # If you have a reserved_quantity field, update it
#             if hasattr(self, 'reserved_quantity'):
#                 self.reserved_quantity += quantity
#             self.save()
#             return True
#         return False
    
#     def release_stock(self, quantity):
#         """Release reserved stock"""
#         self.quantity += quantity
#         if hasattr(self, 'reserved_quantity'):
#             self.reserved_quantity -= quantity
#         self.save()
    
#     @property
#     def available_quantity(self):
#         """Property to get available quantity (if you need it)"""
#         if hasattr(self, 'reserved_quantity'):
#             return self.quantity - self.reserved_quantity
#         return self.quantity
#     def save(self, *args, **kwargs):
#         # Ensure reserved_quantity is never negative
#         if hasattr(self, 'reserved_quantity') and self.reserved_quantity < 0:
#             self.reserved_quantity = 0
            
#         # Ensure quantity is never negative
#         if hasattr(self, 'quantity') and self.quantity < 0:
#             self.quantity = 0
            
#         # Auto-update in_stock status
#         available_quantity = self.quantity - self.reserved_quantity
#         self.in_stock = available_quantity > 0 or self.allow_backorder
        
#         # Generate slug if missing
#         if not self.slug:
#             base_slug = slugify(self.title)
#             unique_id = uuid.uuid4().hex[:8]
#             self.slug = f"{base_slug}-{unique_id}"
        
#         # Generate SKU if missing
#         if not self.sku:
#             super().save(*args, **kwargs)  # Save first to get ID
#             self.sku = f"SKU-{self.id:06d}-{self.title[:3].upper()}"
#             kwargs.pop('force_insert', None)  # Remove force_insert if present
#             super().save(update_fields=['sku'])
#         else:
#             super().save(*args, **kwargs)
    
#     def reserve_stock(self, quantity):
#         """Safely reserve stock for cart items"""
#         if quantity <= self.available_quantity:
#             # Use F() expressions to avoid race conditions
#             Product.objects.filter(id=self.id).update(
#                 quantity=F('quantity') - quantity,
#                 reserved_quantity=F('reserved_quantity') + quantity
#             )
#             self.refresh_from_db()
#             return True
#         return False
    
#     def release_stock(self, quantity):
#         """Safely release reserved stock"""
#         # Ensure we don't release more than reserved
#         actual_release = min(quantity, self.reserved_quantity)
        
#         Product.objects.filter(id=self.id).update(
#             quantity=F('quantity') + actual_release,
#             reserved_quantity=models.Case(
#                 models.When(
#                     reserved_quantity__gte=actual_release,
#                     then=models.F('reserved_quantity') - actual_release
#                 ),
#                 default=0,
#                 output_field=models.IntegerField()
#             )
#         )
#         self.refresh_from_db()
#         return actual_release
    
#     def reduce_stock(self, quantity):
#         """Safely reduce actual stock after purchase"""
#         if quantity <= self.quantity:
#             Product.objects.filter(id=self.id).update(
#                 quantity=F('quantity') - quantity,
#                 reserved_quantity=models.Case(
#                     models.When(
#                         reserved_quantity__gte=quantity,
#                         then=models.F('reserved_quantity') - quantity
#                     ),
#                     default=0,
#                     output_field=models.IntegerField()
#                 ),
#                 sales_count=F('sales_count') + quantity
#             )
#             self.refresh_from_db()
#             return True
#         return False
    
#     def get_average_rating(self):
#         reviews = self.reviews.filter(is_approved=True)
#         if reviews.exists():
#             return reviews.aggregate(models.Avg('rating'))['rating__avg']
#         return 0
    


#     # @property
#     # def discounted_price(self):
#     #     """Return the discounted price as Decimal."""
#     #     if self.discount and 0 < self.discount < 100:
#     #         discount_fraction = Decimal(self.discount) / Decimal('100')
#     #         return (self.price * (Decimal('1') - discount_fraction)).quantize(Decimal('0.01'))
#     #     return self.price

#     @property
#     def discounted_price(self):
#         """Return discounted price as Decimal or full price if no discount."""
#         if self.discount and 0 < self.discount < 100:
#             return (self.price * (Decimal('1') - Decimal(self.discount)/Decimal('100'))).quantize(Decimal('0.01'))
#         return self.price

# class Product(models.Model):
#     # Basic Information
#     title = models.CharField(max_length=200, db_index=True)
#     slug = models.SlugField(max_length=200, unique=True, blank=True)
#     sku = models.CharField(max_length=50, unique=True, blank=True, null=True, db_index=True)
#     barcode = models.CharField(max_length=100, blank=True, null=True)
#     description = models.TextField(blank=True)
#     short_description = models.CharField(max_length=500, blank=True, null=True)
    
#     # Pricing
#     price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
#     cost_price = models.DecimalField(max_digits=10, decimal_places=2, default=0, help_text="Cost price for profit calculation")
#     discount = models.IntegerField(default=0, validators=[MinValueValidator(0), MaxValueValidator(100)])
#     discount_start = models.DateTimeField(null=True, blank=True, default=timezone.now)
#     discount_end = models.DateTimeField(null=True, blank=True)
    
#     # Stock Management
#     quantity = models.PositiveIntegerField(default=0)
#     reserved_quantity = models.PositiveIntegerField(default=0, help_text="Quantity reserved in carts")
#     low_stock_threshold = models.PositiveIntegerField(default=5)
#     in_stock = models.BooleanField(default=True)
#     allow_backorder = models.BooleanField(default=False)
    
#     # Product Details
#     brand = models.CharField(max_length=100, blank=True, null=True)
#     manufacturer = models.CharField(max_length=200, blank=True, null=True)
#     weight = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, help_text="Weight in kg")
#     dimensions = models.CharField(max_length=100, blank=True, null=True, help_text="LxWxH in cm")
    
#     # Attributes (JSON field for flexible attributes)
#     attributes = models.JSONField(default=dict, blank=True, help_text="Product attributes like color, size, material")
    
#     # Relationships
#     category = models.ForeignKey('Category', on_delete=models.CASCADE, related_name="products", db_index=True)
#     created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="products")
    
#     # Metadata
#     is_active = models.BooleanField(default=True, db_index=True)
#     is_featured = models.BooleanField(default=False)
#     is_new = models.BooleanField(default=True)
#     views_count = models.PositiveIntegerField(default=0)
#     sales_count = models.PositiveIntegerField(default=0)
    
#     # SEO
#     meta_title = models.CharField(max_length=200, blank=True, null=True)
#     meta_description = models.TextField(blank=True, null=True)
#     meta_keywords = models.CharField(max_length=255, blank=True, null=True)
    
#     # Timestamps
#     created = models.DateTimeField(auto_now_add=True, db_index=True)
#     updated = models.DateTimeField(auto_now=True)
    
#     class Meta:
#         ordering = ['-created']
#         indexes = [
#             models.Index(fields=['sku', 'is_active']),
#             models.Index(fields=['category', 'is_active', 'is_featured']),
#             models.Index(fields=['-sales_count']),
#             models.Index(fields=['-views_count']),
#             models.Index(fields=['discount', 'discount_end']),
#         ]

#     def __str__(self):
#         return self.title

#     @property
#     def available_quantity(self):
#         return max(self.quantity - self.reserved_quantity, 0)

#     @property
#     def discounted_price(self):
#         """Return discounted price as Decimal or full price if no discount."""
#         if self.discount and 0 < self.discount < 100:
#             return (self.price * (Decimal('1') - Decimal(self.discount)/Decimal('100'))).quantize(Decimal('0.01'))
#         return self.price

#     def save(self, *args, **kwargs):
#         # Reset discount if discount period ended
#         if self.discount_end and self.discount_end < timezone.now():
#             self.discount = 0
#             self.discount_start = None
#             self.discount_end = None

#         # Ensure quantities are not negative
#         self.quantity = max(self.quantity, 0)
#         self.reserved_quantity = max(self.reserved_quantity, 0)

#         # Update in_stock status
#         self.in_stock = self.available_quantity > 0 or self.allow_backorder

#         # Generate slug if missing
#         if not self.slug:
#             base_slug = slugify(self.title)
#             unique_id = uuid.uuid4().hex[:8]
#             self.slug = f"{base_slug}-{unique_id}"

#         super().save(*args, **kwargs)

#         # Generate SKU if missing after initial save
#         if not self.sku:
#             self.sku = f"SKU-{self.id:06d}-{self.title[:3].upper()}"
#             super().save(update_fields=['sku'])

#     def reserve_stock(self, quantity):
#         """Safely reserve stock for cart items."""
#         if quantity <= self.available_quantity:
#             Product.objects.filter(id=self.id).update(
#                 quantity=F('quantity') - quantity,
#                 reserved_quantity=F('reserved_quantity') + quantity
#             )
#             self.refresh_from_db()
#             return True
#         return False

#     def release_stock(self, quantity):
#         """Safely release reserved stock."""
#         actual_release = min(quantity, self.reserved_quantity)
#         Product.objects.filter(id=self.id).update(
#             quantity=F('quantity') + actual_release,
#             reserved_quantity=Case(
#                 When(reserved_quantity__gte=actual_release, then=F('reserved_quantity') - actual_release),
#                 default=0,
#                 output_field=models.IntegerField()
#             )
#         )
#         self.refresh_from_db()
#         return actual_release

#     def reduce_stock(self, quantity):
#         """Reduce actual stock after purchase."""
#         if quantity <= self.quantity:
#             Product.objects.filter(id=self.id).update(
#                 quantity=F('quantity') - quantity,
#                 reserved_quantity=Case(
#                     When(reserved_quantity__gte=quantity, then=F('reserved_quantity') - quantity),
#                     default=0,
#                     output_field=models.IntegerField()
#                 ),
#                 sales_count=F('sales_count') + quantity
#             )
#             self.refresh_from_db()
#             return True
#         return False

#     def get_average_rating(self):
#         reviews = self.reviews.filter(is_approved=True)
#         if reviews.exists():
#             return reviews.aggregate(models.Avg('rating'))['rating__avg']
#         return 0

    
# class ProductImage(models.Model):
#     product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
#     image = models.ImageField(upload_to="product_images/")
#     is_primary = models.BooleanField(default=False)
#     alt_text = models.CharField(max_length=200, blank=True, null=True)
#     display_order = models.IntegerField(default=0)
#     created_at = models.DateTimeField(auto_now_add=True)
    
#     class Meta:
#         ordering = ['display_order', '-is_primary', 'created_at']
#         indexes = [
#             models.Index(fields=['product', 'is_primary']),
#         ]

#     def __str__(self):
#         return f"Image for {self.product.title}"
    
#     def save(self, *args, **kwargs):
#         # If this image is set as primary, unset other primary images
#         if self.is_primary:
#             ProductImage.objects.filter(product=self.product, is_primary=True).exclude(pk=self.pk).update(is_primary=False)
#         super().save(*args, **kwargs)

# class ProductVariant(models.Model):
#     """For products with variations (size, color, etc.)"""
#     product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='variants')
#     sku = models.CharField(max_length=50, unique=True)
#     attributes = models.JSONField(default=dict)  # e.g., {"size": "M", "color": "Red"}
#     price_adjustment = models.DecimalField(max_digits=10, decimal_places=2, default=0)
#     quantity = models.PositiveIntegerField(default=0)
#     image = models.ForeignKey(ProductImage, on_delete=models.SET_NULL, null=True, blank=True)
#     is_active = models.BooleanField(default=True)
    
#     class Meta:
#         indexes = [
#             models.Index(fields=['product', 'is_active']),
#         ]

#     def __str__(self):
#         attrs = ', '.join([f"{k}: {v}" for k, v in self.attributes.items()])
#         return f"{self.product.title} - {attrs}"


from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone
from django.utils.text import slugify
from django.db.models import F, Case, When
from decimal import Decimal
import uuid
from django.conf import settings
from datetime import timedelta


class Category(models.Model):
    """Product category model"""
    name = models.CharField(max_length=100, db_index=True)
    slug = models.SlugField(max_length=100, unique=True, blank=True)
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to='categories/', blank=True, null=True)
    parent = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='children')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name_plural = 'Categories'
        ordering = ['name']
        indexes = [
            models.Index(fields=['slug', 'is_active']),
        ]
    
    def __str__(self):
        return self.name
    
    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)
    
    def get_all_children(self):
        """Get all child categories recursively"""
        children = []
        for child in self.children.filter(is_active=True):
            children.append(child)
            children.extend(child.get_all_children())
        return children


class Product(models.Model):
    # Basic Information
    title = models.CharField(max_length=200, db_index=True)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    sku = models.CharField(max_length=50, unique=True, blank=True, null=True, db_index=True)
    barcode = models.CharField(max_length=100, blank=True, null=True)
    description = models.TextField(blank=True)
    short_description = models.CharField(max_length=500, blank=True, null=True)
    
    # Pricing
    price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    cost_price = models.DecimalField(max_digits=10, decimal_places=2, default=0, help_text="Cost price for profit calculation")
    discount = models.IntegerField(default=0, validators=[MinValueValidator(0), MaxValueValidator(100)])
    discount_start = models.DateTimeField(null=True, blank=True, default=timezone.now)
    discount_end = models.DateTimeField(null=True, blank=True)
    
    # Stock Management
    quantity = models.PositiveIntegerField(default=0)
    reserved_quantity = models.PositiveIntegerField(default=0, help_text="Quantity reserved in carts")
    low_stock_threshold = models.PositiveIntegerField(default=5)
    in_stock = models.BooleanField(default=True)
    allow_backorder = models.BooleanField(default=False)
    
    # Product Details
    brand = models.CharField(max_length=100, blank=True, null=True)
    manufacturer = models.CharField(max_length=200, blank=True, null=True)
    weight = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, help_text="Weight in kg")
    dimensions = models.CharField(max_length=100, blank=True, null=True, help_text="LxWxH in cm")
    
    # Attributes (JSON field for flexible attributes)
    attributes = models.JSONField(default=dict, blank=True, help_text="Product attributes like color, size, material")
    
    # Relationships
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="products", db_index=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="products")
    
    # Metadata
    is_active = models.BooleanField(default=True, db_index=True)
    is_featured = models.BooleanField(default=False)
    is_new = models.BooleanField(default=True)
    views_count = models.PositiveIntegerField(default=0)
    sales_count = models.PositiveIntegerField(default=0)
    
    # SEO
    meta_title = models.CharField(max_length=200, blank=True, null=True)
    meta_description = models.TextField(blank=True, null=True)
    meta_keywords = models.CharField(max_length=255, blank=True, null=True)
    
    # Timestamps
    created = models.DateTimeField(auto_now_add=True, db_index=True)
    updated = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created']
        indexes = [
            models.Index(fields=['sku', 'is_active']),
            models.Index(fields=['category', 'is_active', 'is_featured']),
            models.Index(fields=['-sales_count']),
            models.Index(fields=['-views_count']),
            models.Index(fields=['discount', 'discount_end']),
        ]

    def __str__(self):
        return self.title

    @property
    def available_quantity(self):
        return max(self.quantity - self.reserved_quantity, 0)

    @property
    def discounted_price(self):
        """Return discounted price as Decimal or full price if no discount."""
        if self.discount and 0 < self.discount < 100:
            return (self.price * (Decimal('1') - Decimal(self.discount)/Decimal('100'))).quantize(Decimal('0.01'))
        return self.price
    
    def is_discount_active(self):
        """Check if discount is currently active"""
        now = timezone.now()
        return (self.discount > 0 and 
                self.discount_start and self.discount_start <= now and 
                (self.discount_end is None or self.discount_end >= now))

    def save(self, *args, **kwargs):
        # Reset discount if discount period ended
        if self.discount_end and self.discount_end < timezone.now():
            self.discount = 0
            self.discount_start = None
            self.discount_end = None

        # Ensure quantities are not negative
        self.quantity = max(self.quantity, 0)
        self.reserved_quantity = max(self.reserved_quantity, 0)

        # Update in_stock status
        self.in_stock = self.available_quantity > 0 or self.allow_backorder

        # ==================== AUTO UPDATE IS_NEW STATUS ====================
        # Products are considered "new" for 30 days after creation
        NEW_PRODUCT_DAYS = getattr(settings, 'NEW_PRODUCT_DAYS', 30)
        
        if self.id:  # Existing product (has been saved at least once)
            # Only check if the product has a created date
            if hasattr(self, 'created') and self.created:
                # Check if product is older than the new product threshold
                if timezone.now() - self.created > timedelta(days=NEW_PRODUCT_DAYS):
                    self.is_new = False
                else:
                    # Optional: Automatically mark as new for recently created products
                    # that might have been manually set to False
                    if self.is_new is False and timezone.now() - self.created <= timedelta(days=NEW_PRODUCT_DAYS):
                        self.is_new = True
        else:
            # New product being created for the first time
            self.is_new = True
        # ===================================================================

        # Generate slug if missing
        if not self.slug:
            base_slug = slugify(self.title)
            unique_id = uuid.uuid4().hex[:8]
            self.slug = f"{base_slug}-{unique_id}"

        super().save(*args, **kwargs)

        # Generate SKU if missing after initial save
        if not self.sku:
            self.sku = f"SKU-{self.id:06d}-{self.title[:3].upper()}"
            super().save(update_fields=['sku'])

    def reserve_stock(self, quantity):
        """Safely reserve stock for cart items."""
        if quantity <= self.available_quantity:
            Product.objects.filter(id=self.id).update(
                quantity=F('quantity') - quantity,
                reserved_quantity=F('reserved_quantity') + quantity
            )
            self.refresh_from_db()
            return True
        return False

    def release_stock(self, quantity):
        """Safely release reserved stock."""
        actual_release = min(quantity, self.reserved_quantity)
        Product.objects.filter(id=self.id).update(
            quantity=F('quantity') + actual_release,
            reserved_quantity=Case(
                When(reserved_quantity__gte=actual_release, then=F('reserved_quantity') - actual_release),
                default=0,
                output_field=models.IntegerField()
            )
        )
        self.refresh_from_db()
        return actual_release

    def reduce_stock(self, quantity):
        """Reduce actual stock after purchase."""
        if quantity <= self.quantity:
            Product.objects.filter(id=self.id).update(
                quantity=F('quantity') - quantity,
                reserved_quantity=Case(
                    When(reserved_quantity__gte=quantity, then=F('reserved_quantity') - quantity),
                    default=0,
                    output_field=models.IntegerField()
                ),
                sales_count=F('sales_count') + quantity
            )
            self.refresh_from_db()
            return True
        return False

    def get_average_rating(self):
        reviews = self.reviews.filter(is_approved=True)
        if reviews.exists():
            return reviews.aggregate(models.Avg('rating'))['rating__avg']
        return 0


class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="product_images/")
    is_primary = models.BooleanField(default=False)
    alt_text = models.CharField(max_length=200, blank=True, null=True)
    display_order = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['display_order', '-is_primary', 'created_at']
        indexes = [
            models.Index(fields=['product', 'is_primary']),
        ]

    def __str__(self):
        return f"Image for {self.product.title}"
    
    def save(self, *args, **kwargs):
        # If this image is set as primary, unset other primary images
        if self.is_primary:
            ProductImage.objects.filter(product=self.product, is_primary=True).exclude(pk=self.pk).update(is_primary=False)
        super().save(*args, **kwargs)


class ProductVariant(models.Model):
    """For products with variations (size, color, etc.)"""
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='variants')
    sku = models.CharField(max_length=50, unique=True)
    attributes = models.JSONField(default=dict)  # e.g., {"size": "M", "color": "Red"}
    price_adjustment = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    quantity = models.PositiveIntegerField(default=0)
    image = models.ForeignKey(ProductImage, on_delete=models.SET_NULL, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    
    class Meta:
        indexes = [
            models.Index(fields=['product', 'is_active']),
        ]

    def __str__(self):
        attrs = ', '.join([f"{k}: {v}" for k, v in self.attributes.items()])
        return f"{self.product.title} - {attrs}"
    
    @property
    def effective_price(self):
        """Get price with adjustment"""
        return self.product.price + self.price_adjustment
    
    @property
    def effective_discounted_price(self):
        """Get discounted price with adjustment"""
        if self.product.is_discount_active():
            return self.effective_price * (1 - self.product.discount / 100)
        return self.effective_price


class ProductReview(models.Model):
    """Product reviews from customers"""
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='reviews')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='reviews')
    rating = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    title = models.CharField(max_length=200)
    comment = models.TextField()
    is_approved = models.BooleanField(default=False)
    helpful_count = models.PositiveIntegerField(default=0)
    not_helpful_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        unique_together = ['product', 'user']
        indexes = [
            models.Index(fields=['product', 'is_approved']),
            models.Index(fields=['user', '-created_at']),
        ]
    
    def __str__(self):
        return f"{self.user.username} - {self.product.title} - {self.rating}★"


class ReviewHelpful(models.Model):
    """Track which users found a review helpful"""
    review = models.ForeignKey(ProductReview, on_delete=models.CASCADE, related_name='votes')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    is_helpful = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['review', 'user']
    
    def __str__(self):
        return f"{self.user.username} found {self.review} {'helpful' if self.is_helpful else 'not helpful'}"


# ------------------------
# Product Reviews
# ------------------------
class ProductReview(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='reviews')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    rating = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    title = models.CharField(max_length=200)
    review = models.TextField()
    pros = models.TextField(blank=True, null=True, help_text="What did you like?")
    cons = models.TextField(blank=True, null=True, help_text="What could be improved?")
    
    is_approved = models.BooleanField(default=False)
    helpful_count = models.IntegerField(default=0)
    not_helpful_count = models.IntegerField(default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ['product', 'user']
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['product', 'is_approved', '-created_at']),
            models.Index(fields=['user', '-created_at']),
        ]

    def __str__(self):
        return f"{self.user.username}'s review of {self.product.title}"

class ReviewHelpful(models.Model):
    review = models.ForeignKey(ProductReview, on_delete=models.CASCADE, related_name='helpful_votes')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    is_helpful = models.BooleanField()
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['review', 'user']

# ------------------------
# Enhanced Cart Model
# ------------------------
class Cart(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='cart_items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    variant = models.ForeignKey(ProductVariant, on_delete=models.SET_NULL, null=True, blank=True)
    quantity = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    unit_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    reserved_until = models.DateTimeField(null=True, blank=True)
    added_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ('user', 'product', 'variant')
        verbose_name = 'Cart Item'
        verbose_name_plural = 'Cart Items'
        indexes = [
            models.Index(fields=['user', 'reserved_until']),
            models.Index(fields=['-added_at']),
        ]

    def __str__(self):
        product_title = self.variant.product.title if self.variant else self.product.title
        return f"{self.quantity} x {product_title} ({self.user.username})"

    def is_expired(self):
        if self.reserved_until:
            return timezone.now() > self.reserved_until
        return False
    
    def save(self, *args, **kwargs):
        # Set unit price on save
        if not self.unit_price:
            if self.variant:
                self.unit_price = self.variant.product.price + self.variant.price_adjustment
            else:
                self.unit_price = self.product.discount
        super().save(*args, **kwargs)
    
    @property
    def total(self):
        return self.unit_price * self.quantity
    
    @property
    def product_title(self):
        return self.variant.product.title if self.variant else self.product.title

# ------------------------
# Saved Items (Wishlist)
# ------------------------
class Wishlist(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='wishlist_items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    variant = models.ForeignKey(ProductVariant, on_delete=models.SET_NULL, null=True, blank=True)
    added_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['user', 'product', 'variant']
        ordering = ['-added_at']
        indexes = [
            models.Index(fields=['user', '-added_at']),
        ]

    def __str__(self):
        return f"{self.user.username}'s wishlist - {self.product.title}"

class SavedForLater(models.Model):
    """Items saved for later (separate from wishlist)"""
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    variant = models.ForeignKey(ProductVariant, on_delete=models.SET_NULL, null=True, blank=True)
    quantity = models.PositiveIntegerField(default=1)
    saved_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['user', 'product', 'variant']
        ordering = ['-saved_at']

# ------------------------
# Promo Codes
# ------------------------
class PromoCode(models.Model):
    DISCOUNT_TYPE_CHOICES = [
        ('percentage', 'Percentage'),
        ('fixed', 'Fixed Amount'),
        ('free_shipping', 'Free Shipping'),
    ]
    
    code = models.CharField(max_length=50, unique=True, db_index=True)
    description = models.CharField(max_length=255, blank=True, null=True)
    discount_type = models.CharField(max_length=20, choices=DISCOUNT_TYPE_CHOICES)
    discount_value = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    
    # Usage restrictions
    minimum_order = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    maximum_discount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    
    # Applicable products/categories
    applicable_products = models.ManyToManyField(Product, blank=True)
    applicable_categories = models.ManyToManyField(Category, blank=True)
    
    # Usage limits
    max_uses = models.IntegerField(default=1, help_text="Total times this code can be used")
    max_uses_per_user = models.IntegerField(default=1, help_text="Times per user")
    used_count = models.IntegerField(default=0)
    
    # Validity period
    valid_from = models.DateTimeField()
    valid_to = models.DateTimeField()
    
    # Status
    is_active = models.BooleanField(default=True, db_index=True)
    is_public = models.BooleanField(default=True, help_text="Visible to all users or specific users only")
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    
    class Meta:
        indexes = [
            models.Index(fields=['code', 'is_active', 'valid_from', 'valid_to']),
        ]

    def __str__(self):
        return self.code
    
    def is_valid(self, user=None, order_amount=None):
        """Check if promo code is valid"""
        now = timezone.now()
        
        # Check basic validity
        if not self.is_active:
            return False, "Promo code is inactive"
        
        if now < self.valid_from or now > self.valid_to:
            return False, "Promo code has expired"
        
        # Check usage limits
        if self.max_uses and self.used_count >= self.max_uses:
            return False, "Promo code usage limit exceeded"
        
        # Check per-user limit
        if user and self.max_uses_per_user:
            user_usage = Order.objects.filter(
                user=user,
                promo_code=self
            ).count()
            if user_usage >= self.max_uses_per_user:
                return False, "You have already used this promo code"
        
        # Check minimum order
        if order_amount and self.minimum_order and order_amount < self.minimum_order:
            return False, f"Minimum order of {self.minimum_order} required"
        
        return True, "Valid"
    
    def calculate_discount(self, amount):
        """Calculate discount amount based on promo code"""
        if self.discount_type == 'percentage':
            discount = amount * (self.discount_value / 100)
        elif self.discount_type == 'fixed':
            discount = self.discount_value
        elif self.discount_type == 'free_shipping':
            discount = amount  # Assuming amount includes shipping
        else:
            discount = 0
        
        # Apply maximum discount cap
        if self.maximum_discount and discount > self.maximum_discount:
            discount = self.maximum_discount
        
        return discount

class PromoCodeUsage(models.Model):
    """Track promo code usage"""
    promo_code = models.ForeignKey(PromoCode, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    order = models.ForeignKey('Order', on_delete=models.CASCADE)
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2)
    used_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['promo_code', 'order']
        indexes = [
            models.Index(fields=['promo_code', 'user']),
        ]

# ------------------------
# Enhanced Order Model
# ------------------------
class Order(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('confirmed', 'Confirmed'),
        ('shipped', 'Shipped'),
        ('out_for_delivery', 'Out for Delivery'),
        ('delivered', 'Delivered'),
        ('cancelled', 'Cancelled'),
        ('refunded', 'Refunded'),
        ('failed', 'Failed'),
    ]
    
    PAYMENT_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('refunded', 'Refunded'),
        ('partially_refunded', 'Partially Refunded'),
    ]
    
    PAYMENT_METHOD_CHOICES = [
        ('momo', 'Mobile Money'),
        ('card', 'Credit/Debit Card'),
        ('bank_transfer', 'Bank Transfer'),
        ('cash', 'Cash on Delivery'),
    ]

    # Basic order info
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='orders')
    order_id = models.CharField(max_length=100, unique=True, blank=True, db_index=True)
    status = models.CharField(max_length=100, choices=STATUS_CHOICES, default='pending', db_index=True)
    
    # Payment info
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='pending')
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES, default='momo')
    transaction_id = models.CharField(max_length=100, blank=True, null=True)
    transaction_reference = models.CharField(max_length=100, blank=True, null=True)
    
    # Amounts
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    shipping_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    tax_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    
    # Promo code
    promo_code = models.ForeignKey(PromoCode, on_delete=models.SET_NULL, null=True, blank=True)
    
    # Shipping info
    shipping_address = models.ForeignKey(Address, on_delete=models.SET_NULL, null=True, blank=True, related_name='shipping_orders')
    billing_address = models.ForeignKey(Address, on_delete=models.SET_NULL, null=True, blank=True, related_name='billing_orders')
    tracking_number = models.CharField(max_length=100, blank=True, null=True)
    shipping_method = models.CharField(max_length=100, blank=True, null=True)
    estimated_delivery = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    
    # Additional info
    notes = models.TextField(blank=True, null=True)
    customer_ip = models.GenericIPAddressField(blank=True, null=True)
    user_agent = models.TextField(blank=True, null=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Relationships
    products = models.ManyToManyField('Product', through='OrderItem')
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at']),
            models.Index(fields=['status', '-created_at']),
            models.Index(fields=['payment_status', 'status']),
            models.Index(fields=['order_id']),
        ]
    
    def __str__(self):
        return f"Order #{self.order_id} - {self.user.username}"
    
    def save(self, *args, **kwargs):
        if not self.order_id:
            # Generate order ID with timestamp
            timestamp = timezone.now().strftime('%Y%m%d%H%M%S')
            unique_id = uuid.uuid4().hex[:6].upper()
            self.order_id = f"ORD-{timestamp}-{unique_id}"
        
        # Calculate total if not set
        if not self.total_amount and self.subtotal:
            self.total_amount = self.subtotal + self.shipping_cost + self.tax_amount - self.discount_amount
        
        # Auto-set delivered_at when status changes to delivered
        if self.status == 'delivered' and not self.delivered_at:
            self.delivered_at = timezone.now()
        
        super().save(*args, **kwargs)
    
    def get_status_display_class(self):
        """Return CSS class for status badge"""
        status_classes = {
            'pending': 'warning',
            'processing': 'info',
            'confirmed': 'primary',
            'shipped': 'primary',
            'out_for_delivery': 'info',
            'delivered': 'success',
            'cancelled': 'danger',
            'refunded': 'secondary',
            'failed': 'danger',
        }
        return status_classes.get(self.status, 'secondary')
    
    def get_payment_status_display_class(self):
        """Return CSS class for payment status badge"""
        status_classes = {
            'pending': 'warning',
            'processing': 'info',
            'completed': 'success',
            'failed': 'danger',
            'refunded': 'secondary',
            'partially_refunded': 'warning',
        }
        return status_classes.get(self.payment_status, 'secondary')
    
    @property
    def item_count(self):
        return self.orderitem_set.aggregate(total=Sum('quantity'))['total'] or 0
    
    def can_be_cancelled(self):
        """Check if order can be cancelled"""
        cancellable_statuses = ['pending', 'processing', 'confirmed']
        return self.status in cancellable_statuses

class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    variant = models.ForeignKey(ProductVariant, on_delete=models.SET_NULL, null=True, blank=True)
    quantity = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    price = models.DecimalField(max_digits=10, decimal_places=2)  # Price at time of purchase
    discount_applied = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    
    class Meta:
        indexes = [
            models.Index(fields=['order', 'product']),
        ]

    def __str__(self):
        return f"{self.quantity} x {self.product.title} in Order {self.order.order_id}"
    
    @property
    def total_price(self):
        return self.quantity * self.price

class OrderTracking(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='tracking_history')
    status = models.CharField(max_length=50)
    location = models.CharField(max_length=200, blank=True, null=True)
    description = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(default=timezone.now)
    updated_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    
    class Meta:
        ordering = ['created_at']
        indexes = [
            models.Index(fields=['order', '-created_at']),
        ]
    
    def __str__(self):
        return f"{self.order.order_id} - {self.status}"

# ------------------------
# Transactions
# ------------------------
class Transaction(models.Model):
    TRANSACTION_TYPE_CHOICES = [
        ('payment', 'Payment'),
        ('refund', 'Refund'),
        ('partial_refund', 'Partial Refund'),
    ]
    
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('successful', 'Successful'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='transactions')
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='transactions')
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPE_CHOICES, default='payment')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', db_index=True)
    
    # Payment details
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_method = models.CharField(max_length=20, choices=Order.PAYMENT_METHOD_CHOICES)
    transaction_id = models.CharField(max_length=100, unique=True, db_index=True)
    reference = models.CharField(max_length=100, blank=True, null=True)
    
    # Provider response
    provider_response = models.JSONField(default=dict, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at']),
            models.Index(fields=['order', 'status']),
            models.Index(fields=['transaction_id']),
        ]
    
    def __str__(self):
        return f"{self.transaction_type} - {self.transaction_id}"
    
    def save(self, *args, **kwargs):
        if self.status == 'successful' and not self.completed_at:
            self.completed_at = timezone.now()
        super().save(*args, **kwargs)

# ------------------------
# User Activity Tracking
# ------------------------
class UserProductView(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    viewed_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-viewed_at']
        indexes = [
            models.Index(fields=['user', '-viewed_at']),
            models.Index(fields=['product', '-viewed_at']),
        ]

class UserSearch(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    query = models.CharField(max_length=255)
    results_count = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at']),
            models.Index(fields=['query']),
        ]

# ------------------------
# Notifications
# ------------------------
class Notification(models.Model):
    NOTIFICATION_TYPES = [
        ('order', 'Order Update'),
        ('promo', 'Promotion'),
        ('price_drop', 'Price Drop'),
        ('back_in_stock', 'Back in Stock'),
        ('wishlist', 'Wishlist Update'),
        ('system', 'System Notification'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    notification_type = models.CharField(max_length=20, choices=NOTIFICATION_TYPES)
    title = models.CharField(max_length=200)
    message = models.TextField()
    link = models.CharField(max_length=500, blank=True, null=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at']),
            models.Index(fields=['user', 'is_read', '-created_at']),
        ]
    
    def __str__(self):
        return f"{self.user.username} - {self.title}"
    
    def mark_as_read(self):
        if not self.is_read:
            self.is_read = True
            self.read_at = timezone.now()
            self.save(update_fields=['is_read', 'read_at'])

# ------------------------
# Wishlist Sharing
# ------------------------
class WishlistShare(models.Model):
    wishlist = models.ForeignKey(Wishlist, on_delete=models.CASCADE, related_name='shares')
    shared_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='shared_wishlists')
    shared_with_email = models.EmailField()
    shared_with_user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='received_wishlists')
    share_token = models.CharField(max_length=100, unique=True)
    message = models.TextField(blank=True, null=True)
    is_accepted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    
    class Meta:
        indexes = [
            models.Index(fields=['share_token']),
            models.Index(fields=['shared_by', '-created_at']),
        ]
    
    def __str__(self):
        return f"Wishlist shared by {self.shared_by.username} to {self.shared_with_email}"
    
    def save(self, *args, **kwargs):
        if not self.share_token:
            self.share_token = hashlib.sha256(f"{uuid.uuid4().hex}{timezone.now()}".encode()).hexdigest()[:20]
        super().save(*args, **kwargs)