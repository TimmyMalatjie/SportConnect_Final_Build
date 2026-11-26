"""Shop views — products, cart, wishlist, checkout and orders."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import (
    CreateView, DeleteView, DetailView, ListView, UpdateView, View,
)

from core.permissions import is_staff_or_owner
from core.view_mixins import apply_search, status_tab_context
from payments.services import get_payment_provider

from .forms import CheckoutForm, ProductForm
from .models import CartItem, DigitalEntitlement, Order, OrderItem, Product, WishlistItem
from . import services


class ProductListView(ListView):
    model = Product
    template_name = "shop/product_list.html"
    context_object_name = "products"
    paginate_by = 24

    def get_queryset(self):
        qs = Product.objects.filter(is_active=True).select_related("seller", "product_image")
        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(Q(name__icontains=q) | Q(description__icontains=q))
        category = self.request.GET.get("category", "").strip()
        if category:
            qs = qs.filter(category__iexact=category)
        if self.request.GET.get("featured"):
            qs = qs.filter(is_featured=True)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["categories"] = (
            Product.objects.filter(is_active=True)
            .exclude(category="")
            .values_list("category", flat=True)
            .distinct()
        )
        return ctx


class ProductDetailView(DetailView):
    model = Product
    template_name = "shop/product_detail.html"
    context_object_name = "product"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self):
        return Product.objects.select_related("seller", "product_image")


class ProductStaffMixin:
    def dispatch(self, request, *args, **kwargs):
        product = self.get_object() if hasattr(self, "get_object") else None
        if product is not None and not is_staff_or_owner(request.user, product, "seller"):
            raise PermissionDenied("You do not have permission to manage this product.")
        return super().dispatch(request, *args, **kwargs)


class ProductCreateView(LoginRequiredMixin, CreateView):
    model = Product
    form_class = ProductForm
    template_name = "shop/product_form.html"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        form.instance.seller = self.request.user
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy("shop:product_detail", kwargs={"slug": self.object.slug})


class ProductUpdateView(LoginRequiredMixin, UpdateView):
    model = Product
    form_class = ProductForm
    template_name = "shop/product_form.html"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def dispatch(self, request, *args, **kwargs):
        if not is_staff_or_owner(request.user, self.get_object(), "seller"):
            raise PermissionDenied("You do not have permission to edit this product.")
        return super().dispatch(request, *args, **kwargs)

    def get_success_url(self):
        return reverse_lazy("shop:product_detail", kwargs={"slug": self.object.slug})


class ProductDeleteView(LoginRequiredMixin, DeleteView):
    model = Product
    template_name = "shop/product_confirm_delete.html"
    slug_field = "slug"
    slug_url_kwarg = "slug"
    success_url = reverse_lazy("shop:product_list")

    def dispatch(self, request, *args, **kwargs):
        if not is_staff_or_owner(request.user, self.get_object(), "seller"):
            raise PermissionDenied("You do not have permission to delete this product.")
        return super().dispatch(request, *args, **kwargs)


@login_required
def cart_view(request):
    cart = services.get_or_create_cart(request.user)
    items = cart.items.select_related("product", "product__product_image")
    return render(
        request,
        "shop/cart.html",
        {
            "cart": cart,
            "cart_items": items,
            "cart_total": services.cart_total(cart),
        },
    )


@login_required
@require_POST
def cart_add(request):
    product = get_object_or_404(Product, pk=request.POST.get("product_id"))
    try:
        quantity = max(1, int(request.POST.get("quantity", 1)))
    except (TypeError, ValueError):
        quantity = 1
    item, error = services.add_to_cart(request.user, product, quantity)
    if error:
        messages.error(request, error)
    else:
        messages.success(request, f"Added {product.name} to your cart.")
    return HttpResponseRedirect(product.get_absolute_url())


@login_required
@require_POST
def cart_update(request, pk):
    item = get_object_or_404(CartItem, pk=pk, cart__user=request.user)
    try:
        quantity = int(request.POST.get("quantity", item.quantity))
    except (TypeError, ValueError):
        quantity = item.quantity
    _, error = services.update_cart_item(item, quantity)
    if error:
        messages.error(request, error)
    return redirect("shop:cart_view")


@login_required
@require_POST
def cart_remove(request, pk):
    item = get_object_or_404(CartItem, pk=pk, cart__user=request.user)
    services.remove_cart_item(item)
    messages.success(request, "Item removed from cart.")
    return redirect("shop:cart_view")


@login_required
@require_POST
def cart_clear(request):
    services.clear_cart(services.get_or_create_cart(request.user))
    messages.success(request, "Cart cleared.")
    return redirect("shop:cart_view")


@login_required
def wishlist_view(request):
    wishlist = services.get_or_create_wishlist(request.user)
    items = wishlist.items.select_related("product", "product__product_image")
    q = request.GET.get("q", "").strip()
    if q:
        items = items.filter(product__name__icontains=q)
    return render(
        request,
        "shop/wishlist_list.html",
        {"wishlist": wishlist, "items": items, "q": q},
    )


@login_required
@require_POST
def wishlist_toggle(request):
    product = get_object_or_404(Product, pk=request.POST.get("product_id"))
    added = services.toggle_wishlist_item(request.user, product)
    messages.success(request, f"{'Added to' if added else 'Removed from'} your wishlist.")
    next_url = request.POST.get("next") or product.get_absolute_url()
    return HttpResponseRedirect(next_url)


@login_required
@require_POST
def wishlist_remove(request, pk):
    item = get_object_or_404(WishlistItem, pk=pk, wishlist__user=request.user)
    services.remove_wishlist_item(item)
    return redirect("shop:wishlist_view")


class CheckoutView(LoginRequiredMixin, View):
    template_name = "shop/checkout.html"

    def get(self, request):
        cart = services.get_or_create_cart(request.user)
        items = cart.items.select_related("product")
        if not items.exists():
            messages.info(request, "Your cart is empty.")
            return redirect("shop:cart_view")
        return render(
            request,
            self.template_name,
            {
                "form": CheckoutForm(),
                "cart_items": items,
                "cart_total": services.cart_total(cart),
            },
        )

    def post(self, request):
        cart = services.get_or_create_cart(request.user)
        if not cart.items.exists():
            messages.info(request, "Your cart is empty.")
            return redirect("shop:cart_view")
        form = CheckoutForm(request.POST)
        if not form.is_valid():
            return render(
                request,
                self.template_name,
                {
                    "form": form,
                    "cart_items": cart.items.select_related("product"),
                    "cart_total": services.cart_total(cart),
                },
            )
        try:
            order, error = services.create_order_from_cart(
                request.user,
                shipping_address=form.cleaned_data.get("shipping_address", ""),
                notes=form.cleaned_data.get("notes", ""),
            )
        except ValueError as exc:
            messages.error(request, str(exc))
            return redirect("shop:cart_view")
        if error:
            messages.error(request, error)
            return redirect("shop:cart_view")
        messages.success(request, f"Order {order.public_id} created.")
        provider = get_payment_provider(order.payment.provider or "stub")
        checkout = provider.checkout_context(order.payment, request)
        if checkout:
            return render(
                request,
                "payments/payment_checkout.html",
                {"payment": order.payment, "checkout": checkout},
            )
        return redirect("payments:payment_detail", public_id=order.payment.public_id)


class OrderListView(LoginRequiredMixin, ListView):
    model = Order
    template_name = "shop/order_list.html"
    context_object_name = "orders"

    def get_queryset(self):
        from django.db.models import Exists, OuterRef
        if self.request.user.is_staff:
            queryset = Order.objects.select_related("buyer", "payment")
        else:
            user = self.request.user
            sold_subquery = OrderItem.objects.filter(
                order=OuterRef("pk"), product__seller=user
            )
            queryset = (
                Order.objects.filter(
                    Q(buyer=user) | Q(Exists(sold_subquery))
                )
                .annotate(is_seller_order=Exists(sold_subquery))
                .select_related("buyer", "payment")
            )
        self._base_qs = queryset
        status = self.request.GET.get("status", "")
        if status in Order.Status.values:
            queryset = queryset.filter(status=status)
        return apply_search(
            queryset.distinct(),
            self.request,
            ["items__product__name", "payment__description"],
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                Order.Status.choices,
            )
        )
        return context


class OrderDetailView(LoginRequiredMixin, DetailView):
    model = Order
    template_name = "shop/order_detail.html"
    context_object_name = "order"
    slug_field = "public_id"
    slug_url_kwarg = "public_id"

    def get_queryset(self):
        qs = Order.objects.select_related("buyer", "payment").prefetch_related("items__product")
        if not self.request.user.is_staff:
            qs = qs.filter(buyer=self.request.user)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["can_fulfill"] = self.request.user.is_staff or any(
            item.product_id and item.product.seller_id == self.request.user.pk
            for item in self.object.items.all()
        )
        context["digital_downloads"] = DigitalEntitlement.objects.filter(
            order_item__order=self.object
        ).select_related("asset", "order_item")
        return context


@login_required
@require_POST
def order_fulfill(request, pk):
    order = get_object_or_404(
        Order.objects.prefetch_related("items__product"), pk=pk
    )
    is_seller = any(
        item.product_id and item.product.seller_id == request.user.pk
        for item in order.items.all()
    )
    if not (request.user.is_staff or is_seller):
        raise PermissionDenied("You do not have permission to fulfill this order.")
    services.fulfill_order(
        order,
        tracking_number=request.POST.get("tracking_number", ""),
    )
    messages.success(request, f"Order {order.public_id} marked fulfilled.")
    return redirect("shop:order_detail", public_id=order.public_id)


@login_required
@require_POST
def order_cancel(request, pk):
    order = get_object_or_404(Order, pk=pk)
    if not (request.user.is_staff or order.buyer_id == request.user.pk):
        raise PermissionDenied("You do not have permission to cancel this order.")
    if order.status == Order.Status.FULFILLED and not request.user.is_staff:
        messages.error(request, "This order can no longer be cancelled.")
        return redirect("shop:order_detail", public_id=order.public_id)
    services.cancel_order(order)
    messages.success(request, f"Order {order.public_id} cancelled.")
    return redirect("shop:order_detail", public_id=order.public_id)
