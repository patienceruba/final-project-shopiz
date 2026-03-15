from django import template

register = template.Library()

@register.filter
def multiply(value, arg):
    """Multiply two numbers"""
    try:
        return float(value) * float(arg)
    except (ValueError, TypeError):
        return 0

@register.filter
def get_discounted_price(product):
    """Get the discounted price if available"""
    try:
        if hasattr(product, 'discount') and product.discount and product.discount > 0:
            # Check if discount is active (if it has date fields)
            from django.utils import timezone
            now = timezone.now()
            
            # Check discount start date if it exists
            if hasattr(product, 'discount_start') and product.discount_start:
                if product.discount_start > now:
                    return product.price
            
            # Check discount end date if it exists
            if hasattr(product, 'discount_end') and product.discount_end:
                if product.discount_end < now:
                    return product.price
            
            # Apply discount percentage
            return product.price * (1 - (product.discount / 100))
        
        # Check for discounted_price field
        elif hasattr(product, 'discounted_price') and product.discounted_price:
            return product.discounted_price
        
        # Default to regular price
        return product.price
    except:
        return product.price

@register.filter
def has_active_discount(product):
    """Check if product has an active discount"""
    try:
        if hasattr(product, 'discount') and product.discount and product.discount > 0:
            from django.utils import timezone
            now = timezone.now()
            
            # Check discount start date if it exists
            if hasattr(product, 'discount_start') and product.discount_start:
                if product.discount_start > now:
                    return False
            
            # Check discount end date if it exists
            if hasattr(product, 'discount_end') and product.discount_end:
                if product.discount_end < now:
                    return False
            
            return True
        
        # Check for discounted_price field
        elif hasattr(product, 'discounted_price') and product.discounted_price:
            return product.discounted_price < product.price
        
        return False
    except:
        return False