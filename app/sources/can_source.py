"""Fonte OBD-II direta via python-can / SocketCAN (HAT MCP2515).

Envia pedidos Mode 01 no ID funcional 0x7DF (11-bit, 500 kbit/s) e lê a
resposta das ECUs em 0x7E8–0x7EF. Quadros únicos ISO-TP (até 7 bytes de
dados) cobrem a maioria dos PIDs Mode 01. No modo listen, só decodifica
broadcast (perfil YAML / FuelTech).
"""

from __future__ import annotations

import logging
import threading
import time
from pathlib import Path
from typing import Any

from .. import cvt_uds
from ..can_bitrate import detect_bitrate, normalize_bitrate
from ..can_decode import decode_frame, load_profile
from ..can_profiles import get_can_profile
from ..config import ROOT
from ..signals import SIGNALS, SUPPORT_PIDS, decode_mode01, parse_support_bitmask
from ..store import DataStore
from .base import VehicleSource

log = logging.getLogger(__name__)

DTC_HINTS = {
    "P0420": "Eficiência do catalisador abaixo do limiar (Banca 1)",
    "P0171": "Mistura pobre banca 1",
    "P0300": "Falhas de ignição múltiplas",
}

OBD_RESPONSE_MIN = 0x7E8
OBD_RESPONSE_MAX = 0x7EF


def is_obd_response_id(arb_id: int, preferred: int = 0x7E8) -> bool:
    aid = int(arb_id)
    if aid == int(preferred):
        return True
    return OBD_RESPONSE_MIN <= aid <= OBD_RESPONSE_MAX


def isotp_flow_control_id(response_id: int) -> int:
    """ISO 15765-2: o FC vai no ID físico da ECU (0x7E8 → 0x7E0), não no 0x7DF."""
    rid = int(response_id)
    if OBD_RESPONSE_MIN <= rid <= OBD_RESPONSE_MAX:
        return rid - 8
    return rid


def _decode_dtc_bytes(a: int, b: int) -> str:
    class_map = {0: "P", 1: "C", 2: "B", 3: "U"}
    kind = class_map[(a & 0xC0) >> 6]
    d1 = (a & 0x30) >> 4
    d2 = a & 0x0F
    return f"{kind}{d1}{d2:X}{b:02X}"


def _profile_path(ecu: str, profile_id: str | None = None) -> Path:
    chosen = get_can_profile(profile_id or ecu)
    fname = chosen.get("file")
    if fname:
        return ROOT / "profiles" / "can" / str(fname)
    name = (ecu or "").strip().lower()
    if name in {"lancer", "lancer-2016"}:
        return ROOT / "profiles" / "can" / "lancer-2016.yaml"
    if name in {"universal", "universal-obd2", "obd2"}:
        return ROOT / "profiles" / "can" / "universal-obd2.yaml"
    return ROOT / "profiles" / "can" / f"{name}.yaml"


class CanVehicleSource(VehicleSource):
    name = "can"

    def __init__(self, store: DataStore, cfg: dict) -> None:
        super().__init__(store, cfg)
        self._bus = None
        self._connected = False
        can_cfg = cfg.get("can", {})
        self.request_id = int(can_cfg.get("request_id", 0x7DF))
        self.response_id = int(can_cfg.get("response_id", 0x7E8))
        self.timeout_s = float(can_cfg.get("timeout_s", 0.08))
        self.mode = str(can_cfg.get("mode") or "obd").strip().lower()
        self.ecu = str(can_cfg.get("ecu") or "universal").strip().lower()
        self.profile_id = str(can_cfg.get("profile") or self.ecu or "universal-obd2")
        self.apply_ecu = bool(can_cfg.get("apply_ecu", False))
        self._profile = load_profile(_profile_path(self.ecu, self.profile_id))
        self.bitrate_locked = False
        self.active_bitrate = 500000
        self.last_frames: list[dict[str, Any]] = []
        self._listen_values: dict[str, float] = {}
        self._rx_stop = threading.Event()
        self._rx_thread: threading.Thread | None = None
        self._lock = threading.Lock()

    @property
    def poll_budget_per_s(self) -> float:
        return float(self.cfg.get("scheduler", {}).get("can_budget_per_s", 40))

    def connect(self) -> bool:
        self.disconnect()
        try:
            import can
        except ImportError as exc:
            log.error("python-can não instalado: %s", exc)
            self.store.set_meta("vehicle_connected", False)
            self.store.set_meta("vehicle_link", "waiting")
            return False

        can_cfg = self.cfg.get("can", {})
        self.mode = str(can_cfg.get("mode") or "obd").strip().lower()
        self.ecu = str(can_cfg.get("ecu") or "universal").strip().lower()
        self.profile_id = str(can_cfg.get("profile") or self.ecu or "universal-obd2")
        self._profile = load_profile(_profile_path(self.ecu, self.profile_id))
        channel = can_cfg.get("channel", "can0")
        bustype = can_cfg.get("interface", "socketcan")
        wanted = normalize_bitrate(can_cfg.get("bitrate", "auto"))
        locked = False
        if wanted == "auto" and bustype == "socketcan":
            bitrate, locked = detect_bitrate(channel, interface=bustype)
        else:
            bitrate = int(wanted if wanted != "auto" else 500000)
        self.active_bitrate = int(bitrate)
        self.bitrate_locked = bool(locked) or wanted != "auto"
        try:
            self._bus = can.interface.Bus(
                channel=channel,
                bustype=bustype,
                bitrate=int(bitrate),
                receive_own_messages=False,
            )
            self._connected = True
        except Exception as exc:
            log.error("Falha ao abrir SocketCAN %s: %s", channel, exc)
            self._connected = False
            self.store.set_meta("vehicle_connected", False)
            self.store.set_meta("vehicle_link", "waiting")
            return False
        self.store.set_meta("vehicle_connected", True)
        self.store.set_meta("vehicle_link", "connected")
        self.store.set_meta("source", self.name)
        self.store.set_meta("can_bitrate", int(bitrate))
        self.store.set_meta("can_bitrate_locked", self.bitrate_locked)
        log.info("CAN aberto em %s (%s, %s bit/s, modo %s, perfil %s)", channel, bustype, bitrate, self.mode, self.profile_id)
        if self.mode == "listen":
            self._start_listen()
        return True

    def disconnect(self) -> None:
        self._rx_stop.set()
        if self._rx_thread:
            self._rx_thread.join(timeout=1.5)
            self._rx_thread = None
        try:
            if self._bus:
                self._bus.shutdown()
        except Exception:
            pass
        self._bus = None
        self._connected = False
        self.store.set_meta("vehicle_connected", False)

    def _mark_down(self) -> None:
        self._connected = False
        self.store.set_meta("vehicle_connected", False)
        self.store.set_meta("vehicle_link", "waiting")

    @property
    def connected(self) -> bool:
        return bool(self._connected and self._bus)

    def _remember_frame(self, arb_id: int, data: bytes) -> None:
        frame = {"id": int(arb_id), "data": list(data)}
        with self._lock:
            self.last_frames = [fr for fr in self.last_frames if int(fr.get("id", -1)) != int(arb_id)]
            self.last_frames.append(frame)
            if len(self.last_frames) > 64:
                self.last_frames = self.last_frames[-64:]

    def _apply_decoded(self, arb_id: int, data: bytes) -> None:
        decoded = decode_frame(int(arb_id), bytes(data), self.ecu, self._profile or None)
        if not decoded:
            return
        with self._lock:
            self._listen_values.update(decoded)
        if not self.apply_ecu and self.mode != "listen":
            return
        for key, value in decoded.items():
            sig = SIGNALS.get(key)
            unit = sig.unit if sig else ""
            label = sig.label_pt if sig else key
            self.store.update(key, value, unit, self.name, label)

    def _start_listen(self) -> None:
        self._rx_stop.clear()
        self._rx_thread = threading.Thread(target=self._listen_loop, name="can-listen", daemon=True)
        self._rx_thread.start()

    def _listen_loop(self) -> None:
        while not self._rx_stop.is_set() and self._bus is not None:
            try:
                recv = self._bus.recv(timeout=0.2)
            except Exception as exc:
                log.debug("CAN listen recv: %s", exc)
                self._mark_down()
                break
            if recv is None:
                continue
            data = bytes(recv.data)
            self._remember_frame(int(recv.arbitration_id), data)
            self._apply_decoded(int(recv.arbitration_id), data)

    def _drain(self) -> None:
        if not self._bus:
            return
        try:
            while True:
                recv = self._bus.recv(timeout=0)
                if recv is None:
                    break
                data = bytes(recv.data)
                self._remember_frame(int(recv.arbitration_id), data)
                self._apply_decoded(int(recv.arbitration_id), data)
        except Exception:
            self._mark_down()

    def _recv_obd(self, deadline: float):
        while time.time() < deadline:
            try:
                recv = self._bus.recv(timeout=max(0.0, deadline - time.time()))
            except Exception as exc:
                log.debug("CAN recv falhou: %s", exc)
                self._mark_down()
                return None
            if recv is None:
                return None
            data = bytes(recv.data)
            self._remember_frame(int(recv.arbitration_id), data)
            if is_obd_response_id(int(recv.arbitration_id), self.response_id):
                return recv
            self._apply_decoded(int(recv.arbitration_id), data)
        return None

    def _request(self, mode: int, pid: int | None = None, extra: bytes = b"") -> list[int] | None:
        """Envia um quadro ISO-TP de quadro único e espera 0x7E8–0x7EF."""
        if self.mode == "listen":
            return None
        if not self.connected:
            return None
        import can

        if pid is None:
            payload = bytes([mode]) + extra
        else:
            payload = bytes([mode, pid]) + extra
        data = bytes([len(payload)]) + payload
        data = data.ljust(8, b"\x00")
        msg = can.Message(arbitration_id=self.request_id, data=data, is_extended_id=False)
        self._drain()
        try:
            self._bus.send(msg)
        except Exception as exc:
            log.debug("CAN send falhou: %s", exc)
            self._mark_down()
            return None

        deadline = time.time() + self.timeout_s
        preferred: list[int] | None = None
        fallback: list[int] | None = None
        while time.time() < deadline:
            recv = self._recv_obd(deadline)
            if recv is None:
                break
            raw = list(recv.data)
            if not raw:
                continue
            pci = raw[0] & 0xF0
            if pci == 0x10:
                assembled = self._finish_isotp(recv, deadline)
                if assembled:
                    body = list(assembled)
                    if body and body[0] == (0x40 | mode):
                        parsed = body[1:]
                        if int(recv.arbitration_id) == self.response_id:
                            return parsed
                        fallback = fallback or parsed
                continue
            length = raw[0] & 0x0F if pci == 0x00 else raw[0]
            body = raw[1 : 1 + length]
            if not body:
                continue
            if body[0] == (0x40 | mode):
                parsed = body[1:]
                if int(recv.arbitration_id) == self.response_id:
                    preferred = parsed
                    break
                fallback = fallback or parsed
                continue
            if body[0] == 0x7F:
                log.debug("NRC CAN modo %02X: %s", mode, body)
                if int(recv.arbitration_id) == self.response_id:
                    return None
        return preferred or fallback

    def _finish_isotp(self, first, deadline: float) -> bytes | None:
        raw = bytes(first.data)
        need = ((raw[0] & 0x0F) << 8) | raw[1]
        buf = bytearray(raw[2:])
        fc_id = isotp_flow_control_id(int(first.arbitration_id))
        import can

        try:
            self._bus.send(
                can.Message(
                    arbitration_id=fc_id,
                    data=bytes([0x30, 0x00, 0x00, 0, 0, 0, 0, 0]),
                    is_extended_id=False,
                )
            )
        except Exception:
            self._mark_down()
            return None
        while time.time() < deadline and len(buf) < need:
            recv = self._recv_obd(deadline)
            if recv is None:
                break
            if int(recv.arbitration_id) != int(first.arbitration_id):
                continue
            chunk = bytes(recv.data)
            if chunk and (chunk[0] & 0xF0) == 0x20:
                buf.extend(chunk[1:])
        return bytes(buf[:need]) if buf else None

    def discover(self) -> set[int]:
        supported: set[int] = set()
        if not self.connected:
            self.supported_pids = supported
            self.after_discover()
            return supported
        if self.mode == "listen":
            with self._lock:
                keys = set(self._listen_values)
            for key, sig in SIGNALS.items():
                if key in keys:
                    supported.add(sig.pid)
            self.supported_pids = supported
            self.after_discover()
            return supported
        for base in SUPPORT_PIDS:
            body = self._request(0x01, base)
            if not body or body[0] != base:
                continue
            supported.add(base)
            supported |= parse_support_bitmask(base, body[1:])
        self.supported_pids = supported
        self.after_discover()
        log.info("PIDs CAN suportados (%d): %s", len(supported), sorted(supported))
        return supported

    def read_pid(self, pid: int) -> float | None:
        if self.mode == "listen":
            key = None
            for sig in SIGNALS.values():
                if sig.pid == pid:
                    key = sig.key
                    break
            if key is None:
                return None
            with self._lock:
                val = self._listen_values.get(key)
            return float(val) if val is not None else None
        body = self._request(0x01, pid)
        if not body or body[0] != pid:
            return None
        return decode_mode01(pid, body[1:])

    def read_battery_voltage(self) -> float | None:
        return self.read_pid(0x42)

    def read_dtcs(self) -> list[dict[str, Any]]:
        body = self._request(0x03)
        out: list[dict[str, Any]] = []
        mil = False
        if body:
            data = body
            idx = 1 if data and len(data) % 2 == 1 else 0
            while idx + 1 < len(data):
                a, b = data[idx], data[idx + 1]
                idx += 2
                if a == 0 and b == 0:
                    continue
                code = _decode_dtc_bytes(a, b)
                out.append({"code": code, "status": "stored", "description": DTC_HINTS.get(code, "")})
        status = self._request(0x01, 0x01)
        if status and len(status) >= 2:
            mil = bool(status[1] & 0x80)
        from ..dtc_pt import enrich

        out = enrich(out)
        self.store.set_meta("dtcs", out)
        self.store.set_meta("mil", mil or bool(out))
        return out

    def clear_dtcs(self) -> bool:
        self._request(0x04)
        self.store.set_meta("dtcs", [])
        self.store.set_meta("mil", False)
        return True

    def read_cvt_temp(self) -> float | None:
        if not cvt_uds.is_enabled(self.cfg) or not self.connected:
            return None
        p = cvt_uds.params(self.cfg)
        did = p["did"]
        payload = bytes([0x22, (did >> 8) & 0xFF, did & 0xFF])
        data = bytes([len(payload)]) + payload
        data = data.ljust(8, b"\x00")
        import can

        msg = can.Message(arbitration_id=p["request_id"], data=data, is_extended_id=False)
        self._drain()
        try:
            self._bus.send(msg)
        except Exception as exc:
            log.debug("CAN Mode 22 send: %s", exc)
            self._mark_down()
            return None
        deadline = time.time() + self.timeout_s
        while time.time() < deadline:
            recv = self._bus.recv(timeout=max(0.0, deadline - time.time()))
            if recv is None:
                break
            raw_data = bytes(recv.data)
            self._remember_frame(int(recv.arbitration_id), raw_data)
            if recv.arbitration_id != p["response_id"]:
                continue
            raw = list(recv.data)
            if not raw:
                continue
            length = raw[0] & 0x0F if (raw[0] & 0xF0) == 0x00 else raw[0]
            body = raw[1 : 1 + length]
            if len(body) >= 3 and body[0] == 0x62 and ((body[1] << 8) + body[2]) == did:
                temp = cvt_uds.decode_temp(body[3:], p["decode"])
                if temp is not None:
                    self.store.update("cvt_temp", round(temp, 1), "°C", self.name, "Temp. fluido CVT")
                return temp
            if body and body[0] == 0x7F:
                log.debug("NRC Mode 22 TCM: %s", body)
                return None
        return None

    def read_vin(self) -> str | None:
        """Mode 09 PID 02 com ISO-TP multi-quadro (o VIN não cabe num único frame)."""
        if not self.connected or self.mode == "listen":
            return None
        from ..vin import parse_mode09_pid02

        data = self._request_isotp(0x09, 0x02, expected_len=20)
        if not data:
            return None
        return parse_mode09_pid02(data)

    def _request_isotp(self, mode: int, pid: int, expected_len: int = 20) -> bytes | None:
        """Pedido ISO-TP que aceita first-frame + consecutive frames (VIN, etc.)."""
        if not self.connected:
            return None
        import can

        payload = bytes([mode, pid])
        frame = bytes([len(payload)]) + payload
        frame = frame.ljust(8, b"\x00")
        self._drain()
        try:
            self._bus.send(can.Message(arbitration_id=self.request_id, data=frame, is_extended_id=False))
        except Exception as exc:
            log.debug("CAN VIN send: %s", exc)
            self._mark_down()
            return None

        deadline = time.time() + max(self.timeout_s * 4, 0.25)
        buf = bytearray()
        need = expected_len
        responder = None
        while time.time() < deadline:
            recv = self._recv_obd(deadline)
            if recv is None:
                continue
            raw = bytes(recv.data)
            if not raw:
                continue
            pci = raw[0] & 0xF0
            if pci == 0x00:  # single
                length = raw[0] & 0x0F
                return bytes(raw[1 : 1 + length])
            if pci == 0x10:  # first frame
                responder = int(recv.arbitration_id)
                need = ((raw[0] & 0x0F) << 8) | raw[1]
                buf.extend(raw[2:])
                fc_id = isotp_flow_control_id(responder)
                try:
                    self._bus.send(
                        can.Message(
                            arbitration_id=fc_id,
                            data=bytes([0x30, 0x00, 0x00, 0, 0, 0, 0, 0]),
                            is_extended_id=False,
                        )
                    )
                except Exception:
                    self._mark_down()
                    return None
                continue
            if pci == 0x20:  # consecutive
                if responder is not None and int(recv.arbitration_id) != responder:
                    continue
                buf.extend(raw[1:])
                if len(buf) >= need:
                    return bytes(buf[:need])
        return bytes(buf) if buf else None
