from .base import BasePaymentProvider
from .stub import StubPaymentProvider
from .payfast import PayFastProvider
from .ozow import OzowProvider

_PROVIDERS = {
    "stub": StubPaymentProvider,
    "payfast": PayFastProvider,
    "ozow": OzowProvider,
}


def get_payment_provider(name="stub"):
    cls = _PROVIDERS.get(name, StubPaymentProvider)
    return cls()
