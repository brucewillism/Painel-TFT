"""Perfis CAN: universal OBD2, Lancer 2016 e ECUs aftermarket."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from .config import ROOT

CAN_DIR = ROOT / "profiles" / "can"

_BUILTIN = (
    {
        "id": "universal-obd2",
        "ecu": "universal",
        "name": "Universal OBD2-CAN",
        "mode": "obd",
        "file": "universal-obd2.yaml",
    },
    {
        "id": "lancer-2016",
        "ecu": "lancer",
        "name": "Mitsubishi Lancer 2016",
        "mode": "obd",
        "file": "lancer-2016.yaml",
    },
    {"id": "fueltech", "ecu": "fueltech", "name": "FuelTech FTCAN 2.0", "mode": "listen", "file": None},
    {"id": "haltech", "ecu": "haltech", "name": "Haltech (YAML)", "mode": "listen", "file": "haltech.yaml"},
    {"id": "link", "ecu": "link", "name": "Link G4 (YAML)", "mode": "listen", "file": "link.yaml"},
    {"id": "ecumaster", "ecu": "ecumaster", "name": "ECUMaster (YAML)", "mode": "listen", "file": "ecumaster.yaml"},
    {"id": "aem", "ecu": "aem", "name": "AEM (YAML)", "mode": "listen", "file": "aem.yaml"},
    {"id": "megasquirt", "ecu": "megasquirt", "name": "MegaSquirt (YAML)", "mode": "listen", "file": "megasquirt.yaml"},
)


def _load(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def list_can_profiles() -> list[dict[str, Any]]:
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for item in _BUILTIN:
        row = dict(item)
        if row.get("file"):
            raw = _load(CAN_DIR / str(row["file"]))
            if raw.get("name"):
                row["name"] = raw["name"]
            if raw.get("mode"):
                row["mode"] = raw["mode"]
            row["bitrate"] = raw.get("bitrate", "auto")
        else:
            row["bitrate"] = 500000
        seen.add(row["id"])
        out.append(row)
    if CAN_DIR.is_dir():
        for path in sorted(CAN_DIR.glob("*.yaml")):
            raw = _load(path)
            pid = str(raw.get("id") or path.stem)
            if pid in seen:
                continue
            out.append(
                {
                    "id": pid,
                    "ecu": str(raw.get("ecu") or pid),
                    "name": str(raw.get("name") or pid),
                    "mode": str(raw.get("mode") or "obd"),
                    "file": path.name,
                    "bitrate": raw.get("bitrate", "auto"),
                }
            )
            seen.add(pid)
    return out


def get_can_profile(profile_id: str | None) -> dict[str, Any]:
    want = str(profile_id or "universal-obd2").strip().lower()
    aliases = {
        "universal": "universal-obd2",
        "obd2": "universal-obd2",
        "obd": "universal-obd2",
        "lancer": "lancer-2016",
        "lancer-2016-cvt": "lancer-2016",
    }
    want = aliases.get(want, want)
    for item in list_can_profiles():
        if item["id"] == want or item.get("ecu") == want:
            return item
    return list_can_profiles()[0]


def apply_can_profile(cfg: dict, profile_id: str | None) -> dict:
    prof = get_can_profile(profile_id)
    can = cfg.setdefault("can", {})
    can["profile"] = prof["id"]
    can["ecu"] = prof["ecu"]
    if prof.get("mode"):
        can["mode"] = prof["mode"]
    return prof
