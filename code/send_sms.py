import argparse
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import serial


DEFAULT_MESSAGE = "Hello! This is a test SMS from my GSM module."
GSM_BASIC = (
    "@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞ\x1bÆæßÉ "
    "!\"#¤%&'()*+,-./0123456789:;<=>?¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿"
    "abcdefghijklmnopqrstuvwxyzäöñüà"
)
GSM_EXTENSION = {
    "\f": 0x0A,
    "^": 0x14,
    "{": 0x28,
    "}": 0x29,
    "\\": 0x2F,
    "[": 0x3C,
    "~": 0x3D,
    "]": 0x3E,
    "|": 0x40,
    "€": 0x65,
}
FINAL_RESPONSE = re.compile(
    rb"(?:^|\r?\n)(OK|ERROR|\+CME ERROR:[^\r\n]*|\+CMS ERROR:[^\r\n]*)\s*(?:\r?\n|$)",
    re.IGNORECASE,
)


def log(direction, message):
    timestamp = datetime.now().astimezone().isoformat(timespec="seconds")
    print(f"[{timestamp}] {direction}: {message}", flush=True)


def read_response(port, timeout, wait_for_prompt=False):
    deadline = time.monotonic() + timeout
    response = bytearray()

    while time.monotonic() < deadline:
        chunk = port.read(max(1, port.in_waiting))
        if not chunk:
            continue
        response.extend(chunk)
        if wait_for_prompt and b">" in response:
            return bytes(response), "prompt"
        if FINAL_RESPONSE.search(response):
            return bytes(response), "final"

    return bytes(response), "timeout"


def command(port, text, timeout=5, wait_for_prompt=False):
    encoded = text.encode("ascii") + b"\r"
    port.reset_input_buffer()
    log("TX", repr(encoded))
    port.write(encoded)
    port.flush()
    response, result = read_response(port, timeout, wait_for_prompt)
    log("RX", repr(response))
    return response, result


def require_ok(response, result, operation):
    if result != "final" or not FINAL_RESPONSE.search(response) or not re.search(
        rb"(?:^|\r?\n)OK(?:\r?\n|$)", response, re.IGNORECASE
    ):
        raise RuntimeError(f"{operation} did not return OK: {response!r}")


def diagnostic(port, text):
    response, result = command(port, text, timeout=4)
    if result != "final":
        log("WARN", f"No final response for {text}")
    return response


def encode_gsm(message):
    encoded = bytearray()
    for character in message:
        if character in GSM_EXTENSION:
            encoded.extend((0x1B, GSM_EXTENSION[character]))
        elif character != "\x1b" and character in GSM_BASIC:
            encoded.append(GSM_BASIC.index(character))
        else:
            raise ValueError(f"Character {character!r} is not in the GSM 03.38 alphabet.")
    if not encoded:
        raise ValueError("Message must not be empty.")
    if len(encoded) > 160:
        raise ValueError("Message exceeds the 160-septet single-part SMS limit.")
    return bytes(encoded)


def send_sms(port_name, baud_rate, recipient, message, timeout):
    if not re.fullmatch(r"\+?[0-9]{7,15}", recipient):
        raise ValueError("Recipient must contain 7-15 digits, optionally prefixed with '+'.")
    payload = encode_gsm(message)

    try:
        port = serial.Serial(
            port=port_name,
            baudrate=baud_rate,
            timeout=0.2,
            write_timeout=3,
            xonxoff=False,
            rtscts=False,
            dsrdtr=False,
        )
    except serial.SerialException as exc:
        raise RuntimeError(
            f"Cannot open {port_name} at {baud_rate} baud: {exc}. "
            "Check the USB-serial adapter, driver/device state, and that no serial monitor owns the port."
        ) from exc

    try:
        log("INFO", f"Opened {port_name} at {baud_rate} baud, 8-N-1.")
        port.reset_input_buffer()

        response, result = command(port, "AT")
        require_ok(response, result, "AT")

        for text in (
            "ATI",
            "AT+CPIN?",
            "AT+CSQ",
            "AT+CREG?",
            "AT+COPS?",
            "AT+CSCA?",
            "AT+CMGF?",
            "AT+CSCS?",
            "AT+CSMP?",
            "AT+CSMS?",
        ):
            response = diagnostic(port, text)
            if text == "AT+CPIN?" and b"READY" not in response.upper():
                raise RuntimeError(f"SIM is not READY: {response!r}")
            if text == "AT+CREG?" and not re.search(rb"\+CREG:\s*\d+\s*,\s*[15]", response):
                raise RuntimeError(f"Not registered on the network: {response!r}")
            if text == "AT+CSMS?":
                service = re.search(rb"\+CSMS:\s*\d+\s*,\s*\d+\s*,\s*(\d+)", response)
                if not service or service.group(1) != b"1":
                    raise RuntimeError(f"Modem SMS mobile-originated service is unavailable: {response!r}")

        response, result = command(port, "AT+CMGF=1")
        require_ok(response, result, "Set SMS text mode")
        response, result = command(port, 'AT+CSCS="GSM"')
        require_ok(response, result, "Set GSM default alphabet")

        response, result = command(port, f'AT+CMGS="{recipient}"', timeout=15, wait_for_prompt=True)
        if result != "prompt":
            raise RuntimeError(
                f"Modem did not issue the SMS input prompt; message was not sent: {response!r}"
            )

        log("TX", f"GSM-03.38 message bytes ({len(payload)}): {payload!r}")
        port.write(payload)
        port.flush()
        log("TX", "Ctrl+Z raw byte: 0x1A")
        port.write(bytes((0x1A,)))
        port.flush()

        response, result = read_response(port, timeout)
        log("RX", repr(response))
        if result == "timeout":
            raise RuntimeError(
                "Timed out after submitting the message; outcome is uncertain. "
                "Do not retry until modem/network status is checked."
            )
        if not re.search(rb"\+CMGS:\s*\d+", response) or not re.search(
            rb"(?:^|\r?\n)OK(?:\r?\n|$)", response, re.IGNORECASE
        ):
            raise RuntimeError(f"SMS was not confirmed submitted: {response!r}")

        log("SUCCESS", "Modem returned +CMGS followed by OK; submission accepted, delivery not confirmed.")
    finally:
        port.close()
        log("INFO", f"Closed {port_name}.")


def load_dotenv():
    candidates = [
        Path(__file__).resolve().parent.parent / ".env",
        Path.cwd() / ".env",
    ]
    seen = set()
    for path in candidates:
        resolved = path.resolve()
        if resolved in seen or not resolved.is_file():
            continue
        seen.add(resolved)
        for raw_line in resolved.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
                value = value[1:-1]
            if key:
                os.environ.setdefault(key, value)


def main():
    load_dotenv()

    default_port = os.environ.get("MINELOOP_SMS_PORT", "COM12")
    default_baud = int(os.environ.get("MINELOOP_SMS_BAUD", "9600"))
    default_to = os.environ.get("MINELOOP_SMS_TO")

    parser = argparse.ArgumentParser(description="Send one SMS with a Neoway M590 modem.")
    parser.add_argument("--port", default=default_port, help=f"Serial port (default: {default_port})")
    parser.add_argument("--baud", type=int, default=default_baud, help=f"Baud rate (default: {default_baud})")
    parser.add_argument(
        "--to",
        default=default_to,
        help="Recipient number (defaults to MINELOOP_SMS_TO in .env; future: MineLoop CRM config)",
    )
    parser.add_argument("--message", default=DEFAULT_MESSAGE, help="SMS text")
    parser.add_argument(
        "--timeout",
        type=float,
        default=60,
        help="Seconds to wait for the modem's final SMS response (default: 60)",
    )
    args = parser.parse_args()

    if not args.to:
        log(
            "ERROR",
            "Missing recipient number: pass --to or set MINELOOP_SMS_TO in .env "
            "(future: managed via MineLoop CRM config).",
        )
        return 1

    try:
        send_sms(args.port, args.baud, args.to, args.message, args.timeout)
    except (serial.SerialException, RuntimeError, ValueError) as exc:
        log("ERROR", str(exc))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
