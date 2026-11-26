from django.contrib import admin

from .models import (
    Cart, CartItem, DigitalEntitlement, Order, OrderItem, Product,
    Wishlist, WishlistItem,
)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "price_amount", "currency_code", "stock_quantity", "seller", "is_active", "is_featured")
    list_filter = ("is_active", "is_featured", "category")
    search_fields = ("name", "slug", "description")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ("user", "created_at")
    search_fields = ("user__username", "user__email")


@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ("cart", "product", "quantity")


@admin.register(Wishlist)
class WishlistAdmin(admin.ModelAdmin):
    list_display = ("user", "created_at")


@admin.register(WishlistItem)
class WishlistItemAdmin(admin.ModelAdmin):
    list_display = ("wishlist", "product")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("public_id", "buyer", "status", "total_amount", "currency_code", "payment", "created_at")
    list_filter = ("status",)
    search_fields = ("public_id", "buyer__username", "buyer__email")


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ("order", "product_name", "quantity", "unit_price")


@admin.register(DigitalEntitlement)
class DigitalEntitlementAdmin(admin.ModelAdmin):
    list_display = ("buyer", "asset", "order_item", "created_at")
    search_fields = ("buyer__username", "asset__pk")
