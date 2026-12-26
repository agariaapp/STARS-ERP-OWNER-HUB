from django.urls import path
from . import views

urlpatterns = [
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
