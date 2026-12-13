#!/usr/bin/env python3
"""Três temas/cores da vista Carro e um vídeo curto da rotação."""
from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = Path("/workspace/screenshots")
PORT = 8097
BASE = f"http://127.0.0.1:{PORT}"

SHOTS = [
    ("hud", "#b1121a", "car-hud-red-1920x720.png"),
    ("classic", "#d5d8de", "car-classic-silver-1920x720.png"),
    ("gamer", "#1a3fbf", "car-gamer-blue-1920x720.png"),
]


def req(path, data=None, method=None):
    r = urllib.request.Request(
        BASE + path,
        data=None if data is None else json.dumps(data).encode(),
        method=method or ("PUT" if data is not None else "GET"),
    )
    if data is not None:
        r.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(r, timeout=8) as resp:
        raw = resp.read()
    return json.loads(raw.decode()) if raw else {}


def main() -> int:
    import sys
    py = os.environ.get("PAINEL_PYTHON", sys.executable)
    log = open("/tmp/painel-car3d.log", "w")
    proc = subprocess.Popen(
        [py, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=str(ROOT),
        env={**os.environ, "LANCER_SOURCE": "simulator"},
        stdout=log, stderr=subprocess.STDOUT,
    )
    try:
        for _ in range(50):
            try:
                req("/api/snapshot")
                break
            except Exception:
                time.sleep(0.2)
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
            for skin, color, name in SHOTS:
                req("/api/settings", {"ui": {"car_color": color, "theme": skin, "car_model": "lancer", "cluster_car": True, "cluster_view": "car"}})
                page.goto(f"{BASE}/?layout=cluster&theme={skin}&nointro=1&page=gauges", wait_until="domcontentloaded", timeout=30000)
                page.wait_for_function("() => window.LancerDrive && window.LancerCar3D", timeout=15000)
                page.evaluate("""(color) => {
                  window.LancerDrive.show('car');
                  return window.LancerCar3D.show({model:'lancer', color: color, skin: document.documentElement.getAttribute('data-skin') || 'hud', animate: true});
                }""", color)
                page.wait_for_function(
                    "() => document.querySelector('#cluster-car-stage canvas')",
                    timeout=15000,
                )
                page.wait_for_timeout(700)
                info = page.evaluate("""() => ({
                  sw: document.documentElement.scrollWidth,
                  sh: document.documentElement.scrollHeight,
                  skin: document.documentElement.getAttribute('data-skin'),
                  label: (document.getElementById('cluster-car-name') || {}).textContent,
                  canvas: !!document.querySelector('#cluster-car-stage canvas')
                })""")
                print(name, info, "errors", errors)
                if info["sw"] != 1920 or info["sh"] != 720 or not info["canvas"]:
                    raise SystemExit(info)
                if errors:
                    raise SystemExit(errors)
                page.evaluate("""(color) => {
                  window.LancerDrive.show('car');
                  window.LancerCar3D.setYaw(0.55);
                  return window.LancerCar3D.show({model:'lancer', color: color, skin: document.documentElement.getAttribute('data-skin') || 'hud', animate: false});
                }""", color)
                page.wait_for_timeout(250)
                page.screenshot(path=str(OUT / name))

            page.close()
            req("/api/settings", {"ui": {"car_color": "#b1121a", "theme": "hud", "cluster_car": True, "cluster_view": "car"}})
            vdir = OUT / "_car_video"
            if vdir.exists():
                for f in vdir.glob("*"):
                    f.unlink()
            vdir.mkdir(parents=True, exist_ok=True)
            ctx = browser.new_context(
                viewport={"width": 1920, "height": 720},
                device_scale_factor=1,
                record_video_dir=str(vdir),
                record_video_size={"width": 1920, "height": 720},
            )
            vp = ctx.new_page()
            verr = []
            vp.on("pageerror", lambda e: verr.append(str(e)))
            vp.goto(f"{BASE}/?layout=cluster&theme=hud&nointro=1&page=gauges", wait_until="domcontentloaded", timeout=30000)
            vp.wait_for_function("() => window.LancerDrive && window.LancerCar3D", timeout=20000)
            vp.evaluate("""() => {
              window.LancerDrive.show('car');
              return window.LancerCar3D.show({model:'lancer', color:'#b1121a', skin:'hud', animate:true});
            }""")
            vp.wait_for_timeout(8000)
            if verr:
                print("video page errors", verr)
            vp.close()
            ctx.close()
            webm = next(vdir.glob("*.webm"))
            mp4 = OUT / "car-rotate-1920x720.mp4"
            subprocess.check_call([
                "ffmpeg", "-y", "-i", str(webm), "-t", "10", "-an",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "24",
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
