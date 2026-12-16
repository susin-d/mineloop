"""Checks events against crm/iot/contract/hub_events.schema.json before they enter the outbox.

The same JSON file is checked by the CRM backend's tests, so both sides follow one
contract. This is a small validator for the subset of JSON Schema the contract uses
(type, enum, pattern, minimum, minLength, maxLength, required, properties, items),
so the hub needs no extra package.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

CONTRACT_FILE = Path(__file__).resolve().parents[1] / "contract" / "hub_events.schema.json"

_TYPES = {
    "string": str,
    "boolean": bool,
    "object": dict,
    "array": list,
    "null": type(None),
}


@lru_cache(maxsize=1)
def contract() -> Dict[str, Any]:
    return json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))


def version() -> str:
    return contract()["x-contract-version"]


def event_types() -> Dict[str, Any]:
    return contract()["x-event-types"]


def _is_type(value: Any, t: str) -> bool:
    if t == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if t == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, _TYPES[t])


def _check(value: Any, spec: Dict[str, Any], path: str, errors: List[str]) -> None:
    if "type" in spec:
        types = spec["type"] if isinstance(spec["type"], list) else [spec["type"]]
        if not any(_is_type(value, t) for t in types):
            errors.append(f"{path}: expected {'/'.join(types)}, got {type(value).__name__}")
            return
    if "enum" in spec and value not in spec["enum"]:
        errors.append(f"{path}: must be one of {spec['enum']}")
        return
    if value is None:
        return
    if isinstance(value, str):
        if "pattern" in spec and not re.search(spec["pattern"], value):
            errors.append(f"{path}: does not match {spec['pattern']}")
        if "maxLength" in spec and len(value) > spec["maxLength"]:
            errors.append(f"{path}: longer than {spec['maxLength']}")
        if "minLength" in spec and len(value) < spec["minLength"]:
            errors.append(f"{path}: shorter than {spec['minLength']}")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in spec and value < spec["minimum"]:
            errors.append(f"{path}: below {spec['minimum']}")
    if isinstance(value, dict):
        for req in spec.get("required", []):
            if req not in value:
                errors.append(f"{path}.{req}: required")
        for key, sub in spec.get("properties", {}).items():
            if key in value:
                _check(value[key], sub, f"{path}.{key}", errors)
    if isinstance(value, list) and "items" in spec:
        for i, item in enumerate(value):
            _check(item, spec["items"], f"{path}[{i}]", errors)


def validate(event_type: str, data: Dict[str, Any], batch_id: Optional[str]) -> List[str]:
    """Return a list of problems; empty means the event may be appended."""
    errors: List[str] = []
    envelope = contract()["properties"]
    _check(event_type, envelope["type"], "type", errors)
    spec = event_types().get(event_type)
    if spec is None:
        errors.append(f"type: {event_type!r} is not in contract {version()}")
        return errors
    if batch_id is not None:
        _check(batch_id, envelope["batch_id"], "batch_id", errors)
    elif spec["needs_batch"]:
        errors.append(f"batch_id: {event_type} needs a batch id")
    if not isinstance(data, dict):
        return errors + ["data: must be an object"]
    _check(data, {"type": "object", "required": spec["required"],
                  "properties": spec["properties"]}, "data", errors)
    return errors
