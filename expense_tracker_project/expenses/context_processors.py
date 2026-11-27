from django.conf import settings


def currency(request):
    """Expose the configured currency symbol to every template as {{ CURRENCY }}."""
    return {"CURRENCY": settings.CURRENCY_SYMBOL}
