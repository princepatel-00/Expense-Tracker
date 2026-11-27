import csv
from datetime import date

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, Sum
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from .forms import (
    BudgetForm,
    CategoryForm,
    ExpenseFilterForm,
    ExpenseForm,
    IncomeForm,
    RegisterForm,
)
from .models import Budget, Category, Expense, Income
from .utils import ZERO, create_default_categories, csv_safe, shift_month, total_for


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        create_default_categories(user)
        login(request, user)
        messages.success(request, "Welcome! Your account is ready, and we added some starter categories.")
        return redirect("dashboard")
    return render(request, "registration/register.html", {"form": form})


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

def budget_progress(user, year, month):
    """Spent-vs-limit rows for every budget the user has, for the given month."""
    spent_by_category = {
        row["category"]: row["total"]
        for row in Expense.objects.filter(user=user, date__year=year, date__month=month)
        .order_by()
        .values("category")
        .annotate(total=Sum("amount"))
    }
    rows = []
    for budget in Budget.objects.filter(user=user).select_related("category"):
        spent = spent_by_category.get(budget.category_id, ZERO)
        percent = int(round(spent / budget.monthly_limit * 100)) if budget.monthly_limit else 0
        if percent >= 100:
            status = "danger"
        elif percent >= 80:
            status = "warning"
        else:
            status = "success"
        rows.append(
            {
                "budget": budget,
                "spent": spent,
                "remaining": budget.monthly_limit - spent,
                "over_by": max(spent - budget.monthly_limit, ZERO),
                "percent": percent,
                "bar": min(percent, 100),
                "status": status,
            }
        )
    return rows


@login_required
def dashboard(request):
    user = request.user
    today = timezone.localdate()
    expenses = Expense.objects.filter(user=user)
    incomes = Income.objects.filter(user=user)

    month_expenses = expenses.filter(date__year=today.year, date__month=today.month)
    total_spent = total_for(month_expenses)
    total_income = total_for(incomes.filter(date__year=today.year, date__month=today.month))

    # Compare against last month's spending.
    prev_year, prev_month = shift_month(today.year, today.month, -1)
    prev_spent = total_for(expenses.filter(date__year=prev_year, date__month=prev_month))
    change_percent = None
    if prev_spent:
        change_percent = int(round((total_spent - prev_spent) / prev_spent * 100))

    # Spending by category for the doughnut chart.
    breakdown = list(
        month_expenses.order_by()
        .values("category__name", "category__color")
        .annotate(total=Sum("amount"))
        .order_by("-total")
    )
    pie = {
        "labels": [row["category__name"] or "Uncategorized" for row in breakdown],
        "amounts": [float(row["total"]) for row in breakdown],
        "colors": [row["category__color"] or "#94a3b8" for row in breakdown],
    }

    # Income vs. spending for the last six months.
    months = []
    for offset in range(-5, 1):
        year, month = shift_month(today.year, today.month, offset)
        months.append(
            {
                "label": date(year, month, 1).strftime("%b %Y"),
                "spent": float(total_for(expenses.filter(date__year=year, date__month=month))),
                "income": float(total_for(incomes.filter(date__year=year, date__month=month))),
            }
        )

    context = {
        "month_label": today.strftime("%B %Y"),
        "total_spent": total_spent,
        "total_income": total_income,
        "balance": total_income - total_spent,
        "transaction_count": month_expenses.count(),
        "change_percent": change_percent,
        "budgets": budget_progress(user, today.year, today.month),
        "recent_expenses": expenses.select_related("category")[:8],
        "chart_data": {"pie": pie, "months": months},
    }
    return render(request, "expenses/dashboard.html", context)


# ---------------------------------------------------------------------------
# Shared view mixins
# ---------------------------------------------------------------------------

class OwnedQuerysetMixin(LoginRequiredMixin):
    """Restrict every lookup to objects owned by the current user (404 otherwise)."""

    def get_queryset(self):
        return super().get_queryset().filter(user=self.request.user)


class UserFormMixin(OwnedQuerysetMixin):
    """Shared behaviour for create/update views."""

    template_name = "expenses/form.html"
    title = ""
    success_message = "Saved."

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        form.instance.user = self.request.user
        response = super().form_valid(form)
        messages.success(self.request, self.success_message)
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = self.title
        context["cancel_url"] = self.success_url
        return context


class ConfirmDeleteMixin(OwnedQuerysetMixin):
    template_name = "expenses/confirm_delete.html"
    success_message = "Deleted."
    warning = ""

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, self.success_message)
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["cancel_url"] = self.success_url
        context["warning"] = self.warning
        return context


# ---------------------------------------------------------------------------
# Expenses
# ---------------------------------------------------------------------------

class ExpenseListView(LoginRequiredMixin, ListView):
    template_name = "expenses/expense_list.html"
    context_object_name = "expenses"
    paginate_by = 15

    def get_queryset(self):
        queryset = Expense.objects.filter(user=self.request.user).select_related("category")
        self.filter_form = ExpenseFilterForm(self.request.GET or None, user=self.request.user)
        self.filtered = self.filter_form.filter(queryset)
        return self.filtered

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        params = self.request.GET.copy()
        params.pop("page", None)
        context["filter_form"] = self.filter_form
        context["total"] = total_for(self.filtered)
        context["query_string"] = params.urlencode()
        return context


class ExpenseCreateView(UserFormMixin, CreateView):
    model = Expense
    form_class = ExpenseForm
    success_url = reverse_lazy("expense-list")
    title = "Add expense"
    success_message = "Expense added."


class ExpenseUpdateView(UserFormMixin, UpdateView):
    model = Expense
    form_class = ExpenseForm
    success_url = reverse_lazy("expense-list")
    title = "Edit expense"
    success_message = "Expense updated."


class ExpenseDeleteView(ConfirmDeleteMixin, DeleteView):
    model = Expense
    success_url = reverse_lazy("expense-list")
    success_message = "Expense deleted."


@login_required
def export_expenses_csv(request):
    """Download the (optionally filtered) expense list as a CSV file."""
    queryset = Expense.objects.filter(user=request.user).select_related("category")
    queryset = ExpenseFilterForm(request.GET or None, user=request.user).filter(queryset)

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="expenses.csv"'
    writer = csv.writer(response)
    writer.writerow(["Date", "Title", "Category", "Amount", "Payment method", "Notes"])
    for expense in queryset:
        writer.writerow(
            [
                expense.date.isoformat(),
                csv_safe(expense.title),
                csv_safe(expense.category.name if expense.category else ""),
                expense.amount,
                expense.get_payment_method_display(),
                csv_safe(expense.notes),
            ]
        )
    return response


# ---------------------------------------------------------------------------
# Income
# ---------------------------------------------------------------------------

class IncomeListView(LoginRequiredMixin, ListView):
    template_name = "expenses/income_list.html"
    context_object_name = "incomes"
    paginate_by = 15

    def get_queryset(self):
        return Income.objects.filter(user=self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["total"] = total_for(self.get_queryset())
        return context


class IncomeCreateView(UserFormMixin, CreateView):
    model = Income
    form_class = IncomeForm
    success_url = reverse_lazy("income-list")
    title = "Add income"
    success_message = "Income added."


class IncomeUpdateView(UserFormMixin, UpdateView):
    model = Income
    form_class = IncomeForm
    success_url = reverse_lazy("income-list")
    title = "Edit income"
    success_message = "Income updated."


class IncomeDeleteView(ConfirmDeleteMixin, DeleteView):
    model = Income
    success_url = reverse_lazy("income-list")
    success_message = "Income deleted."


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------

class CategoryListView(LoginRequiredMixin, ListView):
    template_name = "expenses/category_list.html"
    context_object_name = "categories"

    def get_queryset(self):
        return Category.objects.filter(user=self.request.user).annotate(expense_count=Count("expenses"))


class CategoryCreateView(UserFormMixin, CreateView):
    model = Category
    form_class = CategoryForm
    success_url = reverse_lazy("category-list")
    title = "Add category"
    success_message = "Category added."


class CategoryUpdateView(UserFormMixin, UpdateView):
    model = Category
    form_class = CategoryForm
    success_url = reverse_lazy("category-list")
    title = "Edit category"
    success_message = "Category updated."


class CategoryDeleteView(ConfirmDeleteMixin, DeleteView):
    model = Category
    success_url = reverse_lazy("category-list")
    success_message = "Category deleted."
    warning = (
        "Expenses in this category will be kept but become uncategorized, "
        "and any budget for this category will be deleted."
    )


# ---------------------------------------------------------------------------
# Budgets
# ---------------------------------------------------------------------------

@login_required
def budget_list(request):
    today = timezone.localdate()
    context = {
        "month_label": today.strftime("%B %Y"),
        "budgets": budget_progress(request.user, today.year, today.month),
    }
    return render(request, "expenses/budget_list.html", context)


class BudgetCreateView(UserFormMixin, CreateView):
    model = Budget
    form_class = BudgetForm
    success_url = reverse_lazy("budget-list")
    title = "Add budget"
    success_message = "Budget added."


class BudgetUpdateView(UserFormMixin, UpdateView):
    model = Budget
    form_class = BudgetForm
    success_url = reverse_lazy("budget-list")
    title = "Edit budget"
    success_message = "Budget updated."


class BudgetDeleteView(ConfirmDeleteMixin, DeleteView):
    model = Budget
    success_url = reverse_lazy("budget-list")
    success_message = "Budget deleted."
