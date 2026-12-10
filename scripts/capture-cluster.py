#!/usr/bin/env python3
"""Abre o cluster em 1920×720, confere que não há scroll e grava um take do simulador."""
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
PORT = int(os.environ.get("HUD_PORT", "8093"))
BASE = f"http://127.0.0.1:{PORT}"
PY = os.environ.get("PAINEL_PYTHON", sys.executable)


def http(url: str, data: bytes | None = None, timeout: float = 8):
    req = urllib.request.Request(url, data=data, method="POST" if data is not None else "GET")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=timeout) as r:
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


METRICS = """() => {
  const d = document.documentElement;
  const b = document.body;
  return {
    layout: d.getAttribute("data-layout"),
    sw: d.scrollWidth, sh: d.scrollHeight,
    cw: d.clientWidth, ch: d.clientHeight,
    bw: b.scrollWidth, bh: b.scrollHeight,
    iw: window.innerWidth, ih: window.innerHeight,
    speed: (document.getElementById("cluster-speed-value") || {}).textContent || "",
    rpm: (document.getElementById("cluster-rpm-value") || {}).textContent || "",
    gear: (document.getElementById("cluster-gear") || {}).textContent || "",
  };
}"""


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    log = open("/tmp/painel-cluster-cap.log", "w")
    proc = subprocess.Popen(
        [PY, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=str(ROOT),
        env={**os.environ, "LANCER_SOURCE": "simulator"},
        stdout=log,
        stderr=subprocess.STDOUT,
    )
    try:
        wait_up()
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage", "--force-device-scale-factor=1"],
            )
            page = browser.new_page(viewport={"width": 1920, "height": 720}, device_scale_factor=1)
            page.goto(f"{BASE}/?layout=cluster&nointro=1&page=gauges", wait_until="networkidle", timeout=30000)
            page.wait_for_selector("#cluster-speed-value", timeout=10000)
            page.evaluate("() => document.fonts.ready")
            page.wait_for_timeout(800)
            idle = page.evaluate(METRICS)
            print("cluster idle", json.dumps(idle, ensure_ascii=False))
            if idle["layout"] != "cluster":
                raise SystemExit(f"layout inesperado: {idle['layout']}")
            if idle["sw"] != 1920 or idle["sh"] != 720 or idle["iw"] != 1920 or idle["ih"] != 720:
                raise SystemExit(f"viewport/scroll fora de 1920x720: {idle}")

            # arrancada para o still e para ter números vivos
            http(f"{BASE}/api/sim/launch", data=b"{}")
            page.wait_for_function(
                """() => {
                  const t = (document.getElementById('cluster-speed-value') || {}).textContent || '0';
                  return parseInt(t, 10) >= 50;
                }""",
                timeout=20000,
            )
            page.wait_for_timeout(400)
            moving = page.evaluate(METRICS)
            print("cluster moving", json.dumps(moving, ensure_ascii=False))
            if moving["sw"] != 1920 or moving["sh"] != 720:
                raise SystemExit(f"overflow com o carro andando: {moving}")
            shot = OUT / "cluster-1920x720.png"
            page.screenshot(path=str(shot), type="png")
            print("screenshot", shot)

            # 7" continua no formato antigo
            small = browser.new_page(viewport={"width": 800, "height": 480}, device_scale_factor=1)
            small.goto(f"{BASE}/?layout=compact&nointro=1&page=gauges", wait_until="networkidle", timeout=30000)
            small.wait_for_selector("#hud-speed-value", timeout=10000)
            small.wait_for_timeout(400)
            if small.locator("#wiz-skip").count():
                small.locator("#wiz-skip").click()
                small.wait_for_timeout(250)
            compact = small.evaluate("""() => {
              const d = document.documentElement;
              return {
                layout: d.getAttribute('data-layout'),
                sw: d.scrollWidth, sh: d.scrollHeight,
                iw: window.innerWidth, ih: window.innerHeight,
                cluster: getComputedStyle(document.getElementById('cluster')).display,
                hud: getComputedStyle(document.getElementById('hud-gauges')).display,
              };
            }""")
            print("compact", json.dumps(compact, ensure_ascii=False))
            if compact["layout"] != "compact" or compact["iw"] != 800 or compact["ih"] != 480:
                raise SystemExit(f"7 pol inesperado: {compact}")
            if compact["sw"] != 800 or compact["sh"] != 480:
                raise SystemExit(f"7 pol com scroll: {compact}")
            if compact["cluster"] != "none":
                raise SystemExit("cluster visível no 7 pol")
            small.screenshot(path=str(OUT / "compact-800x480.png"), type="png")

            # vídeo: recomeça em 0 e sobe, ~16 s
            http(f"{BASE}/api/sim/ignition", data=b"{}")
            video_dir = OUT / "_video"
            video_dir.mkdir(parents=True, exist_ok=True)
            ctx = browser.new_context(
                viewport={"width": 1920, "height": 720},
                device_scale_factor=1,
                record_video_dir=str(video_dir),
                record_video_size={"width": 1920, "height": 720},
            )
            vp = ctx.new_page()
            vp.goto(f"{BASE}/?layout=cluster&nointro=1&page=gauges", wait_until="domcontentloaded", timeout=30000)
            vp.wait_for_selector("#cluster-speed-canvas", timeout=10000)
            vp.evaluate("() => document.fonts.ready")
            http(f"{BASE}/api/sim/ignition", data=b"{}")
            vp.wait_for_timeout(700)
            http(f"{BASE}/api/sim/crank", data=b"{}")
            vp.wait_for_timeout(1200)
            http(f"{BASE}/api/sim/launch", data=b"{}")
            vp.wait_for_timeout(14000)
            vp.close()
            ctx.close()
            webms = list(video_dir.glob("*.webm"))
            if not webms:
                raise SystemExit("vídeo não foi gravado")
            raw = webms[0]
            mp4 = OUT / "cluster-1920x720.mp4"
            subprocess.check_call([
                "ffmpeg", "-y", "-i", str(raw),
                "-t", "16",
                "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-crf", "26", "-preset", "veryfast",
                "-movflags", "+faststart",
                str(mp4),
            ])
            raw.unlink(missing_ok=True)
            size = mp4.stat().st_size
            print("video", mp4, "bytes", size)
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
