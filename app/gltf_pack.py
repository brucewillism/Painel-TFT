"""Empacota glTF separado em GLB e reduz texturas. Sem Draco: isso fica no Sketchfab."""

from __future__ import annotations

import base64
import io
import json
import struct
import zipfile
from pathlib import Path
from urllib.parse import unquote_to_bytes

GLB_MAGIC = b"glTF"
JSON_CHUNK = 0x4E4F534A
BIN_CHUNK = 0x004E4942


def is_glb(data: bytes) -> bool:
    return len(data) >= 12 and data[:4] == GLB_MAGIC


def _pad(blob: bytes, fill: bytes) -> bytes:
    extra = (-len(blob)) % 4
    return blob + fill * extra


def split_glb(data: bytes) -> tuple[dict, bytes]:
    if not is_glb(data):
        raise ValueError("não é GLB")
    length = struct.unpack_from("<I", data, 8)[0]
    offset = 12
    doc = None
    blob = b""
    while offset + 8 <= min(len(data), length):
        chunk_len, chunk_type = struct.unpack_from("<II", data, offset)
        offset += 8
        chunk = data[offset:offset + chunk_len]
        offset += chunk_len
        if chunk_type == JSON_CHUNK:
            doc = json.loads(chunk.decode("utf-8").rstrip())
        elif chunk_type == BIN_CHUNK:
            blob = chunk
    if doc is None:
        raise ValueError("GLB sem JSON")
    return doc, blob


def join_glb(doc: dict, blob: bytes) -> bytes:
    raw = json.dumps(doc, separators=(",", ":")).encode("utf-8")
    raw = _pad(raw, b" ")
    blob = _pad(blob, b"\x00")
    total = 12 + 8 + len(raw) + (8 + len(blob) if blob else 0)
    out = bytearray()
    out += struct.pack("<III", 0x46546C67, 2, total)
    out += struct.pack("<II", len(raw), JSON_CHUNK)
    out += raw
    if blob:
        out += struct.pack("<II", len(blob), BIN_CHUNK)
        out += blob
    return bytes(out)


def _read_uri(base: Path, uri: str) -> bytes:
    if uri.startswith("data:"):
        header, _, payload = uri.partition(",")
        if ";base64" in header:
            return base64.b64decode(payload)
        return unquote_to_bytes(payload)
    path = (base / uri).resolve()
    root = base.resolve()
    if root != path and root not in path.parents:
        raise ValueError("uri do glTF aponta para fora da pasta")
    return path.read_bytes()


def _mime(name: str) -> str:
    low = name.lower()
    if low.endswith(".png"):
        return "image/png"
    if low.endswith(".jpg") or low.endswith(".jpeg"):
        return "image/jpeg"
    if low.endswith(".webp"):
        return "image/webp"
    return "application/octet-stream"


def pack_gltf(doc: dict, base: Path) -> bytes:
    """Junta scene.gltf, .bin e imagens num GLB."""
    buffers = doc.get("buffers") or []
    parts: list[bytes] = []
    for buf in buffers:
        uri = buf.get("uri")
        parts.append(_read_uri(base, uri) if uri else b"")
        buf.pop("uri", None)
    blob = b"".join(parts)
    # Um buffer só: os glTF de exportação do Sketchfab usam um .bin.
    if len(buffers) > 1:
        raise ValueError("glTF com vários buffers não é suportado")
    if buffers:
        buffers[0]["byteLength"] = len(blob)
    views = doc.setdefault("bufferViews", [])
    for image in doc.get("images") or []:
        uri = image.get("uri")
        if not uri or image.get("bufferView") is not None:
            continue
        payload = _read_uri(base, uri)
        while len(blob) % 4:
            blob += b"\x00"
        view_index = len(views)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(payload)})
        blob += payload
        image["bufferView"] = view_index
        image.setdefault("mimeType", _mime(uri))
        image.pop("uri", None)
        if buffers:
            buffers[0]["byteLength"] = len(blob)
    return join_glb(doc, blob)


def glb_from_zip(data: bytes) -> bytes:
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        names = [n for n in zf.namelist() if not n.endswith("/")]
        glbs = [n for n in names if n.lower().endswith(".glb")]
        if glbs:
            return zf.read(glbs[0])
        gltfs = [n for n in names if n.lower().endswith(".gltf")]
        if not gltfs:
            raise ValueError("o zip não tem scene.gltf nem .glb")
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in names:
                dest = root / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(zf.read(name))
            chosen = root / gltfs[0]
            doc = json.loads(chosen.read_text(encoding="utf-8"))
            return pack_gltf(doc, chosen.parent)


def to_glb(data: bytes) -> bytes:
    if is_glb(data):
        return data
    if data[:2] == b"PK":
        return glb_from_zip(data)
    raise ValueError("esperado um .glb ou um zip com scene.gltf")


def extensions_used(doc: dict) -> set[str]:
    found = set(doc.get("extensionsUsed") or [])
    for mesh in doc.get("meshes") or []:
        for prim in mesh.get("primitives") or []:
            found.update((prim.get("extensions") or {}).keys())
    return found


def count_faces(doc: dict) -> int:
    accessors = doc.get("accessors") or []
    total = 0
    for mesh in doc.get("meshes") or []:
        for prim in mesh.get("primitives") or []:
            mode = prim.get("mode", 4)
            if mode != 4:
                continue
            idx = prim.get("indices")
            if idx is not None and idx < len(accessors):
                total += int(accessors[idx].get("count") or 0) // 3
                continue
            pos = (prim.get("attributes") or {}).get("POSITION")
            if pos is not None and pos < len(accessors):
                total += int(accessors[pos].get("count") or 0) // 3
    return total


def inspect_glb(data: bytes) -> dict:
    doc, _blob = split_glb(data)
    exts = extensions_used(doc)
    return {
        "draco": "KHR_draco_mesh_compression" in exts,
        "meshopt": "EXT_meshopt_compression" in exts,
        "faces": count_faces(doc),
        "bytes": len(data),
        "images": len(doc.get("images") or []),
    }


def _repack_views(doc: dict, blob: bytes, replacements: dict[int, bytes]) -> bytes:
    views = doc.get("bufferViews") or []
    new = bytearray()
    for index, view in enumerate(views):
        while len(new) % 4:
            new.append(0)
        if index in replacements:
            chunk = replacements[index]
        else:
            start = int(view.get("byteOffset") or 0)
            length = int(view.get("byteLength") or 0)
            chunk = blob[start:start + length]
        view["byteOffset"] = len(new)
        view["byteLength"] = len(chunk)
        new += chunk
    if doc.get("buffers"):
        doc["buffers"][0]["byteLength"] = len(new)
    return bytes(new)


def resize_textures(data: bytes, max_px: int) -> tuple[bytes, int]:
    """Reduz imagens embutidas. Devolve o GLB e quantas imagens mudaram."""
    from PIL import Image

    doc, blob = split_glb(data)
    images = doc.get("images") or []
    replacements: dict[int, bytes] = {}
    changed = 0
    for image in images:
        view_index = image.get("bufferView")
        if view_index is None:
            continue
        view = doc["bufferViews"][view_index]
        start = int(view.get("byteOffset") or 0)
        length = int(view.get("byteLength") or 0)
        raw = blob[start:start + length]
        if not raw:
            continue
        try:
            im = Image.open(io.BytesIO(raw))
            im.load()
        except Exception:
            continue
        if max(im.size) <= max_px and len(raw) < 1_500_000:
            continue
        im.thumbnail((max_px, max_px))
        out = io.BytesIO()
        has_alpha = im.mode in {"RGBA", "LA"} or (im.mode == "P" and "transparency" in im.info)
        if has_alpha:
            im.save(out, format="PNG", optimize=True)
            image["mimeType"] = "image/png"
        else:
            im.convert("RGB").save(out, format="JPEG", quality=82, optimize=True)
            image["mimeType"] = "image/jpeg"
        replacements[view_index] = out.getvalue()
        changed += 1
    if not changed:
        return data, 0
    blob = _repack_views(doc, blob, replacements)
    return join_glb(doc, blob), changed
