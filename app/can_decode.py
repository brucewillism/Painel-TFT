"""Decoders CAN. O Lancer fica em YAML e desligado até alguém confirmar o ID.

FuelTech: pacotes simplificados do manual FT450/FT550/FT600 (FTCAN), IDs
públicos 0x14080600–0x14080602. Haltech, Link, ECUMaster e AEM ficam como
gancho: o mapa de bytes muda por firmware e não entra como se fosse certeza.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

# Pacote simplificado FT600/FT550/FT450. Cada campo é int16 big-endian.
# Escalas do manual (MAP em bar × 0.001, temperaturas × 0.1 °C, RPM × 1).
_FT_LAYOUT = {
    0x14080600: (
        ("throttle", 0, 0.1),
        ("map_bar", 2, 0.001),
        ("intake_temp", 4, 0.1),
        ("coolant_temp", 6, 0.1),
    ),
    0x14000600: (
        ("throttle", 0, 0.1),
        ("map_bar", 2, 0.001),
        ("intake_temp", 4, 0.1),
        ("coolant_temp", 6, 0.1),
    ),
    0x14080601: (
        ("oil_pressure_bar", 0, 0.001),
        ("fuel_pressure_bar", 2, 0.001),
        ("water_pressure_bar", 4, 0.001),
        ("gear_num", 6, 1.0),
    ),
    0x14000601: (
        ("oil_pressure_bar", 0, 0.001),
        ("fuel_pressure_bar", 2, 0.001),
        ("water_pressure_bar", 4, 0.001),
        ("gear_num", 6, 1.0),
    ),
    0x14080602: (
        ("lambda", 0, 0.001),
        ("rpm", 2, 1.0),
        ("oil_temp", 4, 0.1),
    ),
    0x14000602: (
        ("lambda", 0, 0.001),
        ("rpm", 2, 1.0),
        ("oil_temp", 4, 0.1),
    ),
}

STUBS = {
    "haltech": "Broadcast Haltech existe na documentação da ECU, mas o mapa de bytes muda com o firmware. Preencha profiles/can/haltech.yaml.",
    "link": "O Generic Dash da Link é público no PCLink, com ID base configurável. Não há um mapa único para gravar aqui.",
    "ecumaster": "O EMU Black publica um stream, porém o layout depende do projeto. Use o YAML.",
    "aem": "O Infinity tem um broadcast documentado pela AEM que varia por versão. Use o YAML.",
    "megasquirt": "O dash broadcast da MegaSquirt tem ID base escolhido no TunerStudio. Use o YAML com o ID do seu projeto.",
}


def s16be(data: bytes, index: int) -> int | None:
    if index + 1 >= len(data):
        return None
    raw = (data[index] << 8) | data[index + 1]
    if raw >= 32768:
        raw -= 65536
    return raw


def u16be(data: bytes, index: int) -> int | None:
    if index + 1 >= len(data):
        return None
    return (data[index] << 8) | data[index + 1]


def decode_fueltech(arb_id: int, data: bytes) -> dict[str, float]:
    layout = _FT_LAYOUT.get(int(arb_id))
    if not layout:
        return {}
    out: dict[str, float] = {}
    for name, index, scale in layout:
        raw = s16be(data, index)
        if raw is None:
            continue
        out[name] = raw * scale
    if "map_bar" in out:
        out["boost_kpa"] = max(0.0, out["map_bar"] * 100.0 - 101.3)
        out["map"] = out["map_bar"] * 100.0
    if "lambda" in out:
        out["afr"] = out["lambda"] * 14.7
    if "oil_pressure_bar" in out:
        out["oil_pressure_kpa"] = out["oil_pressure_bar"] * 100.0
    if "fuel_pressure_bar" in out:
        out["fuel_pressure_kpa"] = out["fuel_pressure_bar"] * 100.0
    return out


def load_profile(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def decode_profile(arb_id: int, data: bytes, profile: dict) -> dict[str, float]:
    """Só sinais com enabled: true. O restante existe para o dono confirmar."""
    out: dict[str, float] = {}
    for name, spec in (profile.get("signals") or {}).items():
        if not isinstance(spec, dict) or not spec.get("enabled"):
            continue
        if int(spec.get("id") or -1) != int(arb_id):
            continue
        index = int(spec.get("byte") or 0)
        length = int(spec.get("length") or 1)
        if index + length > len(data):
            continue
        if length == 2:
            raw = s16be(data, index) if spec.get("signed", True) else u16be(data, index)
        else:
            raw = data[index]
            mask = int(spec.get("mask") or 0xFF)
            shift = int(spec.get("shift") or 0)
            raw = (raw & mask) >> shift
        if raw is None:
            continue
        out[name] = float(raw) * float(spec.get("scale") or 1) + float(spec.get("offset") or 0)
    return out


def decode_frame(arb_id: int, data: bytes, ecu: str, profile: dict | None = None) -> dict[str, float]:
    name = (ecu or "").lower()
    if name in {"universal", "universal-obd2", "obd2", "obd"}:
        return {}
    if name in {"fueltech", "ftcan"}:
        return decode_fueltech(arb_id, data)
    if name in STUBS and not profile:
        return {}
    if profile:
        return decode_profile(arb_id, data, profile)
    return {}


def describe(ecu: str) -> str:
    key = (ecu or "").lower()
    if key in {"universal", "universal-obd2", "obd2", "obd"}:
        return "OBD2 padrão ISO 15765 (RPM, velocidade, temperatura, carga, tensão, DTCs). Serve na maioria dos carros CAN."
    if key in {"fueltech", "ftcan"}:
        return "Pacotes simplificados FTCAN 2.0 (manual FT450/550/600)."
    if key == "lancer":
        return "IDs do Lancer estão no YAML e entram desligados: confirme no sniffer antes de ligar."
    return STUBS.get(key, "Decoder não conhecido.")
