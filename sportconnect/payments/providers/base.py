class BasePaymentProvider:
    """Interface every payment provider implements."""

    name = "base"

    def create_payment_intent(self, payment):
        """Initialise the provider-side payment; set provider/provider_reference."""
        raise NotImplementedError

    def capture(self, payment, reference=None):
        raise NotImplementedError

    def checkout_context(self, payment, request):
        """Return {"url": ..., "data": {...}} for a hosted checkout page, or None."""
        return None

    def verify_itn(self, post):
        """Validate an inbound notification; return parsed dict or None."""
        return None
