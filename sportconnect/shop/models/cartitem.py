from django.db import models

from core.models import TimeStampedModel

from .cart import Cart
from .product import Product


class CartItem(TimeStampedModel):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="cart_items"
    )
    quantity = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["cart", "product"], name="uniq_cartitem_cart_product"
            )
        ]

    @property
    def line_total(self):
        return self.product.price_amount * self.quantity

    def __str__(self):
        return f"{self.quantity}x {self.product.name}"
