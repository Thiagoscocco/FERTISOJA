from __future__ import annotations

from typing import Optional

from app.util import normalizar, parse_float

PH_BAIXO_ALERTA = 5.5
PH_ALTO_ALERTA = 6.5
S_CRITICO_SOJA = 10.0

NIVEIS = ("Muito baixo", "Baixo", "Medio", "Alto", "Muito alto")

# Tabela 6.4 (grupo 2, grãos): limites superiores de Muito baixo a Alto, por classe de argila.
LIMITES_P = {
    1: (3.0, 6.0, 9.0, 18.0),
    2: (4.0, 8.0, 12.0, 24.0),
    3: (6.0, 12.0, 18.0, 36.0),
    4: (10.0, 20.0, 30.0, 60.0),
}

# Tabela 6.9 (grupo 2, grãos): limites superiores de Muito baixo a Alto, por classe de CTC pH 7.
LIMITES_K = {
    "Baixa": (20, 40, 60, 120),
    "Media": (30, 60, 90, 180),
    "Alta": (40, 80, 120, 240),
    "Muito alta": (45, 90, 135, 270),
}

PROB_RESPOSTA = {
    "Muito baixo": "Muito alta",
    "Baixo": "Alta",
    "Medio": "Media",
    "Alto": "Baixa",
    "Muito alto": "Baixa",
}

CLASSE_SOLO_ARGILA = {1: "muito argilosa", 2: "argilosa", 3: "média", 4: "arenosa"}

ROTULOS = {
    "muito baixo": "Muito baixo",
    "baixo": "Baixo",
    "medio": "Médio",
    "alto": "Alto",
    "muito alto": "Muito alto",
    "baixa": "Baixa",
    "media": "Média",
    "alta": "Alta",
    "muito alta": "Muito alta",
}

CAMPOS_DIAGNOSTICO = {
    "pH_H2O": "ph (",
    "argila_percent": "argila",
    "CTC_pH7": "ctc",
    "MO_percent": "m.o",
    "P_mg_dm3": "p (mg",
    "K_mg_dm3": "k (mg",
    "Ca_cmolc_dm3": "ca (cmol",
    "Mg_cmolc_dm3": "mg (cmol",
    "S_mg_dm3": "s (mg",
    "Cu_mg_dm3": "cu (mg",
    "Zn_mg_dm3": "zn (mg",
    "B_mg_dm3": "b (mg",
    "Mn_mg_dm3": "mn (mg",
}


def entradas_diagnostico(entradas: dict) -> dict[str, Optional[float]]:
    def buscar(prefixo: str):
        for chave, valor in entradas.items():
            if normalizar(chave).startswith(prefixo):
                return valor
        return None

    return {campo: parse_float(buscar(prefixo)) for campo, prefixo in CAMPOS_DIAGNOSTICO.items()}


def classificar_classe_argila(argila: Optional[float]) -> int:
    if argila is None:
        return 0
    if argila > 60:
        return 1
    if argila > 40:
        return 2
    if argila > 20:
        return 3
    return 4


def classificar_mo(mo: Optional[float]) -> str:
    if mo is None:
        return ""
    if mo <= 2.5:
        return "Baixo"
    if mo <= 5.0:
        return "Medio"
    return "Alto"


def classificar_ctc(ctc: Optional[float]) -> str:
    if ctc is None:
        return ""
    if ctc <= 7.5:
        return "Baixa"
    if ctc <= 15.0:
        return "Media"
    if ctc <= 30.0:
        return "Alta"
    return "Muito alta"


def _nivel_por_limites(valor: float, limites) -> str:
    for rotulo, limite in zip(NIVEIS, limites):
        if valor <= limite:
            return rotulo
    return "Muito alto"


def classificar_p(p: Optional[float], argila: Optional[float]) -> str:
    if p is None or argila is None:
        return ""
    return _nivel_por_limites(p, LIMITES_P[classificar_classe_argila(argila)])


def classificar_k(k: Optional[float], ctc: Optional[float]) -> str:
    if k is None or ctc is None:
        return ""
    return _nivel_por_limites(k, LIMITES_K[classificar_ctc(ctc)])


def _tres_faixas(valor: Optional[float], lim_baixo: float, lim_medio: float) -> str:
    if valor is None:
        return ""
    if valor < lim_baixo:
        return "Baixo"
    if valor <= lim_medio:
        return "Medio"
    return "Alto"


def classificar_ca(ca: Optional[float]) -> str:
    return _tres_faixas(ca, 2.0, 4.0)


def classificar_mg(mg: Optional[float]) -> str:
    return _tres_faixas(mg, 0.5, 1.0)


def classificar_s(s: Optional[float]) -> str:
    # Tabela 6.11, nota (1): leguminosas exigem teor de S maior que 10 mg/dm3.
    if s is None:
        return ""
    if s < 2.0:
        return "Baixo"
    if s < S_CRITICO_SOJA:
        return "Medio"
    return "Alto"


def classificar_cu(cu: Optional[float]) -> str:
    return _tres_faixas(cu, 0.2, 0.4)


def classificar_zn(zn: Optional[float]) -> str:
    return _tres_faixas(zn, 0.2, 0.5)


def classificar_b(b: Optional[float]) -> str:
    if b is None:
        return ""
    if b <= 0.1:
        return "Baixo"
    if b <= 0.3:
        return "Medio"
    return "Alto"


def classificar_mn(mn: Optional[float]) -> str:
    return _tres_faixas(mn, 2.5, 5.0)


def alertas_micros(ph: Optional[float], mo: Optional[float], argila: Optional[float]) -> list[str]:
    alertas = []
    if mo is not None and mo < 2.0 and argila is not None and argila < 20:
        alertas.append("MATÉRIA ORGÃNICA BAIXA: atenção para B em solos arenosos")
    if ph is not None and ph < PH_BAIXO_ALERTA:
        alertas.append("PH BAIXO: risco de deficiência de Mo e B")
    if ph is not None and ph > PH_ALTO_ALERTA:
        alertas.append("PH ALTO: risco de deficiência de Zn, Cu, Fe e Mn")
    return alertas


def diagnosticar_soja(dados: dict[str, Optional[float]]) -> dict:
    classe_p = classificar_p(dados.get("P_mg_dm3"), dados.get("argila_percent"))
    classe_k = classificar_k(dados.get("K_mg_dm3"), dados.get("CTC_pH7"))
    return {
        "P": {"classe": classe_p, "prob_resposta": PROB_RESPOSTA.get(classe_p, "")},
        "K": {"classe": classe_k, "prob_resposta": PROB_RESPOSTA.get(classe_k, "")},
        "alertas": alertas_micros(dados.get("pH_H2O"), dados.get("MO_percent"), dados.get("argila_percent")),
    }


def _rotulo(classe: str) -> str:
    if not classe:
        return "-"
    return ROTULOS.get(classe.strip().lower(), classe)


def classificacoes_exibicao(dados: dict[str, Optional[float]]) -> dict[str, str]:
    argila = dados.get("argila_percent")
    ctc = dados.get("CTC_pH7")
    classe_argila = classificar_classe_argila(argila)
    return {
        "Classe do teor de Argila": f"Classe {classe_argila} ({CLASSE_SOLO_ARGILA.get(classe_argila, '')})",
        "CTC": _rotulo(classificar_ctc(ctc)),
        "M.O.": _rotulo(classificar_mo(dados.get("MO_percent"))),
        "Fósforo (P)": _rotulo(classificar_p(dados.get("P_mg_dm3"), argila)),
        "Potássio (K)": _rotulo(classificar_k(dados.get("K_mg_dm3"), ctc)),
        "Cálcio (Ca)": _rotulo(classificar_ca(dados.get("Ca_cmolc_dm3"))),
        "Magnésio (Mg)": _rotulo(classificar_mg(dados.get("Mg_cmolc_dm3"))),
        "Enxofre (S)": _rotulo(classificar_s(dados.get("S_mg_dm3"))),
        "Zinco (Zn)": _rotulo(classificar_zn(dados.get("Zn_mg_dm3"))),
        "Cobre (Cu)": _rotulo(classificar_cu(dados.get("Cu_mg_dm3"))),
        "Boro (B)": _rotulo(classificar_b(dados.get("B_mg_dm3"))),
        "Manganês (Mn)": _rotulo(classificar_mn(dados.get("Mn_mg_dm3"))),
    }
