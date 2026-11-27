from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.utils import timezone

hex_color_validator = RegexValidator(
    regex=r"^#[0-9a-fA-F]{6}$",
    message="Enter a hex color such as #10b981.",
)


def positive_amount():
    return [MinValueValidator(Decimal("0.01"), message="Amount must be greater than zero.")]


class Category(models.Model):
    """A spending category. Every category belongs to exactly one user."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="expense_categories"
    )
    name = models.CharField(max_length=50)
    color = models.CharField(max_length=7, default="#10b981", validators=[hex_color_validator])

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"
        constraints = [
            models.UniqueConstraint(fields=["user", "name"], name="unique_category_per_user"),
        ]

    def __str__(self):
        return self.name


class Expense(models.Model):
    class PaymentMethod(models.TextChoices):
        CASH = "cash", "Cash"
        CARD = "card", "Debit/Credit card"
        BANK = "bank", "Bank transfer"
        WALLET = "wallet", "Digital wallet"
        OTHER = "other", "Other"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="expenses")
    category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, null=True, blank=True, related_name="expenses"
    )
    title = models.CharField(max_length=120)
    amount = models.DecimalField(max_digits=10, decimal_places=2, validators=positive_amount())
    date = models.DateField(default=timezone.localdate)
    payment_method = models.CharField(
        max_length=10, choices=PaymentMethod.choices, default=PaymentMethod.CARD
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-id"]
        indexes = [models.Index(fields=["user", "date"])]

    def __str__(self):
        return f"{self.title} ({self.amount})"


INCOME_SOURCES = [
    "Salary",
    "Stipend",
    "Investment returns",
    "Dividend",
    "Interest",
    "Freelance",
    "Business",
    "Rental income",
    "Pocket money",
    "Scholarship",
    "Bonus",
    "Gift",
    "Refund",
    "Other",
]


class Income(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="incomes")
    source = models.CharField(max_length=120)
    amount = models.DecimalField(max_digits=10, decimal_places=2, validators=positive_amount())
    date = models.DateField(default=timezone.localdate)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-id"]
        indexes = [models.Index(fields=["user", "date"])]

    def __str__(self):
        return f"{self.source} ({self.amount})"


class Budget(models.Model):
    """A monthly spending limit for one category."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="budgets")
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="budgets")
    monthly_limit = models.DecimalField(max_digits=10, decimal_places=2, validators=positive_amount())

    class Meta:
        ordering = ["category__name"]
        constraints = [
            models.UniqueConstraint(fields=["user", "category"], name="unique_budget_per_category"),
        ]

    def __str__(self):
        return f"{self.category} - {self.monthly_limit}/month"
