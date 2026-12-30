# -*- coding: utf-8 -*-
import requests
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse

from .models import OwnerPasskey
from .passkey_views import is_owner_passkey_verified


def _headers():
    return {"X-Owner-Bridge-Key": settings.BONYAN_BRIDGE_KEY}


def _fetch_companies():
    try:
        r = requests.get(
            settings.BONYAN_BRIDGE_URL + "/crm/api/owner-bridge/company/list/",
            headers=_headers(), timeout=30,
        )
        if r.status_code == 200:
            return r.json().get("companies") or []
    except Exception:
        pass
    return []


def _fetch_company(cid):
    try:
        r = requests.get(
            settings.BONYAN_BRIDGE_URL + "/crm/api/owner-bridge/company/get/",
            params={"company_id": cid}, headers=_headers(), timeout=30,
        )
        if r.status_code == 200:
            return r.json().get("company")
    except Exception:
        pass
    return None


@login_required
def owner_company_settings(request):
    if not request.user.is_superuser:
        raise Http404

    companies = _fetch_companies()
    company_id = (request.GET.get("company_id") or request.POST.get("company_id") or "").strip()

    if request.method == "POST":
        action = (request.POST.get("action") or "save").strip()

        if action == "share_whatsapp":
            if not is_owner_passkey_verified(request):
                messages.error(request, "🔐 يجب التحقق ببصمتك/وجهك (Passkey المالك) قبل إنشاء رابط واتساب.")
                return redirect(reverse("owner_company_settings") + "?company_id=" + company_id)

            data = {
                "company_id": company_id,
                "manager_name": (request.POST.get("manager_name") or "").strip(),
                "manager_phone": (request.POST.get("manager_phone") or "").strip(),
                "days": (request.POST.get("share_days") or "30").strip(),
                "max_uses": (request.POST.get("share_max_uses") or "0").strip(),
                "note": (request.POST.get("share_note") or "").strip(),
            }
            try:
                r = requests.post(
                    settings.BONYAN_BRIDGE_URL + "/crm/api/owner-bridge/share/create/",
                    data=data, headers=_headers(), timeout=90,
                )
                resp = r.json() if r.headers.get("Content-Type", "").startswith("application/json") else {}
            except Exception as e:
                resp = {"ok": False, "error": str(e)}

            if resp.get("ok"):
                if resp.get("wa_url"):
                    return redirect(resp["wa_url"])
                request.session["last_share"] = resp
                messages.success(request, "✅ تم إنشاء الرابط: " + str(resp.get("share_url")))
                return redirect(reverse("owner_company_settings") + "?company_id=" + company_id)

            messages.error(request, "❌ فشل إنشاء الرابط: " + str(resp.get("error") or "خطأ غير معروف"))
            return redirect(reverse("owner_company_settings") + "?company_id=" + company_id)

        files = {}
        for fname in ("logo", "main_logo", "invoice_logo", "app_logo", "manager_signature", "cashier_signature"):
            f = request.FILES.get(fname)
            if f:
                files[fname] = (f.name, f.read(), f.content_type or "application/octet-stream")

        data = {
            "company_id": company_id,
            "company_name": (request.POST.get("company_name") or "").strip(),
            "manager_name": (request.POST.get("manager_name") or "").strip(),
            "phone": (request.POST.get("phone") or "").strip(),
            "whatsapp_number": (request.POST.get("whatsapp_number") or "").strip(),
        }

        if action == "license":
            mode = (request.POST.get("license_mode") or "monthly").strip()
            if mode == "permanent":
                data["license_permanent"] = "1"
            else:
                months = (request.POST.get("license_months") or "1").strip()
                try:
                    months_i = max(1, int(months))
                except Exception:
                    months_i = 1
                data["license_days"] = str(months_i * 30)

        try:
            r = requests.post(
                settings.BONYAN_BRIDGE_URL + "/crm/api/owner-bridge/company/update/",
                data=data, files=files or None, headers=_headers(), timeout=120,
            )
            resp = r.json() if r.headers.get("Content-Type", "").startswith("application/json") else {}
        except Exception as e:
            resp = {"ok": False, "error": str(e)}

        if resp.get("ok"):
            comp = resp.get("company") or {}
            new_cid = str(comp.get("id") or company_id)
            if action == "license":
                lic = comp.get("license") or {}
                messages.success(request, "✅ تم تفعيل/تجديد الترخيص: " + str(lic.get("serial_number", "")))
            else:
                messages.success(request, "✅ تم حفظ بيانات الشركة والشعارات بنجاح.")
            return redirect(reverse("owner_company_settings") + "?company_id=" + new_cid)

        messages.error(request, "❌ فشل الحفظ: " + str(resp.get("error") or "خطأ غير معروف"))
        return redirect(reverse("owner_company_settings") + "?company_id=" + company_id)

    company = _fetch_company(company_id) if company_id else None
    if company is None and companies:
        company = _fetch_company(companies[0]["id"])

    return render(request, "hub/owner_company_settings.html", {
        "companies": companies,
        "company": company,
        "company_id": (company.get("id") if company else company_id),
        "passkey_count": OwnerPasskey.objects.count(),
        "passkey_verified": is_owner_passkey_verified(request),
    })
