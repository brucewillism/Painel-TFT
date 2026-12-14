#!/usr/bin/env python3
"""Screenshots e vídeo curto dos temas da 0.10.0."""
from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = Path("/workspace/screenshots")
PORT = 8103
BASE = f"http://127.0.0.1:{PORT}"
SHOTS = [
    ("premium", "info", "theme-premium-1920x720.png"),
    ("virtual", "info", "theme-virtual-1920x720.png"),
    ("corrida", "info", "theme-corrida-1920x720.png"),
    ("pista", "info", "theme-pista-1920x720.png"),
    ("vidro", "car", "theme-vidro-1920x720.png"),
    ("showroom", "car", "theme-showroom-1920x720.png"),
]


def put(payload: dict) -> None:
    req = urllib.request.Request(
        BASE + "/api/settings",
        data=json.dumps(payload).encode(),
        method="PUT",
        headers={"Content-Type": "application/json"},
    )
    urllib.request.urlopen(req, timeout=8).read()


def main() -> int:
    import sys
    py = os.environ.get("PAINEL_PYTHON", sys.executable)
    log = open("/tmp/painel-themes10.log", "w")
    proc = subprocess.Popen(
        [py, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=str(ROOT),
        env={**os.environ, "LANCER_SOURCE": "simulator"},
        stdout=log,
        stderr=subprocess.STDOUT,
    )
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(BASE + "/api/health", timeout=2)
                break
            except Exception:
                time.sleep(0.1)
        else:
            raise SystemExit("sem servidor")
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage", "--use-gl=angle", "--use-angle=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"],
            )
            page = browser.new_page(viewport={"width": 1920, "height": 720}, device_scale_factor=1)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            for skin, view, name in SHOTS:
                put({"ui": {"theme": skin, "cluster_view": view, "cluster_widgets": ["boost", "afr", "oilp", "egt"]}})
                page.goto(
                    f"{BASE}/?layout=cluster&theme={skin}&nointro=1&page=gauges",
                    wait_until="domcontentloaded",
                )
                page.wait_for_function("() => window.LancerThemes && document.querySelector('#cluster-speed-canvas')")
                if view == "car":
                    page.evaluate("""(skin) => {
                      window.LancerDrive.show('car');
                      if (window.LancerCar3D) window.LancerCar3D.show({model:'lancer', color:'#c0c4cc', skin: skin, animate:false});
                    }""", skin)
                    page.wait_for_timeout(900)
                else:
                    page.wait_for_timeout(700)
                info = page.evaluate("""() => ({
                  skin: document.documentElement.getAttribute('data-skin'),
                  w: document.documentElement.scrollWidth,
                  h: document.documentElement.scrollHeight
                })""")
                page.screenshot(path=str(OUT / name))
                print(name, info, "errors", errors[-3:])
                if info["w"] != 1920 or info["h"] != 720 or info["skin"] != skin:
                    raise SystemExit(info)

            page.close()
            vdir = OUT / "_themes10"
            if vdir.exists():
                for f in vdir.glob("*"):
                    f.unlink()
            vdir.mkdir(parents=True, exist_ok=True)
            ctx = browser.new_context(
                viewport={"width": 1920, "height": 720},
                record_video_dir=str(vdir),
                record_video_size={"width": 1920, "height": 720},
            )
            vp = ctx.new_page()
            vp.goto(BASE + "/?layout=cluster&theme=premium&nointro=1&page=gauges", wait_until="domcontentloaded")
            vp.wait_for_function("() => window.LancerThemes")
            for skin, _view, _name in SHOTS:
                vp.evaluate("""(skin) => {
                  history.replaceState(null, '', '/?layout=cluster&theme=' + skin + '&nointro=1&page=gauges');
                  if (window.LancerThemes) document.documentElement.setAttribute('data-skin', skin);
                }""", skin)
                vp.wait_for_timeout(1100)
            vp.close()
            ctx.close()
            webm = next(vdir.glob("*.webm"))
            mp4 = OUT / "themes-010-1920x720.mp4"
            subprocess.check_call([
                "ffmpeg", "-y", "-i", str(webm), "-t", "12", "-an",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "26",
                "-preset", "veryfast", "-movflags", "+faststart", str(mp4),
            ])
            webm.unlink()
            print("video", mp4.stat().st_size)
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
