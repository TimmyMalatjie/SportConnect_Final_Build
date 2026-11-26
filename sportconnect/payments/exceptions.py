class PaymentStateError(Exception):
    """Raised when a payment or refund is transitioned from an invalid state."""

    pass
