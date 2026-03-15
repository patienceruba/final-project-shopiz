from django import template

register = template.Library()

@register.filter
def multiply(value, arg):
    """Multiply two numbers safely with Decimal."""
    from decimal import Decimal
    try:
        return Decimal(value) * Decimal(arg)
    except Exception:
        return Decimal('0.00')