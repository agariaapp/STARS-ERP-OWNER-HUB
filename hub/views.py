import requests
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.csrf import csrf_exempt

from .models import BankAccount, CompanySubscriptionRequest


def _bridge_headers():
    return {"X-Owner-Bridge-Key": settings.BONYAN_BRIDGE_KEY}


def bridge_health(request):
    """كود تشخيصي سريع: هل الجسر يعمل؟"""
    try:
        r = requests.get(
            f"{settings.BONYAN_BRIDGE_URL}/crm/api/owner-bridge/health/",
            headers=_bridge_headers(),
            timeout=15,
        )
        return render(request, "hub/diagnostic.html", {
            "ok": r.status_code == 200,
            "status_code": r.status_code,
            "response": r.text,
            "url": settings.BONYAN_BRIDGE_URL,
        })
    except Exception as e:
        return render(request, "hub/diagnostic.html", {
            "ok": False,
            "status_code": "ERR",
            "response": str(e),
            "url": settings.BONYAN_BRIDGE_URL,
        })


def public_onboard(request):
    """تم إلغاء نموذج التسجيل القديم؛ الشركات تسجل من داخل النظام نفسه."""
    return redirect("dashboard")


@login_required
def dashboard(request):
    if not request.user.is_superuser:
        return redirect("login")

    status = (request.GET.get("status") or "pending").strip().lower()
    q = (request.GET.get("q") or "").strip()

    qs = CompanySubscriptionRequest.objects.select_related("bank_account").order_by("-created_at")

    if status in ("pending", "approved", "rejected"):
        qs = qs.filter(status=status)

    if q:
        qs = qs.filter(
            Q(company_name__icontains=q)
            | Q(phone__icontains=q)
            | Q(whatsapp_number__icontains=q)
            | Q(transaction_reference__icontains=q)
        )

    all_qs = CompanySubscriptionRequest.objects.all()
    stats = {
        "pending": all_qs.filter(status="pending").count(),
        "approved": all_qs.filter(status="approved").count(),
        "rejected": all_qs.filter(status="rejected").count(),
        "total": all_qs.count(),
    }

    requests_list = list(qs[:100])

    # حساب عدد الشهور لكل طلب
    for r in requests_list:
        r.months_display = max(1, round((r.plan_days or 30) / 30))

    return render(request, "hub/dashboard.html", {
        "requests": requests_list,
        "stats": stats,
        "current_status": status,
        "q": q,
    })


@login_required
def accounts_view(request):
    if not request.user.is_superuser:
        return redirect("login")

    if request.method == "POST":
        BankAccount.objects.create(
            bank_name=(request.POST.get("bank_name") or "").strip(),
            account_type=request.POST.get("account_type") or "bank",
            account_number=(request.POST.get("account_number") or "").strip(),
            account_holder_name=(request.POST.get("account_holder_name") or "").strip(),
            network_note=(request.POST.get("network_note") or "").strip(),
            logo=request.FILES.get("logo"),
            instructions=(request.POST.get("instructions") or "").strip(),
            sort_order=int(request.POST.get("sort_order") or 0),
            is_active=True,
        )
        messages.success(request, "✅ تمت إضافة وسيلة الدفع بنجاح.")
        return redirect("accounts")

    accounts = BankAccount.objects.all().order_by("sort_order", "id")
    return render(request, "hub/accounts.html", {"accounts": accounts})


@login_required
def account_toggle(request, pk):
    if not request.user.is_superuser:
        return redirect("login")
    acc = get_object_or_404(BankAccount, pk=pk)
    acc.is_active = not acc.is_active
    acc.save(update_fields=["is_active"])
    return redirect("accounts")


@login_required
def request_approve(request, pk):
    if not request.user.is_superuser:
        return redirect("login")
    if request.method != "POST":
        return redirect("dashboard")

    req = get_object_or_404(CompanySubscriptionRequest, pk=pk)
    if req.status == "approved":
        messages.info(request, "هذا الطلب معتمد ومفعّل مسبقاً.")
        return redirect("dashboard")

    payload_data = {
        "company_id": req.bridge_company_id or "",
        "company_name": req.company_name,
        "phone": req.phone,
        "whatsapp_number": req.whatsapp_number or req.phone,
        "username": req.contact_username,
        "password": req.contact_password,
        "amount": str(req.amount or "0"),
        "currency": req.currency or "SDG",
        "provider": req.bank_account.account_type or "bank",
        "reference": req.transaction_reference,
        "plan_days": str(req.plan_days or 30),
        "max_users": str(req.max_users or 2),
    }

    files = {}
    uploads = {
        "logo": req.logo,
        "main_logo": req.main_logo,
        "invoice_logo": req.invoice_logo,
        "app_logo": req.app_logo,
        "manager_signature": req.manager_signature,
        "cashier_signature": req.cashier_signature,
    }
    for key, field in uploads.items():
        if field:
            field.open("rb")
            files[key] = (field.name.split("/")[-1], field.read())
            field.close()

    try:
        r = requests.post(
            f"{settings.BONYAN_BRIDGE_URL}/crm/api/owner-bridge/approve-payment/",
            data=payload_data,
            files=files or None,
            headers=_bridge_headers(),
            timeout=60,
        )
        resp_json = r.json() if "application/json" in r.headers.get("Content-Type", "") else {"raw": r.text}
        if r.status_code == 200 and resp_json.get("ok"):
            req.status = "approved"
            req.reviewed_at = timezone.now()
            req.bridge_company_id = str(resp_json.get("company_id", req.bridge_company_id or ""))
            req.bridge_license_serial = resp_json.get("license_serial", "")
            req.bridge_response = resp_json
            exp = resp_json.get("expires_at")
            if exp:
                req.bridge_expires_at = parse_datetime(exp)
            req.save()
            messages.success(
                request,
                f"✅ تم اعتماد {req.company_name} وتفعيل الترخيص ({req.bridge_license_serial})."
            )
        else:
            messages.error(request, f"❌ رفض الجسر الطلب: {resp_json}")
    except Exception as e:
        messages.error(request, f"❌ فشل الاتصال بجسر Bonyan: {e}")
    finally:
        for f in files.values():
            try:
                f[1].close()
            except Exception:
                pass

    return redirect("dashboard")


@login_required
def request_reject(request, pk):
    if not request.user.is_superuser:
        return redirect("login")
    if request.method != "POST":
        return redirect("dashboard")
    req = get_object_or_404(CompanySubscriptionRequest, pk=pk)
    req.status = "rejected"
    req.reviewed_at = timezone.now()
    req.owner_notes = (request.POST.get("reason") or "مرفوض من الإدارة").strip()
    req.save()
    messages.warning(request, f"تم رفض طلب {req.company_name}.")
    return redirect("dashboard")


# ===== APIs للربط مع نظام Bonyan =====

def api_public_accounts(request):
    if request.method != "GET":
        return JsonResponse({"ok": False, "error": "method not allowed"}, status=405)
    accounts = BankAccount.objects.filter(is_active=True).order_by("sort_order", "id")
    data = []
    for a in accounts:
        logo_url = request.build_absolute_uri(a.logo.url) if a.logo else ""
        data.append({
            "id": a.id,
            "bank_name": a.bank_name,
            "account_type": a.account_type,
            "account_type_label": a.get_account_type_display(),
            "account_number": a.account_number,
            "account_holder_name": a.account_holder_name,
            "network_note": a.network_note,
            "instructions": a.instructions,
            "logo_url": logo_url,
        })
    return JsonResponse({"ok": True, "accounts": data})


@csrf_exempt
def api_intake(request):
    if request.method != "POST":
        return JsonResponse({"ok": False, "error": "method not allowed"}, status=405)

    key = (request.headers.get("X-Owner-Bridge-Key") or "").strip()
    if not settings.BONYAN_BRIDGE_KEY or key != settings.BONYAN_BRIDGE_KEY:
        return JsonResponse({"ok": False, "error": "unauthorized"}, status=401)

    data = request.POST
    files = request.FILES

    bank_account = BankAccount.objects.filter(
        id=data.get("bank_account_id"), is_active=True
    ).first()
    if not bank_account:
        return JsonResponse({"ok": False, "error": "وسيلة الدفع غير صالحة"}, status=400)

    company_name = (data.get("company_name") or "").strip()
    phone = (data.get("phone") or "").strip()
    reference = (data.get("transaction_reference") or "").strip()

    if not company_name or not phone or not reference:
        return JsonResponse({"ok": False, "error": "البيانات الأساسية ناقصة"}, status=400)

    if CompanySubscriptionRequest.objects.filter(transaction_reference=reference).exists():
        return JsonResponse({"ok": False, "error": "هذا الطلب مسجل مسبقاً"}, status=400)

    try:
        plan_days = int(data.get("plan_days") or 30)
        req = CompanySubscriptionRequest.objects.create(
            bridge_company_id=(data.get("company_id") or "").strip(),
            company_name=company_name,
            phone=phone,
            whatsapp_number=(data.get("whatsapp_number") or "").strip(),
            contact_username=(data.get("contact_username") or "").strip(),
            contact_password=(data.get("contact_password") or "").strip(),
            bank_account=bank_account,
            amount=data.get("amount") or 0,
            currency=(data.get("currency") or "SDG").strip().upper(),
            plan_days=plan_days,
            max_users=int(data.get("max_users") or 2),
            transaction_reference=reference,
            receipt_image=files.get("receipt_image"),
            logo=files.get("logo"),
            main_logo=files.get("main_logo"),
            invoice_logo=files.get("invoice_logo"),
            app_logo=files.get("app_logo"),
            manager_signature=files.get("manager_signature"),
            cashier_signature=files.get("cashier_signature"),
        )
    except Exception as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)

    return JsonResponse({"ok": True, "request_id": req.id})


from django.http import HttpResponse

def ping(request):
    return HttpResponse("pong", content_type="text/plain")
