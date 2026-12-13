"""Busca e download do Sketchfab, com a API simulada e sem rede."""

from __future__ import annotations

import json
import struct
import sys
import zipfile
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.gltf_pack import count_faces, inspect_glb, join_glb, to_glb
from app.sketchfab import (
    LICENSE_BY_UID,
    SketchfabAuthError,
    SketchfabOffline,
    SketchfabService,
    TokenStore,
    credit_line,
    normalize_license,
    normalize_model,
)
from app.theme import apply_defaults

UID = "8d02638a33de4bbbb0b3be6b6d4e503e"
NC_UID = "a31a821037c94684bbbd3312cd4d5896"
BY_LICENSE = "322a749bcfa841b29dff1e8a1bb74b0b"
NC_LICENSE = "2628dbe5140a4e9592126c8df566c0b7"


def _model(uid: str, name: str, license_uid: str, label: str, faces: int = 1200) -> dict:
    return {
        "uid": uid,
        "name": name,
        "user": {"displayName": "Autora", "username": "autora"},
        "license": {"uid": license_uid, "label": label},
        "faceCount": faces,
        "vertexCount": faces,
        "viewerUrl": f"https://sketchfab.com/models/{uid}",
        "thumbnails": {"images": [
            {"width": 64, "url": "https://cdn.example/tiny.jpg"},
            {"width": 256, "url": "https://cdn.example/mid.jpg"},
        ]},
    }


def _glb(extra: dict | None = None) -> bytes:
    doc = {"asset": {"version": "2.0"}, "buffers": [{"byteLength": 4}]}
    if extra:
        doc.update(extra)
    return join_glb(doc, b"\x00\x00\x00\x00")


def _service(tmp: Path, fetch, stream=None, decompress=None) -> SketchfabService:
    return SketchfabService(
        token_path=tmp / "sketchfab_token",
        library_dir=tmp / "uploads",
        client_id="",
        fetch=fetch,
        decompress=decompress if decompress is not None else (lambda _data: None),
        stream=stream,
    )


def test_license_nc_and_credit() -> None:
    by = normalize_license({"uid": BY_LICENSE, "label": "CC Attribution"})
    nc = normalize_license({"uid": NC_LICENSE, "label": "CC Attribution-NonCommercial-ShareAlike"})
    assert by["slug"] == "by" and by["nc"] is False
    assert nc["slug"] == "by-nc-sa" and nc["nc"] is True
    assert set(LICENSE_BY_UID) >= {BY_LICENSE, NC_LICENSE}
    line = credit_line({"name": "Lancer", "author": "Ana", "license_label": "CC Attribution"})
    assert line == "Lancer · Ana · CC Attribution"


def test_search_maps_cursor_and_license_filter(tmp_path: Path) -> None:
    seen = []

    def fetch(url, headers, data=None, timeout=30):
        seen.append(url)
        body = {
            "cursors": {"next": "3", "previous": None},
            "results": [
                _model(UID, "Mitsubishi Lancer", BY_LICENSE, "CC Attribution", 187489),
                _model(NC_UID, "Evo X", NC_LICENSE, "CC Attribution-NonCommercial-ShareAlike", 225047),
            ],
        }
        return 200, json.dumps(body).encode()

    svc = _service(tmp_path, fetch)
    page = svc.search("Mitsubishi Lancer 2016")
    assert "downloadable=true" in seen[0] and "type=models" in seen[0]
    assert page["cursor"] == "3"
    assert page["results"][0]["thumbnail"] == "https://cdn.example/mid.jpg"
    assert page["results"][0]["author"] == "Autora"
    assert page["results"][0]["faces"] == 187489
    assert page["results"][1]["license"]["nc"] is True
    only_nc = svc.search("Lancer", license_slug="nc")
    assert [m["uid"] for m in only_nc["results"]] == [NC_UID]
    only_by = svc.search("Lancer", license_slug="by")
    assert [m["uid"] for m in only_by["results"]] == [UID]


def test_search_offline(tmp_path: Path) -> None:
    def fetch(url, headers, data=None, timeout=30):
        raise SketchfabOffline("Sem internet. A busca no Sketchfab precisa de rede. Os modelos já baixados continuam no painel.")

    svc = _service(tmp_path, fetch)
    try:
        svc.search("Lancer")
    except SketchfabOffline as exc:
        assert "Sem internet" in str(exc)
    else:
        raise AssertionError("deveria falhar sem rede")


def test_token_is_local_and_not_returned(tmp_path: Path) -> None:
    secret = "sekrettokenvalue"
    store = TokenStore(tmp_path / "sketchfab_token")
    store.save(secret)
    assert (store.path.stat().st_mode & 0o777) == 0o600
    scheme, value = store.load()
    assert scheme == "Token" and value == secret
    svc = _service(tmp_path, lambda *a, **k: (200, b"{}"))
    svc.tokens = store
    status = svc.status()
    assert status["connected"] is True
    assert secret not in json.dumps(status)
    svc.disconnect()
    assert svc.status()["connected"] is False
    assert not store.path.exists()


def test_download_prefers_glb_and_keeps_credit(tmp_path: Path) -> None:
    calls = []
    payload = _glb()

    def fetch(url, headers, data=None, timeout=30):
        calls.append((url, headers.get("Authorization")))
        if url.endswith("/download"):
            return 200, json.dumps({"gltf": {"url": "https://files.example/a.zip"}, "glb": {"url": "https://files.example/car.glb"}}).encode()
        return 200, json.dumps(_model(UID, "Mitsubishi Lancer", BY_LICENSE, "CC Attribution")).encode()

    def stream(url, headers, on_progress):
        assert url.endswith("car.glb")
        on_progress(len(payload), len(payload))
        return payload

    svc = _service(tmp_path, fetch, stream=stream)
    svc.save_token("sekrettokenvalue")
    job = svc.run_inline(UID, light=False)
    assert job["status"] == "done"
    assert any(auth == "Token sekrettokenvalue" and url.endswith("/download") for url, auth in calls)
    stored = svc.library.get(UID)
    assert stored["name"] == "Mitsubishi Lancer"
    assert stored["credit"].startswith("Mitsubishi Lancer · Autora")
    assert svc.library.glb_path(UID).read_bytes()[:4] == b"glTF"
    assert "sekrettokenvalue" not in json.dumps(stored)
    active = svc.activate(UID)
    assert active["car_model"] == "sf:" + UID
    ui = apply_defaults(active)
    svc.annotate(ui)
    assert ui["car_credit"].startswith("Mitsubishi Lancer")
    assert ui["car_url"].startswith("/static/models/uploads/" + UID)


def test_gltf_zip_converts_and_draco_warns(tmp_path: Path) -> None:
    gltf = {
        "asset": {"version": "2.0"},
        "buffers": [{"uri": "a.bin", "byteLength": 4}],
        "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": 4}],
        "accessors": [{"bufferView": 0, "componentType": 5126, "count": 1, "type": "SCALAR"}],
    }
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("scene.gltf", json.dumps(gltf))
        zf.writestr("a.bin", b"\x00\x00\x00\x00")
    packed = to_glb(buf.getvalue())
    assert packed[:4] == b"glTF"
    assert count_faces(json.loads(packed[20:20 + struct.unpack_from("<I", packed, 12)[0]])) == 0

    draco = _glb({"extensionsUsed": ["KHR_draco_mesh_compression"]})
    assert inspect_glb(draco)["draco"] is True

    def fetch(url, headers, data=None, timeout=30):
        if url.endswith("/download"):
            return 200, json.dumps({"gltf": {"url": "https://files.example/pack.zip"}}).encode()
        return 200, json.dumps(_model(UID, "Lancer Draco", BY_LICENSE, "CC Attribution", 200000)).encode()

    def stream(url, headers, on_progress):
        return draco

    svc = _service(tmp_path, fetch, stream=stream, decompress=lambda _data: None)
    svc.save_token("sekrettokenvalue")
    job = svc.run_inline(UID)
    assert job["status"] == "done"
    assert "Draco" in (job.get("warning") or "")
    assert "faces" in (svc.library.get(UID).get("warning") or "") or "Muitas faces" in (svc.library.get(UID).get("warning") or "")


def test_download_auth_failure_points_to_oauth(tmp_path: Path) -> None:
    def fetch(url, headers, data=None, timeout=30):
        if url.endswith("/download"):
            return 401, b'{"detail":"Authentication credentials were not provided."}'
        return 200, json.dumps(_model(UID, "Lancer", BY_LICENSE, "CC Attribution")).encode()

    svc = _service(tmp_path, fetch, stream=lambda *a, **k: b"")
    svc.save_token("sekrettokenvalue")
    job = svc.run_inline(UID)
    assert job["status"] == "error"
    assert "OAuth" in job["message"]
    assert "sekrettokenvalue" not in job["message"]


def test_oauth_implicit_url_uses_only_client_id(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("PAINEL_SKETCHFAB_CLIENT_SECRET", raising=False)
    svc = SketchfabService(tmp_path / "tok", tmp_path / "up", client_id="meu-client")
    started = svc.oauth_start("http://pi:8080")
    assert "response_type=token" in started["url"]
    assert "client_id=meu-client" in started["url"]
    assert started["redirect_uri"] == "http://pi:8080/ajustes"
    try:
        svc.oauth_finish_implicit("oauth-access-token-value", "errado")
    except Exception as exc:
        assert "Estado" in str(exc)
    else:
        raise AssertionError("state")
    svc.oauth_finish_implicit("oauth-access-token-value", svc._oauth_state)
    status = svc.status()
    assert status["connected"] is True
    assert "oauth-access-token-value" not in json.dumps(status)


def test_theme_accepts_sketchfab_model() -> None:
    uid = "sf:" + UID
    ui = apply_defaults({"car_model": uid, "car_yaw": 9, "car_scale": 0.1, "car_paint": False})
    assert ui["car_model"] == uid
    assert ui["car_yaw"] == 3.15
    assert ui["car_scale"] == 0.3
    assert ui["car_paint"] is False
    assert apply_defaults({"car_model": "sf:nao-e-uid"})["car_model"] == "lancer"


def test_routes_exist() -> None:
    from app.main import app
    paths = {getattr(route, "path", "") for route in app.routes}
    for path in (
        "/api/sketchfab/search",
        "/api/sketchfab/token",
        "/api/sketchfab/download",
        "/api/sketchfab/library",
        "/api/sketchfab/library/{uid}/use",
        "/api/sketchfab/oauth/start",
        "/api/sketchfab/oauth/callback",
        "/api/sketchfab/jobs/{uid}",
    ):
        assert path in paths


def test_normalize_model_shape() -> None:
    item = normalize_model(_model(UID, "Mitsubishi Lancer", BY_LICENSE, "CC Attribution", 10))
    assert item["url"].endswith(UID)
    assert item["license"]["slug"] == "by"
    try:
        raise SketchfabAuthError("x")
    except SketchfabAuthError:
        pass
