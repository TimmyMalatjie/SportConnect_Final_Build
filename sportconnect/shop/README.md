Owns the product shop: Product catalog (physical, digital and service
types), per-user Cart/CartItem and Wishlist/WishlistItem, and Order/OrderItem
with payment, fulfillment and tracking fields. Digital products deliver
through a media.MediaAsset; physical stock is only tracked for
product_type=physical.

Reads from accounts.User, media.MediaAsset, taxonomy.Hashtag and
payments.Payment. Payments app owns all money movement; shop delegates
payment capture and refunds to payments.services.
