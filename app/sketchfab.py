"""Busca e download na Data API do Sketchfab. O token nunca sai do Pi."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import threading
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from .gltf_pack import inspect_glb, resize_textures, to_glb

SEARCH_URL = "https://api.sketchfab.com/v3/search"
MODEL_URL = "https://api.sketchfab.com/v3/models/{uid}"
DOWNLOAD_URL = "https://api.sketchfab.com/v3/models/{uid}/download"
AUTHORIZE_URL = "https://sketchfab.com/oauth2/authorize/"
TOKEN_URL = "https://sketchfab.com/oauth2/token/"
USER_AGENT = "PainelTFT/0.8"
MAX_BYTES = 80 * 1024 * 1024
WARN_BYTES = 20 * 1024 * 1024
HEAVY_FACES = 80_000

# UIDs estáveis publicados em https://api.sketchfab.com/v3/licenses
LICENSE_BY_UID = {
    "322a749bcfa841b29dff1e8a1bb74b0b": "by",
    "b9ddc40b93e34cdca1fc152f39b9f375": "by-sa",
    "72360ff1740d419791934298b8b6d270": "by-nd",
    "bbfe3f7dbcdd4122b966b85b9786a989": "by-nc",
    "2628dbe5140a4e9592126c8df566c0b7": "by-nc-sa",
    "34b725081a6a4184957efaec2cb84ed3": "by-nc-nd",
    "7c23a1ba438d4306920229c12afcb5f9": "cc0",
    "72eb2b1960364637901eacce19283624": "free-st",
    "783b685da9bf457d81e829fa283f3567": "st",
    "5b54cf13b1a4422ca439696eb152070d": "ed",
}

Fetch = Callable[..., tuple[int, bytes]]


class SketchfabError(Exception):
    pass


class SketchfabOffline(SketchfabError):
    pass


class SketchfabAuthError(SketchfabError):
    pass


def urllib_fetch(url: str, headers: dict[str, str] | None = None, data: bytes | None = None, timeout: float = 30) -> tuple[int, bytes]:
    req = urllib.request.Request(
        url,
        data=data,
        headers={"User-Agent": USER_AGENT, **(headers or {})},
        method="POST" if data is not None else "GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return int(resp.status), resp.read()
    except urllib.error.HTTPError as exc:
        body = exc.read() if exc.fp else b""
        return int(exc.code), body
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise SketchfabOffline("Sem internet. A busca no Sketchfab precisa de rede. Os modelos já baixados continuam no painel.") from exc


def _json(status: int, body: bytes) -> Any:
    if status == 401 or status == 403:
        raise SketchfabAuthError("O Sketchfab recusou a autenticação.")
    if status < 200 or status >= 300:
        raise SketchfabError(f"Sketchfab respondeu {status}.")
    return json.loads(body.decode("utf-8"))


def normalize_license(raw: dict | None) -> dict[str, Any]:
    raw = raw or {}
    uid = str(raw.get("uid") or "")
    label = str(raw.get("label") or raw.get("fullName") or "licença desconhecida")
    slug = str(raw.get("slug") or LICENSE_BY_UID.get(uid) or "")
    compact = label.lower().replace("-", "").replace(" ", "")
    nc = "nc" in slug.split("-") or "noncommercial" in compact
    return {"uid": uid, "label": label, "slug": slug, "nc": nc}


def pick_thumbnail(raw: dict) -> str | None:
    images = ((raw.get("thumbnails") or {}).get("images")) or []
    if not images:
        return None
    best = min(images, key=lambda im: abs(int(im.get("width") or 0) - 256))
    return best.get("url")


def normalize_model(raw: dict) -> dict[str, Any]:
    user = raw.get("user") or {}
    author = user.get("displayName") or user.get("username") or ""
    uid = str(raw.get("uid") or "")
    license_info = normalize_license(raw.get("license"))
    return {
        "uid": uid,
        "name": raw.get("name") or uid,
        "author": author,
        "license": license_info,
        "faces": raw.get("faceCount"),
        "vertices": raw.get("vertexCount"),
        "thumbnail": pick_thumbnail(raw),
        "url": raw.get("viewerUrl") or (f"https://sketchfab.com/models/{uid}" if uid else ""),
    }


def credit_line(meta: dict | None) -> str:
    if not meta:
        return ""
    name = meta.get("name") or "Modelo"
    author = meta.get("author") or "autor desconhecido"
    label = meta.get("license_label") or ""
    text = f"{name} · {author}"
    if label:
        text += f" · {label}"
    return text


def valid_uid(uid: str) -> bool:
    return len(uid) == 32 and all(c in "0123456789abcdef" for c in uid)


class TokenStore:
    """Arquivo local, modo 600. O valor não volta para o navegador."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def save(self, value: str, scheme: str = "Token") -> None:
        token = (value or "").strip()
        if len(token) < 8 or len(token) > 512 or any(c.isspace() for c in token):
            raise SketchfabError("Token inválido.")
        if scheme not in {"Token", "Bearer"}:
            scheme = "Token"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps({"scheme": scheme, "value": token}).encode("utf-8")
        fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            os.write(fd, payload)
        finally:
            os.close(fd)
        os.chmod(self.path, 0o600)

    def load(self) -> tuple[str, str] | None:
        if not self.path.is_file():
            return None
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        value = str(raw.get("value") or "")
        scheme = str(raw.get("scheme") or "Token")
        if not value:
            return None
        return scheme, value

    def clear(self) -> None:
        if self.path.is_file():
            self.path.unlink()

    def header(self) -> dict[str, str]:
        loaded = self.load()
        if not loaded:
            return {}
        scheme, value = loaded
        return {"Authorization": f"{scheme} {value}"}


class Library:
    def __init__(self, root: Path) -> None:
        self.root = root

    def glb_path(self, uid: str) -> Path:
        self._check(uid)
        return self.root / f"{uid}.glb"

    def meta_path(self, uid: str) -> Path:
        self._check(uid)
        return self.root / f"{uid}.json"

    def _check(self, uid: str) -> None:
        if not valid_uid(uid):
            raise SketchfabError("uid inválido")

    def list(self) -> list[dict]:
        if not self.root.is_dir():
            return []
        items = []
        for path in sorted(self.root.glob("*.json")):
            try:
                meta = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            uid = str(meta.get("uid") or path.stem)
            if not valid_uid(uid):
                continue
            meta["uid"] = uid
            meta["credit"] = credit_line(meta)
            meta["bytes"] = self.glb_path(uid).stat().st_size if self.glb_path(uid).is_file() else 0
            items.append(meta)
        return items

    def get(self, uid: str) -> dict | None:
        path = self.meta_path(uid)
        if not path.is_file():
            return None
        meta = json.loads(path.read_text(encoding="utf-8"))
        meta["uid"] = uid
        meta["credit"] = credit_line(meta)
        return meta

    def write(self, uid: str, data: bytes, meta: dict) -> dict:
        self.root.mkdir(parents=True, exist_ok=True)
        self.glb_path(uid).write_bytes(data)
        stored = dict(meta)
        stored["uid"] = uid
        stored["bytes"] = len(data)
        stored["credit"] = credit_line(stored)
        self.meta_path(uid).write_text(json.dumps(stored, ensure_ascii=False, indent=2), encoding="utf-8")
        return stored

    def update(self, uid: str, **fields: Any) -> dict:
        meta = self.get(uid)
        if not meta:
            raise SketchfabError("modelo não está na biblioteca")
        meta.update(fields)
        meta["credit"] = credit_line(meta)
        self.meta_path(uid).write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        return meta

    def delete(self, uid: str) -> None:
        for path in (self.glb_path(uid), self.meta_path(uid)):
            if path.is_file():
                path.unlink()


def _stream(url: str, headers: dict[str, str], on_progress: Callable[[int, int | None], None], timeout: float = 120) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            total = resp.headers.get("Content-Length")
            total_n = int(total) if total and total.isdigit() else None
            chunks = []
            got = 0
            while True:
                block = resp.read(256 * 1024)
                if not block:
                    break
                chunks.append(block)
                got += len(block)
                if got > MAX_BYTES:
                    raise SketchfabError("O arquivo passa de 80 MB.")
                on_progress(got, total_n)
            return b"".join(chunks)
    except SketchfabError:
        raise
    except urllib.error.HTTPError as exc:
        raise SketchfabError(f"O download respondeu {exc.code}.") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise SketchfabOffline("Sem internet para baixar o modelo.") from exc


def gltf_transform_decompress(data: bytes) -> bytes | None:
    """Tenta tirar Draco/meshopt com gltf-transform, se o Node estiver instalado."""
    if not shutil.which("node") or not shutil.which("npx"):
        return None
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "in.glb"
        dst = Path(tmp) / "out.glb"
        src.write_bytes(data)
        try:
            subprocess.run(
                ["npx", "--yes", "@gltf-transform/cli@4", "copy", str(src), str(dst)],
                check=True,
                timeout=180,
                capture_output=True,
            )
        except (subprocess.SubprocessError, OSError):
            return None
        if not dst.is_file():
            return None
        return dst.read_bytes()


class SketchfabService:
    def __init__(
        self,
        token_path: Path,
        library_dir: Path,
        client_id: Callable[[], str] | str = "",
        fetch: Fetch | None = None,
        decompress: Callable[[bytes], bytes | None] | None = None,
        stream: Callable[..., bytes] | None = None,
    ) -> None:
        self.tokens = TokenStore(token_path)
        self.library = Library(library_dir)
        self._client_id = client_id
        self.fetch = fetch or urllib_fetch
        self.decompress = decompress if decompress is not None else gltf_transform_decompress
        self.stream = stream or _stream
        self._jobs: dict[str, dict] = {}
        self._lock = threading.Lock()
        self._busy = False
        self._oauth_state = ""

    def client_id(self) -> str:
        value = self._client_id() if callable(self._client_id) else self._client_id
        return str(value or "").strip()

    def status(self) -> dict[str, Any]:
        loaded = self.tokens.load()
        return {
            "connected": bool(loaded),
            "oauth": bool(self.client_id()),
            "redirect_hint": "implicit" if not os.environ.get("PAINEL_SKETCHFAB_CLIENT_SECRET") else "code",
        }

    def save_token(self, token: str, scheme: str = "Token") -> dict[str, Any]:
        self.tokens.save(token, scheme=scheme)
        return self.status()

    def disconnect(self) -> dict[str, Any]:
        self.tokens.clear()
        return self.status()

    def search(self, query: str, cursor: str | None = None, license_slug: str | None = None, count: int = 12) -> dict[str, Any]:
        q = (query or "").strip()
        if len(q) < 2:
            raise SketchfabError("Digite pelo menos duas letras, por exemplo Mitsubishi Lancer 2016.")
        params = {
            "type": "models",
            "q": q,
            "downloadable": "true",
            "count": str(max(1, min(24, count))),
        }
        if cursor:
            params["cursor"] = cursor
        url = SEARCH_URL + "?" + urllib.parse.urlencode(params)
        status, body = self.fetch(url, {"Accept": "application/json"})
        payload = _json(status, body)
        models = [normalize_model(item) for item in payload.get("results") or []]
        wanted = (license_slug or "").strip().lower()
        if wanted:
            if wanted == "nc":
                models = [m for m in models if m["license"]["nc"]]
            else:
                models = [m for m in models if m["license"]["slug"] == wanted]
        cursors = payload.get("cursors") or {}
        return {"results": models, "cursor": cursors.get("next"), "q": q}

    def oauth_start(self, origin: str) -> dict[str, str]:
        client_id = self.client_id()
        if not client_id:
            raise SketchfabError("Defina companion.sketchfab_client_id. O README explica como registrar o app no Sketchfab.")
        import secrets
        self._oauth_state = secrets.token_urlsafe(16)
        secret = os.environ.get("PAINEL_SKETCHFAB_CLIENT_SECRET") or ""
        origin = origin.rstrip("/")
        if secret:
            redirect = origin + "/api/sketchfab/oauth/callback"
            response_type = "code"
            flow = "code"
        else:
            redirect = origin + "/ajustes"
            response_type = "token"
            flow = "implicit"
        query = urllib.parse.urlencode({
            "response_type": response_type,
            "client_id": client_id,
            "redirect_uri": redirect,
            "state": self._oauth_state,
        })
        return {"url": AUTHORIZE_URL + "?" + query, "flow": flow, "redirect_uri": redirect}

    def oauth_finish_implicit(self, access_token: str, state: str) -> dict[str, Any]:
        if not state or state != self._oauth_state:
            raise SketchfabError("Estado OAuth inválido. Comece de novo em Ajustes.")
        self.tokens.save(access_token, scheme="Bearer")
        self._oauth_state = ""
        return self.status()

    def oauth_finish_code(self, code: str, state: str, origin: str) -> dict[str, Any]:
        if not state or state != self._oauth_state:
            raise SketchfabError("Estado OAuth inválido. Comece de novo em Ajustes.")
        client_id = self.client_id()
        secret = os.environ.get("PAINEL_SKETCHFAB_CLIENT_SECRET") or ""
        if not secret:
            raise SketchfabError("Falta PAINEL_SKETCHFAB_CLIENT_SECRET para trocar o código.")
        redirect = origin.rstrip("/") + "/api/sketchfab/oauth/callback"
        form = urllib.parse.urlencode({
            "grant_type": "authorization_code",
            "code": code,
            "client_id": client_id,
            "client_secret": secret,
            "redirect_uri": redirect,
        }).encode("utf-8")
        status, body = self.fetch(TOKEN_URL, {"Content-Type": "application/x-www-form-urlencoded"}, data=form)
        payload = _json(status, body)
        access = str(payload.get("access_token") or "")
        if not access:
            raise SketchfabAuthError("O Sketchfab não devolveu access_token.")
        self.tokens.save(access, scheme="Bearer")
        self._oauth_state = ""
        return self.status()

    def job(self, uid: str) -> dict:
        if not valid_uid(uid):
            raise SketchfabError("uid inválido")
        with self._lock:
            found = self._jobs.get(uid)
        if not found:
            raise SketchfabError("não há download deste modelo")
        return dict(found)

    def start_download(self, uid: str, light: bool = False) -> dict:
        if not valid_uid(uid):
            raise SketchfabError("uid inválido")
        with self._lock:
            if self._busy:
                raise SketchfabError("Já existe um download em andamento.")
            self._busy = True
            self._jobs[uid] = {"uid": uid, "status": "queued", "progress": 0, "message": "Na fila", "warning": ""}
        thread = threading.Thread(target=self._run, args=(uid, light), daemon=True)
        thread.start()
        return self.job(uid)

    def run_inline(self, uid: str, light: bool = False) -> dict:
        """Mesmo caminho do download, sem thread. Os testes usam isto."""
        with self._lock:
            self._jobs[uid] = {"uid": uid, "status": "queued", "progress": 0, "message": "Na fila", "warning": ""}
            self._busy = True
        self._run(uid, light)
        return self.job(uid)

    def _set(self, uid: str, **fields: Any) -> None:
        with self._lock:
            job = self._jobs.setdefault(uid, {"uid": uid})
            job.update(fields)

    def _run(self, uid: str, light: bool) -> None:
        try:
            self._download(uid, light)
        except SketchfabAuthError:
            self._set(
                uid,
                status="error",
                progress=0,
                message="O token não autorizou o download. O token pessoal às vezes não baixa arquivos. Use o OAuth do README (app no Sketchfab, client_id em config.yaml).",
            )
        except SketchfabOffline as exc:
            self._set(uid, status="error", progress=0, message=str(exc))
        except SketchfabError as exc:
            self._set(uid, status="error", progress=0, message=str(exc))
        except Exception:
            self._set(uid, status="error", progress=0, message="Falha ao preparar o modelo.")
        finally:
            with self._lock:
                self._busy = False

    def _download(self, uid: str, light: bool) -> None:
        auth = self.tokens.header()
        if not auth:
            raise SketchfabError("Cole o token do Sketchfab em Ajustes antes de baixar.")
        self._set(uid, status="downloading", progress=2, message="Consultando o modelo…")
        status, body = self.fetch(MODEL_URL.format(uid=uid), {"Accept": "application/json"})
        info = normalize_model(_json(status, body))
        status, body = self.fetch(DOWNLOAD_URL.format(uid=uid), {"Accept": "application/json", **auth})
        manifest = _json(status, body)
        url, kind = _pick_archive(manifest)
        self._set(uid, status="downloading", progress=8, message="Baixando " + ("GLB" if kind == "glb" else "glTF") + "…")

        def on_progress(got: int, total: int | None) -> None:
            if total:
                pct = 8 + int(70 * min(got, total) / total)
            else:
                pct = min(70, 8 + got // (512 * 1024))
            self._set(uid, progress=pct, message=f"Baixando… {got // 1024} KB")

        raw = self.stream(url, {}, on_progress)
        self._set(uid, status="converting", progress=80, message="Convertendo para GLB…")
        data = to_glb(raw)
        warning = ""
        inspected = inspect_glb(data)
        if inspected["draco"] or inspected["meshopt"]:
            self._set(uid, status="converting", progress=84, message="Tirando Draco/meshopt…")
            decoded = self.decompress(data) if self.decompress else None
            if decoded and not (inspect_glb(decoded)["draco"] or inspect_glb(decoded)["meshopt"]):
                data = decoded
                inspected = inspect_glb(data)
            else:
                warning = (
                    "Este arquivo usa Draco ou meshopt e não foi descompactado. "
                    "Instale Node.js e tente de novo, ou exporte o modelo sem Draco. "
                    "O painel pode não conseguir mostrar a malha."
                )
        if light or len(data) > WARN_BYTES:
            self._set(uid, status="optimizing", progress=90, message="Reduzindo texturas…")
            max_px = 1024 if light else 2048
            try:
                data, _n = resize_textures(data, max_px)
            except Exception:
                warning = (warning + " " if warning else "") + "Não deu para reduzir as texturas."
        if len(data) > MAX_BYTES:
            raise SketchfabError("O GLB continua maior que 80 MB.")
        faces = info.get("faces") or inspected["faces"]
        if faces and int(faces) > HEAVY_FACES:
            extra = f"Muitas faces ({int(faces)}). No Pi 4 o quadro pode parar."
            warning = (warning + " " if warning else "") + extra
        if len(data) > WARN_BYTES:
            extra = f"O arquivo ficou com {len(data) // (1024 * 1024)} MB."
            warning = (warning + " " if warning else "") + extra
        meta = {
            "name": info["name"],
            "author": info["author"],
            "license_label": info["license"]["label"],
            "license_slug": info["license"]["slug"],
            "license_nc": info["license"]["nc"],
            "url": info["url"],
            "faces": faces,
            "vertices": info.get("vertices"),
            "downloaded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "yaw": 0.55,
            "scale": 1.0,
            "paint": True,
            "warning": warning.strip(),
        }
        stored = self.library.write(uid, data, meta)
        self._set(uid, status="done", progress=100, message="Na biblioteca.", warning=stored.get("warning") or "", name=stored.get("name"))

    def activate(self, uid: str) -> dict[str, Any]:
        meta = self.library.get(uid)
        if not meta or not self.library.glb_path(uid).is_file():
            raise SketchfabError("Baixe o modelo antes de usar.")
        return {
            "car_model": f"sf:{uid}",
            "car_yaw": float(meta.get("yaw") if meta.get("yaw") is not None else 0.55),
            "car_scale": float(meta.get("scale") if meta.get("scale") is not None else 1),
            "car_paint": bool(meta.get("paint", True)),
            "cluster_view": "car",
        }

    def update_fit(self, uid: str, yaw: float | None, scale: float | None, paint: bool | None) -> dict:
        fields: dict[str, Any] = {}
        if yaw is not None:
            fields["yaw"] = max(-3.15, min(3.15, float(yaw)))
        if scale is not None:
            fields["scale"] = max(0.3, min(2.5, float(scale)))
        if paint is not None:
            fields["paint"] = bool(paint)
        meta = self.library.update(uid, **fields)
        return meta

    def delete(self, uid: str) -> None:
        self.library.delete(uid)

    def annotate(self, ui: dict) -> dict:
        model = str(ui.get("car_model") or "")
        if model.startswith("sf:") and valid_uid(model[3:]):
            meta = self.library.get(model[3:])
            ui["car_credit"] = credit_line(meta) if meta else ""
            if meta and self.library.glb_path(model[3:]).is_file():
                ui["car_url"] = f"/static/models/uploads/{model[3:]}.glb?v={meta.get('bytes') or 0}"
            else:
                ui["car_url"] = ""
        else:
            ui["car_credit"] = ""
            ui["car_url"] = ""
        return ui


def _pick_archive(manifest: dict) -> tuple[str, str]:
    glb = manifest.get("glb") or {}
    if glb.get("url"):
        return str(glb["url"]), "glb"
    gltf = manifest.get("gltf") or {}
    if gltf.get("url"):
        return str(gltf["url"]), "gltf"
    raise SketchfabError("Este modelo não oferece GLB nem glTF para baixar.")
