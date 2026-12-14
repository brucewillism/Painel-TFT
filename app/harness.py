"""Entradas do chicote: digitais com debounce, pulso e ADC.

Nada aqui liga 12 V no GPIO. O módulo só interpreta níveis já isolados
(optoacoplador) e tensões já divididas (ADS1115). Sem pino configurado,
não escreve por cima do OBD nem do simulador.
"""

from __future__ import annotations

from typing import Any, Callable

DIGITALS = (
    "turn_left", "turn_right", "high_beam", "low_beam", "parking_lights",
    "parking_brake", "seatbelt", "door_open", "battery_lamp", "oil",
    "check_engine", "abs", "airbag", "reverse_lamp", "ignition", "brake",
)


def debounce(samples: list[tuple[float, bool]], now: float, window_s: float) -> bool | None:
    """Nível estável: todos os pontos da janela iguais. Janela vazia devolve None."""
    window = [level for ts, level in samples if now - window_s <= ts <= now]
    if not window:
        return None
    if all(window):
        return True
    if not any(window):
        return False
    return None


def blinking(edges: list[float], now: float, window_s: float = 1.4, min_hz: float = 0.4, max_hz: float = 3.0) -> bool:
    """True se as bordas recentes caem na faixa de uma seta (cerca de 1 Hz)."""
    recent = [ts for ts in edges if now - window_s <= ts <= now]
    if len(recent) < 2:
        return False
    gaps = [b - a for a, b in zip(recent, recent[1:]) if b > a]
    if not gaps:
        return False
    hz = 1.0 / (sum(gaps) / len(gaps))
    return min_hz <= hz <= max_hz


def pulse_hz(stamps: list[float], now: float, window_s: float) -> float:
    recent = [ts for ts in stamps if now - window_s <= ts <= now]
    if len(recent) < 2:
        return 0.0
    span = recent[-1] - recent[0]
    if span <= 0:
        return 0.0
    return (len(recent) - 1) / span


def speed_kmh(hz: float, pulses_per_km: float) -> float:
    if pulses_per_km <= 0:
        return 0.0
    return hz * 3600.0 / pulses_per_km


def rpm_from_hz(hz: float, pulses_per_rev: float) -> float:
    if pulses_per_rev <= 0:
        return 0.0
    return hz * 60.0 / pulses_per_rev


def interp_table(table: list[tuple[float, float]], x: float) -> float | None:
    """Interpola y numa tabela (x crescente). Fora da faixa, trava nos extremos."""
    if not table:
        return None
    pts = sorted(table, key=lambda p: p[0])
    if x <= pts[0][0]:
        return float(pts[0][1])
    if x >= pts[-1][0]:
        return float(pts[-1][1])
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= x <= x1 and x1 != x0:
            t = (x - x0) / (x1 - x0)
            return float(y0 + t * (y1 - y0))
    return float(pts[-1][1])


def ads1115_volts(raw: int, fsr: float = 4.096) -> float:
    """Contagem com sinal de 16 bits do ADS1115 para volts."""
    if raw >= 32768:
        raw -= 65536
    return max(-fsr, min(fsr, raw * fsr / 32768.0))


def divider_ohms(v_out: float, v_pull: float, r_pull: float) -> float | None:
    """Sensor no terra, resistor de pull-up para v_pull. Aberto devolve None."""
    if r_pull <= 0 or v_pull <= 0 or v_out < 0:
        return None
    if v_out >= v_pull * 0.98:
        return None
    if v_out <= 0:
        return 0.0
    return r_pull * v_out / (v_pull - v_out)


def merge_value(obd: float | None, harness: float | None, priority: str) -> float | None:
    """obd | harness | harness_if_present. Sem leitura, fica o outro."""
    mode = (priority or "obd").lower()
    if mode == "harness":
        return harness if harness is not None else obd
    if mode == "harness_if_present":
        return harness if harness is not None else obd
    return obd if obd is not None else harness


class Harness:
    def __init__(self, store, cfg: dict, pin_reader: Callable | None = None, adc_reader: Callable | None = None) -> None:
        self.store = store
        self.cfg = cfg or {}
        self.pin_reader = pin_reader
        self.adc_reader = adc_reader
        self._samples: dict[str, list[tuple[float, bool]]] = {}
        self._edges: dict[str, list[float]] = {}
        self._pulses: dict[str, list[float]] = {}
        self._last: dict[str, bool] = {}

    def block(self) -> dict:
        return dict(self.cfg.get("harness") or {})

    @property
    def enabled(self) -> bool:
        return bool(self.block().get("enabled"))

    def note_pulse(self, name: str, now: float) -> None:
        bucket = self._pulses.setdefault(name, [])
        bucket.append(now)
        del bucket[:-80]

    def tick(self, now: float | None = None) -> dict[str, Any]:
        import time
        now = time.time() if now is None else now
        if not self.enabled:
            return {}
        out: dict[str, Any] = {}
        spec = self.block()
        window = float(spec.get("debounce_s") or 0.04)
        active_high = bool(spec.get("active_high", False))
        pins = spec.get("pins") or {}
        for name in DIGITALS:
            pin_spec = pins.get(name) or {}
            pin = pin_spec.get("pin") if isinstance(pin_spec, dict) else pin_spec
            if pin is None or self.pin_reader is None:
                continue
            try:
                level = self.pin_reader(int(pin))
            except (TypeError, ValueError):
                continue
            if level is None:
                continue
            high_means_on = active_high
            if isinstance(pin_spec, dict) and "active_high" in pin_spec:
                high_means_on = bool(pin_spec.get("active_high"))
            raw = bool(level) if high_means_on else (not bool(level))
            hist = self._samples.setdefault(name, [])
            hist.append((now, raw))
            del hist[:-24]
            stable = debounce(hist, now, window)
            if stable is None:
                continue
            prev = self._last.get(name)
            if prev is not None and prev != stable:
                edges = self._edges.setdefault(name, [])
                edges.append(now)
                del edges[:-16]
            self._last[name] = stable
            out[name] = stable
            if name in {"turn_left", "turn_right"}:
                out[name + "_blink"] = blinking(self._edges.get(name, []), now)
        self._apply_pulses(now, out)
        self._apply_analog(out)
        priority = str(spec.get("priority") or "obd")
        for key, value in out.items():
            if key.endswith("_blink"):
                continue
            current = self.store.value(key) if hasattr(self.store, "value") else None
            chosen = merge_value(current if isinstance(current, (int, float)) else None, float(value) if not isinstance(value, bool) else (1.0 if value else 0.0), priority)
            if chosen is None:
                continue
            if priority == "obd" and current is not None:
                continue
            self.store.update(key, chosen, "", "harness", key)
        return out

    def _apply_pulses(self, now: float, out: dict) -> None:
        spec = self.block()
        vss = spec.get("vss") or {}
        if vss.get("enabled") and "vss" in self._pulses:
            hz = pulse_hz(self._pulses["vss"], now, float(vss.get("window_s") or 0.5))
            out["speed"] = speed_kmh(hz, float(vss.get("pulses_per_km") or 4000))
            out["vss_hz"] = hz
        tach = spec.get("tach") or {}
        if tach.get("enabled") and "tach" in self._pulses:
            hz = pulse_hz(self._pulses["tach"], now, float(tach.get("window_s") or 0.3))
            out["rpm"] = rpm_from_hz(hz, float(tach.get("pulses_per_rev") or 2))
            out["tach_hz"] = hz

    def _apply_analog(self, out: dict) -> None:
        if self.adc_reader is None:
            return
        for name, spec in (self.block().get("analog") or {}).items():
            if not isinstance(spec, dict):
                continue
            channel = spec.get("channel")
            if channel is None:
                continue
            raw = self.adc_reader(int(channel))
            if raw is None:
                continue
            volts = ads1115_volts(int(raw), float(spec.get("fsr") or 4.096))
            ohms = divider_ohms(volts, float(spec.get("v_pull") or 3.3), float(spec.get("r_pull") or 220))
            table = spec.get("table") or []
            pts = [(float(a), float(b)) for a, b in table]
            if ohms is None or not pts:
                continue
            out[name] = interp_table(pts, ohms)
