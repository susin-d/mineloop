"""GSM 03.38 single-part SMS validation aligned with code/gsm/src/encode.rs."""

from __future__ import annotations

import re

PHONE_RE = re.compile(r"^\+?[0-9]{7,15}$")

GSM_BASIC = set(
    "@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?"
    "¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà"
)
GSM_EXTENDED = set("^{}\\[~]|€")


def validate_phone(phone: str) -> str:
    cleaned = phone.strip()
    if not PHONE_RE.match(cleaned):
        raise ValueError("Phone number must be 7-15 digits with optional leading '+'")
    return cleaned


def gsm_septet_length(message: str) -> int:
    septets = 0
    for ch in message:
        if ch in GSM_BASIC:
            septets += 1
        elif ch in GSM_EXTENDED:
            septets += 2
        else:
            raise ValueError(f"Unsupported non-GSM-03.38 character: {ch!r}")
    return septets


def sanitize_gsm_message(message: str, max_septets: int = 160) -> str:
    """Replace non-GSM chars with ASCII equivalents and clamp to 160 septets."""
    ascii_safe = "".join(ch if (ch in GSM_BASIC or ch in GSM_EXTENDED) else " " for ch in message)
    out: list[str] = []
    used = 0
    for ch in ascii_safe:
        cost = 2 if ch in GSM_EXTENDED else 1
        if used + cost > max_septets:
            break
        out.append(ch)
        used += cost
    return "".join(out).strip()
