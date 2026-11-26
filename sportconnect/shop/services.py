"""Shop business logic — cart, wishlist and order lifecycle."""

from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from payments.services import create_payment
from payments.models import Payment

from .models import (
    Cart,
    CartItem,
    DigitalEntitlement,
    Order,
    OrderItem,
    Product,
    Wishlist,
    WishlistItem,
)


def get_or_create_cart(user):
    cart, _ = Cart.objects.get_or_create(user=user)
    return cart


def get_or_create_wishlist(user):
    wishlist, _ = Wishlist.objects.get_or_create(user=user)
    return wishlist


def cart_total(cart):
    return sum((item.line_total for item in cart.items.select_related("product")), Decimal("0"))


def _stock_limited(product):
    return product.product_type == product.ProductType.PHYSICAL


def _vat_rate():
    return Decimal(str(getattr(settings, "SA_VAT_RATE_PERCENT", 15)))


def _inclusive_vat(total):
    """VAT portion of a VAT-inclusive total (SA VAT)."""
    rate = _vat_rate()
    if rate <= 0 or total <= 0:
        return Decimal("0")
    return (total * rate / (Decimal("100") + rate)).quantize(Decimal("0.01"))


def _reserve_stock(order):
    """Decrement stock for a pending order's physical items.

    Products are already row-locked by the caller's transaction; the
    conditional update guards against overselling regardless.
    """
    for item in order.items.select_related("product"):
        if item.product_id and _stock_limited(item.product):
            updated = Product.objects.filter(
                pk=item.product_id,
                stock_quantity__gte=item.quantity,
            ).update(stock_quantity=F("stock_quantity") - item.quantity)
            if not updated:
                raise ValueError(f"Not enough stock for {item.product_name}.")


def _restore_stock(order):
    """Return an order's reserved stock to inventory."""
    for item in order.items.select_related("product"):
        if item.product_id and _stock_limited(item.product):
            Product.objects.filter(pk=item.product_id).update(
                stock_quantity=F("stock_quantity") + item.quantity
            )


def _grant_digital_entitlements(order):
    """Create DigitalEntitlement rows for digital items in a paid order."""
    for item in order.items.select_related("product__digital_asset"):
        product = item.product
        if (
            product is not None
            and product.product_type == product.ProductType.DIGITAL
            and product.digital_asset_id
        ):
            DigitalEntitlement.objects.get_or_create(
                order_item=item,
                defaults={
                    "buyer": order.buyer,
                    "asset": product.digital_asset,
                },
            )


@transaction.atomic
def add_to_cart(user, product, quantity=1):
    if not product.is_active:
        return None, "This product is not available."
    if _stock_limited(product) and product.stock_quantity < quantity:
        return None, "Not enough stock for this product."
    cart = get_or_create_cart(user)
    item, created = CartItem.objects.get_or_create(
        cart=cart, product=product, defaults={"quantity": quantity}
    )
    if not created:
        new_qty = item.quantity + quantity
        if _stock_limited(product) and new_qty > product.stock_quantity:
            return None, "Not enough stock for this product."
        item.quantity = new_qty
        item.save(update_fields=["quantity", "updated_at"])
    return item, None


@transaction.atomic
def update_cart_item(item, quantity):
    if quantity <= 0:
        item.delete()
        return item, None
    if _stock_limited(item.product) and quantity > item.product.stock_quantity:
        return None, "Quantity exceeds available stock."
    item.quantity = quantity
    item.save(update_fields=["quantity", "updated_at"])
    return item, None


def remove_cart_item(item):
    item.delete()


def clear_cart(cart):
    cart.items.all().delete()


def toggle_wishlist_item(user, product):
    wishlist = get_or_create_wishlist(user)
    item = WishlistItem.objects.filter(wishlist=wishlist, product=product).first()
    if item:
        item.delete()
        return False
    WishlistItem.objects.create(wishlist=wishlist, product=product)
    return True


def remove_wishlist_item(item):
    item.delete()


@transaction.atomic
@transaction.atomic
def create_order_from_cart(user, shipping_address="", notes=""):
    """Snapshot the cart into an Order and create a pending shop payment."""
    cart = get_or_create_cart(user)
    items = list(
        cart.items.select_related("product").select_for_update(of=("product",))
    )
    if not items:
        return None, "Your cart is empty."
    for item in items:
        if not item.product.is_active:
            return None, f"{item.product.name} is no longer available."
        if _stock_limited(item.product) and item.quantity > item.product.stock_quantity:
            return None, f"Not enough stock for {item.product.name}."

    total = cart_total(cart)
    order = Order.objects.create(
        buyer=user,
        status=Order.Status.PENDING,
        total_amount=total,
        tax_amount=_inclusive_vat(total),
        currency_code=items[0].product.currency_code,
        shipping_address=shipping_address,
        notes=notes,
    )
    for item in items:
        OrderItem.objects.create(
            order=order,
            product=item.product,
            product_name=item.product.name,
            quantity=item.quantity,
            unit_price=item.product.price_amount,
        )
    _reserve_stock(order)
    payment = create_payment(
        payer=user,
        amount=total,
        purpose=Payment.Purpose.SHOP_ORDER,
        description=f"Order {order.public_id}",
        provider_name=getattr(settings, "PAYMENT_PROVIDER", "stub"),
    )
    order.payment = payment
    order.save(update_fields=["payment", "updated_at"])
    cart.items.all().delete()
    return order, None


def mark_order_paid_for_payment(payment):
    """Called by payments.fulfill_payment when a SHOP_ORDER payment is captured.

    Stock was already reserved at checkout; here we only grant digital
    entitlements and auto-fulfil orders containing no physical goods.
    """
    for order in payment.shop_orders.filter(status=Order.Status.PENDING):
        with transaction.atomic():
            order.status = Order.Status.PAID
            order.save(update_fields=["status", "updated_at"])
            _grant_digital_entitlements(order)
            items_qs = order.items.select_related("product")
            has_physical = any(
                item.product_id and _stock_limited(item.product)
                for item in items_qs
            )
            all_known = all(item.product_id for item in items_qs)
            if all_known and not has_physical:
                fulfill_order(order, shipped=False)


def fulfill_order(order, tracking_number="", shipped=True):
    if order.status != Order.Status.PAID:
        return order
    now = timezone.now()
    order.status = Order.Status.FULFILLED
    order.fulfilled_at = now
    update_fields = ["status", "fulfilled_at", "updated_at"]
    if shipped:
        order.shipped_at = now
        update_fields.append("shipped_at")
    if tracking_number:
        order.tracking_number = tracking_number
        update_fields.append("tracking_number")
    order.save(update_fields=update_fields)
    return order


def handle_order_payment_refunded(payment):
    """Apply shop side effects when an order payment is fully refunded.

    Paid-but-unfulfilled orders are marked refunded and stock is restored.
    Fulfilled orders are marked refunded for finance accuracy but stock is not
    restocked because the goods were already dispatched.
    """
    from notifications.services import send_notification

    orders = payment.shop_orders.prefetch_related("items__product")
    for order in orders:
        previous_status = order.status
        if previous_status not in (Order.Status.PENDING, Order.Status.PAID, Order.Status.FULFILLED):
            continue
        order.status = Order.Status.REFUNDED
        order.save(update_fields=["status", "updated_at"])
        if previous_status == Order.Status.PAID:
            for item in order.items.select_related("product"):
                if item.product_id and _stock_limited(item.product):
                    Product.objects.filter(pk=item.product_id).update(
                        stock_quantity=F("stock_quantity") + item.quantity
                    )
        recipients = {order.buyer}
        recipients.update(
            item.product.seller
            for item in order.items.select_related("product")
            if item.product and item.product.seller_id
        )
        for recipient in recipients:
            send_notification(
                recipient,
                "system",
                f"Order payment refunded: {order.public_id}",
                body=f"Amount: {order.currency_code} {order.total_amount}",
                actor=payment.payer,
                content_object=order,
            )
    return orders


def handle_order_payment_failed(payment):
    """Release reserved stock and cancel orders whose payment failed."""
    for order in payment.shop_orders.filter(status=Order.Status.PENDING):
        with transaction.atomic():
            _restore_stock(order)
            order.status = Order.Status.CANCELLED
            order.save(update_fields=["status", "updated_at"])


def cancel_order(order):
    if order.status not in (
        Order.Status.PENDING,
        Order.Status.PAID,
        Order.Status.FULFILLED,
    ):
        return order
    payment = order.payment
    if payment is not None and payment.status == Payment.Status.PAID:
        from payments.services import mark_payment_refunded

        mark_payment_refunded(payment)
        order.refresh_from_db(fields=["status"])
        return order
    if order.status == Order.Status.FULFILLED:
        return order
    _restore_stock(order)
    order.status = Order.Status.CANCELLED
    order.save(update_fields=["status", "updated_at"])
    if payment is not None and payment.status == Payment.Status.PENDING:
        payment.status = Payment.Status.FAILED
        payment.failure_reason = "Order cancelled before payment."
        payment.save(update_fields=["status", "failure_reason", "updated_at"])
    return order
