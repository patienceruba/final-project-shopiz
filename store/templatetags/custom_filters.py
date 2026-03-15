from django import template

register = template.Library()

# ==================== CATEGORY FILTERS ====================

@register.filter
def get_category(categories, category_id):
    """
    Return the category object with the given ID from a list of categories.
    Usage: categories|get_category:category_id
    """
    try:
        category_id = int(category_id)
        for category in categories:
            if category.id == category_id:
                return category
    except (ValueError, TypeError):
        pass
    return None

@register.filter
def get_category_name(categories, category_id):
    """Get category name from list of categories by ID"""
    category = get_category(categories, category_id)
    return category.name if category else ""

@register.filter
def get_category_by_id(categories, category_id):
    """Alias for get_category - returns category object by ID"""
    return get_category(categories, category_id)


# ==================== DISCOUNT CALCULATION FILTERS ====================

@register.filter
def calculate_discount_percent(original_price, discounted_price):
    """
    Calculate discount percentage: ((original - discounted) / original) * 100
    Usage: original_price|calculate_discount_percent:discounted_price
    """
    try:
        original = float(original_price)
        discounted = float(discounted_price)
        
        if original <= 0 or discounted >= original:
            return 0
            
        discount = ((original - discounted) / original) * 100
        return round(discount)
    except (ValueError, ZeroDivisionError, TypeError):
        return 0

@register.filter
def percentage_discount(original_price, discounted_price):
    """Alias for calculate_discount_percent"""
    return calculate_discount_percent(original_price, discounted_price)

@register.filter
def discount_percentage(product):
    """Calculate discount percentage from a product object"""
    try:
        if hasattr(product, 'discounted_price') and product.discounted_price:
            if float(product.discounted_price) < float(product.price):
                return round(((float(product.price) - float(product.discounted_price)) / float(product.price)) * 100)
        return 0
    except (ValueError, TypeError, AttributeError):
        return 0

@register.filter
def get_discounted_price(product):
    """Get the discounted price if available, otherwise return regular price"""
    try:
        if hasattr(product, 'discounted_price') and product.discounted_price:
            if float(product.discounted_price) < float(product.price):
                return product.discounted_price
        return product.price
    except (ValueError, TypeError, AttributeError):
        return getattr(product, 'price', 0)


# ==================== ARITHMETIC FILTERS ====================

@register.filter
def add(value, arg):
    """Add arg to value"""
    try:
        return float(value) + float(arg)
    except (ValueError, TypeError):
        return value

@register.filter
def sub(value, arg):
    """Subtract arg from value"""
    try:
        return float(value) - float(arg)
    except (ValueError, TypeError):
        return value

@register.filter
def subtract(value, arg):
    """Alias for sub"""
    return sub(value, arg)

@register.filter
def multiply(value, arg):
    """Multiply value by arg"""
    try:
        return float(value) * float(arg)
    except (ValueError, TypeError):
        return 0

@register.filter
def divide(value, arg):
    """Divide value by arg"""
    try:
        if float(arg) != 0:
            return float(value) / float(arg)
        return 0
    except (ValueError, TypeError, ZeroDivisionError):
        return 0

@register.filter
def percentage(value, total):
    """Calculate what percentage value is of total"""
    try:
        if float(total) > 0:
            return (float(value) / float(total)) * 100
    except (ValueError, TypeError, ZeroDivisionError):
        pass
    return 0

@register.filter
def modulo(value, arg):
    """Return value modulo arg"""
    try:
        return int(value) % int(arg)
    except (ValueError, TypeError, ZeroDivisionError):
        return 0


# ==================== STRING FILTERS ====================

@register.filter
def truncate_chars(value, max_length):
    """Truncate a string after a certain number of characters"""
    try:
        if len(value) > max_length:
            return value[:max_length] + "..."
    except (TypeError, ValueError):
        pass
    return value

@register.filter
def split(value, separator=";"):
    """Split a string by given separator"""
    try:
        if value:
            return value.split(separator)
    except (AttributeError, TypeError):
        pass
    return []


# ==================== DICTIONARY FILTERS ====================

@register.filter
def get_item(dictionary, key):
    """Safely get dictionary[key]"""
    try:
        if isinstance(dictionary, dict):
            return dictionary.get(key)
    except (TypeError, AttributeError):
        pass
    return None


# ==================== LIST FILTERS ====================

@register.filter
def get_index(sequence, index):
    """Get item from list by index"""
    try:
        return sequence[int(index)]
    except (IndexError, ValueError, TypeError):
        return None

@register.filter
def first(sequence):
    """Get first item from list"""
    try:
        return sequence[0]
    except (IndexError, TypeError):
        return None

@register.filter
def last(sequence):
    """Get last item from list"""
    try:
        return sequence[-1]
    except (IndexError, TypeError):
        return None


# ==================== PRODUCT SPECIFIC FILTERS ====================

@register.filter
def in_stock_status(product):
    """Return stock status text"""
    try:
        if product.quantity > 0:
            if product.quantity <= 5:
                return f"Only {product.quantity} left in stock"
            return "In Stock"
        return "Out of Stock"
    except AttributeError:
        return "Unknown"

@register.filter
def stock_class(product):
    """Return CSS class for stock status"""
    try:
        if product.quantity > 0:
            if product.quantity <= 5:
                return "warning"
            return "success"
        return "danger"
    except AttributeError:
        return "secondary"


# ==================== DATE FILTERS ====================

@register.filter
def days_since(date):
    """Return number of days since given date"""
    from django.utils import timezone
    try:
        delta = timezone.now() - date
        return delta.days
    except (TypeError, AttributeError):
        return 0

@register.filter
def is_new(product, days=30):
    """Check if product is new (added within days)"""
    from django.utils import timezone
    try:
        if hasattr(product, 'created'):
            delta = timezone.now() - product.created
            return delta.days <= days
    except (TypeError, AttributeError):
        pass
    return False