from django.db import models

from core.models import TimeStampedModel

from .product import Product
from .wishlist import Wishlist


class WishlistItem(TimeStampedModel):
    wishlist = models.ForeignKey(
        Wishlist, on_delete=models.CASCADE, related_name="items"
    )
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="wishlist_items"
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["wishlist", "product"], name="uniq_wishlistitem_wishlist_product"
            )
        ]

    def __str__(self):
        return f"{self.product.name} in wishlist"
