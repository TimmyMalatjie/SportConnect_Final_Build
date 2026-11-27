from django.conf import settings
from django.db import models
from django.urls import reverse

from core.models import TimeStampedModel
from core.seo import unique_slug


class Product(TimeStampedModel):
    class Category(models.TextChoices):
        APPAREL = "apparel", "Apparel"
        EQUIPMENT = "equipment", "Equipment"
        SUPPLEMENTS = "supplements", "Supplements"
        MEMBERSHIP = "membership", "Membership"
        DIGITAL = "digital", "Digital"
        SERVICE = "service", "Service"
        OTHER = "other", "Other"

    class ProductType(models.TextChoices):
        PHYSICAL = "physical", "Physical"
        DIGITAL = "digital", "Digital"
        SERVICE = "service", "Service"

    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=100, blank=True, choices=Category)
    price_amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency_code = models.CharField(max_length=3, default="ZAR")
    stock_quantity = models.PositiveIntegerField(default=0)
    product_type = models.CharField(
        max_length=10, choices=ProductType.choices, default=ProductType.PHYSICAL
    )
    digital_asset = models.ForeignKey(
        "media.MediaAsset",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="digital_products",
    )
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="products",
    )
    product_image = models.ForeignKey(
        "media.MediaAsset",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="product_images",
    )
    tags = models.ManyToManyField(
        "taxonomy.Hashtag", blank=True, related_name="products"
    )
    is_active = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False)

    class Meta:
        ordering = ["-is_featured", "name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, self.name)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("shop:product_detail", kwargs={"slug": self.slug})

    @property
    def in_stock(self):
        if self.product_type != self.ProductType.PHYSICAL:
            return True
        return self.stock_quantity > 0

    @property
    def requires_shipping(self):
        return self.product_type == self.ProductType.PHYSICAL
