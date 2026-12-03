from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

# Tabela 5.2: índice SMP e necessidade de calcário (t/ha, PRNT 100%) para pH 5,5 / 6,0 / 6,5.
TABELA_SMP = (
    (4.4, 15.0, 21.0, 29.0), (4.5, 12.5, 17.3, 24.0), (4.6, 10.9, 15.1, 20.0), (4.7, 9.6, 13.3, 17.5),
    (4.8, 8.5, 11.9, 15.7), (4.9, 7.7, 10.7, 14.2), (5.0, 6.6, 9.9, 13.3), (5.1, 6.0, 9.1, 12.3),
    (5.2, 5.3, 8.3, 11.3), (5.3, 4.8, 7.5, 10.4), (5.4, 4.2, 6.8, 9.5), (5.5, 3.7, 6.1, 8.6),
    (5.6, 3.2, 5.4, 7.8), (5.7, 2.8, 4.8, 7.0), (5.8, 2.3, 4.2, 6.3), (5.9, 2.0, 3.7, 5.6),
    (6.0, 1.6, 3.2, 4.9), (6.1, 1.3, 2.7, 4.3), (6.2, 1.0, 2.2, 3.7), (6.3, 0.8, 1.8, 3.1),
    (6.4, 0.6, 1.4, 2.6), (6.5, 0.4, 1.1, 2.1), (6.6, 0.2, 0.8, 1.6), (6.7, 0.0, 0.5, 1.2),
    (6.8, 0.0, 0.3, 0.8), (6.9, 0.0, 0.2, 0.5), (7.0, 0.0, 0.0, 0.2), (7.1, 0.0, 0.0, 0.0),
)
COLUNA_PH = {5.5: 1, 6.0: 2, 6.5: 3}
V_ALVO = {5.5: 65.0, 6.0: 75.0, 6.5: 85.0}
POLINOMIO = {
    5.5: (-0.653, 0.480, 1.937),
    6.0: (-0.516, 0.805, 2.435),
    6.5: (-0.122, 1.193, 2.713),
}

# Tabela 5.3 (culturas de grãos).
PH_DECISAO = 5.5
V_DISPENSA_PD = 65.0
AL_DISPENSA_PD = 10.0
AL_RESTRICAO = 30.0
SMP_BAIXO_TAMPAO = 6.3
LIMITE_SUPERFICIAL_T_HA = 5.0
MG_BAIXO = 1.0

SISTEMA_CONVENCIONAL = "Convencional"
SISTEMA_IMPLANTACAO = "Implantação do PD"
SISTEMA_PD_SEM = "PD consolidado (sem restrições em 10-20 cm)"
SISTEMA_PD_COM = "PD consolidado (com restrições em 10-20 cm)"
SISTEMAS = [SISTEMA_CONVENCIONAL, SISTEMA_IMPLANTACAO, SISTEMA_PD_SEM, SISTEMA_PD_COM]

PROFUNDIDADE_POR_SISTEMA = {
    SISTEMA_CONVENCIONAL: "0-20 cm",
    SISTEMA_IMPLANTACAO: "0-20 cm",
    SISTEMA_PD_SEM: "0-10 cm",
    SISTEMA_PD_COM: "0-10 e 10-20 cm (separadas)",
}

EPOCA_INCORPORADO = "Aplicar e incorporar na camada de 0-20 cm, preferencialmente antes dos cultivos de inverno."
EPOCA_SUPERFICIAL = "Aplicar em superfície, sem incorporação."
MONITORAMENTO = "Repetir a análise na próxima safra para monitoramento."


@dataclass
class ParametrosCalagem:
    sistema: str
    ph_alvo: float
    ph_agua: Optional[float]
    smp: Optional[float]
    smp_10_20: Optional[float]
    argila: Optional[float]
    mo: Optional[float]
    ctc: Optional[float]
    mg: Optional[float]
    v_pct: Optional[float]
    al_pct: Optional[float]
    al_trocavel: Optional[float]
    prnt: Optional[float]


@dataclass
class ResultadoCalagem:
    necessaria: bool
    metodo: str
    tecnica: str
    dose_prnt100: float = 0.0
    dose_ajustada: float = 0.0
    modo: str = ""
    epoca: str = ""
    tipo: str = ""


def dose_smp(smp: float, ph_alvo: float) -> float:
    coluna = COLUNA_PH[ph_alvo]
    if smp <= TABELA_SMP[0][0]:
        return TABELA_SMP[0][coluna]
    for baixo, alto in zip(TABELA_SMP, TABELA_SMP[1:]):
        if baixo[0] <= smp <= alto[0]:
            fracao = (smp - baixo[0]) / (alto[0] - baixo[0])
            return baixo[coluna] + fracao * (alto[coluna] - baixo[coluna])
    return TABELA_SMP[-1][coluna]


def v_alvo(ph_alvo: float, ctc: Optional[float] = None) -> float:
    # O Manual indica V% cerca de 5 pontos menor com CTC < 7,5 e maior com CTC > 15.
    alvo = V_ALVO[ph_alvo]
    if ctc is not None:
        if ctc < 7.5:
            alvo -= 5.0
        elif ctc > 15.0:
            alvo += 5.0
    return alvo


def dose_v(ctc: float, v_atual: float, ph_alvo: float) -> float:
    return (v_alvo(ph_alvo, ctc) - v_atual) / 100.0 * ctc


def dose_polinomial(mo: float, al: float, ph_alvo: float) -> float:
    a, b, c = POLINOMIO[ph_alvo]
    return a + b * mo + c * al


def validar(p: ParametrosCalagem) -> None:
    if p.ph_agua is None:
        raise ValueError("Informe o pH em água na aba de dados da análise.")
    if p.prnt is None or p.prnt <= 0:
        raise ValueError("Informe o PRNT do corretivo.")


def smp_utilizado(p: ParametrosCalagem) -> Optional[float]:
    if p.sistema == SISTEMA_PD_COM and p.smp is not None and p.smp_10_20 is not None:
        return (p.smp + p.smp_10_20) / 2.0
    return p.smp


def doses_por_metodo(p: ParametrosCalagem) -> dict[str, float]:
    doses = {}
    smp = smp_utilizado(p)
    if smp is not None:
        doses["SMP"] = max(0.0, dose_smp(smp, p.ph_alvo))
    if p.ctc is not None and p.v_pct is not None:
        doses["V%"] = max(0.0, dose_v(p.ctc, p.v_pct, p.ph_alvo))
    if p.mo is not None and p.al_trocavel is not None:
        doses["Polinomial"] = max(0.0, dose_polinomial(p.mo, p.al_trocavel, p.ph_alvo))
    return doses


def _sem_necessidade(motivo: str) -> ResultadoCalagem:
    return ResultadoCalagem(necessaria=False, metodo="sem necessidade", tecnica=f"{motivo} {MONITORAMENTO}")


def _motivo_dispensa(p: ParametrosCalagem) -> Optional[str]:
    if p.ph_agua >= PH_DECISAO:
        return f"pH em água {p.ph_agua:.1f} ≥ 5,5: calagem não indicada."
    if p.sistema == SISTEMA_PD_SEM and p.v_pct is not None and p.al_pct is not None:
        if p.v_pct >= V_DISPENSA_PD and p.al_pct < AL_DISPENSA_PD:
            return (
                f"PD consolidado com V = {p.v_pct:.0f}% (≥ 65%) e saturação por Al = {p.al_pct:.0f}% (< 10%): "
                "calagem não indicada."
            )
    if p.sistema == SISTEMA_PD_COM:
        if p.al_pct is None:
            raise ValueError("Para PD consolidado com restrições, informe a saturação por Al (%) da camada de 10-20 cm.")
        if p.al_pct < AL_RESTRICAO:
            return (
                f"Saturação por Al na camada de 10-20 cm = {p.al_pct:.0f}% (< 30%): incorporação não indicada. "
                "Avaliar a camada de 0-10 cm pelo critério do PD consolidado sem restrições."
            )
    return None


def recomendar_calagem(p: ParametrosCalagem, doses: dict[str, float]) -> ResultadoCalagem:
    motivo = _motivo_dispensa(p)
    if motivo:
        return _sem_necessidade(motivo)
    if not doses:
        raise ValueError("Forneça o índice SMP, ou V% com CTC, ou MO e Al trocável para calcular a dose.")

    smp = smp_utilizado(p)
    baixo_tampao = (smp is not None and smp > SMP_BAIXO_TAMPAO) or (p.argila is not None and p.argila < 20.0)
    if baixo_tampao and "Polinomial" in doses:
        metodo, dose = "Equação polinomial (solo de baixo poder tampão)", doses["Polinomial"]
    elif "SMP" in doses:
        metodo, dose = "Tabela SMP", doses["SMP"]
    elif "V%" in doses:
        metodo, dose = "Saturação por bases (V%)", doses["V%"]
    else:
        metodo, dose = next(iter(doses.items()))
    dose = max(0.0, dose)

    notas = []
    if baixo_tampao and "Polinomial" not in doses:
        notas.append(
            "Solo de baixo poder tampão: o SMP pode subestimar a dose. Informe MO e Al trocável "
            "para usar a equação polinomial do Manual."
        )
    if p.sistema == SISTEMA_PD_SEM:
        modo, epoca = "Superficial", EPOCA_SUPERFICIAL
        dose *= 0.25
        if dose > LIMITE_SUPERFICIAL_T_HA:
            notas.append("Dose superficial limitada a 5 t/ha (PRNT 100%).")
        dose = min(dose, LIMITE_SUPERFICIAL_T_HA)
        metodo += " (¼ da dose)"
    else:
        modo, epoca = "Incorporado", EPOCA_INCORPORADO
        notas.append("Se P e K estiverem abaixo do teor crítico, aproveitar a mobilização do solo para a adubação de correção.")
        if p.sistema == SISTEMA_PD_COM:
            if p.smp_10_20 is None:
                notas.append("Informe o SMP da camada de 10-20 cm para usar a média das duas camadas (Manual).")
            else:
                notas.append(f"Dose pelo SMP médio das camadas 0-10 e 10-20 cm ({smp:.2f}).")
    if p.ph_alvo != 6.0:
        notas.append("Atenção: para soja o Manual usa pH de referência 6,0.")
    notas.append("Repetir a análise na próxima safra para verificar a correção da acidez.")

    tipo = "Preferir calcário dolomítico" if (p.mg is not None and p.mg < MG_BAIXO) else "Calcítico ou dolomítico"
    return ResultadoCalagem(
        necessaria=True,
        metodo=metodo,
        tecnica="\n".join(notas),
        dose_prnt100=dose,
        dose_ajustada=dose * (100.0 / p.prnt),
        modo=modo,
        epoca=epoca,
        tipo=tipo,
    )
