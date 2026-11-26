from django.conf import settings
from django.contrib import messages
from django.db import IntegrityError
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.views.generic import DetailView, ListView

from core.permissions import has_capability
from core.view_mixins import apply_search, status_tab_context
from .exceptions import PaymentStateError
from .forms import (
    PaymentMethodForm, PayoutDetailForm, RefundRequestForm,
)
from .models import (
    Invoice, Payment, PaymentMethod, PaymentWebhookEvent, Payout,
    Refund, Subscription, SubscriptionPlan,
)
from .providers.payfast import PayFastProvider
from .services import (
    create_booking_payment, create_invoice_payment, enable_auto_renew,
    get_payment_provider, get_or_create_payout_detail, mark_payout_paid,
    process_refund, record_webhook_event, remove_payment_method,
    request_refund, save_payment_method, save_payout_detail, set_default_payment_method,
    subscribe_user,
)


class PaymentListView(LoginRequiredMixin, ListView):
    model = Payment
    paginate_by = 20
    context_object_name = "payment_list"

    def get_queryset(self):
        queryset = Payment.objects.filter(
            Q(payer=self.request.user) | Q(payee=self.request.user)
        ).select_related("payer", "payee")
        self._base_qs = queryset
        status = self.request.GET.get("status", "")
        if status in Payment.Status.values:
            queryset = queryset.filter(status=status)
        return apply_search(
            queryset,
            self.request,
            ["description", "payer__username", "payee__username"],
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                Payment.Status.choices,
            )
        )
        context["payment_summary"] = Payment.objects.filter(
            Q(payer=self.request.user) | Q(payee=self.request.user)
        ).aggregate(
            total=Count("pk"),
            pending=Count("pk", filter=Q(status=Payment.Status.PENDING)),
            paid=Count("pk", filter=Q(status=Payment.Status.PAID)),
        )
        return context


class PaymentDetailView(LoginRequiredMixin, DetailView):
    model = Payment
    slug_field = "public_id"
    slug_url_kwarg = "public_id"
    context_object_name = "payment"

    def get_queryset(self):
        return Payment.objects.filter(
            Q(payer=self.request.user) | Q(payee=self.request.user)
        ).select_related("payer", "payee")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["refunds"] = self.object.refunds.select_related("requested_by").order_by("-created_at")
        context["can_request_refund"] = (
            self.object.status == Payment.Status.PAID
            and self.object.payer_id == self.request.user.pk
        )
        context["booking"] = self.object.bookings.select_related(
            "service"
        ).first()
        context["receipt_reference"] = self.object.public_id
        return context


class InvoiceListView(LoginRequiredMixin, ListView):
    model = Invoice
    paginate_by = 20
    context_object_name = "invoice_list"

    def get_queryset(self):
        queryset = Invoice.objects.filter(
            Q(billed_to=self.request.user) | Q(issued_by=self.request.user)
        )
        self._base_qs = queryset
        status = self.request.GET.get("status", "")
        if status in Invoice.Status.values:
            queryset = queryset.filter(status=status)
        return apply_search(
            queryset,
            self.request,
            ["invoice_number", "billed_to__username", "issued_by__username"],
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                Invoice.Status.choices,
            )
        )
        return context


class InvoiceDetailView(LoginRequiredMixin, DetailView):
    model = Invoice
    slug_field = "public_id"
    slug_url_kwarg = "public_id"
    context_object_name = "invoice"

    def get_queryset(self):
        user = self.request.user
        queryset = Invoice.objects.select_related("billed_to", "issued_by").prefetch_related("lines")
        if has_capability(user, "payments.manage"):
            return queryset
        return queryset.filter(Q(billed_to=user) | Q(issued_by=user))

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        invoice = self.object
        user = self.request.user
        context["payments"] = invoice.payments.select_related("payer", "payee")
        context["can_pay"] = (
            user.is_authenticated
            and invoice.billed_to_id == user.pk
            and invoice.status
            in (
                Invoice.Status.ISSUED,
                Invoice.Status.OVERDUE,
                Invoice.Status.PARTIALLY_PAID,
            )
        )
        context["can_void"] = (
            user.is_authenticated
            and invoice.status
            in (Invoice.Status.DRAFT, Invoice.Status.ISSUED, Invoice.Status.OVERDUE)
            and (has_capability(user, "payments.manage") or invoice.issued_by_id == user.pk)
        )
        return context


@login_required
@require_POST
def invoice_pay(request, public_id):
    invoice = get_object_or_404(
        Invoice.objects.select_related("billed_to", "issued_by"),
        public_id=public_id,
    )
    if invoice.billed_to_id != request.user.pk and not has_capability(request.user, "payments.manage"):
        messages.error(request, "Permission denied.")
        return redirect("payments:invoice_detail", public_id=invoice.public_id)
    if invoice.status not in (
        Invoice.Status.ISSUED,
        Invoice.Status.OVERDUE,
        Invoice.Status.PARTIALLY_PAID,
    ):
        messages.error(request, "This invoice cannot be paid in its current state.")
        return redirect("payments:invoice_detail", public_id=invoice.public_id)
    payment = create_invoice_payment(invoice)
    messages.success(request, "Payment created.")
    return redirect("payments:payment_detail", public_id=payment.public_id)


@login_required
@require_POST
def invoice_void(request, public_id):
    invoice = get_object_or_404(Invoice, public_id=public_id)
    if not has_capability(request.user, "payments.manage") and invoice.issued_by_id != request.user.pk:
        messages.error(request, "Permission denied.")
        return redirect("payments:invoice_detail", public_id=invoice.public_id)
    if invoice.status not in (
        Invoice.Status.DRAFT,
        Invoice.Status.ISSUED,
        Invoice.Status.OVERDUE,
    ):
        messages.error(request, "Only unpaid invoices can be voided.")
        return redirect("payments:invoice_detail", public_id=invoice.public_id)
    invoice.status = Invoice.Status.VOID
    invoice.save(update_fields=["status", "updated_at"])
    messages.success(request, "Invoice voided.")
    return redirect("payments:invoice_detail", public_id=invoice.public_id)


@login_required
@require_POST
def booking_payment_create(request, booking_id):
    from bookings.models import Booking

    booking = get_object_or_404(
        Booking.objects.select_related("service", "payment"),
        pk=booking_id,
        owner=request.user,
    )
    if booking.status not in (Booking.Status.PENDING, Booking.Status.CONFIRMED):
        messages.error(request, "Payment can only be created for active bookings.")
        return redirect("bookings:booking_detail", pk=booking.pk)
    amount = booking.service.rate_amount
    payment = create_booking_payment(booking, amount=amount)
    provider = get_payment_provider(payment.provider or "stub")
    checkout = provider.checkout_context(payment, request)
    if checkout:
        return render(
            request,
            "payments/payment_checkout.html",
            {"payment": payment, "checkout": checkout},
        )
    messages.success(request, "Payment created.")
    return redirect("payments:payment_detail", public_id=payment.public_id)


@login_required
@require_POST
def payment_capture(request, public_id):
    payment = get_object_or_404(
        Payment.objects.filter(
            Q(payer=request.user) | Q(payee=request.user)
        ),
        public_id=public_id,
    )
    provider_name = payment.provider or "stub"
    if provider_name != "stub":
        messages.error(
            request,
            "This payment must be completed through the provider checkout.",
        )
        return redirect("payments:payment_detail", public_id=payment.public_id)
    provider = get_payment_provider(provider_name)
    if payment.status != Payment.Status.PENDING:
        messages.error(request, "Only pending payments can be captured.")
        return redirect("payments:payment_detail", public_id=payment.public_id)
    provider.capture(payment)
    messages.success(request, "Payment captured.")
    return redirect("payments:payment_detail", public_id=payment.public_id)


@login_required
def payment_webhook_events(request):
    if not has_capability(request.user, "payments.manage"):
        events = PaymentWebhookEvent.objects.none()
    else:
        events = PaymentWebhookEvent.objects.all()[:50]
    return render(
        request,
        "payments/payment_webhook_events.html",
        {"events": events},
    )


class SubscriptionPlanListView(ListView):
    model = SubscriptionPlan
    paginate_by = 20
    context_object_name = "subscriptionplan_list"
    template_name = "payments/subscriptionplan_list.html"

    def get_queryset(self):
        return apply_search(
            SubscriptionPlan.objects.filter(is_active=True).order_by(
                "price_amount"
            ),
            self.request,
            ["name", "description"],
        )


class SubscriptionListView(LoginRequiredMixin, ListView):
    model = Subscription
    paginate_by = 20
    context_object_name = "subscription_list"
    template_name = "payments/subscription_list.html"

    def get_queryset(self):
        queryset = Subscription.objects.filter(
            subscriber=self.request.user
        ).select_related("plan")
        self._base_qs = queryset
        status = self.request.GET.get("status", "")
        if status in Subscription.Status.values:
            queryset = queryset.filter(status=status)
        return apply_search(queryset, self.request, ["plan__name"])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                Subscription.Status.choices,
            )
        )
        context["auto_renew_enabled"] = getattr(settings, "SUBSCRIPTION_AUTO_RENEW", False)
        return context


@login_required
@require_POST
def subscription_subscribe(request, pk):
    plan = get_object_or_404(SubscriptionPlan, pk=pk, is_active=True)
    payment = subscribe_user(request.user, plan)
    provider = get_payment_provider(payment.provider or "stub")
    checkout = provider.checkout_context(payment, request)
    if checkout:
        return render(
            request, "payments/payment_checkout.html",
            {"payment": payment, "checkout": checkout},
        )
    messages.success(request, "Subscription payment created.")
    return redirect("payments:payment_detail", public_id=payment.public_id)


@login_required
@require_POST
def subscription_cancel(request, pk):
    subscription = get_object_or_404(
        Subscription, pk=pk, subscriber=request.user
    )
    if subscription.status in (Subscription.Status.ACTIVE, Subscription.Status.PAST_DUE):
        from django.utils import timezone
        subscription.cancelled_at = timezone.now()
        subscription.save(update_fields=["cancelled_at", "updated_at"])
        messages.success(
            request,
            "Subscription cancelled — access continues until the end of the current period.",
        )
    return redirect("payments:subscription_list")


@login_required
def payment_checkout(request, public_id):
    payment = get_object_or_404(
        Payment.objects.filter(payer=request.user), public_id=public_id
    )
    provider = get_payment_provider(payment.provider or "stub")
    checkout = provider.checkout_context(payment, request)
    if not checkout:
        messages.error(request, "This payment cannot be checked out online.")
        return redirect("payments:payment_detail", public_id=payment.public_id)
    return render(
        request, "payments/payment_checkout.html",
        {"payment": payment, "checkout": checkout},
    )


class PaymentMethodListView(LoginRequiredMixin, ListView):
    model = PaymentMethod
    paginate_by = 20
    context_object_name = "paymentmethod_list"
    template_name = "payments/paymentmethod_list.html"

    def get_queryset(self):
        return PaymentMethod.objects.filter(
            owner=self.request.user, is_active=True
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["method_form"] = PaymentMethodForm()
        context["auto_renew_enabled"] = getattr(settings, "SUBSCRIPTION_AUTO_RENEW", False)
        return context


@login_required
@require_POST
def payment_method_add(request):
    form = PaymentMethodForm(request.POST)
    if form.is_valid():
        data = form.cleaned_data
        save_payment_method(
            owner=request.user,
            provider=data["provider"],
            provider_token=data["provider_token"],
            card_brand=data.get("card_brand", ""),
            card_last4=data.get("card_last4", ""),
            expiry_month=data.get("expiry_month"),
            expiry_year=data.get("expiry_year"),
            make_default=not PaymentMethod.objects.filter(
                owner=request.user, is_active=True
            ).exists(),
        )
        messages.success(request, "Payment method saved.")
    else:
        for error in form.errors.values():
            for e in error:
                messages.error(request, e)
    return redirect("payments:paymentmethod_list")


@login_required
@require_POST
def payment_method_remove(request, pk):
    method = get_object_or_404(
        PaymentMethod, pk=pk, owner=request.user, is_active=True
    )
    remove_payment_method(method)
    messages.success(request, "Payment method removed.")
    return redirect("payments:paymentmethod_list")


@login_required
@require_POST
def payment_method_set_default(request, pk):
    method = get_object_or_404(
        PaymentMethod, pk=pk, owner=request.user, is_active=True
    )
    try:
        set_default_payment_method(method)
    except PaymentStateError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, "Default payment method updated.")
    return redirect("payments:paymentmethod_list")


@login_required
def payout_detail_edit(request):
    detail = get_or_create_payout_detail(request.user)
    if request.method == "POST":
        form = PayoutDetailForm(request.POST, instance=detail)
        if form.is_valid():
            save_payout_detail(request.user, **form.cleaned_data)
            messages.success(request, "Payout details saved.")
            return redirect("payments:payout_detail_edit")
    else:
        form = PayoutDetailForm(instance=detail)
    return render(
        request,
        "payments/payoutdetail_form.html",
        {"form": form, "detail": detail},
    )


@login_required
@require_POST
def subscription_autorenew(request, pk):
    subscription = get_object_or_404(
        Subscription, pk=pk, subscriber=request.user
    )
    enable = request.POST.get("action") == "enable"
    try:
        if enable:
            enable_auto_renew(subscription)
            messages.success(request, "Auto-renewal enabled.")
        else:
            subscription.auto_renew = False
            subscription.next_charge_at = None
            subscription.save(
                update_fields=["auto_renew", "next_charge_at", "updated_at"]
            )
            messages.success(request, "Auto-renewal disabled.")
    except PaymentStateError as exc:
        messages.error(request, str(exc))
    return redirect("payments:subscription_list")


class PayoutApprovalListView(LoginRequiredMixin, ListView):
    """Staff screen listing pending payouts with payee banking details."""

    model = Payout
    paginate_by = 20
    context_object_name = "payout_list"
    template_name = "payments/payout_approval_list.html"

    def dispatch(self, request, *args, **kwargs):
        if not has_capability(request.user, "payments.manage"):
            from django.core.exceptions import PermissionDenied
            raise PermissionDenied("Staff access required")
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        return (
            Payout.objects.filter(
                status__in=[Payout.Status.PENDING, Payout.Status.PROCESSING]
            )
            .select_related("payee", "payee__payout_detail")
            .order_by("created_at")
        )


@login_required
@require_POST
def payout_mark_paid(request, pk):
    if not has_capability(request.user, "payments.manage"):
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied("Staff access required")
    payout = get_object_or_404(Payout, pk=pk)
    try:
        mark_payout_paid(payout, processed_by=request.user)
    except PaymentStateError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, "Payout marked as paid.")
    return redirect("payments:payout_approval_list")


class PayoutListView(LoginRequiredMixin, ListView):
    model = Payout
    paginate_by = 20
    context_object_name = "payout_list"
    template_name = "payments/payout_list.html"

    def get_queryset(self):
        qs = Payout.objects.filter(payee=self.request.user)
        self._base_qs = qs
        status = self.request.GET.get("status", "")
        if status in Payout.Status.values:
            qs = qs.filter(status=status)
        return apply_search(qs, self.request, ["reference", "notes"])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                Payout.Status.choices,
            )
        )
        return context


class RefundListView(LoginRequiredMixin, ListView):
    model = Refund
    paginate_by = 20
    context_object_name = "refund_list"
    template_name = "payments/refund_list.html"

    def get_queryset(self):
        user = self.request.user
        qs = Refund.objects.select_related("payment", "requested_by")
        if not has_capability(user, "payments.manage"):
            qs = qs.filter(Q(payment__payer=user) | Q(payment__payee=user))
        self._base_qs = qs
        status = self.request.GET.get("status", "")
        if status in Refund.Status.values:
            qs = qs.filter(status=status)
        return apply_search(qs, self.request, ["reason", "payment__description"])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                Refund.Status.choices,
            )
        )
        return context


@login_required
def payment_refund_request(request, public_id):
    payment = get_object_or_404(
        Payment.objects.filter(payer=request.user), public_id=public_id
    )
    if request.method == "POST":
        form = RefundRequestForm(request.POST)
        if form.is_valid():
            try:
                refund = request_refund(
                    payment,
                    requested_by=request.user,
                    amount=form.cleaned_data["amount"],
                    reason=form.cleaned_data.get("reason", ""),
                )
            except PaymentStateError as exc:
                messages.error(request, str(exc))
            else:
                messages.success(request, "Refund request submitted.")
                return redirect("payments:refund_list")
    else:
        form = RefundRequestForm(initial={"amount": payment.amount})
    return render(
        request,
        "payments/refund_form.html",
        {"form": form, "payment": payment},
    )


@login_required
@require_POST
def refund_process(request, pk):
    if not has_capability(request.user, "payments.manage"):
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied("Staff access required")
    refund = get_object_or_404(Refund, pk=pk)
    try:
        process_refund(refund)
    except PaymentStateError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, "Refund processed.")
    return redirect("payments:refund_list")


@csrf_exempt
@require_POST
def payfast_itn(request):
    """PayFast Instant Transaction Notification endpoint."""
    from decimal import Decimal, InvalidOperation

    provider = PayFastProvider()
    data = provider.verify_itn(request.POST)
    if data is None:
        return HttpResponse("invalid signature", status=400)
    from .schemas import PayFastItn
    from pydantic import ValidationError

    try:
        PayFastItn.model_validate(data)
    except ValidationError:
        return HttpResponse("invalid itn payload", status=400)

    # Server-side validation POST back to PayFast (in addition to signature).
    if getattr(settings, "PAYFAST_VALIDATE_ITN", True):
        verdict = provider.validate_itn(request.POST)
        if verdict == "INVALID":
            return HttpResponse("itn validation failed", status=400)
    payment = None
    m_payment_id = data.get("m_payment_id", "")
    try:
        payment = Payment.objects.filter(public_id=m_payment_id).first()
    except (ValueError, Payment.DoesNotExist):
        payment = None
    event_type = {
        "COMPLETE": "payment.paid",
        "FAILED": "payment.failed",
    }.get(data.get("payment_status", ""), "payment.other")

    # Deduplicate repeated ITNs for the same PayFast transaction.
    pf_payment_id = data.get("pf_payment_id", "")
    if pf_payment_id and PaymentWebhookEvent.objects.filter(
        provider="payfast",
        event_type=event_type,
        payload__pf_payment_id=pf_payment_id,
        processed_at__isnull=False,
    ).exists():
        return HttpResponse("OK")

    # Reconcile the notified amount against the payment before capturing.
    if payment and event_type == "payment.paid":
        try:
            gross = Decimal(str(data.get("amount_gross", "")))
        except InvalidOperation:
            gross = None
        if gross is None or gross != payment.amount:
            event = record_webhook_event("payfast", event_type, data, payment=payment)
            event.error = "amount_gross does not match payment amount"
            event.processed_at = timezone.now()
            event.save(update_fields=["error", "processed_at", "updated_at"])
            return HttpResponse("amount mismatch", status=400)

    try:
        event = record_webhook_event("payfast", event_type, data, payment=payment)
    except IntegrityError:
        # Lost a dedupe race — the constraint already recorded this ITN.
        return HttpResponse("OK")
    from .tasks import process_payment_webhook_task

    process_payment_webhook_task.delay(event.pk)
    return HttpResponse("OK")


@csrf_exempt
@require_POST
def ozow_itn(request):
    """Ozow Instant Transaction Notification endpoint."""
    from decimal import Decimal, InvalidOperation
    from .providers.ozow import OzowProvider

    provider = OzowProvider()
    data = provider.verify_itn(request.POST)
    if data is None:
        return HttpResponse("invalid hash", status=400)

    payment = Payment.objects.filter(
        provider_reference=data.get("BankRef", "")
    ).first()
    event_type = (
        "payment.failed" if (data.get("Error") or "").strip() else "payment.paid"
    )

    if payment and event_type == "payment.paid":
        try:
            amount = Decimal(str(data.get("Amount", "")))
        except InvalidOperation:
            amount = None
        if amount is None or amount != payment.amount:
            event = record_webhook_event("ozow", event_type, data, payment=payment)
            event.error = "Amount does not match payment amount"
            event.processed_at = timezone.now()
            event.save(update_fields=["error", "processed_at", "updated_at"])
            return HttpResponse("amount mismatch", status=400)

    try:
        event = record_webhook_event("ozow", event_type, data, payment=payment)
    except IntegrityError:
        return HttpResponse("OK")

    from .tasks import process_payment_webhook_task
    process_payment_webhook_task.delay(event.pk)
    return HttpResponse("OK")


payment_list = PaymentListView.as_view()
payout_list = PayoutListView.as_view()
payment_detail = PaymentDetailView.as_view()
refund_list = RefundListView.as_view()
invoice_list = InvoiceListView.as_view()
invoice_detail = InvoiceDetailView.as_view()
subscriptionplan_list = SubscriptionPlanListView.as_view()
subscription_list = SubscriptionListView.as_view()
