#!/usr/bin/env python3
"""Captura cada tema em 1920×720 e um vídeo curto trocando os temas com o simulador."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(os.environ.get("CLUSTER_OUT", ROOT / "screenshots"))
PORT = int(os.environ.get("HUD_PORT", "8095"))
BASE = f"http://127.0.0.1:{PORT}"
PY = os.environ.get("PAINEL_PYTHON", sys.executable)
THEMES = ["hud", "classic", "moderno", "gamer", "esportivo", "retro", "noite"]

METRICS = """() => {
  const d = document.documentElement;
  return {
    skin: d.getAttribute("data-skin"),
    sw: d.scrollWidth, sh: d.scrollHeight,
    iw: window.innerWidth, ih: window.innerHeight,
    speed: (document.getElementById("cluster-speed-value") || {}).textContent || "",
    label: (document.getElementById("cluster-skin") || {}).textContent || ""
  };
}"""


def http(url: str, data: bytes | None = None):
    req = urllib.request.Request(url, data=data, method="POST" if data is not None else "GET")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=8) as r:
        raw = r.read()
    return json.loads(raw.decode()) if raw else {}


def wait_up() -> None:
    t0 = time.time()
    while time.time() - t0 < 30:
        try:
            http(f"{BASE}/api/snapshot")
            return
        except Exception:
            time.sleep(0.2)
    raise SystemExit("servidor não subiu")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    log = open("/tmp/painel-themes-cap.log", "w")
    proc = subprocess.Popen(
        [PY, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=str(ROOT),
        env={**os.environ, "LANCER_SOURCE": "simulator"},
        stdout=log,
        stderr=subprocess.STDOUT,
    )
    try:
        wait_up()
        http(f"{BASE}/api/sim/launch", data=b"{}")
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage", "--force-device-scale-factor=1"],
            )
            page = browser.new_page(viewport={"width": 1920, "height": 720}, device_scale_factor=1)
            for theme in THEMES:
                page.goto(
                    f"{BASE}/?layout=cluster&theme={theme}&nointro=1&page=gauges",
                    wait_until="domcontentloaded",
                    timeout=30000,
                )
                page.wait_for_selector("#cluster-speed-canvas", timeout=10000)
                page.evaluate("() => document.fonts.ready")
                page.wait_for_timeout(700)
                info = page.evaluate(METRICS)
                print(theme, json.dumps(info, ensure_ascii=False))
                if info["skin"] != theme or info["sw"] != 1920 or info["sh"] != 720:
                    raise SystemExit(f"tema {theme} fora do 1920×720: {info}")
                if info["iw"] != 1920 or info["ih"] != 720:
                    raise SystemExit(f"viewport {theme}: {info}")
                page.screenshot(path=str(OUT / f"theme-{theme}-1920x720.png"), type="png")

            small = browser.new_page(viewport={"width": 800, "height": 480}, device_scale_factor=1)
            for theme in ("hud", "classic", "gamer"):
                small.goto(
                    f"{BASE}/?layout=compact&theme={theme}&nointro=1&page=gauges",
                    wait_until="domcontentloaded",
                    timeout=30000,
                )
                small.wait_for_timeout(500)
                skip = small.locator("#wiz-skip")
                if skip.count() and skip.is_visible():
                    skip.click()
                    small.wait_for_timeout(200)
                compact = small.evaluate("""() => {
                  const d = document.documentElement;
                  return {
                    skin: d.getAttribute("data-skin"),
                    sw: d.scrollWidth, sh: d.scrollHeight,
                    iw: window.innerWidth, ih: window.innerHeight,
                    cluster: getComputedStyle(document.getElementById("cluster")).display
                  };
                }""")
                print("compact", theme, json.dumps(compact))
                if compact["sw"] != 800 or compact["sh"] != 480 or compact["cluster"] != "none":
                    raise SystemExit(f"7 pol quebrou em {theme}: {compact}")

            http(f"{BASE}/api/sim/ignition", data=b"{}")
            video_dir = OUT / "_themes_video"
            if video_dir.exists():
                for old in video_dir.glob("*"):
                    old.unlink()
            video_dir.mkdir(parents=True, exist_ok=True)
            ctx = browser.new_context(
                viewport={"width": 1920, "height": 720},
                device_scale_factor=1,
                record_video_dir=str(video_dir),
                record_video_size={"width": 1920, "height": 720},
            )
            vp = ctx.new_page()
            vp.goto(f"{BASE}/?layout=cluster&nointro=1&page=gauges", wait_until="domcontentloaded", timeout=30000)
            vp.wait_for_function("() => window.LancerThemeCtl", timeout=10000)
            vp.evaluate("() => document.fonts.ready")
            http(f"{BASE}/api/sim/launch", data=b"{}")
            # um tempo em cada tema, com o simulador em arrancada
            for i, _theme in enumerate(THEMES):
                vp.wait_for_timeout(1600)
                if i == 3:
                    http(f"{BASE}/api/sim/launch", data=b"{}")
                if i < len(THEMES) - 1:
                    vp.evaluate("() => window.LancerThemeCtl.cycle(1)")
            vp.close()
            ctx.close()
            webms = list(video_dir.glob("*.webm"))
            if not webms:
                raise SystemExit("vídeo não foi gravado")
            raw = webms[0]
            mp4 = OUT / "themes-1920x720.mp4"
            subprocess.check_call([
                "ffmpeg", "-y", "-i", str(raw),
                "-t", "16", "-an",
                "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-crf", "26", "-preset", "veryfast",
                "-movflags", "+faststart", str(mp4),
            ])
            raw.unlink(missing_ok=True)
            size = mp4.stat().st_size
            print("video", mp4, size)
            if size > 15 * 1024 * 1024:
                raise SystemExit("vídeo passou de 15 MB")
            browser.close()
        return 0
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
