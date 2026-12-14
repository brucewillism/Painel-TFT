"""Atualização pelo celular: git pull com volta ao commit anterior se falhar.

O runner é injetável. O endpoint só chama isto com update.enabled: true.
"""

from __future__ import annotations

from typing import Callable

Runner = Callable[[list[str]], tuple[int, str]]


def apply_update(ref: str, runner: Runner, rollback: str | None = None) -> dict:
    ref = (ref or "HEAD").strip()
    if any(c in ref for c in ";&|`$"):
        return {"ok": False, "error": "referência inválida"}
    code, head = runner(["git", "rev-parse", "HEAD"])
    head = (head or "").strip()
    if code != 0 or not head:
        return {"ok": False, "error": "não li o commit atual", "rolled_back": False}
    saved = rollback or head
    fetch = runner(["git", "fetch", "origin", ref])
    if fetch[0] != 0:
        return {"ok": False, "error": "fetch falhou", "from": saved, "rolled_back": False}
    pull = runner(["git", "pull", "--ff-only", "origin", ref])
    if pull[0] != 0:
        back = runner(["git", "reset", "--hard", saved])
        return {
            "ok": False,
            "error": "pull falhou; repositório voltou ao commit anterior" if back[0] == 0 else "pull falhou e o rollback também",
            "from": saved,
            "rolled_back": back[0] == 0,
        }
    return {"ok": True, "from": saved, "ref": ref, "rolled_back": False}
