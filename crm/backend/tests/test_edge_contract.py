"""The backend models must match crm/iot/contract/hub_events.schema.json (D-36)."""

from __future__ import annotations

import json
import typing
from pathlib import Path

from app.schemas.edge import EVENT_TYPES, HubEventIn

CONTRACT = Path(__file__).resolve().parents[2] / "iot" / "contract" / "hub_events.schema.json"


def _contract() -> dict:
    return json.loads(CONTRACT.read_text(encoding="utf-8"))


def _required(model) -> set[str]:
    return {name for name, f in model.model_fields.items() if f.is_required()}


def test_event_type_list_matches_contract() -> None:
    assert set(EVENT_TYPES) == set(_contract()["x-event-types"])


def test_envelope_matches_contract() -> None:
    c = _contract()
    assert _required(HubEventIn) | {"data"} == set(c["required"])
    assert set(HubEventIn.model_fields) == set(c["properties"])


def test_each_event_data_matches_contract() -> None:
    for etype, spec in _contract()["x-event-types"].items():
        model, needs_batch = EVENT_TYPES[etype]
        assert needs_batch == spec["needs_batch"], etype
        assert _required(model) == set(spec["required"]), etype
        assert set(spec["properties"]) <= set(model.model_fields), etype
        for prop, pspec in spec["properties"].items():
            if "enum" in pspec:
                ann = model.model_fields[prop].annotation
                args = {a for a in typing.get_args(ann) if a is not type(None)}
                values = set()
                for a in args or {ann}:
                    values |= set(typing.get_args(a)) or {a}
                assert set(pspec["enum"]) == values, f"{etype}.{prop}"
