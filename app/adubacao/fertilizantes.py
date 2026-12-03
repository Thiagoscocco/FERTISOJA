from __future__ import annotations

from dataclasses import dataclass, field

from app.util import normalizar


@dataclass(frozen=True)
class Fertilizante:
    codigo: str
    nome: str
    p2o5: float = 0.0
    k2o: float = 0.0
    s: float = 0.0
    mo: float = 0.0
    n: float = 0.0


@dataclass
class FertilizacaoResultado:
    produtos: list[tuple[str, float]]
    alertas: list[str]
    faltantes: dict[str, float] = field(default_factory=dict)


FOSFATADOS = {
    f.codigo: f
    for f in (
        Fertilizante("TSP", "Superfosfato Triplo (TSP)", p2o5=0.46),
        Fertilizante("SSP", "Superfosfato Simples (SSP)", p2o5=0.18, s=0.12),
        Fertilizante("MAP", "MAP", p2o5=0.52, n=0.11),
        Fertilizante("DAP", "DAP", p2o5=0.46, n=0.18),
    )
}
POTASSICOS = {
    f.codigo: f
    for f in (
        Fertilizante("KCl", "Cloreto de Potássio (KCl)", k2o=0.60),
        Fertilizante("K2SO4", "Sulfato de Potássio (K2SO4)", k2o=0.50, s=0.18),
    )
}
FOSFATADOS_CHOICES = tuple(f.nome for f in FOSFATADOS.values())
POTASSICOS_CHOICES = tuple(f.nome for f in POTASSICOS.values())

GESSO_PADRAO = Fertilizante("GESSO", "Gesso agrícola", s=0.17)
MOLIBDATO_PADRAO = Fertilizante("MOLIBDATO", "Molibdato de sódio (Mo)", mo=0.39)
COMPLEMENTO_P = FOSFATADOS["TSP"]
COMPLEMENTO_K = POTASSICOS["KCl"]


def _buscar_por_nome(nome: str | None, catalogo: dict[str, Fertilizante]) -> Fertilizante | None:
    if not nome:
        return None
    alvo = normalizar(nome)
    for fertilizante in catalogo.values():
        if fertilizante.nome == nome or normalizar(fertilizante.nome) == alvo:
            return fertilizante
    return None


def codigo_fosfatado(nome: str | None) -> str | None:
    fertilizante = _buscar_por_nome(nome, FOSFATADOS)
    return fertilizante.codigo if fertilizante else None


def codigo_potassico(nome: str | None) -> str | None:
    fertilizante = _buscar_por_nome(nome, POTASSICOS)
    return fertilizante.codigo if fertilizante else None


def _adicionar(produtos: list[tuple[str, float]], nome: str, quantidade: float) -> None:
    if quantidade > 1e-6:
        produtos.append((nome, quantidade))


def _complementar_s_mo(produtos: list[tuple[str, float]], s_req: float, mo_req: float) -> None:
    if s_req > 0:
        _adicionar(produtos, GESSO_PADRAO.nome, s_req / GESSO_PADRAO.s)
    if mo_req > 0:
        _adicionar(produtos, MOLIBDATO_PADRAO.nome, mo_req / MOLIBDATO_PADRAO.mo)


def _alerta_nitrogenio(fertilizante: Fertilizante) -> str | None:
    if fertilizante.n <= 0:
        return None
    return f"{fertilizante.nome} fornece nitrogênio; utilizar com cautela em soja."


def _requisitos(demanda: dict[str, float]) -> tuple[float, float, float, float]:
    return tuple(max(demanda.get(chave, 0.0), 0.0) for chave in ("P2O5", "K2O", "S", "Mo"))


def calcular_formulado(demanda: dict[str, float], grade: dict[str, float], nome_formulado: str) -> FertilizacaoResultado:
    produtos: list[tuple[str, float]] = []
    p_req, k_req, s_req, mo_req = _requisitos(demanda)
    p_frac = max(grade.get("P2O5", 0.0), 0.0) / 100.0
    k_frac = max(grade.get("K2O", 0.0), 0.0) / 100.0

    massas = []
    if p_req > 0 and p_frac > 0:
        massas.append(p_req / p_frac)
    if k_req > 0 and k_frac > 0:
        massas.append(k_req / k_frac)
    kg_formulado = min(massas) if massas else 0.0
    _adicionar(produtos, nome_formulado, kg_formulado)

    p_restante = max(p_req - kg_formulado * p_frac, 0.0)
    k_restante = max(k_req - kg_formulado * k_frac, 0.0)
    if p_restante > 0:
        _adicionar(produtos, COMPLEMENTO_P.nome, p_restante / COMPLEMENTO_P.p2o5)
    if k_restante > 0:
        _adicionar(produtos, COMPLEMENTO_K.nome, k_restante / COMPLEMENTO_K.k2o)
    _complementar_s_mo(produtos, s_req, mo_req)
    return FertilizacaoResultado(produtos=produtos, alertas=[])


def calcular_misto(
    demanda: dict[str, float],
    grade: dict[str, float],
    sacos_50kg: float,
    nome_formulado: str,
    modo_individual: str,
    fosfatado_codigo: str | None = None,
    potassico_codigo: str | None = None,
) -> FertilizacaoResultado:
    produtos: list[tuple[str, float]] = []
    alertas: list[str] = []

    sacos = max(sacos_50kg, 0.0)
    massa_formulado = sacos * 50.0
    p_aplicado = massa_formulado * max(grade.get("P2O5", 0.0), 0.0) / 100.0
    k_aplicado = massa_formulado * max(grade.get("K2O", 0.0), 0.0) / 100.0

    if massa_formulado > 0:
        sacos_desc = str(int(sacos)) if sacos.is_integer() else f"{sacos:.2f}".rstrip("0").rstrip(".")
        _adicionar(produtos, f"{nome_formulado} (sacos definidos: {sacos_desc} x 50 kg)", massa_formulado)

    restante = dict(demanda)
    restante["P2O5"] = max(demanda.get("P2O5", 0.0) - p_aplicado, 0.0)
    restante["K2O"] = max(demanda.get("K2O", 0.0) - k_aplicado, 0.0)

    if p_aplicado > demanda.get("P2O5", 0.0):
        alertas.append(f"O formulado excede o P2O5 em {p_aplicado - demanda.get('P2O5', 0.0):.2f} kg/ha.")
    if k_aplicado > demanda.get("K2O", 0.0):
        alertas.append(f"O formulado excede o K2O em {k_aplicado - demanda.get('K2O', 0.0):.2f} kg/ha.")

    if normalizar(modo_individual).startswith("escolha do software"):
        complemento = calcular_individual_software(restante)
    else:
        complemento = calcular_individual_usuario(restante, fosfatado_codigo, potassico_codigo)

    return FertilizacaoResultado(
        produtos=produtos + complemento.produtos,
        alertas=alertas + complemento.alertas,
        faltantes=complemento.faltantes,
    )


def _aplicar_individual(
    produtos: list[tuple[str, float]],
    requisito: float,
    fertilizante: Fertilizante,
    teor: float,
) -> float:
    kg = requisito / teor
    _adicionar(produtos, fertilizante.nome, kg)
    return kg * fertilizante.s


def calcular_individual_usuario(
    demanda: dict[str, float],
    fosfatado_codigo: str | None,
    potassico_codigo: str | None,
) -> FertilizacaoResultado:
    produtos: list[tuple[str, float]] = []
    alertas: list[str] = []
    faltantes: dict[str, float] = {}
    p_req, k_req, s_req, mo_req = _requisitos(demanda)

    fert_p = FOSFATADOS.get(fosfatado_codigo or "")
    if p_req > 0:
        if fert_p is None:
            faltantes["P2O5"] = p_req
            alertas.append("Selecione um fertilizante fosfatado para atender ao P2O5.")
        else:
            s_req = max(s_req - _aplicar_individual(produtos, p_req, fert_p, fert_p.p2o5), 0.0)
            alerta_n = _alerta_nitrogenio(fert_p)
            if alerta_n:
                alertas.append(alerta_n)
    elif fosfatado_codigo:
        alertas.append("Nenhuma necessidade de P2O5 foi identificada.")

    fert_k = POTASSICOS.get(potassico_codigo or "")
    if k_req > 0:
        if fert_k is None:
            faltantes["K2O"] = k_req
            alertas.append("Selecione um fertilizante potássico para atender ao K2O.")
        else:
            s_req = max(s_req - _aplicar_individual(produtos, k_req, fert_k, fert_k.k2o), 0.0)
    elif potassico_codigo:
        alertas.append("Nenhuma necessidade de K2O foi identificada.")

    _complementar_s_mo(produtos, s_req, mo_req)
    return FertilizacaoResultado(produtos=produtos, alertas=alertas, faltantes=faltantes)


def calcular_individual_software(demanda: dict[str, float]) -> FertilizacaoResultado:
    produtos: list[tuple[str, float]] = []
    alertas: list[str] = []
    p_req, k_req, s_req, mo_req = _requisitos(demanda)
    fosfatado = FOSFATADOS["SSP"] if (s_req > 0 and k_req == 0) else FOSFATADOS["TSP"]
    potassico = POTASSICOS["K2SO4"] if s_req > 0 else POTASSICOS["KCl"]

    if p_req > 0:
        s_req = max(s_req - _aplicar_individual(produtos, p_req, fosfatado, fosfatado.p2o5), 0.0)
        alerta_n = _alerta_nitrogenio(fosfatado)
        if alerta_n:
            alertas.append(alerta_n)
    if k_req > 0:
        s_req = max(s_req - _aplicar_individual(produtos, k_req, potassico, potassico.k2o), 0.0)

    _complementar_s_mo(produtos, s_req, mo_req)
    return FertilizacaoResultado(produtos=produtos, alertas=alertas, faltantes={})
