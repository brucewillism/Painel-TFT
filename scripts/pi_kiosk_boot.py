#!/usr/bin/env python3
"""Edições idempotentes de config.txt e cmdline.txt para o LCD 1920×720.

O script de kiosk chama este módulo. Também dá para testar com um diretório
falso: ``python3 scripts/pi_kiosk_boot.py --boot /tmp/boot --hdmi HDMI-A-1``.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

BEGIN = "# BEGIN painel-tft-hdmi"
END = "# END painel-tft-hdmi"
_BLOCK_RE = re.compile(re.escape(BEGIN) + r".*?" + re.escape(END) + r"\n?", re.S)


def config_block(hdmi: str) -> str:
    return (
        f"{BEGIN}\n"
        "# LCD 12,3 pol 1920x720 no lugar do cluster do Lancer.\n"
        "# No Pi 4/5 com KMS (vc4-kms-v3d, padrão do Pi OS Bookworm/Trixie)\n"
        "# hdmi_mode é ignorado. O modo que vale é o video= do cmdline.txt.\n"
        f"# video={hdmi}:1920x720M@60D\n"
        "hdmi_force_hotplug=1\n"
        "hdmi_group=2\n"
        "hdmi_mode=87\n"
        "hdmi_cvt=1920 720 60 6 0 0 0\n"
        "hdmi_drive=2\n"
        "disable_overscan=1\n"
        f"{END}\n"
    )


def patch_config_text(text: str, hdmi: str) -> str:
    body = _BLOCK_RE.sub("", text).rstrip() + "\n\n" + config_block(hdmi)
    return body


def patch_cmdline_text(text: str, hdmi: str) -> str:
    parts = [p for p in text.split() if p]
    prefix = f"video={hdmi}:"
    parts = [p for p in parts if not p.startswith(prefix) and not p.startswith("consoleblank=")]
    parts.append(f"video={hdmi}:1920x720M@60D")
    parts.append("consoleblank=0")
    return " ".join(parts) + "\n"


def _write_if_changed(path: Path, new: str) -> bool:
    old = path.read_text(encoding="utf-8") if path.exists() else None
    if old == new:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(new, encoding="utf-8")
    return True


def apply_boot(boot: Path, hdmi: str) -> list[str]:
    """Atualiza config.txt e cmdline.txt. Devolve os caminhos que mudaram."""
    changed: list[str] = []
    config = boot / "config.txt"
    cmdline = boot / "cmdline.txt"
    if not config.exists() and not cmdline.exists():
        raise SystemExit(f"não achei config.txt nem cmdline.txt em {boot}")
    if config.exists():
        new = patch_config_text(config.read_text(encoding="utf-8"), hdmi)
        if _write_if_changed(config, new):
            changed.append(str(config))
    if cmdline.exists():
        new = patch_cmdline_text(cmdline.read_text(encoding="utf-8"), hdmi)
        if _write_if_changed(cmdline, new):
            changed.append(str(cmdline))
    return changed


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Força 1920x720 no boot do Raspberry Pi")
    p.add_argument("--boot", required=True, help="Diretório com config.txt e cmdline.txt")
    p.add_argument("--hdmi", default="HDMI-A-1", help="Saída DRM, ex.: HDMI-A-1")
    args = p.parse_args(argv)
    hdmi = args.hdmi.strip()
    if not re.fullmatch(r"HDMI-A-[12]", hdmi):
        print("HDMI inválido (use HDMI-A-1 ou HDMI-A-2)", file=sys.stderr)
        return 2
    changed = apply_boot(Path(args.boot), hdmi)
    if changed:
        print("atualizado: " + ", ".join(changed))
    else:
        print("boot já estava em 1920x720")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
