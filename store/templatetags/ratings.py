from django import template

register = template.Library()

@register.simple_tag
def show_rating(value):
    """Example: return stars for a rating"""
    return "★" * int(value) + "☆" * (5 - int(value))
