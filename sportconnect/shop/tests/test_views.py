from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from shop import services
from shop.models import Product

User = get_user_model()


class ShopViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="buyer", password="x")
        self.staff = User.objects.create_user(username="staff", password="x", is_staff=True)
        self.product = Product.objects.create(
            name="Water Bottle",
            price_amount=Decimal("80.00"),
            currency_code="ZAR",
            stock_quantity=10,
        )

    def test_product_list_renders(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("shop:product_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Water Bottle")

    def test_cart_requires_login(self):
        response = self.client.get(reverse("shop:cart_view"))
        self.assertEqual(response.status_code, 302)

    def test_cart_add_and_checkout_flow(self):
        self.client.force_login(self.user)
        self.client.post(reverse("shop:cart_add"), {"product_id": self.product.pk, "quantity": 2})
        response = self.client.get(reverse("shop:cart_view"))
        self.assertContains(response, "Water Bottle")
        response = self.client.post(reverse("shop:checkout"), {"shipping_address": "1 Main St"})
        self.assertEqual(response.status_code, 302)
        order = self.user.orders.get()
        self.assertEqual(order.status, "pending")
        self.assertEqual(order.total_amount, Decimal("160.00"))

    def test_product_create_requires_login(self):
        response = self.client.get(reverse("shop:product_create"))
        self.assertEqual(response.status_code, 302)

    def test_staff_can_create_product(self):
        self.client.force_login(self.staff)
        response = self.client.post(reverse("shop:product_create"), {
            "name": "Staff Product",
            "price_amount": "50.00",
            "currency_code": "ZAR",
            "stock_quantity": 3,
            "product_type": "physical",
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Product.objects.filter(name="Staff Product").exists())

    def test_order_detail_owner_only(self):
        services.add_to_cart(self.user, self.product, 1)
        order, _ = services.create_order_from_cart(self.user)
        other = User.objects.create_user(username="other", password="x")
        self.client.force_login(other)
        response = self.client.get(order.get_absolute_url())
        self.assertEqual(response.status_code, 404)
