from .base import BasePaymentProvider


class StubPaymentProvider(BasePaymentProvider):
    """In-process provider for local development and tests."""

    name = "stub"
    supports_recurring = True

    def create_payment_intent(self, payment):
        reference = f"stub_{payment.public_id.hex[:12]}"
        payment.provider = self.name
        payment.provider_reference = reference
        payment.save(update_fields=["provider", "provider_reference", "updated_at"])
        return {
            "provider": self.name,
            "reference": reference,
            "status": payment.status,
        }

    def capture(self, payment, reference=None):
        from payments.services import capture_payment
        return capture_payment(
            payment, provider_reference=reference or payment.provider_reference
        )

    def charge_token(self, payment_method, payment):
        """Simulate a merchant-initiated charge against a saved method."""
        from payments.services import capture_payment

        reference = f"stub_token_{payment.public_id.hex[:12]}"
        payment.provider = self.name
        payment.provider_reference = reference
        payment.save(update_fields=["provider", "provider_reference", "updated_at"])
        capture_payment(payment, provider_reference=reference)
        return {"provider": self.name, "reference": reference, "status": payment.status}
