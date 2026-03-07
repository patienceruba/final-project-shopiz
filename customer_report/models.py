# # models.py
# from django.db import models
# from django.contrib.auth.models import User
# import uuid

# class Order(models.Model):
#     STATUS_CHOICES = [
#         ('pending', 'Pending'),
#         ('processing', 'Processing'),
#         ('shipped', 'Shipped'),
#         ('delivered', 'Delivered'),
#         ('cancelled', 'Cancelled'),
#         ('refunded', 'Refunded'),
#     ]
    
#     PAYMENT_STATUS_CHOICES = [
#         ('pending', 'Pending'),
#         ('completed', 'Completed'),
#         ('failed', 'Failed'),
#         ('refunded', 'Refunded'),
#     ]
    
#     PAYMENT_METHOD_CHOICES = [
#         ('card', 'Credit/Debit Card'),
#         ('mobile', 'Mobile Money'),
#         ('cash', 'Cash on Delivery'),
#         ('bank', 'Bank Transfer'),
#     ]
    
#     order_id = models.CharField(max_length=20, unique=True, default=uuid.uuid4().hex[:12].upper())
#     user = models.ForeignKey(User, on_delete=models.CASCADE)
#     status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
#     payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='pending')
#     payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES)
#     subtotal = models.DecimalField(max_digits=10, decimal_places=2)
#     shipping_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
#     tax_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
#     discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
#     total_amount = models.DecimalField(max_digits=10, decimal_places=2)
#     transaction_id = models.CharField(max_length=100, blank=True, null=True)
#     tracking_number = models.CharField(max_length=100, blank=True, null=True)
#     shipping_address = models.TextField()
#     created_at = models.DateTimeField(auto_now_add=True)
#     updated_at = models.DateTimeField(auto_now=True)
    
#     class Meta:
#         ordering = ['-created_at']
    
#     def __str__(self):
#         return f"Order #{self.order_id} - {self.user.username}"

# class OrderItem(models.Model):
#     order = models.ForeignKey(Order, on_delete=models.CASCADE)
#     product = models.ForeignKey('Product', on_delete=models.CASCADE)
#     quantity = models.PositiveIntegerField()
#     price = models.DecimalField(max_digits=10, decimal_places=2)
    
#     @property
#     def total_price(self):
#         return self.quantity * self.price
    
#     def __str__(self):
#         return f"{self.quantity} x {self.product.title}"

# class OrderTracking(models.Model):
#     order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='tracking_history')
#     status = models.CharField(max_length=50)
#     location = models.CharField(max_length=200, blank=True, null=True)
#     description = models.TextField()
#     created_at = models.DateTimeField(auto_now_add=True)
    
#     class Meta:
#         ordering = ['created_at']
    
#     def __str__(self):
#         return f"{self.order.order_id} - {self.status}"

# class ShippingAddress(models.Model):
#     user = models.ForeignKey(User, on_delete=models.CASCADE)
#     full_name = models.CharField(max_length=100)
#     address_line1 = models.CharField(max_length=200)
#     address_line2 = models.CharField(max_length=200, blank=True, null=True)
#     city = models.CharField(max_length=100)
#     state = models.CharField(max_length=100)
#     country = models.CharField(max_length=100)
#     postal_code = models.CharField(max_length=20)
#     phone = models.CharField(max_length=20)
#     is_default = models.BooleanField(default=False)
    
#     def __str__(self):
#         return f"{self.full_name} - {self.city}"