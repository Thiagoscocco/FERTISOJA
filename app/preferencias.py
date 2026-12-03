from __future__ import annotations

import json
import os
from pathlib import Path

PASTA = Path(os.getenv("APPDATA") or Path.home() / ".config") / "FertiSoja"
ARQUIVO = PASTA / "preferencias.json"
PADRAO = {"tema": "System", "boas_vindas_vistas": False}


def carregar() -> dict:
    try:
        dados = json.loads(ARQUIVO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        dados = {}
    return {**PADRAO, **{chave: valor for chave, valor in dados.items() if chave in PADRAO}}


def salvar(preferencias: dict) -> None:
    try:
        PASTA.mkdir(parents=True, exist_ok=True)
        ARQUIVO.write_text(json.dumps(preferencias, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass
