"""
Twilio WhatsApp notifications for new consultation leads.

Config-driven: while TWILIO_ACCOUNT_SID / TWILIO_AUTH_TOKEN are empty the
module stays inert (notify_new_lead returns {"configured": False, ...}) and
the lead pipeline continues with email-only notifications. Nothing raises —
a WhatsApp failure must never break lead capture.

Sandbox notes (until a production sender is registered):
- Recipients must first send "join <keyword>" to +14155238886 on WhatsApp.
- Freeform messages are only allowed inside the 24-hour session window.
"""
import asyncio
import logging
import os
import re

from twilio.base.exceptions import TwilioRestException
from twilio.rest import Client

logger = logging.getLogger("caremanto.whatsapp")

TWILIO_ACCOUNT_SID = os.environ.get("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = os.environ.get("TWILIO_AUTH_TOKEN", "")
# Twilio WhatsApp Sandbox shared sender. Replace with the registered
# production sender after completing Twilio WhatsApp Self Sign-up.
TWILIO_WHATSAPP_FROM = os.environ.get("TWILIO_WHATSAPP_FROM", "whatsapp:+14155238886")
# Studio owner's WhatsApp number — receives the new-lead alert.
STUDIO_WHATSAPP_TO = os.environ.get("STUDIO_WHATSAPP_TO", "whatsapp:+919595944417")

_client = None


def twilio_configured() -> bool:
    return bool(TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN)


def _get_client() -> Client:
    # Construct once and reuse — never per request.
    global _client
    if _client is None:
        _client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
    return _client


def to_e164(phone: str) -> str:
    """Normalise an Indian-audience phone input to E.164 (+<cc><number>)."""
    digits = re.sub(r"\D", "", phone or "").lstrip("0")
    if len(digits) == 10:                       # local Indian mobile → +91
        digits = "91" + digits
    return f"+{digits}"


def _business_alert_body(lead: dict) -> str:
    service = lead.get("service_type") or lead.get("project_type") or "—"
    return (
        "New Consultation — Caremanto Solutions\n"
        f"Ref: {lead['customer_uid']}\n"
        f"Name: {lead['name']}\n"
        f"Phone: {lead.get('phone') or '—'}\n"
        f"Email: {lead['email']}\n"
        f"Service: {service}\n"
        f"Pincode: {lead.get('pincode') or '—'}\n"
        f"Message: {lead.get('message') or '—'}"
    )


def _client_confirmation_body(lead: dict) -> str:
    return (
        f"Thank you, {lead['name']}. Your consultation request "
        f"({lead['customer_uid']}) has been received by Caremanto Solutions. "
        "Our studio will reach out within one business day."
    )


async def _send(to: str, body: str) -> str:
    """Send one WhatsApp message. Returns 'queued:<sid>' or 'failed:<reason>'."""
    try:
        msg = await asyncio.to_thread(
            _get_client().messages.create, body=body, from_=TWILIO_WHATSAPP_FROM, to=to
        )
        return f"queued:{msg.sid}"
    except TwilioRestException as e:
        logger.error(f"WhatsApp send to {to} failed — Twilio {e.code}: {e.msg}")
        if e.code == 63015:
            return "failed:recipient-not-joined-sandbox"
        if e.code == 63016:
            return "failed:outside-24h-window"
        if e.code == 21607:
            return "failed:unapproved-sender"
        return f"failed:twilio-{e.code}"
    except Exception as e:
        logger.error(f"WhatsApp send to {to} failed: {e}")
        return "failed:unexpected"


async def notify_new_lead(lead: dict) -> dict:
    """Studio alert + client confirmation for a freshly created lead."""
    result = {"configured": twilio_configured(), "studio": "skipped", "client": "skipped"}
    if not result["configured"]:
        return result
    result["studio"] = await _send(STUDIO_WHATSAPP_TO, _business_alert_body(lead))
    phone = (lead.get("phone") or "").strip()
    if phone:
        result["client"] = await _send(
            f"whatsapp:{to_e164(phone)}", _client_confirmation_body(lead)
        )
    return result
