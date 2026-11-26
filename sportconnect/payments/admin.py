from django.contrib import admin

from .models import (
    Commission,
    Invoice,
    InvoiceLine,
    Payment,
    PaymentMethod,
    PaymentWebhookEvent,
    Payout,
    PayoutDetail,
    Refund,
    Subscription,
    SubscriptionPlan,
)


class InvoiceLineInline(admin.TabularInline):
    model = InvoiceLine
    extra = 0


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ["public_id", "payer", "purpose", "status", "amount", "currency_code", "created_at"]
    list_filter = ["status", "purpose", "currency_code"]
    search_fields = ["public_id", "provider_reference", "payer__username"]
    readonly_fields = ["public_id"]


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ["invoice_number", "billed_to", "status", "total_amount", "currency_code", "due_on"]
    list_filter = ["status"]
    search_fields = ["invoice_number", "billed_to__username"]
    inlines = [InvoiceLineInline]


@admin.register(Refund)
class RefundAdmin(admin.ModelAdmin):
    list_display = ["payment", "amount", "currency_code", "status", "requested_by"]
    list_filter = ["status"]


@admin.register(SubscriptionPlan)
class SubscriptionPlanAdmin(admin.ModelAdmin):
    list_display = ["name", "price_amount", "currency_code", "billing_period", "is_active"]
    list_filter = ["is_active", "billing_period"]


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ["subscriber", "plan", "status", "current_period_end"]
    list_filter = ["status"]


@admin.register(PaymentWebhookEvent)
class PaymentWebhookEventAdmin(admin.ModelAdmin):
    list_display = ["provider", "event_type", "processed", "created_at"]
    list_filter = ["provider", "processed"]


@admin.register(Payout)
class PayoutAdmin(admin.ModelAdmin):
    list_display = ["payee", "amount", "currency_code", "status", "paid_at"]
    list_filter = ["status", "currency_code"]
    search_fields = ["payee__username", "reference"]


@admin.register(Commission)
class CommissionAdmin(admin.ModelAdmin):
    list_display = ["payment", "payee", "amount", "rate_percent", "status"]
    list_filter = ["status"]


@admin.register(PaymentMethod)
class PaymentMethodAdmin(admin.ModelAdmin):
    list_display = ["owner", "provider", "card_brand", "card_last4", "is_default", "is_active"]
    list_filter = ["provider", "is_active", "is_default"]
    search_fields = ["owner__username", "card_last4"]


@admin.register(PayoutDetail)
class PayoutDetailAdmin(admin.ModelAdmin):
    list_display = ["user", "bank_name", "account_holder", "branch_code", "account_type"]
    search_fields = ["user__username", "bank_name", "account_holder"]
