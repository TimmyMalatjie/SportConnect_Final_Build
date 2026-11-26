from django.contrib.auth import views as auth_views
from django.urls import path

from . import security_views, views
from .views import email_verification_confirm, onboarding, signup

app_name = "accounts"

urlpatterns = [
    path("login/", views.login, name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("account-locked/", views.account_locked, name="account_locked"),
    path("account-deleted/", views.account_deleted, name="account_deleted"),
    path("signup/", signup, name="signup"),
    path("onboarding/", onboarding, name="onboarding"),
    path("verify-email/<str:token>/", email_verification_confirm, name="email_verification_confirm"),
    path("verify-email/send/", security_views.email_verification_send, name="email_verification_send"),
    path("security/", security_views.account_security, name="account_security"),
    path("settings/", security_views.account_settings, name="account_settings"),
    path("phone/verify/", security_views.phone_verification_request, name="phone_verification_request"),
    path("phone/verify/confirm/", security_views.phone_verification_confirm, name="phone_verification_confirm"),
    path("2fa/setup/", security_views.two_factor_setup, name="two_factor_setup"),
    path("2fa/confirm/<int:pk>/", security_views.two_factor_confirm, name="two_factor_confirm"),
    path("social/<str:provider>/start/", security_views.social_login_start, name="social_login_start"),
    path("social/<str:provider>/callback/", security_views.social_login_callback, name="social_login_callback"),
    path("password-change/", auth_views.PasswordChangeView.as_view(), name="password_change"),
    path("password-change/done/", auth_views.PasswordChangeDoneView.as_view(), name="password_change_done"),
    path("password-reset/", auth_views.PasswordResetView.as_view(), name="password_reset"),
    path("password-reset/done/", auth_views.PasswordResetDoneView.as_view(), name="password_reset_done"),
    path("password-reset/<uidb64>/<token>/", auth_views.PasswordResetConfirmView.as_view(), name="password_reset_confirm"),
    path("password-reset/complete/", auth_views.PasswordResetCompleteView.as_view(), name="password_reset_complete"),
    path("users/", views.user_list, name="user_list"),
    path("users/<int:pk>/", views.user_detail, name="user_detail"),
    path("users/<int:pk>/edit/", views.user_update, name="user_update"),
    path("users/<int:pk>/delete/", views.user_delete, name="user_delete"),
]
