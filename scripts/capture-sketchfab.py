#!/usr/bin/env python3
"""Screenshot da busca Sketchfab em /ajustes e do cluster com o carro."""
from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = Path("/workspace/screenshots")
PORT = 8099
BASE = f"http://127.0.0.1:{PORT}"


def main() -> int:
    import sys
    py = os.environ.get("PAINEL_PYTHON", sys.executable)
    log = open("/tmp/painel-sketchfab.log", "w")
    proc = subprocess.Popen(
        [py, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=str(ROOT),
        env={**os.environ, "LANCER_SOURCE": "simulator"},
        stdout=log,
        stderr=subprocess.STDOUT,
    )
    try:
        for _ in range(50):
            try:
                urllib.request.urlopen(BASE + "/api/snapshot", timeout=2)
                break
            except Exception:
                time.sleep(0.2)
        else:
            raise SystemExit("sem servidor")
        q = urllib.parse.urlencode({"q": "Mitsubishi Lancer", "count": "5"})
        with urllib.request.urlopen(BASE + "/api/sketchfab/search?" + q, timeout=30) as resp:
            data = json.loads(resp.read().decode())
        (OUT / "sketchfab-lancer-search.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        print("busca", len(data.get("results") or []), "cursor", data.get("cursor"))
        for item in (data.get("results") or [])[:5]:
            lic = item.get("license") or {}
            print("-", item.get("name"), "|", item.get("author"), "|", lic.get("label"), "| nc" if lic.get("nc") else "ok", "|", item.get("faces"))

        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage", "--use-gl=angle", "--use-angle=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"],
            )
            page = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=1)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(BASE + "/ajustes", wait_until="domcontentloaded", timeout=30000)
            page.wait_for_selector("#sf-go")
            page.click("#sf-go")
            page.wait_for_selector("#sf-results .card", timeout=30000)
            page.wait_for_timeout(400)
            page.screenshot(path=str(OUT / "ajustes-sketchfab-390x844.png"), full_page=True)
            print("ajustes", errors)

            vdir = OUT / "_sf_video"
            if vdir.exists():
                for f in vdir.glob("*"):
                    f.unlink()
            vdir.mkdir(parents=True, exist_ok=True)
            ctx = browser.new_context(
                viewport={"width": 390, "height": 844},
                record_video_dir=str(vdir),
                record_video_size={"width": 390, "height": 844},
            )
            vp = ctx.new_page()
            vp.goto(BASE + "/ajustes", wait_until="domcontentloaded")
            vp.click("#sf-go")
            vp.wait_for_selector("#sf-results .card", timeout=30000)
            vp.wait_for_timeout(2500)
            vp.mouse.wheel(0, 500)
            vp.wait_for_timeout(1500)
            vp.close()
            ctx.close()
            webm = next(vdir.glob("*.webm"))
            mp4 = OUT / "ajustes-sketchfab-390x844.mp4"
            subprocess.check_call([
                "ffmpeg", "-y", "-i", str(webm), "-t", "8", "-an",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "26",
                "-preset", "veryfast", "-movflags", "+faststart", str(mp4),
            ])
            webm.unlink()
            print("video", mp4.stat().st_size)

            req = urllib.request.Request(
                BASE + "/api/settings",
                data=json.dumps({"ui": {"cluster_view": "car", "car_model": "lancer", "theme": "hud"}}).encode(),
                method="PUT",
                headers={"Content-Type": "application/json"},
            )
            urllib.request.urlopen(req, timeout=8).read()
            cluster = browser.new_page(viewport={"width": 1920, "height": 720}, device_scale_factor=1)
            cerr = []
            cluster.on("pageerror", lambda e: cerr.append(str(e)))
            cluster.goto(BASE + "/?layout=cluster&theme=hud&nointro=1&page=gauges", wait_until="domcontentloaded")
            cluster.wait_for_function("() => window.LancerDrive && window.LancerCar3D")
            cluster.evaluate("""() => {
              window.LancerDrive.show('car');
              return window.LancerCar3D.show({model:'lancer', color:'#b1121a', skin:'hud', animate:false});
            }""")
            cluster.wait_for_function("() => document.getElementById('cluster-car-stage').clientHeight > 200")
            cluster.wait_for_timeout(600)
            cluster.evaluate("() => window.LancerCar3D.setYaw(0.55)")
            cluster.wait_for_timeout(200)
            info = cluster.evaluate("""() => ({
              sw: document.documentElement.scrollWidth,
              sh: document.documentElement.scrollHeight,
              label: (document.getElementById('cluster-car-name') || {}).textContent
            })""")
            cluster.screenshot(path=str(OUT / "car-sketchfab-ready-1920x720.png"))
            print("cluster", info, cerr)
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
