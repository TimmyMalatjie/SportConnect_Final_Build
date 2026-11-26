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


class ShopReservationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="buyer2", password="x")
        self.seller = User.objects.create_user(username="seller2", password="x")
        self.product = Product.objects.create(
            name="Training Ball",
            price_amount=Decimal("150.00"),
            currency_code="ZAR",
            stock_quantity=5,
            seller=self.seller,
        )

    def _order(self, qty=2):
        services.add_to_cart(self.user, self.product, qty)
        order, error = services.create_order_from_cart(self.user)
        self.assertIsNone(error)
        return order

    def test_stock_reserved_at_checkout(self):
        self._order(2)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 3)

    def test_cancel_pending_order_restores_stock(self):
        order = self._order(2)
        services.cancel_order(order)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 5)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)

    def test_failed_payment_cancels_order_and_restores_stock(self):
        from payments.services import fail_payment

        order = self._order(2)
        fail_payment(order.payment, reason="card declined")
        order.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(self.product.stock_quantity, 5)

    def test_second_buyer_cannot_oversell_reserved_stock(self):
        self._order(5)
        other = User.objects.create_user(username="other", password="x")
        services.add_to_cart(other, self.product, 1)
        order, error = services.create_order_from_cart(other)
        self.assertIsNone(order)
        self.assertIn("stock", error.lower())

    def test_order_records_inclusive_vat(self):
        order = self._order(1)
        # 150 incl. 15% VAT -> tax = 150 * 15/115 = 19.57
        self.assertEqual(order.tax_amount, Decimal("19.57"))
        self.assertEqual(order.total_amount, Decimal("150.00"))


class DigitalEntitlementTests(TestCase):
    def setUp(self):
        from media.models import MediaAsset

        self.user = User.objects.create_user(username="digibuyer", password="x")
        self.seller = User.objects.create_user(username="digiseller", password="x")
        self.asset = MediaAsset.objects.create(
            owner=self.seller, file="media/test/ebook.pdf"
        )
        self.product = Product.objects.create(
            name="Training Ebook",
            price_amount=Decimal("99.00"),
            currency_code="ZAR",
            product_type=Product.ProductType.DIGITAL,
            digital_asset=self.asset,
            seller=self.seller,
        )

    def test_capture_grants_entitlement_and_fulfils(self):
        from shop.models import DigitalEntitlement
        from payments.services import capture_payment

        services.add_to_cart(self.user, self.product, 1)
        order, _ = services.create_order_from_cart(self.user)
        capture_payment(order.payment)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.FULFILLED)
        entitlement = DigitalEntitlement.objects.get(
            order_item__order=order, buyer=self.user
        )
        self.assertEqual(entitlement.asset, self.asset)
