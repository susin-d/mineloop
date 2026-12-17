"""HTTPS client for the CRM's hub endpoints (POST /edge/events, GET /edge/sms-jobs).

Two kinds of failure, handled differently by the agent:
- Offline: no network, timeout, CRM 5xx or 429. Keep everything, retry later.
- Refused: CRM 4xx (bad key, wrong site/hub name, seq conflict). Retrying the same
  thing will not help; a person must fix the config. Events stay in the outbox.
"""

from __future__ import annotations

import json
import socket
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

from . import __version__

USER_AGENT = f"mineloop-hub-agent/{__version__}"


class Offline(Exception):
    pass


class Refused(Exception):
    def __init__(self, status: int, detail: str) -> None:
        super().__init__(f"HTTP {status}: {detail}")
        self.status = status
        self.detail = detail


class CrmClient:
    def __init__(self, base_url: str, device_key: str, timeout_s: float = 20.0) -> None:
        self.base = base_url.rstrip("/") + "/api/v1"
        self.key = device_key
        self.timeout_s = timeout_s

    def _call(self, method: str, path: str, body: Optional[Dict[str, Any]] = None) -> Any:
        data = None if body is None else json.dumps(body, separators=(",", ":")).encode()
        req = urllib.request.Request(
            self.base + path,
            data=data,
            method=method,
            headers={"Content-Type": "application/json", "Accept": "application/json",
                     "X-Device-Key": self.key, "User-Agent": USER_AGENT},
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                return json.loads(resp.read().decode("utf-8") or "null")
        except urllib.error.HTTPError as exc:
            detail = _detail(exc)
            if exc.code >= 500 or exc.code in (408, 425, 429):
                raise Offline(f"CRM busy or failing (HTTP {exc.code}): {detail}") from exc
            raise Refused(exc.code, detail) from exc
        except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError, OSError) as exc:
            raise Offline(str(getattr(exc, "reason", exc))) from exc
        except json.JSONDecodeError as exc:
            raise Offline(f"CRM sent a reply that is not JSON: {exc}") from exc

    def push_events(self, envelopes: List[Dict[str, Any]]) -> Dict[str, Any]:
        return self._call("POST", "/edge/events", {"events": envelopes})

    def put_dashboard(self, snapshot: Dict[str, Any]) -> Dict[str, Any]:
        """Latest read-only dashboard copy (D-85); the CRM keeps only this one."""
        return self._call("PUT", "/edge/dashboard", snapshot)

    def sms_jobs(self, *, claim: bool, limit: int = 3) -> List[Dict[str, Any]]:
        return self._call("GET", f"/edge/sms-jobs?limit={limit}&claim={'true' if claim else 'false'}")


def _detail(exc: urllib.error.HTTPError) -> str:
    try:
        body = json.loads(exc.read().decode("utf-8"))
        d = body.get("detail", body)
        return d if isinstance(d, str) else json.dumps(d)[:500]
    except Exception:  # noqa: BLE001 - any unreadable body
        return exc.reason if isinstance(exc.reason, str) else "no detail"
