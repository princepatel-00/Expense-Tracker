from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Budget, Category, Expense
from .utils import DEFAULT_CATEGORIES, create_default_categories, shift_month

User = get_user_model()


class BaseTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("alice", "alice@example.com", "pass12345")
        self.other = User.objects.create_user("bob", "bob@example.com", "pass12345")
        create_default_categories(self.user)
        create_default_categories(self.other)
        self.food = Category.objects.get(user=self.user, name="Food")
        self.transport = Category.objects.get(user=self.user, name="Transport")
        self.client.login(username="alice", password="pass12345")

    def make_expense(self, **kwargs):
        data = {
            "user": self.user,
            "title": "Lunch",
            "amount": Decimal("10.00"),
            "category": self.food,
            "date": timezone.localdate(),
        }
        data.update(kwargs)
        return Expense.objects.create(**data)


class UtilsTests(TestCase):
    def test_shift_month_wraps_years(self):
        self.assertEqual(shift_month(2026, 1, -1), (2025, 12))
        self.assertEqual(shift_month(2026, 12, 1), (2027, 1))
        self.assertEqual(shift_month(2026, 3, -5), (2025, 10))
        self.assertEqual(shift_month(2026, 6, 0), (2026, 6))


class AuthTests(BaseTestCase):
    def test_dashboard_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse("dashboard"))
        self.assertRedirects(response, f"{reverse('login')}?next={reverse('dashboard')}")

    def test_register_creates_user_and_default_categories(self):
        self.client.logout()
        response = self.client.post(
            reverse("register"),
            {
                "username": "carol",
                "email": "carol@example.com",
                "password1": "a-Strong-pass-123",
                "password2": "a-Strong-pass-123",
            },
        )
        self.assertRedirects(response, reverse("dashboard"))
        carol = User.objects.get(username="carol")
        self.assertEqual(Category.objects.filter(user=carol).count(), len(DEFAULT_CATEGORIES))

    def test_register_rejects_duplicate_email(self):
        self.client.logout()
        response = self.client.post(
            reverse("register"),
            {
                "username": "alice2",
                "email": "ALICE@example.com",
                "password1": "a-Strong-pass-123",
                "password2": "a-Strong-pass-123",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="alice2").exists())


class ExpenseTests(BaseTestCase):
    def test_add_expense(self):
        response = self.client.post(
            reverse("expense-add"),
            {
                "title": "Bus ticket",
                "amount": "2.50",
                "category": self.transport.pk,
                "date": timezone.localdate().isoformat(),
                "payment_method": "cash",
                "notes": "",
            },
        )
        self.assertRedirects(response, reverse("expense-list"))
        expense = Expense.objects.get(title="Bus ticket")
        self.assertEqual(expense.user, self.user)
        self.assertEqual(expense.amount, Decimal("2.50"))

    def test_rejects_non_positive_amount(self):
        response = self.client.post(
            reverse("expense-add"),
            {"title": "Bad", "amount": "0", "date": timezone.localdate().isoformat(), "payment_method": "cash"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Expense.objects.filter(title="Bad").exists())

    def test_cannot_use_another_users_category(self):
        bobs_food = Category.objects.get(user=self.other, name="Food")
        response = self.client.post(
            reverse("expense-add"),
            {
                "title": "Sneaky",
                "amount": "5.00",
                "category": bobs_food.pk,
                "date": timezone.localdate().isoformat(),
                "payment_method": "cash",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Expense.objects.filter(title="Sneaky").exists())

    def test_cannot_edit_or_delete_another_users_expense(self):
        theirs = self.make_expense(user=self.other, category=None)
        self.assertEqual(self.client.get(reverse("expense-edit", args=[theirs.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("expense-delete", args=[theirs.pk])).status_code, 404)
        self.assertTrue(Expense.objects.filter(pk=theirs.pk).exists())

    def test_list_only_shows_own_expenses(self):
        self.make_expense(title="Mine")
        self.make_expense(title="Theirs", user=self.other, category=None)
        response = self.client.get(reverse("expense-list"))
        titles = [e.title for e in response.context["expenses"]]
        self.assertEqual(titles, ["Mine"])

    def test_filter_by_category_and_total(self):
        self.make_expense(amount=Decimal("10.00"), category=self.food)
        self.make_expense(amount=Decimal("5.00"), category=self.transport)
        response = self.client.get(reverse("expense-list"), {"category": self.food.pk})
        self.assertEqual(len(response.context["expenses"]), 1)
        self.assertEqual(response.context["total"], Decimal("10.00"))

    def test_search_filter(self):
        self.make_expense(title="Pizza night")
        self.make_expense(title="Taxi")
        response = self.client.get(reverse("expense-list"), {"q": "pizza"})
        self.assertEqual([e.title for e in response.context["expenses"]], ["Pizza night"])

    def test_invalid_filter_input_does_not_crash(self):
        response = self.client.get(reverse("expense-list"), {"date_from": "not-a-date"})
        self.assertEqual(response.status_code, 200)

    def test_csv_export_neutralises_formulas(self):
        self.make_expense(title="=HYPERLINK(\"http://evil\")")
        response = self.client.get(reverse("expense-export"))
        self.assertEqual(response["Content-Type"], "text/csv")
        body = response.content.decode()
        self.assertIn("'=HYPERLINK", body)
        self.assertNotIn(",=HYPERLINK", body)


class CategoryAndBudgetTests(BaseTestCase):
    def test_duplicate_category_name_rejected_case_insensitively(self):
        response = self.client.post(reverse("category-add"), {"name": "food", "color": "#112233"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Category.objects.filter(user=self.user, name__iexact="food").count(), 1)

    def test_same_category_name_allowed_for_different_users(self):
        response = self.client.post(reverse("category-add"), {"name": "Pets", "color": "#112233"})
        self.assertRedirects(response, reverse("category-list"))
        self.assertTrue(Category.objects.filter(user=self.user, name="Pets").exists())
        self.assertFalse(Category.objects.filter(user=self.other, name="Pets").exists())

    def test_deleting_category_keeps_expenses(self):
        expense = self.make_expense()
        self.client.post(reverse("category-delete", args=[self.food.pk]))
        expense.refresh_from_db()
        self.assertIsNone(expense.category)

    def test_duplicate_budget_rejected(self):
        Budget.objects.create(user=self.user, category=self.food, monthly_limit=Decimal("100"))
        response = self.client.post(reverse("budget-add"), {"category": self.food.pk, "monthly_limit": "50"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Budget.objects.filter(user=self.user, category=self.food).count(), 1)

    def test_budget_progress_on_dashboard(self):
        Budget.objects.create(user=self.user, category=self.food, monthly_limit=Decimal("100"))
        self.make_expense(amount=Decimal("80.00"), category=self.food)
        response = self.client.get(reverse("dashboard"))
        row = response.context["budgets"][0]
        self.assertEqual(row["percent"], 80)
        self.assertEqual(row["status"], "warning")
        self.assertEqual(row["over_by"], Decimal("0"))

    def test_over_budget(self):
        Budget.objects.create(user=self.user, category=self.food, monthly_limit=Decimal("50"))
        self.make_expense(amount=Decimal("65.00"), category=self.food)
        row = self.client.get(reverse("dashboard")).context["budgets"][0]
        self.assertEqual(row["status"], "danger")
        self.assertEqual(row["over_by"], Decimal("15.00"))
        self.assertEqual(row["bar"], 100)


class DashboardTests(BaseTestCase):
    def test_dashboard_totals(self):
        self.make_expense(amount=Decimal("10.00"))
        self.make_expense(amount=Decimal("20.00"))
        self.make_expense(amount=Decimal("99.00"), user=self.other, category=None)
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_spent"], Decimal("30.00"))
        self.assertEqual(response.context["transaction_count"], 2)

    def test_dashboard_renders_with_no_data(self):
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_spent"], Decimal("0"))
        self.assertIsNone(response.context["change_percent"])


class RupeeAndIncomeSourceTests(TestCase):
    def test_inr_filter_uses_lakh_crore_grouping(self):
        from expenses.templatetags.money import inr

        self.assertEqual(inr(1234567.5), "₹12,34,567.50")
        self.assertEqual(inr(-120), "-₹120.00")

    def test_income_form_dropdown_and_custom_other(self):
        from expenses.forms import IncomeForm

        user = get_user_model().objects.create_user("inc", password="x12345678")
        base = {"amount": "5000", "date": timezone.localdate().isoformat()}

        form = IncomeForm({**base, "source": "Stipend"}, user=user)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save(commit=False).source, "Stipend")

        form = IncomeForm({**base, "source": "Other", "custom_source": "Tuition"}, user=user)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save(commit=False).source, "Tuition")
