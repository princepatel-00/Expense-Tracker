import random
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from expenses.models import Budget, Category, Expense, Income
from expenses.utils import create_default_categories, shift_month

# (category, title, min amount, max amount)
SPENDING = [
    ("Food", "Groceries", 300, 2000),
    ("Food", "Restaurant", 250, 1500),
    ("Food", "Chai / Coffee", 20, 200),
    ("Transport", "Petrol", 300, 1500),
    ("Transport", "Metro / auto", 30, 400),
    ("Utilities", "Electricity bill", 600, 2500),
    ("Utilities", "Mobile & WiFi recharge", 299, 999),
    ("Entertainment", "Movie night", 250, 900),
    ("Entertainment", "OTT subscription", 149, 499),
    ("Health", "Pharmacy", 100, 800),
    ("Shopping", "Clothes", 800, 4000),
    ("Education", "Online course", 500, 3000),
    ("Other", "Miscellaneous", 50, 700),
]
PAYMENTS = ["cash", "card", "card", "bank", "wallet"]


def money(rng, low, high):
    return Decimal(str(rng.uniform(low, high))).quantize(Decimal("0.01"))


class Command(BaseCommand):
    help = "Create a demo user (demo / demo12345) with ~3 months of sample data."

    def handle(self, *args, **options):
        User = get_user_model()
        user, created = User.objects.get_or_create(username="demo", defaults={"email": "demo@example.com"})
        if created:
            user.set_password("demo12345")
            user.save()
        create_default_categories(user)

        if Expense.objects.filter(user=user).exists():
            self.stdout.write("Demo data already exists - nothing to do.")
            return

        rng = random.Random(42)  # deterministic demo data
        categories = {c.name: c for c in Category.objects.filter(user=user)}
        today = timezone.localdate()

        # Day-to-day spending over the last ~90 days.
        for days_ago in range(90):
            day = today - timedelta(days=days_ago)
            for _ in range(rng.choice([0, 1, 1, 2])):
                name, title, low, high = rng.choice(SPENDING)
                Expense.objects.create(
                    user=user,
                    category=categories[name],
                    title=title,
                    amount=money(rng, low, high),
                    date=day,
                    payment_method=rng.choice(PAYMENTS),
                )

        # Monthly rent + salary for the current and previous two months.
        for offset in (0, -1, -2):
            year, month = shift_month(today.year, today.month, offset)
            first = today.replace(year=year, month=month, day=1)
            Expense.objects.create(
                user=user, category=categories["Housing"], title="Rent",
                amount=Decimal("9000.00"), date=first, payment_method="bank",
            )
            Income.objects.create(user=user, source="Salary", amount=Decimal("45000.00"), date=first)
            if offset != -1:
                Income.objects.create(
                    user=user, source="Freelance",
                    amount=money(rng, 3000, 10000), date=min(first + timedelta(days=9), today),
                )

        # Monthly budgets.
        for name, limit in [("Food", "6000"), ("Transport", "2500"), ("Entertainment", "1500"), ("Shopping", "3000")]:
            Budget.objects.get_or_create(
                user=user, category=categories[name], defaults={"monthly_limit": Decimal(limit)}
            )

        self.stdout.write(self.style.SUCCESS("Demo data created. Log in with demo / demo12345"))
