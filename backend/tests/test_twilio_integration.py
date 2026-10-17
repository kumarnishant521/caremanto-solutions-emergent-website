"""Backend tests for Twilio WhatsApp integration (inert path) + lead flow regression."""
import os
import requests
import pytest

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://design-restore-pro.preview.emergentagent.com").rstrip("/")
ADMIN_EMAIL = "admin@caremanto.com"
ADMIN_PASSWORD = "Caremanto@2026"


@pytest.fixture(scope="module")
def admin_token():
    r = requests.post(f"{BASE_URL}/api/auth/login",
                      json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
                      timeout=20)
    if r.status_code != 200:
        pytest.skip(f"Admin login failed: {r.status_code} {r.text}")
    data = r.json()
    token = data.get("access_token") or data.get("token")
    if not token:
        pytest.skip(f"No token in login response: {data}")
    return token


# ---------------------------------------------------- Twilio status endpoint
class TestTwilioStatus:
    def test_requires_auth(self):
        r = requests.get(f"{BASE_URL}/api/admin/integrations/twilio", timeout=20)
        assert r.status_code in (401, 403), f"expected 401/403, got {r.status_code}"

    def test_returns_inert_config(self, admin_token):
        r = requests.get(f"{BASE_URL}/api/admin/integrations/twilio",
                         headers={"Authorization": f"Bearer {admin_token}"}, timeout=20)
        assert r.status_code == 200
        data = r.json()
        assert data["configured"] is False
        assert data["from"] == "whatsapp:+14155238886"
        assert data["studio_to"] == "whatsapp:+919595944417"


# ---------------------------------------------------- Lead flow regression
class TestLeadFlow:
    created_id = None

    def test_create_lead_returns_customer_uid(self, admin_token):
        payload = {
            "name": "TEST_Twilio Lead",
            "email": "TEST_twilio@example.com",
            "phone": "9595944417",
            "project_type": "Residential",
            "service_type": "Interior Design",
            "pincode": "110001",
            "message": "Automated test lead for Twilio inert path."
        }
        r = requests.post(f"{BASE_URL}/api/leads", json=payload, timeout=30)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["name"] == payload["name"]
        assert data["email"] == payload["email"]
        assert "customer_uid" in data
        assert data["customer_uid"].startswith("CS-")
        parts = data["customer_uid"].split("-")
        assert len(parts) == 3 and len(parts[1]) == 8 and len(parts[2]) == 6
        # whatsapp field must NOT be present (unconfigured path doesn't write it)
        assert "whatsapp" not in data or data.get("whatsapp") in (None, {})
        TestLeadFlow.created_id = data["id"]

    def test_lead_appears_in_admin_list(self, admin_token):
        r = requests.get(f"{BASE_URL}/api/admin/leads",
                         headers={"Authorization": f"Bearer {admin_token}"}, timeout=20)
        assert r.status_code == 200
        leads = r.json()
        assert isinstance(leads, list)
        assert any(l.get("id") == TestLeadFlow.created_id for l in leads), \
            "Just-created lead not visible in /admin/leads"

    def test_cleanup_delete_test_lead(self, admin_token):
        if not TestLeadFlow.created_id:
            pytest.skip("no lead to delete")
        r = requests.delete(f"{BASE_URL}/api/admin/leads/{TestLeadFlow.created_id}",
                            headers={"Authorization": f"Bearer {admin_token}"}, timeout=20)
        assert r.status_code == 200
