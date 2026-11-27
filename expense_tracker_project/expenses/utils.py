from decimal import Decimal

from django.db.models import Sum

DEFAULT_CATEGORIES = [
    ("Food", "#f97316"),
    ("Transport", "#3b82f6"),
    ("Housing", "#8b5cf6"),
    ("Utilities", "#06b6d4"),
    ("Entertainment", "#ec4899"),
    ("Health", "#10b981"),
    ("Shopping", "#eab308"),
    ("Education", "#6366f1"),
    ("Other", "#64748b"),
]

ZERO = Decimal("0")


def create_default_categories(user):
    """Give a new user a sensible starter set of categories (idempotent)."""
    from .models import Category

    for name, color in DEFAULT_CATEGORIES:
        Category.objects.get_or_create(user=user, name=name, defaults={"color": color})


def shift_month(year, month, delta):
    """Return (year, month) moved by `delta` months (delta may be negative)."""
    index = year * 12 + (month - 1) + delta
    new_year, new_month = divmod(index, 12)
    return new_year, new_month + 1


def total_for(queryset):
    """Sum of `amount` for a queryset, or 0 if it is empty."""
    return queryset.aggregate(total=Sum("amount"))["total"] or ZERO


def csv_safe(value):
    """Neutralise spreadsheet formula injection in CSV cells.

    Cells starting with = + - @ (or tab/CR) are interpreted as formulas by Excel
    and LibreOffice, so prefix them with a single quote.
    """
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text
