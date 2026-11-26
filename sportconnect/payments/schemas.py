"""Pydantic schemas for inbound payment provider notifications."""
from pydantic import BaseModel, ConfigDict


class PayFastItn(BaseModel):
    """PayFast Instant Transaction Notification (post-signature-verification)."""

    model_config = ConfigDict(extra="allow")

    payment_status: str = ""
    m_payment_id: str = ""
    pf_payment_id: str = ""
    amount_gross: str = ""
