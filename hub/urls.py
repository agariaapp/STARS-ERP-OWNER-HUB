from django.urls import path
from . import views, passkey_views, owner_settings_views

urlpatterns = [
    path('company-settings/', owner_settings_views.owner_company_settings, name='owner_company_settings'),
    path('passkey/register/begin/', passkey_views.passkey_register_begin, name='passkey_register_begin'),
    path('passkey/register/complete/', passkey_views.passkey_register_complete, name='passkey_register_complete'),
    path('passkey/verify/begin/', passkey_views.passkey_verify_begin, name='passkey_verify_begin'),
    path('passkey/verify/complete/', passkey_views.passkey_verify_complete, name='passkey_verify_complete'),
    path("ping/", views.ping, name="ping"),
    path("", views.dashboard, name="dashboard"),
    path("onboard/", views.public_onboard, name="public_onboard"),
    path("accounts/", views.accounts_view, name="accounts"),
    path("accounts/<int:pk>/toggle/", views.account_toggle, name="account_toggle"),
    path("requests/<int:pk>/approve/", views.request_approve, name="request_approve"),
    path("requests/<int:pk>/reject/", views.request_reject, name="request_reject"),
    path("diagnostic/bridge/", views.bridge_health, name="bridge_health"),
    path("api/accounts/", views.api_public_accounts, name="api_public_accounts"),
    path("api/intake/", views.api_intake, name="api_intake"),
]
