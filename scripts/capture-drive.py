#!/usr/bin/env python3
"""Captura as vistas novas do cluster e um vídeo da abertura + ciclo."""
from __future__ import annotations

import os
import subprocess
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(os.environ.get("CLUSTER_OUT", ROOT / "screenshots"))
PORT = int(os.environ.get("HUD_PORT", "8096"))
BASE = f"http://127.0.0.1:{PORT}"
PY = os.environ.get("PAINEL_PYTHON", sys.executable) if False else os.environ.get("PAINEL_PYTHON", __import__("sys").executable)

VIEWS = ["car", "graphs", "diag", "trip", "themes", "info"]


def wait_up() -> None:
    t0 = time.time()
    while time.time() - t0 < 30:
        try:
            urllib.request.urlopen(f"{BASE}/api/snapshot", timeout=1)
            return
        except Exception:
            time.sleep(0.2)
    raise SystemExit("servidor não subiu")


def metrics(page) -> dict:
    return page.evaluate("""() => {
      const d = document.documentElement;
      return {
        sw: d.scrollWidth, sh: d.scrollHeight,
        iw: window.innerWidth, ih: window.innerHeight,
        view: window.LancerDrive ? LancerDrive.current() : "",
        boot: document.getElementById("cluster-boot") ? !document.getElementById("cluster-boot").hidden : false
      };
    }""")


def main() -> int:
    import sys
    py = os.environ.get("PAINEL_PYTHON", sys.executable)
    OUT.mkdir(parents=True, exist_ok=True)
    log = open("/tmp/painel-drive-cap.log", "w")
    proc = subprocess.Popen(
        [py, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=str(ROOT),
        env={**os.environ, "LANCER_SOURCE": "simulator"},
        stdout=log, stderr=subprocess.STDOUT,
    )
    try:
        wait_up()
        urllib.request.urlopen(urllib.request.Request(f"{BASE}/api/sim/launch", data=b"{}", method="POST"))
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage", "--force-device-scale-factor=1"])
            errors = []
            page = browser.new_page(viewport={"width": 1920, "height": 720}, device_scale_factor=1)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"{BASE}/?layout=cluster&page=gauges", wait_until="domcontentloaded", timeout=30000)
            page.wait_for_function(
                "() => { const b = document.getElementById('cluster-boot'); return b && !b.hidden; }",
                timeout=15000,
            )
            page.wait_for_timeout(350)
            info = metrics(page)
            print("boot", info, "errors", errors)
            if info["sw"] != 1920 or info["sh"] != 720:
                raise SystemExit(f"boot overflow {info}")
            page.screenshot(path=str(OUT / "view-boot-1920x720.png"))

            page.goto(f"{BASE}/?layout=cluster&nointro=1&page=gauges", wait_until="domcontentloaded", timeout=30000)
            page.wait_for_function("() => window.LancerDrive", timeout=15000)
            page.wait_for_timeout(800)
            for name in VIEWS:
                page.evaluate("(name) => window.LancerDrive.show(name)", name)
                page.wait_for_timeout(450)
                info = metrics(page)
                print(name, info)
                if info["sw"] != 1920 or info["sh"] != 720 or info["view"] != name:
                    raise SystemExit(f"vista {name} fora do quadro: {info}")
                if errors:
                    raise SystemExit(errors)
                page.screenshot(path=str(OUT / f"view-{name}-1920x720.png"))

            small = browser.new_page(viewport={"width": 800, "height": 480}, device_scale_factor=1)
            small.goto(f"{BASE}/?layout=compact&nointro=1&page=gauges", wait_until="domcontentloaded", timeout=30000)
            small.wait_for_timeout(600)
            skip = small.locator("#wiz-skip")
            if skip.count() and skip.is_visible():
                skip.click()
            compact = small.evaluate("""() => ({
              sw: document.documentElement.scrollWidth,
              sh: document.documentElement.scrollHeight,
              cluster: getComputedStyle(document.getElementById('cluster')).display
            })""")
            print("compact", compact)
            if compact["sw"] != 800 or compact["sh"] != 480 or compact["cluster"] != "none":
                raise SystemExit(f"7 pol {compact}")

            phone = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=1)
            phone.goto(f"{BASE}/ajustes", wait_until="domcontentloaded", timeout=20000)
            phone.wait_for_timeout(400)
            phone.screenshot(path=str(OUT / "view-ajustes-390x844.png"), full_page=False)
            print("phone", phone.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth, ih: innerHeight})"))

            video_dir = OUT / "_drive_video"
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
            urllib.request.urlopen(urllib.request.Request(f"{BASE}/api/sim/launch", data=b"{}", method="POST"))
            vp.goto(f"{BASE}/?layout=cluster&page=gauges", wait_until="domcontentloaded", timeout=30000)
            vp.wait_for_function("() => window.LancerDrive", timeout=15000)
            vp.wait_for_timeout(2200)
            for _ in VIEWS:
                vp.evaluate("() => window.LancerDrive.cycle(1)")
                vp.wait_for_timeout(1400)
            vp.close()
            ctx.close()
            webm = next(video_dir.glob("*.webm"))
            mp4 = OUT / "views-1920x720.mp4"
            subprocess.check_call([
                "ffmpeg", "-y", "-i", str(webm), "-t", "16", "-an",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "26",
                "-preset", "veryfast", "-movflags", "+faststart", str(mp4),
            ])
            webm.unlink(missing_ok=True)
            print("video", mp4.stat().st_size)
            if mp4.stat().st_size > 15 * 1024 * 1024:
                raise SystemExit("vídeo grande")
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
