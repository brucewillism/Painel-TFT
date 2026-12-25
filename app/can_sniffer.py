"""Sniffer passivo em SocketCAN. Não substitui o pedido OBD; só observa o barramento.

Cada socket SocketCAN recebe uma cópia dos quadros, então o sniffer pode
abrir can0 ao mesmo tempo que a fonte ISO-TP.
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Any, Callable

log = logging.getLogger(__name__)

OnFrame = Callable[[dict[str, Any]], None]


def format_candump(frame: dict[str, Any], channel: str = "can0") -> str:
    """Uma linha no estilo candump -t a: (ts) can0 ID [dlc] bytes."""
    arb = int(frame.get("id") or 0)
    data = list(frame.get("data") or [])
    ts = float(frame.get("ts") or 0.0)
    hex_id = f"{arb:03X}" if arb <= 0x7FF else f"{arb:08X}"
    payload = " ".join(f"{int(b) & 0xFF:02X}" for b in data)
    return f" ({ts:.6f})  {channel}  {hex_id}   [{len(data)}]  {payload}"


class CanSniffer:
    """Agrupa o último quadro de cada ID, conta ocorrências e marca bytes que mudaram."""

    def __init__(self, store, cfg: dict, bus=None, on_frame: OnFrame | None = None) -> None:
        self.store = store
        self.cfg = cfg
        self._bus = bus
        self._own_bus = bus is None
        self.on_frame = on_frame
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._frames: dict[int, dict[str, Any]] = {}
        self._order: list[int] = []
        self._history: list[dict[str, Any]] = []
        self._history_max = 400
        can_cfg = cfg.get("can") or {}
        self.channel = str(can_cfg.get("channel") or "can0")
        self.interface = str(can_cfg.get("interface") or "socketcan")
        from .can_bitrate import normalize_bitrate
        wanted = normalize_bitrate(can_cfg.get("bitrate", "auto"))
        self.bitrate = 500000 if wanted == "auto" else int(wanted)

    def observe(self, arb_id: int, data: bytes | list[int], ts: float | None = None) -> dict[str, Any]:
        payload = [int(b) & 0xFF for b in list(data)]
        now = float(ts if ts is not None else time.time())
        arb = int(arb_id)
        with self._lock:
            prev = self._frames.get(arb)
            changed: list[int] = []
            if prev:
                old = list(prev.get("data") or [])
                width = max(len(old), len(payload))
                for i in range(width):
                    a = old[i] if i < len(old) else None
                    b = payload[i] if i < len(payload) else None
                    if a != b:
                        changed.append(i)
            else:
                self._order.append(arb)
            entry = {
                "id": arb,
                "id_hex": f"{arb:03X}" if arb <= 0x7FF else f"{arb:08X}",
                "data": payload,
                "hex": " ".join(f"{b:02X}" for b in payload),
                "dlc": len(payload),
                "count": int(prev.get("count") or 0) + 1 if prev else 1,
                "changed": changed,
                "ts": now,
            }
            self._frames[arb] = entry
            snap = dict(entry)
            self._history.append(snap)
            if len(self._history) > self._history_max:
                self._history = self._history[-self._history_max :]
        self._publish()
        if self.on_frame:
            try:
                self.on_frame(snap)
            except Exception:
                log.debug("callback do sniffer falhou", exc_info=True)
        return snap

    def snapshot(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(self._frames[i]) for i in self._order if i in self._frames]

    def history(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(x) for x in self._history]

    def export_candump(self) -> str:
        lines = [format_candump(fr, self.channel) for fr in self.history()]
        return "\n".join(lines) + ("\n" if lines else "")

    def clear(self) -> None:
        with self._lock:
            self._frames.clear()
            self._order.clear()
            self._history.clear()
        self._publish()

    def _publish(self) -> None:
        if self.store is None:
            return
        self.store.set_meta("can_sniff", self.snapshot())
        self.store.set_meta("can_sniff_live", True)

    def _open_bus(self):
        import can

        return can.interface.Bus(
            channel=self.channel,
            bustype=self.interface,
            bitrate=self.bitrate,
            receive_own_messages=False,
        )

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="can-sniffer", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)
        if self._own_bus and self._bus is not None:
            try:
                self._bus.shutdown()
            except Exception:
                pass
            self._bus = None
        if self.store is not None:
            self.store.set_meta("can_sniff_live", False)

    def _loop(self) -> None:
        delay = 0.5
        while not self._stop.is_set():
            if self._bus is None:
                try:
                    self._bus = self._open_bus()
                    delay = 0.5
                    log.info("Sniffer CAN aberto em %s", self.channel)
                except Exception as exc:
                    log.debug("Sniffer CAN ainda sem %s: %s", self.channel, exc)
                    if self.store is not None:
                        self.store.set_meta("can_sniff_live", False)
                    if self._stop.wait(delay):
                        break
                    delay = min(8.0, delay * 1.6)
                    continue
            try:
                msg = self._bus.recv(timeout=0.2)
            except Exception as exc:
                log.debug("Sniffer recv: %s", exc)
                try:
                    self._bus.shutdown()
                except Exception:
                    pass
                self._bus = None
                continue
            if msg is None:
                continue
            self.observe(int(msg.arbitration_id), bytes(msg.data), ts=getattr(msg, "timestamp", None) or time.time())
