from django import template

register = template.Library()


@register.filter
def mod(value, arg):
    """Return value % arg."""
    try:
        return int(value) % int(arg)
    except (ValueError, TypeError, ZeroDivisionError):
        return 0
