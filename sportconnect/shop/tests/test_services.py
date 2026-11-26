from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from payments.models import Payment
from payments.services import capture_payment
from shop import services
from shop.models import Cart, Order, Product

User = get_user_model()


class ShopServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="buyer", password="x")
        self.seller = User.objects.create_user(username="seller", password="x")
        self.product = Product.objects.create(
            name="Training Ball",
            price_amount=Decimal("150.00"),
            currency_code="ZAR",
            stock_quantity=5,
            seller=self.seller,
        )

    def test_add_to_cart_creates_cart_and_item(self):
        item, error = services.add_to_cart(self.user, self.product, 2)
        self.assertIsNone(error)
        self.assertEqual(item.quantity, 2)
        self.assertTrue(Cart.objects.filter(user=self.user).exists())

    def test_add_to_cart_rejects_insufficient_stock(self):
        _, error = services.add_to_cart(self.user, self.product, 99)
        self.assertIsNotNone(error)

    def test_add_to_cart_merges_quantities(self):
        services.add_to_cart(self.user, self.product, 1)
        item, error = services.add_to_cart(self.user, self.product, 2)
        self.assertIsNone(error)
        self.assertEqual(item.quantity, 3)

    def test_order_from_cart_creates_payment_and_clears_cart(self):
        services.add_to_cart(self.user, self.product, 2)
        order, error = services.create_order_from_cart(self.user, "1 Main St")
        self.assertIsNone(error)
        self.assertEqual(order.status, Order.Status.PENDING)
        self.assertEqual(order.total_amount, Decimal("300.00"))
        self.assertEqual(order.items.count(), 1)
        self.assertEqual(order.items.first().unit_price, Decimal("150.00"))
        self.assertEqual(order.payment.purpose, Payment.Purpose.SHOP_ORDER)
        self.assertEqual(order.payment.status, Payment.Status.PENDING)
        self.assertEqual(order.payment.shop_orders.first(), order)
        self.assertFalse(Cart.objects.get(user=self.user).items.exists())

    def test_capture_payment_marks_order_paid_and_decrements_stock(self):
        services.add_to_cart(self.user, self.product, 2)
        order, _ = services.create_order_from_cart(self.user)
        capture_payment(order.payment)
        order.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAID)
        self.assertEqual(self.product.stock_quantity, 3)

    def test_stock_decrement_is_idempotent(self):
        services.add_to_cart(self.user, self.product, 2)
        order, _ = services.create_order_from_cart(self.user)
        capture_payment(order.payment)
        services.mark_order_paid_for_payment(order.payment)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 3)

    def test_fulfill_order_requires_paid(self):
        services.add_to_cart(self.user, self.product, 1)
        order, _ = services.create_order_from_cart(self.user)
        services.fulfill_order(order)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PENDING)

    def test_wishlist_toggle(self):
        added = services.toggle_wishlist_item(self.user, self.product)
        self.assertTrue(added)
        added = services.toggle_wishlist_item(self.user, self.product)
        self.assertFalse(added)
