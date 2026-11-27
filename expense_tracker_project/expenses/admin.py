from django.contrib import admin

from .models import Budget, Category, Expense, Income


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "color")
    list_filter = ("user",)
    search_fields = ("name", "user__username")


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "category", "amount", "date", "payment_method")
    list_filter = ("payment_method", "category", "date")
    search_fields = ("title", "notes", "user__username")
    date_hierarchy = "date"


@admin.register(Income)
class IncomeAdmin(admin.ModelAdmin):
    list_display = ("source", "user", "amount", "date")
    list_filter = ("date",)
    search_fields = ("source", "user__username")


@admin.register(Budget)
class BudgetAdmin(admin.ModelAdmin):
    list_display = ("category", "user", "monthly_limit")
    list_filter = ("user",)
