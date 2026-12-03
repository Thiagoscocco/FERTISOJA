from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from app.analise.diagnostico import S_CRITICO_SOJA
from app.util import normalizar

NIVEIS_SOLO = ("muito baixo", "baixo", "medio", "alto", "muito alto")
K2O_MAX_LINHA = 80.0
S_DOSE_KG_HA = 20.0
MO_G_HA_SEMENTE = 20.0
CO_G_HA_MAX = 3.0

# Tabela 6.1.1: correção total (kg/ha).
CORRECAO_TOTAL = {
    "muito baixo": {"P2O5": 160.0, "K2O": 120.0},
    "baixo": {"P2O5": 80.0, "K2O": 60.0},
    "medio": {"P2O5": 40.0, "K2O": 30.0},
}

# Parcelas 2/3 e 1/3 da correção, como arredondadas na tabela da soja (item 6.1.18).
CORRECAO_GRADUAL = {
    ("muito baixo", "P2O5"): (110.0, 50.0),
    ("baixo", "P2O5"): (50.0, 30.0),
    ("muito baixo", "K2O"): (80.0, 40.0),
    ("baixo", "K2O"): (40.0, 20.0),
}


@dataclass
class EntradaSoja:
    p_class: str
    k_class: str
    produtividade: float
    cultivo: int = 1
    argila_pct: Optional[float] = None
    ctc: Optional[float] = None
    teor_s_mg_dm3: Optional[float] = None
    ph_agua: Optional[float] = None
    correcao_gradual: bool = False


@dataclass
class ResultadoAdubacao:
    totais: dict[str, float]
    manutencao: dict[str, float]
    reposicao: dict[str, float]
    classe_p: str
    classe_k: str


def nivel(texto: str) -> str:
    normalizado = normalizar(texto)
    return normalizado if normalizado in NIVEIS_SOLO else "medio"


def manutencao(produtividade: float) -> dict[str, float]:
    extra = max(0.0, produtividade - 3.0)
    return {"P2O5": 45.0 + 15.0 * extra, "K2O": 75.0 + 25.0 * extra}


def reposicao(produtividade: float) -> dict[str, float]:
    return {"P2O5": 14.0 * produtividade, "K2O": 20.0 * produtividade}


def solo_restringe_correcao_total(argila_pct: Optional[float], ctc: Optional[float]) -> bool:
    return (argila_pct is not None and argila_pct < 20.0) or (ctc is not None and ctc < 7.5)


def _arredondar(valor: float) -> float:
    return round(valor / 5.0) * 5.0


def _dose(nutriente: str, nivel_solo: str, man: float, rep: float, cultivo: int, gradual: bool) -> float:
    primeiro = cultivo == 1
    if nivel_solo in ("muito baixo", "baixo"):
        if gradual:
            parcela_1, parcela_2 = CORRECAO_GRADUAL[(nivel_solo, nutriente)]
            return (parcela_1 if primeiro else parcela_2) + man
        return CORRECAO_TOTAL[nivel_solo][nutriente] + man if primeiro else man
    if nivel_solo == "medio":
        return CORRECAO_TOTAL["medio"][nutriente] + man if primeiro else man
    if nivel_solo == "alto":
        return man
    return 0.0 if primeiro else min(man, rep)


def recomendar_adubacao_soja(entrada: EntradaSoja) -> ResultadoAdubacao:
    classe_p = nivel(entrada.p_class)
    classe_k = nivel(entrada.k_class)
    man = manutencao(entrada.produtividade)
    rep = reposicao(entrada.produtividade)

    p_total = _dose("P2O5", classe_p, man["P2O5"], rep["P2O5"], entrada.cultivo, entrada.correcao_gradual)
    k_total = _dose("K2O", classe_k, man["K2O"], rep["K2O"], entrada.cultivo, entrada.correcao_gradual)
    k_linha = min(k_total, K2O_MAX_LINHA)

    teor_s = entrada.teor_s_mg_dm3
    totais = {
        "P2O5_total": _arredondar(p_total),
        "K2O_total": _arredondar(k_total),
        "K2O_linha": _arredondar(k_linha),
        "K2O_lanco": _arredondar(max(0.0, k_total - k_linha)),
        "S_SO4": S_DOSE_KG_HA if (teor_s is not None and teor_s < S_CRITICO_SOJA) else 0.0,
        "Mo_g_ha": MO_G_HA_SEMENTE if (entrada.ph_agua is not None and entrada.ph_agua < 5.5) else 0.0,
    }
    return ResultadoAdubacao(totais=totais, manutencao=man, reposicao=rep, classe_p=classe_p, classe_k=classe_k)
