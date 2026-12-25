"""v0.11.0: cristal CAN, reconexão, sniffer, ISO-TP, layout 10" e hotspot."""

from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import yaml

from app.can_sniffer import CanSniffer, format_candump
from app.config import load
from app.derived import DerivedComputer
from app.scheduler import PollScheduler
from app.sources.base import VehicleSource
from app.sources.can_source import is_obd_response_id, isotp_flow_control_id
from app.store import DataStore
from app.theme import layout_for_viewport, normalize_layout
import pi_kiosk_boot as boot


class _FakeSource(VehicleSource):
    name = "obd"

    def __init__(self, store, cfg):
        super().__init__(store, cfg)
        self._connected = False
        self.connects = 0
        self.fail_until = 2

    @property
    def poll_budget_per_s(self) -> float:
        return 10

    def connect(self) -> bool:
        self.connects += 1
        self._connected = self.connects > self.fail_until
        store_ok = self._connected
        self.store.set_meta("vehicle_connected", store_ok)
        return store_ok

    def disconnect(self) -> None:
        self._connected = False

    @property
    def connected(self) -> bool:
        return self._connected

    def discover(self) -> set[int]:
        self.supported_pids = {0x0C, 0x0D}
        self.after_discover()
        return self.supported_pids

    def read_pid(self, pid: int) -> float | None:
        return 800.0 if pid == 0x0C else 0.0

    def read_dtcs(self) -> list:
        return []

    def clear_dtcs(self) -> bool:
        return True


def test_config_media_keys_merged_and_unique() -> None:
    text = (ROOT / "config.yaml").read_text(encoding="utf-8")
    keys = [line.split(":")[0] for line in text.splitlines() if line.startswith("media:")]
    assert keys == ["media"]
    cfg = yaml.safe_load(text)
    assert cfg["media"]["eq"] == [0, 0, 0, 0, 0]
    assert cfg["media"]["backend"] == "mock"
    assert cfg["media"]["music_dir"] == "data/music"
    loaded = load(ROOT / "config.yaml")
    assert loaded["reconnect"]["enabled"] is True
    assert loaded["can"]["oscillator"] == 12000000
    assert loaded["can"]["profile"] == "universal-obd2"
    assert loaded["can"]["ecu"] == "universal"
    assert str(loaded["can"]["bitrate"]) == "auto"
    raw_ids = []

    class _CountLoader(yaml.SafeLoader):
        pass

    def _mapping(loader, node, deep=False):
        mapping = {}
        for key_node, value_node in node.value:
            key = loader.construct_object(key_node, deep=deep)
            raw_ids.append(key)
            mapping[key] = loader.construct_object(value_node, deep=deep)
        return mapping

    _CountLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _mapping)
    yaml.load(text, Loader=_CountLoader)
    assert raw_ids.count("media") == 1


def test_can_overlay_defaults_to_12mhz_and_accepts_other_crystals() -> None:
    default = boot.can_block()
    assert "oscillator=12000000" in default
    assert "spimaxfrequency=2000000" in default
    assert "16000000" not in default
    old = boot.patch_can_text("dtparam=audio=on\n", oscillator=8000000)
    assert "oscillator=8000000" in old
    assert "spimaxfrequency=1000000" in old
    sixteen = boot.can_block(oscillator=16000000)
    assert "oscillator=16000000" in sixteen
    try:
        boot.normalize_can_osc(10000000)
        raise AssertionError("devia recusar cristal desconhecido")
    except ValueError:
        pass
    again = boot.patch_can_text(old, oscillator=12000000)
    assert again.count(boot.CAN_BEGIN) == 1
    assert "oscillator=12000000" in again


def test_isotp_flow_control_uses_physical_ecu_id() -> None:
    assert isotp_flow_control_id(0x7E8) == 0x7E0
    assert isotp_flow_control_id(0x7E9) == 0x7E1
    assert isotp_flow_control_id(0x7EF) == 0x7E7
    assert isotp_flow_control_id(0x7E8) != 0x7DF
    assert is_obd_response_id(0x7E8)
    assert is_obd_response_id(0x7EA)
    assert is_obd_response_id(0x7EF)
    assert not is_obd_response_id(0x7DF)
    assert not is_obd_response_id(0x7E0)


def test_sniffer_tracks_changing_bytes_and_candump() -> None:
    store = DataStore()
    sniff = CanSniffer(store, {"can": {"channel": "can0"}})
    first = sniff.observe(0x215, [0x00, 0x10, 0x00], ts=10.0)
    assert first["count"] == 1
    assert first["changed"] == []
    second = sniff.observe(0x215, [0x00, 0x22, 0x00], ts=10.1)
    assert second["count"] == 2
    assert second["changed"] == [1]
    snap = sniff.snapshot()
    assert snap[0]["id_hex"] == "215"
    line = format_candump(second, "can0")
    assert "can0" in line and "215" in line and "22" in line
    exported = sniff.export_candump()
    assert "215" in exported
    meta = store.get_meta("can_sniff")
    assert meta and meta[0]["count"] == 2
    sniff.clear()
    assert sniff.snapshot() == []


def test_reconnect_backoff_until_source_comes_up() -> None:
    store = DataStore()
    cfg = {"reconnect": {"enabled": True, "min_s": 0.05, "max_s": 0.1}, "scheduler": {"dtc_interval_s": 30}}
    src = _FakeSource(store, cfg)
    derived = DerivedComputer(store, cfg)
    sched = PollScheduler(store, src, derived, cfg)
    sched.start()
    try:
        deadline = time.time() + 2.0
        while time.time() < deadline and not src.connected:
            time.sleep(0.05)
        assert src.connects >= 3
        assert src.connected
        assert store.get_meta("vehicle_link") == "connected"
        before = src.connects
        src._connected = False
        deadline = time.time() + 2.0
        while time.time() < deadline and src.connects <= before:
            time.sleep(0.05)
        assert src.connects > before
        deadline = time.time() + 2.0
        while time.time() < deadline and not src.connected:
            time.sleep(0.05)
        assert src.connected
        assert store.get_meta("vehicle_link") == "connected"
    finally:
        sched.stop()


def test_viewport_layouts_keep_cluster_and_7in() -> None:
    assert layout_for_viewport(1920, 720) == "cluster"
    assert layout_for_viewport(800, 480) == "compact"
    assert layout_for_viewport(1280, 720) == "multimidia"
    assert layout_for_viewport(1024, 600) == "multimidia"
    assert layout_for_viewport(1920, 1080) == "multimidia"
    assert normalize_layout("1920x1080") == "multimidia"
    assert normalize_layout("headunit") == "multimidia"
    js = (ROOT / "app/static/js/app.js").read_text(encoding="utf-8")
    assert "multimidia" in js
    assert "touch-dock" in (ROOT / "app/templates/index.html").read_text(encoding="utf-8")
    css = (ROOT / "app/static/css/cluster.css").read_text(encoding="utf-8")
    assert "layout-multimidia" in css
    assert "html.layout-cluster" in css


def test_systemd_respects_config_and_can_boot_files() -> None:
    unit = (ROOT / "systemd/lancer-painel.service").read_text(encoding="utf-8")
    assert "LANCER_SOURCE=obd" not in unit
    assert "LANCER_OBD_PORT" not in unit
    can_unit = (ROOT / "systemd/painel-tft-can0.service").read_text(encoding="utf-8")
    assert "can0-up.sh" in can_unit
    drop = (ROOT / "systemd/lancer-painel.service.d/can.conf").read_text(encoding="utf-8")
    assert "LANCER_SOURCE=can" in drop
    setup = (ROOT / "scripts/setup-pi-kiosk.sh").read_text(encoding="utf-8")
    assert "--can-osc" in setup
    assert "--with-hotspot" in setup
    assert "12000000" in setup
    hot = (ROOT / "scripts/setup-hotspot.sh").read_text(encoding="utf-8")
    assert "PainelTFT" in hot
    assert "hotspot.psk" in hot
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "12000000" in readme
    assert "120 Ω" in readme or "120 ohm" in readme.lower() or "120 Ω" in readme
    html = (ROOT / "app/templates/ajustes.html").read_text(encoding="utf-8")
    assert "io-can-profile" in html
    assert "universal-obd2" in html or "Universal OBD2-CAN" in html
    assert "io-bitrate" in html
    assert "io-vehicle-profile" in html


def test_universal_can_profile_and_bitrate_detect() -> None:
    from app.can_bitrate import detect_bitrate, normalize_bitrate
    from app.can_decode import describe
    from app.can_profiles import get_can_profile, list_can_profiles

    assert normalize_bitrate("auto") == "auto"
    assert normalize_bitrate(250000) == 250000
    profiles = list_can_profiles()
    assert profiles[0]["id"] == "universal-obd2"
    assert get_can_profile("lancer")["id"] == "lancer-2016"
    assert "OBD2" in describe("universal")
    uni = yaml.safe_load((ROOT / "profiles/can/universal-obd2.yaml").read_text(encoding="utf-8"))
    assert uni["mode"] == "obd"
    assert uni["pids"]["rpm"] == 0x0C

    class _Msg:
        arbitration_id = 0x7E8
        data = b"\x06\x41\x00\x00\x00\x00\x00\x00"

    class _Bus:
        def __init__(self, rate: int, live_at: int) -> None:
            self.rate = rate
            self.live_at = live_at

        def recv(self, timeout: float = 0):
            return _Msg() if self.rate == self.live_at else None

        def send(self, msg) -> None:
            return None

        def shutdown(self) -> None:
            return None

    rate, locked = detect_bitrate(
        "can0",
        opener=lambda ch, br: _Bus(br, 250000),
        apply=lambda ch, br: True,
        listen_s=0.05,
    )
    assert rate == 250000 and locked is True
    rate, locked = detect_bitrate(
        "can0",
        opener=lambda ch, br: _Bus(br, 500000),
        apply=lambda ch, br: True,
        listen_s=0.05,
    )
    assert rate == 500000 and locked is True
    rate, locked = detect_bitrate(
        "can0",
        opener=lambda ch, br: _Bus(br, 0),
        apply=lambda ch, br: True,
        listen_s=0.05,
    )
    assert rate == 500000 and locked is False
