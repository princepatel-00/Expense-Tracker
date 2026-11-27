from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django import template
from django.conf import settings

register = template.Library()


def indian_group(digits):
    """'1234567' -> '12,34,567' (lakh / crore grouping)."""
    if len(digits) <= 3:
        return digits
    head, tail = digits[:-3], digits[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ",".join(parts + [tail])


@register.filter
def inr(value, decimals=2):
    """Format a number as rupees: 1234567.5 -> ₹12,34,567.50 (negatives: -₹120.00)."""
    try:
        amount = Decimal(str(value))
        places = int(decimals)
    except (InvalidOperation, ValueError, TypeError):
        return value
    amount = amount.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    sign = "-" if amount < 0 else ""
    whole, _, fraction = f"{abs(amount):f}".partition(".")
    text = indian_group(whole)
    if places:
        text += "." + fraction.ljust(places, "0")
    return f"{sign}{settings.CURRENCY_SYMBOL}{text}"
