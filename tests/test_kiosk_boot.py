"""O script de boot do kiosk é idempotente."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import pi_kiosk_boot as boot  # noqa: E402


SAMPLE_CMD = (
    "console=serial0,115200 console=tty1 root=PARTUUID=abc "
    "rootfstype=ext4 fsck.repair=yes rootwait quiet splash\n"
)


def test_cmdline_forces_mode_and_is_idempotent() -> None:
    once = boot.patch_cmdline_text(SAMPLE_CMD, "HDMI-A-1")
    twice = boot.patch_cmdline_text(once, "HDMI-A-1")
    assert once == twice
    assert "video=HDMI-A-1:1920x720M@60D" in once
    assert "consoleblank=0" in once
    assert once.count("video=HDMI-A-1:") == 1
    assert once.count("consoleblank=") == 1
    assert "rootwait" in once


def test_cmdline_keeps_the_other_port() -> None:
    text = "rootwait video=HDMI-A-2:1280x720@60 quiet\n"
    out = boot.patch_cmdline_text(text, "HDMI-A-1")
    assert "video=HDMI-A-2:1280x720@60" in out
    assert "video=HDMI-A-1:1920x720M@60D" in out


def test_config_block_replaced_once() -> None:
    original = "dtparam=audio=on\n[all]\ndtoverlay=vc4-kms-v3d\n"
    once = boot.patch_config_text(original, "HDMI-A-1")
    twice = boot.patch_config_text(once, "HDMI-A-1")
    assert once == twice
    assert once.count(boot.BEGIN) == 1
    assert once.count(boot.END) == 1
    assert "hdmi_cvt=1920 720 60 6 0 0 0" in once
    assert "dtoverlay=vc4-kms-v3d" in once
    assert "hdmi_force_hotplug=1" in once


def test_apply_boot_on_a_fake_tree(tmp_path: Path) -> None:
    (tmp_path / "config.txt").write_text("arm_64bit=1\n", encoding="utf-8")
    (tmp_path / "cmdline.txt").write_text(SAMPLE_CMD, encoding="utf-8")
    first = boot.apply_boot(tmp_path, "HDMI-A-1")
    assert len(first) == 2
    second = boot.apply_boot(tmp_path, "HDMI-A-1")
    assert second == []
