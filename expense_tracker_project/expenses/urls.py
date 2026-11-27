from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("register/", views.register, name="register"),

    # Expenses
    path("expenses/", views.ExpenseListView.as_view(), name="expense-list"),
    path("expenses/add/", views.ExpenseCreateView.as_view(), name="expense-add"),
    path("expenses/export/", views.export_expenses_csv, name="expense-export"),
    path("expenses/<int:pk>/edit/", views.ExpenseUpdateView.as_view(), name="expense-edit"),
    path("expenses/<int:pk>/delete/", views.ExpenseDeleteView.as_view(), name="expense-delete"),

    # Income
    path("income/", views.IncomeListView.as_view(), name="income-list"),
    path("income/add/", views.IncomeCreateView.as_view(), name="income-add"),
    path("income/<int:pk>/edit/", views.IncomeUpdateView.as_view(), name="income-edit"),
    path("income/<int:pk>/delete/", views.IncomeDeleteView.as_view(), name="income-delete"),

    # Categories
    path("categories/", views.CategoryListView.as_view(), name="category-list"),
    path("categories/add/", views.CategoryCreateView.as_view(), name="category-add"),
    path("categories/<int:pk>/edit/", views.CategoryUpdateView.as_view(), name="category-edit"),
    path("categories/<int:pk>/delete/", views.CategoryDeleteView.as_view(), name="category-delete"),

    # Budgets
    path("budgets/", views.budget_list, name="budget-list"),
    path("budgets/add/", views.BudgetCreateView.as_view(), name="budget-add"),
    path("budgets/<int:pk>/edit/", views.BudgetUpdateView.as_view(), name="budget-edit"),
    path("budgets/<int:pk>/delete/", views.BudgetDeleteView.as_view(), name="budget-delete"),
]
