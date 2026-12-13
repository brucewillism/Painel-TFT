"""Explicações em português para DTCs OBD-II genéricos (P0xxx), sem internet."""

from __future__ import annotations

# Códigos genéricos SAE J2012 mais comuns em carros flex/gasolina.
CODES: dict[str, str] = {
    "P0100": "Sensor de fluxo de ar (MAF) — circuito",
    "P0101": "Sensor MAF fora da faixa esperada",
    "P0102": "Sensor MAF — sinal baixo",
    "P0103": "Sensor MAF — sinal alto",
    "P0106": "Sensor MAP fora da faixa",
    "P0107": "Sensor MAP — sinal baixo",
    "P0108": "Sensor MAP — sinal alto",
    "P0110": "Sensor de temperatura do ar (IAT) — circuito",
    "P0112": "Sensor IAT — sinal baixo",
    "P0113": "Sensor IAT — sinal alto",
    "P0115": "Sensor de temperatura do motor — circuito",
    "P0117": "Sensor de temperatura do motor — sinal baixo",
    "P0118": "Sensor de temperatura do motor — sinal alto",
    "P0120": "Sensor do acelerador/pedal — circuito",
    "P0121": "Sensor do acelerador fora da faixa",
    "P0122": "Sensor do acelerador — sinal baixo",
    "P0123": "Sensor do acelerador — sinal alto",
    "P0128": "Termostato: o motor não chega na temperatura",
    "P0130": "Sonda lambda B1S1 — circuito",
    "P0133": "Sonda lambda B1S1 resposta lenta",
    "P0134": "Sonda lambda B1S1 sem atividade",
    "P0135": "Aquecedor da sonda lambda B1S1",
    "P0171": "Mistura pobre (banco 1)",
    "P0172": "Mistura rica (banco 1)",
    "P0174": "Mistura pobre (banco 2)",
    "P0175": "Mistura rica (banco 2)",
    "P0200": "Circuito dos injetores",
    "P0201": "Injetor do cilindro 1",
    "P0202": "Injetor do cilindro 2",
    "P0203": "Injetor do cilindro 3",
    "P0204": "Injetor do cilindro 4",
    "P0300": "Falhas de ignição em vários cilindros",
    "P0301": "Falha de ignição no cilindro 1",
    "P0302": "Falha de ignição no cilindro 2",
    "P0303": "Falha de ignição no cilindro 3",
    "P0304": "Falha de ignição no cilindro 4",
    "P0325": "Sensor de detonação — circuito",
    "P0335": "Sensor de rotação (CKP) — circuito",
    "P0340": "Sensor de fase (CMP) — circuito",
    "P0400": "Recirculação de gases (EGR) — fluxo",
    "P0401": "EGR — fluxo insuficiente",
    "P0420": "Catalisador abaixo da eficiência (banco 1)",
    "P0430": "Catalisador abaixo da eficiência (banco 2)",
    "P0440": "Sistema de vapor de combustível (EVAP)",
    "P0442": "Vazamento pequeno no EVAP/canister",
    "P0455": "Vazamento grande no EVAP",
    "P0456": "Vazamento muito pequeno no EVAP",
    "P0460": "Sensor do nível de combustível",
    "P0480": "Ventoinha do radiador — circuito",
    "P0500": "Sensor de velocidade do veículo",
    "P0505": "Controle da marcha lenta",
    "P0507": "Marcha lenta acima do esperado",
    "P0562": "Tensão do sistema baixa",
    "P0563": "Tensão do sistema alta",
    "P0600": "Falha de comunicação da ECU",
    "P0700": "Avaria na transmissão (peça leitura da TCM)",
    "P0715": "Sensor de rotação da transmissão",
    "P0720": "Sensor de velocidade de saída da transmissão",
    "P0741": "Embreagem do conversor de torque",
}

_GROUP = {
    "0": "medição de ar e combustível",
    "1": "medição de ar e combustível",
    "2": "injetores",
    "3": "ignição ou falha de combustão",
    "4": "emissões e catalisador",
    "5": "marcha lenta ou velocidade",
    "6": "computador do motor",
    "7": "transmissão",
    "8": "transmissão",
    "9": "transmissão",
}


def explain(code: str | None) -> str:
    """Frase curta em português. Códigos fora da tabela ganham uma pista pelo grupo SAE."""
    raw = (code or "").strip().upper()
    if raw in CODES:
        return CODES[raw]
    if len(raw) == 5 and raw[0] == "P" and raw[1:].isdigit():
        kind = _GROUP.get(raw[2], "sistema do motor")
        return f"Código genérico de {kind} ({raw}). Confira com o scanner antes de apagar."
    if raw:
        return f"Código {raw} sem texto local. A ECU pode detalhar no scanner."
    return "Código desconhecido"


def enrich(items: list[dict] | None) -> list[dict]:
    out: list[dict] = []
    for item in items or []:
        row = dict(item)
        code = str(row.get("code") or "")
        desc = str(row.get("description") or "").strip()
        if not desc or desc.lower() in {"unknown", "desconhecido"}:
            row["description"] = explain(code)
        row["code"] = code.upper()
        row["status"] = row.get("status") or "stored"
        out.append(row)
    return out
