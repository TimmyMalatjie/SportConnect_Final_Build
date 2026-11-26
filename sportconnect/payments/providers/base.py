class BasePaymentProvider:
    """Interface every payment provider implements."""

    name = "base"
    supports_recurring = False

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

    def charge_token(self, payment_method, payment):
        """Charge a saved payment method for ``payment`` (merchant-initiated).

        Returns a result dict; implementations signal failure by raising or
        returning ``{"status": "failed", ...}``. Only providers with
        ``supports_recurring = True`` may be used for auto-renewal.
        """
        raise NotImplementedError
