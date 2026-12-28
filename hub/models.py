from django.db import models
from django.utils import timezone


class BankAccount(models.Model):
    ACCOUNT_TYPES = [
        ("bank", "حساب بنكي / محفظة محلية"),
        ("binance", "Binance / USDT"),
        ("paypal", "PayPal"),
        ("other", "أخرى"),
    ]
    bank_name = models.CharField(max_length=100, verbose_name="اسم البنك / الخدمة")
    account_type = models.CharField(max_length=16, choices=ACCOUNT_TYPES, default="bank")
    account_number = models.CharField(max_length=120, verbose_name="رقم الحساب / Pay ID / Wallet")
    account_holder_name = models.CharField(max_length=200, verbose_name="اسم المستفيد")
    network_note = models.CharField(max_length=120, blank=True, default="", verbose_name="الشبكة/العملة (مثال TRC20-USDT)")
    logo = models.ImageField(upload_to="bank_logos/", blank=True, null=True, verbose_name="شعار البنك (Logo)")
    instructions = models.TextField(blank=True, default="", verbose_name="تعليمات التحويل للعميل")
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "id"]
        verbose_name = "حساب تحصيل"
        verbose_name_plural = "حسابات التحصيل (بنوك / Binance)"

    def __str__(self):
        return f"{self.bank_name} — {self.account_number}"


class CompanySubscriptionRequest(models.Model):
    STATUS_CHOICES = [
        ("pending", "قيد المراجعة"),
        ("approved", "تم الاعتماد وتفعيل الترخيص"),
        ("rejected", "مرفوض"),
    ]

    company_name = models.CharField(max_length=200, verbose_name="اسم الشركة")
    phone = models.CharField(max_length=30, verbose_name="هاتف الشركة")
    whatsapp_number = models.CharField(max_length=30, blank=True, default="", verbose_name="واتساب")
    contact_username = models.CharField(max_length=150, blank=True, default="", verbose_name="اسم مستخدم الدخول (اختياري)")
    contact_password = models.CharField(max_length=128, blank=True, default="", verbose_name="كلمة المرور (اختياري)")

    # الشعارات والتوقيعات
    logo = models.ImageField(upload_to="company_branding/", blank=True, null=True, verbose_name="شعار الشريط العلوي")
    main_logo = models.ImageField(upload_to="company_branding/", blank=True, null=True, verbose_name="الشعار الرئيسي")
    invoice_logo = models.ImageField(upload_to="company_branding/", blank=True, null=True, verbose_name="شعار الفواتير")
    app_logo = models.ImageField(upload_to="company_branding/", blank=True, null=True, verbose_name="شعار التطبيق")
    manager_signature = models.ImageField(upload_to="company_branding/", blank=True, null=True, verbose_name="توقيع المدير")
    cashier_signature = models.ImageField(upload_to="company_branding/", blank=True, null=True, verbose_name="توقيع الكاشير")

    # الدفع
    bank_account = models.ForeignKey(BankAccount, on_delete=models.PROTECT, verbose_name="حساب الاستلام")
    amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="المبلغ")
    currency = models.CharField(max_length=10, default="SDG", verbose_name="العملة")
    plan_days = models.PositiveIntegerField(default=30, verbose_name="مدة الاشتراك (أيام)")
    max_users = models.PositiveIntegerField(default=2, verbose_name="عدد المستخدمين")
    transaction_reference = models.CharField(max_length=150, unique=True, verbose_name="الرقم المرجعي / TXID / Pay ID")
    receipt_image = models.ImageField(upload_to="payment_receipts/", verbose_name="صورة إشعار الدفع")

    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default="pending", db_index=True)
    owner_notes = models.TextField(blank=True, default="", verbose_name="ملاحظات المالك")

    bridge_company_id = models.CharField(max_length=64, blank=True, default="")
    bridge_license_serial = models.CharField(max_length=120, blank=True, default="")
    bridge_expires_at = models.DateTimeField(null=True, blank=True)
    bridge_response = models.JSONField(default=dict, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "طلب اشتراك/دفع شركة"
        verbose_name_plural = "طلبات اشتراكات الشركات"

    def __str__(self):
        return f"{self.company_name} — {self.amount} {self.currency} [{self.status}]"

class OwnerPasskey(models.Model):
    credential_id = models.CharField(max_length=512, unique=True)
    public_key = models.TextField()
    sign_count = models.BigIntegerField(default=0)
    transports = models.JSONField(default=list, blank=True)
    device_name = models.CharField(max_length=200, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "بصمة المالك (Passkey)"
        verbose_name_plural = "بصمات المالك"

    def __str__(self):
        return self.device_name or self.credential_id[:16]
