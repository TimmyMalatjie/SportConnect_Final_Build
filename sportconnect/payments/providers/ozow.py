import hashlib

from django.conf import settings
from django.urls import reverse

from .base import BasePaymentProvider

# Ozow hash input order for the payment-request POST (blank fields count as "").
_REQUEST_HASH_ORDER = [
    "siteCode", "countryCode", "currencyCode", "amount", "transactionReference",
    "bankRef", "redirectUrl", "cancelUrl", "notifyUrl", "privateLabel",
    "bankType", "customerFirstName", "customerLastName", "customerEmail",
    "customerCell", "customerAddress1", "customerAddress2", "customerCity",
    "customerState", "customerPostCode", "customerCountry", "customerNotes",
]

# Ozow ITN hash input order.
_ITN_HASH_ORDER = [
    "SiteCode", "CountryCode", "Amount", "TransactionId", "CustomerId",
    "BankRef", "TransactionDate", "Error",
]


class OzowProvider(BasePaymentProvider):
    """Ozow (South African bank-transfer / EFT) hosted-checkout provider.

    Configure via SPORTCONNECT_OZOW_SITE_CODE and SPORTCONNECT_OZOW_SANDBOX.
    Without a site code is_configured() is False and checkout_context returns
    None. Ozow authenticates the payment request with an SHA-512 hashCheck
    computed over the concatenated field values.
    """

    name = "ozow"
    LIVE_URL = "https://pay.ozow.com/"
    SANDBOX_URL = "https://pay.ozow.com/posttest.aspx"

    @property
    def site_code(self):
        return getattr(settings, "OZOW_SITE_CODE", "")

    @property
    def sandbox(self):
        return getattr(settings, "OZOW_SANDBOX", True)

    def is_configured(self):
        return bool(self.site_code)

    @staticmethod
    def _hash(values):
        """SHA-512 hex of concatenated field values, in Ozow's canonical order."""
        raw = "".join(str(v or "") for v in values)
        return hashlib.sha512(raw.encode("utf-8")).hexdigest()

    def create_payment_intent(self, payment):
        reference = f"oz_{payment.public_id.hex[:16]}"
        payment.provider = self.name
        payment.provider_reference = reference
        payment.save(update_fields=["provider", "provider_reference", "updated_at"])
        return {"provider": self.name, "reference": reference, "status": payment.status}

    def capture(self, payment, reference=None):
        from payments.services import capture_payment
        return capture_payment(
            payment, provider_reference=reference or payment.provider_reference
        )

    def _base_data(self, request, payment):
        base = request.build_absolute_uri("/").rstrip("/")
        payer = payment.payer
        name_parts = ((payer.get_full_name() or payer.username).split(" ", 1)
                      if payer is not None else ["", ""])
        data = {
            "siteCode": self.site_code,
            "countryCode": "ZA",
            "currencyCode": payment.currency_code or "ZAR",
            "amount": f"{payment.amount:.2f}",
            "transactionReference": str(payment.public_id),
            "bankRef": payment.provider_reference or str(payment.public_id),
            "redirectUrl": f"{base}{reverse('payments:payment_detail', kwargs={'public_id': payment.public_id})}",
            "cancelUrl": f"{base}{reverse('payments:subscriptionplan_list')}",
            "notifyUrl": f"{base}{reverse('payments:ozow_itn')}",
            "privateLabel": "SportConnect",
            "customerFirstName": name_parts[0],
            "customerLastName": name_parts[1] if len(name_parts) > 1 else "",
            "customerEmail": payer.email if payer is not None else "",
        }
        return data

    def checkout_context(self, payment, request):
        if not self.is_configured() or payment.status != payment.Status.PENDING:
            return None
        if not payment.provider_reference:
            self.create_payment_intent(payment)
        data = self._base_data(request, payment)
        data["hashCheck"] = self._hash(
            [data.get(k, "") for k in _REQUEST_HASH_ORDER]
        )
        url = self.SANDBOX_URL if self.sandbox else self.LIVE_URL
        return {"url": url, "data": data}

    def verify_itn(self, post):
        """Validate an Ozow ITN POST. Returns parsed dict or None."""
        if not self.is_configured():
            return None
        received_hash = (post.get("HashCheck") or "").strip().lower()
        expected = self._hash(
            [(post.get(k) or "") for k in _ITN_HASH_ORDER]
        ).lower()
        import hmac
        if not received_hash or not hmac.compare_digest(expected, received_hash):
            return None
        return {
            "BankRef": post.get("BankRef", ""),
            "Amount": post.get("Amount", ""),
            "TransactionId": post.get("TransactionId", ""),
            "Error": post.get("Error", ""),
            "TransactionDate": post.get("TransactionDate", ""),
            "CustomerId": post.get("CustomerId", ""),
        }
