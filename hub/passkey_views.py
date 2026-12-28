# -*- coding: utf-8 -*-
import json
from datetime import datetime, timedelta

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_POST

from webauthn import (
    generate_registration_options,
    verify_registration_response,
    generate_authentication_options,
    verify_authentication_response,
)
from webauthn.helpers import (
    options_to_json,
    base64url_to_bytes,
    bytes_to_base64url,
)
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    AuthenticatorAttachment,
    UserVerificationRequirement,
    ResidentKeyRequirement,
    AttestationConveyancePreference,
    PublicKeyCredentialDescriptor,
)

from .models import OwnerPasskey


def _rp(request):
    rp_id = (getattr(settings, "OWNERHUB_WEBAUTHN_RP_ID", "") or "").strip()
    origin = (getattr(settings, "OWNERHUB_WEBAUTHN_ORIGIN", "") or "").strip()
    if not rp_id:
        rp_id = request.get_host().split(":")[0]
    if not origin:
        origin = request.scheme + "://" + request.get_host()
    return rp_id, origin


def is_owner_passkey_verified(request, max_age_seconds=600):
    ts = request.session.get("owner_passkey_verified_at")
    if not ts:
        return False
    try:
        dt = datetime.fromisoformat(ts)
    except Exception:
        return False
    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt)
    return (timezone.now() - dt) <= timedelta(seconds=max_age_seconds)


@login_required
@require_POST
def passkey_register_begin(request):
    if not request.user.is_superuser:
        return JsonResponse({"ok": False, "error": "forbidden"}, status=403)
    rp_id, _origin = _rp(request)
    exclude = []
    for c in OwnerPasskey.objects.all():
        try:
            exclude.append(PublicKeyCredentialDescriptor(id=base64url_to_bytes(c.credential_id)))
        except Exception:
            pass
    options = generate_registration_options(
        rp_id=rp_id,
        rp_name=getattr(settings, "OWNERHUB_WEBAUTHN_RP_NAME", "STARS ERP Owner Hub"),
        user_id=str(request.user.id).encode("utf-8"),
        user_name=request.user.username,
        user_display_name=request.user.get_full_name() or request.user.username,
        exclude_credentials=exclude,
        authenticator_selection=AuthenticatorSelectionCriteria(
            authenticator_attachment=AuthenticatorAttachment.PLATFORM,
            user_verification=UserVerificationRequirement.PREFERRED,
            resident_key=ResidentKeyRequirement.PREFERRED,
        ),
        attestation=AttestationConveyancePreference.NONE,
    )
    request.session["owner_pk_reg_challenge"] = bytes_to_base64url(options.challenge)
    return JsonResponse({"ok": True, "options": json.loads(options_to_json(options))})


@login_required
@require_POST
def passkey_register_complete(request):
    if not request.user.is_superuser:
        return JsonResponse({"ok": False, "error": "forbidden"}, status=403)
    try:
        body = json.loads(request.body or "{}")
    except Exception:
        return JsonResponse({"ok": False, "error": "invalid_json"}, status=400)
    credential = body.get("credential") or body
    challenge_b64 = request.session.get("owner_pk_reg_challenge")
    if not challenge_b64:
        return JsonResponse({"ok": False, "error": "no_challenge"}, status=400)
    rp_id, origin = _rp(request)
    try:
        verification = verify_registration_response(
            credential=credential,
            expected_challenge=base64url_to_bytes(challenge_b64),
            expected_rp_id=rp_id,
            expected_origin=origin,
            require_user_verification=False,
        )
    except Exception as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)
    cred_id_b64 = bytes_to_base64url(verification.credential_id)
    pub_key_b64 = bytes_to_base64url(verification.credential_public_key)
    transports = body.get("transports") or []
    if not isinstance(transports, list):
        transports = []
    device_name = (body.get("device_name") or "جهاز المالك").strip()[:200]
    OwnerPasskey.objects.update_or_create(
        credential_id=cred_id_b64,
        defaults={
            "public_key": pub_key_b64,
            "sign_count": verification.sign_count,
            "transports": transports,
            "device_name": device_name,
        },
    )
    request.session.pop("owner_pk_reg_challenge", None)
    return JsonResponse({"ok": True})


@login_required
@require_POST
def passkey_verify_begin(request):
    if not request.user.is_superuser:
        return JsonResponse({"ok": False, "error": "forbidden"}, status=403)
    pks = list(OwnerPasskey.objects.all())
    if not pks:
        return JsonResponse({"ok": False, "error": "no_passkey_registered"}, status=400)
    allow = []
    for c in pks:
        try:
            allow.append(PublicKeyCredentialDescriptor(id=base64url_to_bytes(c.credential_id)))
        except Exception:
            pass
    rp_id, _origin = _rp(request)
    options = generate_authentication_options(
        rp_id=rp_id,
        allow_credentials=allow,
        user_verification=UserVerificationRequirement.PREFERRED,
    )
    request.session["owner_pk_auth_challenge"] = bytes_to_base64url(options.challenge)
    return JsonResponse({"ok": True, "options": json.loads(options_to_json(options))})


@login_required
@require_POST
def passkey_verify_complete(request):
    if not request.user.is_superuser:
        return JsonResponse({"ok": False, "error": "forbidden"}, status=403)
    try:
        body = json.loads(request.body or "{}")
    except Exception:
        return JsonResponse({"ok": False, "error": "invalid_json"}, status=400)
    credential = body.get("credential") or body
    challenge_b64 = request.session.get("owner_pk_auth_challenge")
    if not challenge_b64:
        return JsonResponse({"ok": False, "error": "no_challenge"}, status=400)
    cred_id = credential.get("id") or credential.get("rawId") or ""
    pk = OwnerPasskey.objects.filter(credential_id=cred_id).first()
    if pk is None:
        return JsonResponse({"ok": False, "error": "unknown_credential"}, status=400)
    rp_id, origin = _rp(request)
    try:
        verification = verify_authentication_response(
            credential=credential,
            expected_challenge=base64url_to_bytes(challenge_b64),
            expected_rp_id=rp_id,
            expected_origin=origin,
            credential_public_key=base64url_to_bytes(pk.public_key),
            credential_current_sign_count=pk.sign_count,
            require_user_verification=False,
        )
    except Exception as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)
    pk.sign_count = verification.new_sign_count
    pk.last_used_at = timezone.now()
    pk.save(update_fields=["sign_count", "last_used_at"])
    request.session.pop("owner_pk_auth_challenge", None)
    request.session["owner_passkey_verified_at"] = timezone.now().isoformat()
    return JsonResponse({"ok": True})
