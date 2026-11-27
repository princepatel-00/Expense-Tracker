from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.db.models import Q

from .models import INCOME_SOURCES, Budget, Category, Expense, Income

User = get_user_model()


class BootstrapMixin:
    """Add Bootstrap 5 CSS classes to every widget on the form."""

    def style_fields(self):
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                css = "form-check-input"
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                css = "form-select"
            else:
                css = "form-control"
            existing = widget.attrs.get("class", "")
            widget.attrs["class"] = f"{existing} {css}".strip()


# --- Auth -----------------------------------------------------------------

class LoginForm(BootstrapMixin, AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.style_fields()


class RegisterForm(BootstrapMixin, UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.style_fields()

    def clean_email(self):
        email = self.cleaned_data["email"].strip()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email


# --- Per-user model forms -------------------------------------------------

class UserScopedForm(BootstrapMixin, forms.ModelForm):
    """Base for forms whose choices and validation depend on the current user."""

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        if "category" in self.fields:
            self.fields["category"].queryset = Category.objects.filter(user=user)
        self.style_fields()


class ExpenseForm(UserScopedForm):
    class Meta:
        model = Expense
        fields = ["title", "amount", "category", "date", "payment_method", "notes"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "notes": forms.Textarea(attrs={"rows": 2}),
            "amount": forms.NumberInput(attrs={"step": "0.01", "min": "0.01"}),
        }


class IncomeForm(UserScopedForm):
    """Income source is picked from a list; choosing "Other" lets you type your own."""

    source = forms.ChoiceField(choices=[(name, name) for name in INCOME_SOURCES])
    custom_source = forms.CharField(
        required=False, max_length=120, label="Specify source",
        widget=forms.TextInput(attrs={"placeholder": "e.g. Tuition, Cashback..."}),
    )

    class Meta:
        model = Income
        fields = ["source", "custom_source", "amount", "date", "notes"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "notes": forms.Textarea(attrs={"rows": 2}),
            "amount": forms.NumberInput(attrs={"step": "0.01", "min": "0.01"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Editing an older entry whose source isn't in the list -> show it as "Other".
        saved = self.instance.source if self.instance.pk else ""
        if saved and saved not in INCOME_SOURCES:
            self.initial["source"] = "Other"
            self.initial["custom_source"] = saved

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("source") == "Other":
            custom = (cleaned.get("custom_source") or "").strip()
            if custom:
                cleaned["source"] = custom
        return cleaned


class CategoryForm(UserScopedForm):
    class Meta:
        model = Category
        fields = ["name", "color"]
        widgets = {"color": forms.TextInput(attrs={"type": "color", "class": "form-control-color"})}

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        duplicates = Category.objects.filter(user=self.user, name__iexact=name)
        if self.instance.pk:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise forms.ValidationError("You already have a category with this name.")
        return name


class BudgetForm(UserScopedForm):
    class Meta:
        model = Budget
        fields = ["category", "monthly_limit"]
        widgets = {"monthly_limit": forms.NumberInput(attrs={"step": "0.01", "min": "0.01"})}

    def clean_category(self):
        category = self.cleaned_data["category"]
        duplicates = Budget.objects.filter(user=self.user, category=category)
        if self.instance.pk:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise forms.ValidationError("A budget for this category already exists. Edit it instead.")
        return category


# --- Filtering ------------------------------------------------------------

class ExpenseFilterForm(BootstrapMixin, forms.Form):
    """Validates GET parameters for the expense list and the CSV export."""

    q = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Search title or notes..."}),
    )
    category = forms.ModelChoiceField(
        queryset=Category.objects.none(), required=False, empty_label="All categories"
    )
    date_from = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    date_to = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.filter(user=user)
        self.style_fields()

    def filter(self, queryset):
        """Apply the (valid) filters to an Expense queryset. Invalid input is ignored."""
        if not self.is_valid():
            return queryset
        data = self.cleaned_data
        if data["q"]:
            queryset = queryset.filter(Q(title__icontains=data["q"]) | Q(notes__icontains=data["q"]))
        if data["category"]:
            queryset = queryset.filter(category=data["category"])
        if data["date_from"]:
            queryset = queryset.filter(date__gte=data["date_from"])
        if data["date_to"]:
            queryset = queryset.filter(date__lte=data["date_to"])
        return queryset
