# store/templatetags/product_filters.py
from decimal import Decimal
from django import template



register = template.Library()

@register.filter
def get_discounted_price(product):
    """Return discounted price as Decimal"""
    if getattr(product, 'discount', 0) > 0:
        return (product.price * (Decimal('1') - Decimal(product.discount)/Decimal('100'))).quantize(Decimal('0.01'))
    return Decimal(product.price)