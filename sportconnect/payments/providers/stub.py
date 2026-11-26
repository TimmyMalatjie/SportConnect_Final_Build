from .base import BasePaymentProvider


class StubPaymentProvider(BasePaymentProvider):
    """In-process provider for local development and tests."""

    name = "stub"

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
