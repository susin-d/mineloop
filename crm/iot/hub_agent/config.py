"""Hub agent configuration.

Values come from crm/iot/config/hub.env (gitignored; template hub.env.example),
overridden by real environment variables. The site's device map comes from
crm/iot/config/site_devices.json (template site_devices.example.json).
No secrets, phone numbers or working values are ever written back by the agent.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

IOT_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = IOT_DIR.parents[1]
CONFIG_DIR = IOT_DIR / "config"
DEFAULT_ENV_FILE = CONFIG_DIR / "hub.env"
DEFAULT_DEVICES_FILE = CONFIG_DIR / "site_devices.json"
# The GSM modem hangs off a USB-serial adapter; set the real port in hub.env.
DEFAULT_SMS_PORT = "COM12" if os.name == "nt" else "/dev/ttyUSB0"

SITE_RE = re.compile(r"^[A-Z0-9]{2,12}$")
HUB_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{1,79}$")
NODE_KINDS = {"pit", "station1", "station2", "modem", "backup"}


class ConfigError(ValueError):
    pass


def read_env_file(path: Path) -> Dict[str, str]:
    """Parse KEY=VALUE lines (no shell expansion). Missing file -> empty."""
    values: Dict[str, str] = {}
    if not path.exists():
        return values
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
            val = val[1:-1]
        values[key.strip()] = val
    return values


def _bool(v: str) -> bool:
    return v.strip().lower() in ("1", "true", "yes", "on")


def _resolve(p: str) -> Path:
    path = Path(p).expanduser()
    return path if path.is_absolute() else (REPO_ROOT / path)


@dataclass
class AgentConfig:
    crm_url: str
    device_key: str
    site_id: str
    hub_id: str
    mode: str = "bench"
    outbox_db: Path = IOT_DIR / "data" / "outbox.db"
    hub_url: str = "http://127.0.0.1:5000"
    hub_log_dir: Path = REPO_ROOT / "code" / "bench" / "hub"
    devices_file: Path = DEFAULT_DEVICES_FILE
    push_interval_s: float = 10.0
    sms_poll_s: float = 60.0
    status_interval_s: float = 300.0
    sms_live: bool = False
    sms_port: str = DEFAULT_SMS_PORT
    sms_baud: int = 9600
    sms_timeout_s: float = 60.0
    allow_http: bool = False
    assume_clock_synced: Optional[bool] = None
    step1_adapter: bool = True

    @classmethod
    def load(cls, env_file: Optional[Path] = None, environ: Optional[Dict[str, str]] = None
             ) -> AgentConfig:
        env = read_env_file(env_file or DEFAULT_ENV_FILE)
        env.update({k: v for k, v in (environ if environ is not None else os.environ).items()
                    if k.startswith("MINELOOP_")})

        def get(key: str, default: Optional[str] = None) -> Optional[str]:
            v = env.get(key)
            return v if v not in (None, "") else default

        clock = get("MINELOOP_ASSUME_CLOCK_SYNCED")
        cfg = cls(
            crm_url=(get("MINELOOP_CRM_URL", "") or "").rstrip("/"),
            device_key=get("MINELOOP_EDGE_DEVICE_KEY", "") or "",
            site_id=get("MINELOOP_SITE_ID", "") or "",
            hub_id=get("MINELOOP_HUB_ID", "") or "",
            mode=get("MINELOOP_MODE", "bench") or "bench",
            outbox_db=_resolve(get("MINELOOP_OUTBOX_DB", str(IOT_DIR / "data" / "outbox.db"))),
            hub_url=(get("MINELOOP_HUB_URL", "http://127.0.0.1:5000") or "").rstrip("/"),
            hub_log_dir=_resolve(get("MINELOOP_HUB_LOG_DIR", "code/bench/hub")),
            devices_file=_resolve(get("MINELOOP_DEVICES_FILE", str(DEFAULT_DEVICES_FILE))),
            push_interval_s=float(get("MINELOOP_PUSH_INTERVAL_S", "10")),
            sms_poll_s=float(get("MINELOOP_SMS_POLL_S", "60")),
            status_interval_s=float(get("MINELOOP_STATUS_INTERVAL_S", "300")),
            sms_live=_bool(get("MINELOOP_SMS_LIVE", "false") or "false"),
            sms_port=get("MINELOOP_SMS_PORT", DEFAULT_SMS_PORT) or DEFAULT_SMS_PORT,
            sms_baud=int(get("MINELOOP_SMS_BAUD", "9600")),
            sms_timeout_s=float(get("MINELOOP_SMS_TIMEOUT_S", "60")),
            allow_http=_bool(get("MINELOOP_ALLOW_HTTP", "false") or "false"),
            assume_clock_synced=None if clock is None else _bool(clock),
            step1_adapter=_bool(get("MINELOOP_STEP1_ADAPTER", "true") or "true"),
        )
        return cfg

    # ---------------------------------------------------------------- checks
    def problems(self, *, need_crm: bool = True) -> List[str]:
        """Human-readable configuration problems; empty list = OK."""
        out: List[str] = []
        if not SITE_RE.match(self.site_id):
            out.append("MINELOOP_SITE_ID must be a short code of 2-12 capital letters/digits "
                       "(never the quarry's name).")
        if not HUB_RE.match(self.hub_id):
            out.append("MINELOOP_HUB_ID must be the device name the CRM key was issued to "
                       "(letters, digits, - and _).")
        if self.mode not in ("bench", "field"):
            out.append("MINELOOP_MODE must be 'bench' or 'field'.")
        if need_crm:
            if not self.crm_url:
                out.append("MINELOOP_CRM_URL is not set.")
            else:
                u = urlparse(self.crm_url)
                local = u.hostname in ("localhost", "127.0.0.1", "::1")
                if u.scheme != "https" and not (self.allow_http and (local or self.mode == "bench")):
                    out.append("MINELOOP_CRM_URL must use https:// (System Design 10.7). "
                               "For a local test CRM set MINELOOP_ALLOW_HTTP=true.")
            if not self.device_key.startswith("ml_edge_"):
                out.append("MINELOOP_EDGE_DEVICE_KEY is missing or not a CRM hub key (ml_edge_...).")
        for name in ("push_interval_s", "sms_poll_s", "status_interval_s"):
            if getattr(self, name) < 1:
                out.append(f"{name} must be at least 1 second.")
        if self.sms_poll_s < 15:
            out.append("MINELOOP_SMS_POLL_S below 15 s would load the modem and the CRM for no gain.")
        return out

    def masked(self) -> Dict[str, Any]:
        d = {k: (str(v) if isinstance(v, Path) else v) for k, v in self.__dict__.items()}
        if self.device_key:
            d["device_key"] = self.device_key[:8] + "…" + self.device_key[-4:]
        return d


# -------------------------------------------------------------------- device map


@dataclass
class NodeSpec:
    node_id: str
    kind: str
    board: str = ""
    link: str = ""
    enabled: bool = True
    firmware: Optional[str] = None
    local_config: List[str] = field(default_factory=list)
    state_key: Optional[str] = None  # where hub step 1 /state reports this node's link


@dataclass
class SiteDevices:
    site_id: str
    hub_id: str
    mode: str
    nodes: List[NodeSpec]
    source: Path

    @classmethod
    def load(cls, path: Path) -> SiteDevices:
        if not path.exists():
            example = path.with_name("site_devices.example.json")
            if path == DEFAULT_DEVICES_FILE and example.exists():
                path = example
            else:
                raise ConfigError(f"Device map not found: {path}")
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
        nodes = [NodeSpec(**{k: v for k, v in n.items() if k in NodeSpec.__dataclass_fields__})
                 for n in raw.get("nodes", [])]
        return cls(site_id=raw.get("site_id", ""), hub_id=raw.get("hub_id", ""),
                   mode=raw.get("mode", "bench"), nodes=nodes, source=path)

    def problems(self, cfg: AgentConfig) -> List[str]:
        out: List[str] = []
        if self.source.name.endswith(".example.json"):
            out.append("Using site_devices.example.json; copy it to site_devices.json and edit it "
                       "for this site.")
        if self.site_id and self.site_id != cfg.site_id:
            out.append(f"site_devices.json site_id {self.site_id!r} != MINELOOP_SITE_ID "
                       f"{cfg.site_id!r}.")
        if self.hub_id and self.hub_id != cfg.hub_id:
            out.append(f"site_devices.json hub_id {self.hub_id!r} != MINELOOP_HUB_ID {cfg.hub_id!r}.")
        seen = set()
        for n in self.nodes:
            if n.node_id in seen:
                out.append(f"Node id {n.node_id!r} appears twice.")
            seen.add(n.node_id)
            if n.kind not in NODE_KINDS:
                out.append(f"Node {n.node_id!r}: kind must be one of {sorted(NODE_KINDS)}.")
            if not n.enabled:
                continue
            if n.firmware and not (REPO_ROOT / n.firmware).exists():
                out.append(f"Node {n.node_id!r}: firmware source {n.firmware} not found in the repo.")
            for lc in n.local_config:
                if not (REPO_ROOT / lc).exists():
                    out.append(f"Node {n.node_id!r}: local config {lc} is missing (copy its "
                               ".example file and fill in the site's values; see code/bench/README.md).")
        return out
