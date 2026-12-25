import os
import requests
from dotenv import load_dotenv

load_dotenv()

BASE = os.getenv("BONYAN_BRIDGE_URL", "http://127.0.0.1:9090").rstrip("/")
KEY = os.getenv("OWNER_BRIDGE_KEY", "").strip()
HEADERS = {"X-Owner-Bridge-Key": KEY}


def main():
    print("1) فحص الجسر...")
    r = requests.get(f"{BASE}/crm/api/owner-bridge/health/", headers=HEADERS, timeout=20)
    print("   HTTP", r.status_code, r.text)
    if r.status_code != 200:
        print("❌ الجسر لا يعمل أو المفتاح خاطئ")
        return

    print("2) بحث عن شركة باسم تجريبي...")
    r2 = requests.get(
        f"{BASE}/crm/api/owner-bridge/company-lookup/",
        params={"name": "شركة اختبار تشخيصي"},
        headers=HEADERS,
        timeout=20,
    )
    print("   HTTP", r2.status_code, r2.text)

    print("3) اعتماد دفعة تجريبية (إنشاء شركة إن لم توجد + إصدار ترخيص 30 يوم)...")
    payload = {
        "company_name": "شركة اختبار تشخيصي",
        "phone": "0912345678",
        "whatsapp_number": "0912345678",
        "amount": "15000",
        "currency": "SDG",
        "provider": "binance",
        "reference": "DIAG-TXID-001",
        "plan_days": "30",
        "max_users": "2",
    }
    r3 = requests.post(
        f"{BASE}/crm/api/owner-bridge/approve-payment/",
        data=payload,
        headers=HEADERS,
        timeout=60,
    )
    print("   HTTP", r3.status_code, r3.text)

    if r3.status_code == 200:
        data = r3.json()
        if data.get("ok"):
            print("✅ نجح التشخيص: الترخيص الصادر =", data.get("license_serial"))
        else:
            print("❌ رفض الجسر العملية:", data)
    else:
        print("❌ فشل اعتماد الدفعة")


if __name__ == "__main__":
    main()
