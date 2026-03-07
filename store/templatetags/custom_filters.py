# store/templatetags/custom_filters.py
from django import template


register = template.Library()

@register.filter
def get_category_name(categories, category_id):
    """Get category name from list of categories by ID"""
    try:
        category_id = int(category_id)
        for category in categories:
            if category.id == category_id:
                return category.name
    except (ValueError, TypeError):
        pass
    return ""

@register.filter
def get_category_by_id(categories, category_id):
    """Get category object from list of categories by ID"""
    try:
        category_id = int(category_id)
        for category in categories:
            if category.id == category_id:
                return category
    except (ValueError, TypeError):
        pass
    return None

@register.filter
def multiply(value, arg):
    """Multiply the value by the argument"""
    try:
        return float(value) * float(arg)
    except (ValueError, TypeError):
        return 0

@register.filter
def percentage(value, total):
    """Calculate percentage"""
    try:
        if total > 0:
            return (float(value) / float(total)) * 100
    except (ValueError, TypeError, ZeroDivisionError):
        pass
    return 0

@register.filter
def truncate_chars(value, max_length):
    """Truncate a string after a certain number of characters"""
    if len(value) > max_length:
        return value[:max_length] + "..."
    return value


# store/templatetags/custom_filters.py





@register.filter
def get_item(dictionary, key):
    """
    Returns dictionary[key] safely
    """
    if isinstance(dictionary, dict):
        return dictionary.get(key)
    return None



@register.filter
def split(value, key=";"):
    """
    Split a string by given separator
    Usage: {{ text|split:";" }}
    """
    if value:
        return value.split(key)
    return []


@register.filter
def subtract(val, arg):
    """Subtract arg from val"""
    try:
        return float(val) - float(arg)
    except:
        return 0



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
def calculate_discount_percent(original_price, discounted_price):
    """
    Calculate discount percentage: ((original - discounted) / original) * 100
    Usage: original_price|calculate_discount_percent:discounted_price
    """
    try:
        discount = ((float(original_price) - float(discounted_price)) / float(original_price)) * 100
        return int(discount)  # return as integer percent
    except (ValueError, ZeroDivisionError, TypeError):
        return 0



@register.filter
def percentage_discount(original_price, discounted_price):
    try:
        original = float(original_price)
        discounted = float(discounted_price)

        if original <= 0:
            return 0

        discount = ((original - discounted) / original) * 100
        return round(discount)

    except (ValueError, TypeError):
        return 0


@register.filter
def percentage_discount(original_price, discounted_price):
    try:
        original = float(original_price)
        discounted = float(discounted_price)

        if original <= 0:
            return 0

        discount = ((original - discounted) / original) * 100
        return round(discount)

    except (ValueError, TypeError):
        return 0


@register.filter
def divide(value, arg):
    """
    Divide value by arg
    """
    try:
        return float(value) / float(arg)
    except (ValueError, TypeError, ZeroDivisionError):
        return 0
