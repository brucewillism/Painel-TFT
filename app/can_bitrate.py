"""Bitrate SocketCAN: 500 kbit/s (maioria dos carros) ou 250 kbit/s (alguns comerciais)."""

from __future__ import annotations

import logging
import shutil
import subprocess
import time
from typing import Any, Callable

log = logging.getLogger(__name__)

CANDIDATES = (500000, 250000)
DEFAULT_BITRATE = 500000


def normalize_bitrate(value: Any) -> int | str:
    if value is None:
        return "auto"
    if isinstance(value, str) and value.strip().lower() in {"", "auto", "detect", "automatic"}:
        return "auto"
    try:
        rate = int(value)
    except (TypeError, ValueError):
        return "auto"
    if rate <= 0:
        return "auto"
    return rate


def other_candidate(bitrate: int) -> int:
    return 250000 if int(bitrate) == 500000 else 500000


def apply_iface_bitrate(channel: str, bitrate: int, runner: Callable | None = None) -> bool:
    """Tenta `ip link set canX up type can bitrate N`. Sem permissão, devolve False."""
    ip_bin = shutil.which("ip") or "/sbin/ip"
    cmds = [
        [ip_bin, "link", "set", channel, "down"],
        [ip_bin, "link", "set", channel, "up", "type", "can", "bitrate", str(int(bitrate))],
    ]
    run = runner or (lambda args: subprocess.run(args, capture_output=True, text=True, timeout=3))
    try:
        run(cmds[0])
        done = run(cmds[1])
    except (OSError, subprocess.TimeoutExpired) as exc:
        log.debug("não deu para ajustar bitrate de %s: %s", channel, exc)
        return False
    code = getattr(done, "returncode", 1)
    return int(code) == 0


def probe_traffic(bus, timeout_s: float = 0.35) -> bool:
    """True se chegar qualquer quadro no intervalo (ignição ligada / barramento vivo)."""
    deadline = time.time() + max(0.05, float(timeout_s))
    while time.time() < deadline:
        try:
            msg = bus.recv(timeout=max(0.0, deadline - time.time()))
        except Exception:
            return False
        if msg is not None:
            return True
    return False


def probe_obd(bus, request_id: int = 0x7DF, timeout_s: float = 0.25) -> bool:
    """Manda um PID 00 em 0x7DF e espera qualquer resposta 0x7E8–0x7EF."""
    try:
        import can
    except ImportError:
        return False
    payload = bytes([0x02, 0x01, 0x00, 0, 0, 0, 0, 0])
    try:
        bus.send(can.Message(arbitration_id=int(request_id), data=payload, is_extended_id=False))
    except Exception:
        return False
    deadline = time.time() + max(0.05, float(timeout_s))
    while time.time() < deadline:
        try:
            msg = bus.recv(timeout=max(0.0, deadline - time.time()))
        except Exception:
            return False
        if msg is None:
            continue
        aid = int(msg.arbitration_id)
        if 0x7E8 <= aid <= 0x7EF:
            return True
    return False


def detect_bitrate(
    channel: str,
    *,
    interface: str = "socketcan",
    opener: Callable | None = None,
    apply: Callable | None = None,
    candidates: tuple[int, ...] = CANDIDATES,
    listen_s: float = 0.3,
) -> tuple[int, bool]:
    """Devolve (bitrate, locked). locked=True se viu tráfego ou resposta OBD."""
    open_bus = opener
    if open_bus is None:
        import can

        def open_bus(ch: str, br: int):
            return can.interface.Bus(channel=ch, bustype=interface, bitrate=br, receive_own_messages=False)

    set_rate = apply or (lambda ch, br: apply_iface_bitrate(ch, br))
    fallback = candidates[0] if candidates else DEFAULT_BITRATE
    for rate in candidates:
        set_rate(channel, rate)
        bus = None
        try:
            bus = open_bus(channel, rate)
            if probe_traffic(bus, listen_s) or probe_obd(bus):
                return int(rate), True
        except Exception as exc:
            log.debug("sonda %s @ %s: %s", channel, rate, exc)
        finally:
            if bus is not None:
                try:
                    bus.shutdown()
                except Exception:
                    pass
        fallback = int(rate)
    # Sem carro / ignição: fica no primeiro candidato (500 kbit/s).
    preferred = candidates[0] if candidates else DEFAULT_BITRATE
    set_rate(channel, preferred)
    return int(preferred), False
