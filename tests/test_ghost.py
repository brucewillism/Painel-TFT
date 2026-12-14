"""Chicote, CAN, standby e boot rápido, sem hardware."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from app.can_decode import decode_frame, decode_fueltech, decode_profile, load_profile
from app.harness import (
    ads1115_volts,
    blinking,
    debounce,
    divider_ohms,
    interp_table,
    merge_value,
    pulse_hz,
    rpm_from_hz,
    speed_kmh,
)
from app.ota import apply_update
from app.standby import Standby
import pi_kiosk_boot as boot


def test_debounce_and_blink() -> None:
    assert debounce([(0.0, True), (0.02, True)], 0.03, 0.04) is True
    assert debounce([(0.0, True), (0.02, False)], 0.03, 0.04) is None
    assert blinking([0.0, 0.5, 1.0], 1.2) is True
    assert blinking([0.0], 1.0) is False


def test_vss_and_adc() -> None:
    stamps = [0.0, 0.1, 0.2, 0.3]
    hz = pulse_hz(stamps, 0.3, 0.5)
    assert abs(hz - 10) < 0.01
    assert abs(speed_kmh(hz, 36000) - 1) < 0.01
    assert abs(rpm_from_hz(100, 2) - 3000) < 0.01
    assert abs(ads1115_volts(16384, 4.096) - 2.048) < 0.01
    ohms = divider_ohms(1.65, 3.3, 220)
    assert ohms is not None and abs(ohms - 220) < 1
    assert interp_table([(10, 100), (110, 0)], 60) == 50
    assert merge_value(30, 40, "obd") == 30
    assert merge_value(None, 40, "obd") == 40
    assert merge_value(30, 40, "harness") == 40


def test_fueltech_packet_and_lancer_stays_off() -> None:
    data = bytes([0x00, 100, 0x05, 0xDC, 0x00, 250, 0x03, 0xE8])
    out = decode_fueltech(0x14080600, data)
    assert abs(out["throttle"] - 10) < 0.01
    assert abs(out["map_bar"] - 1.5) < 0.01
    assert out["boost_kpa"] > 0
    profile = load_profile(ROOT / "profiles/can/lancer-2016.yaml")
    assert decode_profile(0x308, b"\x10\x00\x00\x00", profile) == {}
    assert decode_frame(0x308, b"\x10\x00", "haltech") == {}
    assert "haltech.yaml" in __import__("app.can_decode", fromlist=["describe"]).describe("haltech")


def test_standby_wakes_and_shuts_down() -> None:
    box = Standby({"power": {"enabled": True, "standby_minutes": 10, "cutoff_v": 11.8, "shutdown_always": False}})
    assert box.tick(0, ignition=True)["state"] == "run"
    assert box.tick(1, ignition=False)["state"] == "standby"
    assert box.tick(2, ignition=False, door=True)["state"] == "run"
    assert box.tick(3, ignition=False)["state"] == "standby"
    assert box.tick(3 + 11 * 60, ignition=False, voltage=11.2)["state"] == "shutdown"
    off = Standby({"power": {"enabled": False}})
    assert off.tick(0, ignition=False)["state"] == "run"


def test_update_rolls_back() -> None:
    calls = []

    def runner(args):
        calls.append(args)
        if args[:2] == ["git", "rev-parse"]:
            return 0, "abc123\n"
        if args[:2] == ["git", "fetch"]:
            return 0, ""
        if args[:2] == ["git", "pull"]:
            return 1, "conflito"
        if args[:3] == ["git", "reset", "--hard"]:
            return 0, ""
        return 1, "não"

    out = apply_update("main", runner)
    assert out["ok"] is False and out["rolled_back"] is True
    assert ["git", "reset", "--hard", "abc123"] in calls
    assert apply_update("main;rm", runner)["ok"] is False


def test_wallpaper_and_boot_video_magic() -> None:
    from app.decor import image_kind, is_mp4, save_wallpaper
    assert image_kind(b"\xff\xd8\xff\xe0") == "jpg"
    assert image_kind(b"\x89PNG\r\n\x1a\nrest") == "png"
    assert image_kind(b"not an image") is None
    assert is_mp4(b"\x00\x00\x00\x18ftypisom") is True
    assert is_mp4(b"webm") is False


def test_fast_boot_and_can_overlay_are_idempotent() -> None:
    base = "dtparam=audio=on\n"
    once = boot.patch_fast_text(base)
    twice = boot.patch_fast_text(once)
    assert once == twice
    assert once.count("boot_delay=0") == 1
    can = boot.patch_can_text(twice)
    assert boot.patch_can_text(can) == can
    assert "dtoverlay=mcp2515-can0" in can
    cmd = boot.patch_cmdline_fast("rootwait quiet\n")
    assert "logo.nologo" in cmd
    assert boot.patch_cmdline_fast(cmd) == cmd
