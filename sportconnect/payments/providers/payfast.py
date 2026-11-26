import hashlib
import hmac
from urllib.parse import quote

from django.conf import settings
from django.urls import reverse

from .base import BasePaymentProvider

# Canonical PayFast signature field order (subset covering what we send/receive).
_FIELD_ORDER = [
    "merchant_id", "merchant_key", "return_url", "cancel_url", "notify_url",
    "name_first", "name_last", "email_address", "cell_number",
    "m_payment_id", "amount", "item_name", "item_description",
    "custom_int1", "custom_int2", "custom_int3", "custom_int4", "custom_int5",
    "email_confirmation", "confirmation_address", "currency",
    "payment_status", "pf_payment_id", "payment_date", "amount_gross",
    "amount_fee", "amount_net", "custom_str1", "custom_str2", "custom_str3",
    "custom_str4", "custom_str5", "email_address_confirmation",
]


class PayFastProvider(BasePaymentProvider):
    """PayFast (South African) hosted-checkout provider.

    Configure via SPORTCONNECT_PAYFAST_MERCHANT_ID / _MERCHANT_KEY /
    _PASSPHRASE / _SANDBOX env vars. Without credentials is_configured()
    is False and checkout_context returns None.
    """

    name = "payfast"
    LIVE_URL = "https://www.payfast.co.za/eng/process"
    SANDBOX_URL = "https://sandbox.payfast.co.za/eng/process"
    LIVE_VALIDATE_URL = "https://www.payfast.co.za/eng/query/validate/"
    SANDBOX_VALIDATE_URL = "https://sandbox.payfast.co.za/eng/query/validate/"

    @property
    def merchant_id(self):
        return getattr(settings, "PAYFAST_MERCHANT_ID", "")

    @property
    def merchant_key(self):
        return getattr(settings, "PAYFAST_MERCHANT_KEY", "")

    @property
    def passphrase(self):
        return getattr(settings, "PAYFAST_PASSPHRASE", "")

    @property
    def sandbox(self):
        return getattr(settings, "PAYFAST_SANDBOX", True)

    def is_configured(self):
        return bool(self.merchant_id and self.merchant_key)

    def _signature(self, pairs):
        """PayFast signature: urlencoded 'k=v&...' in canonical order + passphrase, md5."""
        ordered = [(k, v) for k, v in pairs if k != "signature" and v not in (None, "")]
        pf_string = "&".join(f"{k}={quote(str(v), safe='')}" for k, v in ordered)
        if self.passphrase:
            pf_string += f"&passphrase={quote(self.passphrase, safe='')}"
        return hashlib.md5(pf_string.encode("utf-8")).hexdigest()

    def create_payment_intent(self, payment):
        reference = f"pf_{payment.public_id.hex[:16]}"
        payment.provider = self.name
        payment.provider_reference = reference
        payment.save(update_fields=["provider", "provider_reference", "updated_at"])
        return {"provider": self.name, "reference": reference, "status": payment.status}

    def capture(self, payment, reference=None):
        from payments.services import capture_payment
        return capture_payment(
            payment, provider_reference=reference or payment.provider_reference
        )

    def _checkout_url(self, request, payment):
        base = request.build_absolute_uri("/").rstrip("/")
        return {
            "merchant_id": self.merchant_id,
            "merchant_key": self.merchant_key,
            "return_url": f"{base}{reverse('payments:payment_detail', kwargs={'public_id': payment.public_id})}",
            "cancel_url": f"{base}{reverse('payments:subscriptionplan_list')}",
            "notify_url": f"{base}{reverse('payments:payfast_itn')}",
        }

    def checkout_context(self, payment, request):
        if not self.is_configured() or payment.status != payment.Status.PENDING:
            return None
        payer = payment.payer
        urls = self._checkout_url(request, payment)
        data = dict(urls)
        data.update({
            "amount": f"{payment.amount:.2f}",
            "item_name": (payment.description or "SportConnect payment")[:100],
            "m_payment_id": str(payment.public_id),
        })
        if payer is not None:
            name_parts = (payer.get_full_name() or payer.username).split(" ", 1)
            data["name_first"] = name_parts[0]
            if len(name_parts) > 1:
                data["name_last"] = name_parts[1]
            data["email_address"] = payer.email
        # Signature over the canonical field order
        ordered = [(k, data[k]) for k in _FIELD_ORDER if k in data]
        data["signature"] = self._signature(ordered)
        url = self.SANDBOX_URL if self.sandbox else self.LIVE_URL
        return {"url": url, "data": data}

    def verify_itn(self, post):
        """Validate a PayFast ITN POST. Returns parsed dict or None."""
        if not self.is_configured():
            return None
        received = {k: post.get(k, "") for k in _FIELD_ORDER if post.get(k)}
        # Signature must be computed over fields in the order PayFast sent them.
        ordered = [(k, v) for k, v in post.items() if k != "signature" and v != ""]
        expected = self._signature(ordered)
        if not hmac.compare_digest(expected, post.get("signature", "")):
            return None
        return {
            "payment_status": received.get("payment_status", ""),
            "m_payment_id": received.get("m_payment_id", ""),
            "pf_payment_id": received.get("pf_payment_id", ""),
            "amount_gross": received.get("amount_gross", ""),
        }

    def validate_itn(self, post):
        """Server-to-server ITN validation POST back to PayFast.

        Returns "VALID", "INVALID", or None when the check could not be
        performed (network error / not configured). Signature verification
        in verify_itn() is still required regardless.
        """
        if not self.is_configured():
            return None
        import requests

        url = self.SANDBOX_VALIDATE_URL if self.sandbox else self.LIVE_VALIDATE_URL
        try:
            response = requests.post(
                url,
                data={k: v for k, v in post.items()},
                timeout=10,
            )
        except requests.RequestException:
            return None
        body = (response.text or "").strip().upper()
        if body == "VALID":
            return "VALID"
        if body == "INVALID":
            return "INVALID"
        return None
