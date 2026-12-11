"""Hybrid Buyer & Operator Notifications: Meta WhatsApp Cloud API / wa.me + Pi SMS Outbox (D-25)."""

from __future__ import annotations

import urllib.parse
import uuid

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.gsm import sanitize_gsm_message
from app.models.entities import Buyer, Order, SiteNotificationConfig, SmsOutbox


def build_wa_me_link(phone: str, message: str) -> str:
    digits = "".join(ch for ch in phone if ch.isdigit())
    encoded = urllib.parse.quote(message, safe="")
    return f"https://wa.me/{digits}?text={encoded}"


async def _send_whatsapp_cloud_api(phone: str, message: str) -> bool:
    settings = get_settings()
    if not settings.whatsapp_api_token or not settings.whatsapp_phone_number_id:
        return False
    digits = "".join(ch for ch in phone if ch.isdigit())
    url = f"https://graph.facebook.com/v21.0/{settings.whatsapp_phone_number_id}/messages"
    payload = {
        "messaging_product": "whatsapp",
        "to": digits,
        "type": "text",
        "text": {"preview_url": True, "body": message},
    }
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                url,
                headers={"Authorization": f"Bearer {settings.whatsapp_api_token}"},
                json=payload,
            )
            return 200 <= resp.status_code < 300
    except httpx.HTTPError:
        return False


async def notify_order_dispatch(
    db: AsyncSession,
    *,
    site_id: uuid.UUID,
    order: Order,
    buyer: Buyer,
    lot_codes: list[str],
    passport_urls: list[str],
) -> None:
    settings = get_settings()
    cfg = (
        await db.execute(
            select(SiteNotificationConfig).where(SiteNotificationConfig.site_id == site_id)
        )
    ).scalar_one_or_none()

    wa_mode = cfg.whatsapp_mode if cfg else settings.whatsapp_mode
    sms_enabled = cfg.sms_enabled if cfg else True

    primary_passport = passport_urls[0] if passport_urls else settings.public_base_url
    lots_preview = ", ".join(lot_codes[:3]) + ("..." if len(lot_codes) > 3 else "")

    wa_body = (
        f"MineLoop Dispatch {order.dispatch_slip_code}\n"
        f"Order: {order.order_code}\n"
        f"Lots: {lots_preview}\n"
        f"Delivery Code: {order.delivery_code}\n"
        f"QR Passport: {primary_passport}"
    )

    wa_phone = buyer.whatsapp_phone or buyer.sms_phone
    if not buyer.whatsapp_opt_in or wa_mode == "disabled":
        order.whatsapp_status = "Skipped"
    elif wa_mode == "wa_me":
        order.whatsapp_link = build_wa_me_link(wa_phone, wa_body)
        order.whatsapp_status = "ManualLink"
    elif wa_mode == "cloud_api":
        sent = await _send_whatsapp_cloud_api(wa_phone, wa_body)
        order.whatsapp_link = build_wa_me_link(wa_phone, wa_body)
        order.whatsapp_status = "Sent" if sent else "Failed"

    # Enqueue concise GSM-03.38 single-part SMS (<= 160 septets) for Raspberry Pi M590 outbox
    if sms_enabled:
        sms_text = sanitize_gsm_message(
            f"MineLoop {order.dispatch_slip_code}: {lots_preview} dispatched. "
            f"Code {order.delivery_code}. Passport: {primary_passport}"
        )
        db.add(
            SmsOutbox(
                site_id=site_id,
                order_id=order.id,
                recipient_phone=buyer.sms_phone,
                message_text=sms_text,
                category="dispatch",
                status="Pending",
            )
        )
        order.sms_status = "Queued"
    else:
        order.sms_status = "Skipped"


async def enqueue_failsafe_alerts(
    db: AsyncSession,
    *,
    site_id: uuid.UUID,
    fault_codes: list[str],
) -> int:
    cfg = (
        await db.execute(
            select(SiteNotificationConfig).where(SiteNotificationConfig.site_id == site_id)
        )
    ).scalar_one_or_none()
    if not cfg or not cfg.sms_enabled or not cfg.operator_alert_phones:
        return 0

    faults_str = ",".join(fault_codes) if fault_codes else "FAILSAFE"
    msg = sanitize_gsm_message(
        f"MineLoop ALERT: Fail-safe locked to Grade C ({faults_str}). Pump halted; manual reset required."
    )
    queued = 0
    for phone in cfg.operator_alert_phones:
        db.add(
            SmsOutbox(
                site_id=site_id,
                order_id=None,
                recipient_phone=phone,
                message_text=msg,
                category="failsafe_alert",
                status="Pending",
            )
        )
        queued += 1
    return queued
