#!/usr/bin/env python3
"""Screenshots 0.9.0: luzes, multimídia e ajustes do chicote."""
from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = Path("/workspace/screenshots")
PORT = 8101
BASE = f"http://127.0.0.1:{PORT}"


def put(path: str, payload: dict) -> None:
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(payload).encode(),
        method="PUT",
        headers={"Content-Type": "application/json"},
    )
    urllib.request.urlopen(req, timeout=8).read()


def main() -> int:
    import sys
    py = os.environ.get("PAINEL_PYTHON", sys.executable)
    log = open("/tmp/painel-ghost.log", "w")
    t0 = time.perf_counter()
    proc = subprocess.Popen(
        [py, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=str(ROOT),
        env={**os.environ, "LANCER_SOURCE": "simulator", "PAINEL_BULB_CHECK": "6"},
        stdout=log,
        stderr=subprocess.STDOUT,
    )
    try:
        for _ in range(80):
            try:
                urllib.request.urlopen(BASE + "/api/health", timeout=2)
                break
            except Exception:
                time.sleep(0.05)
        else:
            raise SystemExit("sem servidor")
        ready = time.perf_counter() - t0
        print(f"health_s {ready:.2f}")
        put("/api/settings", {"ui": {
            "theme": "hud",
            "cluster_view": "info",
            "layout": "cluster",
            "cluster_widgets": ["boost", "afr", "oilp", "egt"],
        }})
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage", "--use-gl=angle", "--use-angle=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"],
            )
            page = browser.new_page(viewport={"width": 1920, "height": 720}, device_scale_factor=1)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(BASE + "/?layout=cluster&theme=hud&nointro=1&page=gauges", wait_until="domcontentloaded")
            page.wait_for_function("() => window.LancerCluster && document.querySelector('#ct-turn_left')")
            page.wait_for_timeout(1200)
            page.screenshot(path=str(OUT / "ghost-telltales-1920x720.png"))
            page.wait_for_timeout(7000)
            put("/api/settings", {"ui": {"cluster_view": "media", "cluster_widgets": ["boost", "afr", "oilp", "egt"]}})
            page.evaluate("() => window.LancerDrive && window.LancerDrive.show('media')")
            page.wait_for_selector("#view-media.on", timeout=5000)
            page.screenshot(path=str(OUT / "ghost-media-1920x720.png"))
            print("cluster", page.evaluate("() => ({w: document.documentElement.scrollWidth, h: document.documentElement.scrollHeight, abs: document.getElementById('ct-abs').className})"), errors)

            phone = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=1)
            phone.goto(BASE + "/ajustes", wait_until="domcontentloaded")
            phone.wait_for_selector("#sec-harness")
            phone.locator("#sec-harness").scroll_into_view_if_needed()
            phone.wait_for_timeout(300)
            phone.screenshot(path=str(OUT / "ajustes-chicote-390x844.png"))
            phone.locator("#sec-can").scroll_into_view_if_needed()
            phone.wait_for_timeout(300)
            phone.screenshot(path=str(OUT / "ajustes-can-390x844.png"))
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
