from django.urls import path

from . import views

app_name = "shop"

urlpatterns = [
    path("", views.ProductListView.as_view(), name="product_list"),
    path("products/new/", views.ProductCreateView.as_view(), name="product_create"),
    path("products/<slug:slug>/", views.ProductDetailView.as_view(), name="product_detail"),
    path("products/<slug:slug>/edit/", views.ProductUpdateView.as_view(), name="product_update"),
    path("products/<slug:slug>/delete/", views.ProductDeleteView.as_view(), name="product_delete"),
    path("cart/", views.cart_view, name="cart_view"),
    path("cart/add/", views.cart_add, name="cart_add"),
    path("cart/items/<int:pk>/update/", views.cart_update, name="cart_update"),
    path("cart/items/<int:pk>/remove/", views.cart_remove, name="cart_remove"),
    path("cart/clear/", views.cart_clear, name="cart_clear"),
    path("wishlist/", views.wishlist_view, name="wishlist_view"),
    path("wishlist/toggle/", views.wishlist_toggle, name="wishlist_toggle"),
    path("wishlist/items/<int:pk>/remove/", views.wishlist_remove, name="wishlist_remove"),
    path("checkout/", views.CheckoutView.as_view(), name="checkout"),
    path("orders/", views.OrderListView.as_view(), name="order_list"),
    path("orders/<uuid:public_id>/", views.OrderDetailView.as_view(), name="order_detail"),
    path("orders/<int:pk>/fulfill/", views.order_fulfill, name="order_fulfill"),
    path("orders/<int:pk>/cancel/", views.order_cancel, name="order_cancel"),
]
