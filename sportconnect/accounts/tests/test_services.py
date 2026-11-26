from django.contrib.auth import get_user_model
from django.test import TestCase

from accounts.models import PhoneVerificationCode, TwoFactorDevice
from accounts.services import confirm_two_factor_device, create_phone_verification, create_two_factor_device, totp_code, verify_phone_code

User = get_user_model()


class AccountsServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="acct", password="pw", email="a@example.com")

    def test_phone_verification(self):
        obj = create_phone_verification(self.user, "+27123456789")
        self.assertFalse(verify_phone_code(self.user, "+27123456789", "000000"))
        self.assertTrue(verify_phone_code(self.user, "+27123456789", obj.code))

    def test_two_factor_device_confirm(self):
        device = create_two_factor_device(self.user)
        self.assertFalse(device.is_confirmed)
        self.assertFalse(confirm_two_factor_device(device, "000000"))
        self.assertTrue(confirm_two_factor_device(device, totp_code(device.secret)))
        device.refresh_from_db()
        self.assertTrue(device.is_confirmed)
