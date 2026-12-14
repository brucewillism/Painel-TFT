"""Standby em vez de desligar. Sem hardware, só muda o estado.

Acorda com ignição, porta, desarme do alarme ou um pulso. Depois de X
minutos, pede desligamento se a tensão estiver baixa ou se shutdown_always
estiver ligado. O blank da tela (vcgencmd) só roda com power.hardware: true.
"""

from __future__ import annotations

from typing import Any


class Standby:
    def __init__(self, cfg: dict | None = None) -> None:
        self.cfg = cfg or {}
        self.state = "run"
        self._since = 0.0
        self.last_reason = ""

    def block(self) -> dict:
        return dict(self.cfg.get("power") or {})

    @property
    def enabled(self) -> bool:
        return bool(self.block().get("enabled"))

    def tick(
        self,
        now: float,
        ignition: bool,
        door: bool = False,
        alarm_disarm: bool = False,
        pulse: bool = False,
        voltage: float | None = None,
    ) -> dict[str, Any]:
        if not self.enabled:
            self.state = "run"
            return {"state": "run", "enabled": False}
        wake = ignition or door or alarm_disarm or pulse
        if self.state == "run":
            if not ignition:
                self.state = "standby"
                self._since = now
                self.last_reason = "ignição desligou"
        elif wake:
            self.state = "run"
            self.last_reason = "acordou"
        else:
            minutes = float(self.block().get("standby_minutes") or 15)
            cutoff = float(self.block().get("cutoff_v") or 11.8)
            elapsed = now - self._since
            low = voltage is not None and voltage < cutoff
            if elapsed >= minutes * 60 and (low or bool(self.block().get("shutdown_always"))):
                self.state = "shutdown"
                self.last_reason = "bateria" if low else "tempo"
        return {
            "state": self.state,
            "enabled": True,
            "reason": self.last_reason,
            "voltage": voltage,
        }
