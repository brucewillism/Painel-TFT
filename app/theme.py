"""Tema HUD, presets de cor de destaque e resolução da cor efetiva."""

from __future__ import annotations

from typing import Any

# Reator arc (padrão): ciano "arc reactor" com brilho branco-quente.
ACCENT_PRESETS: dict[str, dict[str, str]] = {
    "arc": {"hex": "#00D8FF", "label": "Reator arc"},
    "red": {"hex": "#E10600", "label": "Vermelho"},
    "matrix": {"hex": "#00FF6A", "label": "Verde Matrix"},
    "amber": {"hex": "#FFB000", "label": "Âmbar"},
    "violet": {"hex": "#B14CFF", "label": "Roxo"},
    "white": {"hex": "#F4FBFF", "label": "Branco"},
}

DEFAULT_THEME = "hud"
DEFAULT_ACCENT = "arc"
DEFAULT_ACCENT_HEX = ACCENT_PRESETS[DEFAULT_ACCENT]["hex"]

# Ordem do ciclo (tecla T e POST /api/theme/cycle). O id `classic` é o
# Clássico analógico; no layout de 7" ele continua trocando para os
# medidores vermelhos que já existiam.
THEME_ORDER: tuple[str, ...] = (
    "hud",
    "classic",
    "moderno",
    "gamer",
    "esportivo",
    "retro",
    "noite",
    "premium",
    "virtual",
    "corrida",
    "pista",
    "vidro",
    "showroom",
)
THEME_LABELS: dict[str, str] = {
    "hud": "HUD",
    "classic": "Clássico",
    "moderno": "Moderno",
    "gamer": "Gamer",
    "esportivo": "Esportivo",
    "retro": "Retrô",
    "noite": "Noite",
    "premium": "Premium",
    "virtual": "Virtual",
    "corrida": "Corrida",
    "pista": "Pista",
    "vidro": "Vidro",
    "showroom": "Showroom",
}

_ACCENT_ALIASES = {
    "cyan": "arc",
    "blue": "arc",
    "reactor": "arc",
    "crimson": "red",
    "orange": "amber",
    "green": "matrix",
    "purple": "violet",
    "roxo": "violet",
}

_THEME_ALIASES = {
    "classic-red": "classic",
    "classico": "classic",
    "clássico": "classic",
    "analog": "classic",
    "analógico": "classic",
    "analogico": "classic",
    "vermelho": "classic",
    "red-classic": "classic",
    "dark": "hud",
    "wireframe": "hud",
    "reactor": "hud",
    "modern": "moderno",
    "minimal": "moderno",
    "ev": "moderno",
    "racing": "gamer",
    "game": "gamer",
    "sport": "esportivo",
    "carbon": "esportivo",
    "vaporwave": "retro",
    "retrô": "retro",
    "lcd": "retro",
    "night": "noite",
    "dim": "noite",
    "cockpit": "virtual",
    "race": "corrida",
    "datalog": "pista",
    "glass": "vidro",
    "studio": "showroom",
}


def normalize_hex(value: str | None, fallback: str = DEFAULT_ACCENT_HEX) -> str:
    raw = (value or "").strip()
    if not raw:
        return fallback
    if not raw.startswith("#"):
        raw = "#" + raw
    raw = raw.upper()
    if len(raw) == 4 and all(c in "0123456789ABCDEF#" for c in raw):
        raw = "#" + "".join(ch * 2 for ch in raw[1:])
    if len(raw) != 7 or any(c not in "0123456789ABCDEF#" for c in raw):
        return fallback
    return raw


_LAYOUT_CLUSTER = {"cluster", "wide", "bar", "1920x720", "1920"}
_LAYOUT_COMPACT = {"compact", "7", "7in", "800x480", "800"}
_LAYOUT_MULTIMIDIA = {
    "multimidia",
    "multimedia",
    "headunit",
    "10",
    "10in",
    "1280x720",
    "1024x600",
    "1920x1080",
    "1280",
    "1024",
    "9",
    "9in",
    "12",
    "12in",
}


def normalize_layout(value: str | None) -> str:
    """auto | cluster (1920×720) | compact (7\" 800×480) | multimidia (qualquer central)."""
    raw = str(value or "auto").strip().lower()
    if raw in _LAYOUT_CLUSTER:
        return "cluster"
    if raw in _LAYOUT_COMPACT:
        return "compact"
    if raw in _LAYOUT_MULTIMIDIA:
        return "multimidia"
    return "auto"


def layout_for_viewport(width: int | float, height: int | float) -> str:
    """Escolhe o formato pela janela.

    1920×720 (barra larga) continua cluster. 800×480 continua o HUD 7".
    Qualquer outra central a partir de 960×540 (9", 10", 12", 1280×720,
    1024×600, 1920×1080) usa o modo multimídia escalado.
    """
    w = float(width or 0)
    h = float(height or 0)
    if h <= 0:
        return "compact"
    ratio = w / h
    if w >= 1600 and 600 <= h <= 960 and ratio >= 2:
        return "cluster"
    if w >= 960 and h >= 540:
        return "multimidia"
    return "compact"


def normalize_theme(value: str | None) -> str:
    """Id do tema visual. Desconhecido volta para hud.

    `classic` (e o alias Clássico) continua sendo o id histórico: no cluster
    desenha o painel analógico; no 7" mantém os medidores vermelhos.
    """
    theme = str(value or DEFAULT_THEME).strip().lower()
    theme = _THEME_ALIASES.get(theme, theme)
    if theme in THEME_ORDER:
        return theme
    return "hud"


def chrome_for(theme: str | None) -> str:
    """Modo da página de 7": só `classic` troca o miolo para os medidores antigos."""
    return "classic" if normalize_theme(theme) == "classic" else "hud"


def cycle_theme(current: str | None, step: int = 1) -> str:
    cur = normalize_theme(current)
    idx = THEME_ORDER.index(cur)
    return THEME_ORDER[(idx + int(step)) % len(THEME_ORDER)]


def theme_catalog() -> list[dict[str, str]]:
    return [{"id": key, "label": THEME_LABELS[key]} for key in THEME_ORDER]


def resolve_accent(ui: dict[str, Any] | None) -> tuple[str, str]:
    """Retorna (id do preset ou 'custom', hex #RRGGBB)."""
    ui = ui or {}
    acc = str(ui.get("accent") or DEFAULT_ACCENT).strip().lower()
    acc = _ACCENT_ALIASES.get(acc, acc)
    hex_in = ui.get("accent_hex")
    if acc in ACCENT_PRESETS:
        preset_hex = ACCENT_PRESETS[acc]["hex"].upper()
        if hex_in:
            hx = normalize_hex(str(hex_in), preset_hex)
            if hx != preset_hex:
                return "custom", hx
        return acc, preset_hex
    if hex_in:
        hx = normalize_hex(str(hex_in))
        for key, meta in ACCENT_PRESETS.items():
            if meta["hex"].upper() == hx:
                return key, hx
        return "custom", hx
    if acc == "custom":
        return "custom", normalize_hex(None)
    return DEFAULT_ACCENT, DEFAULT_ACCENT_HEX


def apply_defaults(ui: dict[str, Any] | None) -> dict[str, Any]:
    """Preenche theme/accent/hud_rotate/unused_telltales sem apagar escolhas existentes."""
    out = dict(ui or {})
    out["theme"] = normalize_theme(out.get("theme") or DEFAULT_THEME)
    acc, hx = resolve_accent(out)
    out["accent"], out["accent_hex"] = acc, hx
    if "hud_rotate" not in out:
        out["hud_rotate"] = True
    unused = str(out.get("unused_telltales") or "dim").lower()
    out["unused_telltales"] = "hide" if unused in {"hide", "hidden", "off"} else "dim"
    out["layout"] = normalize_layout(out.get("layout"))
    widgets = out.get("cluster_widgets")
    allowed = {"fuel", "coolant", "volt", "trip", "kml", "avgkml", "throttle", "load", "intake", "map", "boost", "afr", "oilp", "fuelp", "egt"}
    if not isinstance(widgets, list):
        widgets = ["fuel", "coolant", "volt", "kml"]
    clean = [str(w) for w in widgets if str(w) in allowed][:4]
    while len(clean) < 4:
        for fallback in ("fuel", "coolant", "volt", "kml"):
            if fallback not in clean:
                clean.append(fallback)
            if len(clean) >= 4:
                break
    out["cluster_widgets"] = clean[:4]
    fx = str(out.get("cluster_fx") or "auto").lower()
    out["cluster_fx"] = fx if fx in {"auto", "on", "off"} else "auto"
    model = str(out.get("car_model") or "lancer").lower()
    builtin = {"lancer", "sedan", "custom", "hatch", "suv", "pickup", "coupe", "wagon"}
    if model not in builtin and not (model.startswith("sf:") and len(model) == 35 and all(c in "0123456789abcdef" for c in model[3:])):
        model = "lancer"
    out["car_model"] = model
    try:
        yaw = float(out.get("car_yaw", 0.55))
    except (TypeError, ValueError):
        yaw = 0.55
    out["car_yaw"] = max(-3.15, min(3.15, yaw))
    try:
        scale = float(out.get("car_scale", 1))
    except (TypeError, ValueError):
        scale = 1.0
    out["car_scale"] = max(0.3, min(2.5, scale))
    try:
        dim = float(out.get("wallpaper_dim", 0.55))
    except (TypeError, ValueError):
        dim = 0.55
    out["wallpaper_dim"] = max(0.0, min(0.85, dim))
    out["wallpaper"] = bool(out.get("wallpaper"))
    if "turn_sound" not in out:
        out["turn_sound"] = False
    else:
        out["turn_sound"] = bool(out["turn_sound"])
    if "car_paint" not in out:
        out["car_paint"] = True
    else:
        out["car_paint"] = bool(out["car_paint"])
    if "cluster_car" not in out:
        out["cluster_car"] = True
    else:
        out["cluster_car"] = bool(out["cluster_car"])
    view = str(out.get("cluster_view") or "info").lower()
    if view not in {"info", "car", "graphs", "diag", "trip", "themes", "media"}:
        view = "info"
    out["cluster_view"] = view
    return out
