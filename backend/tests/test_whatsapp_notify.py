"""Unit tests for the Twilio WhatsApp notification module (no network calls)."""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import whatsapp_notify as wn


def test_to_e164_ten_digit_indian():
    assert wn.to_e164("95959 44417") == "+919595944417"


def test_to_e164_with_country_code():
    assert wn.to_e164("+91 95959 44417") == "+919595944417"


def test_to_e164_strips_trunk_zero():
    assert wn.to_e164("09595944417") == "+919595944417"


def test_to_e164_passthrough_other_country():
    assert wn.to_e164("+1 415 523 8886") == "+14155238886"


def test_notify_skipped_when_unconfigured(monkeypatch):
    monkeypatch.setattr(wn, "TWILIO_ACCOUNT_SID", "")
    monkeypatch.setattr(wn, "TWILIO_AUTH_TOKEN", "")
    lead = {"name": "A", "email": "a@b.co", "phone": "9595944417", "customer_uid": "CS-X"}
    res = asyncio.run(wn.notify_new_lead(lead))
    assert res == {"configured": False, "studio": "skipped", "client": "skipped"}


def test_bodies_contain_reference_and_details():
    lead = {
        "name": "Riya", "email": "r@x.in", "phone": "9595944417",
        "customer_uid": "CS-20260717-ABC123", "service_type": "interiors",
        "pincode": "400078", "message": "2BHK",
    }
    assert "CS-20260717-ABC123" in wn._business_alert_body(lead)
    assert "Riya" in wn._business_alert_body(lead)
    assert "CS-20260717-ABC123" in wn._client_confirmation_body(lead)
    assert "Riya" in wn._client_confirmation_body(lead)
