from __future__ import annotations

from app.adubacao.fertilizantes import GESSO_PADRAO, MOLIBDATO_PADRAO
from app.util import normalizar

SUPLEMENTOS = {GESSO_PADRAO.nome, MOLIBDATO_PADRAO.nome}
SACA_PESO_KG = 50.0
NOTA_SACAS = "Fertilizantes em sacas de 50 kg."


def formatar_numero(valor: float) -> str:
    absoluto = abs(valor)
    if absoluto >= 1000:
        return f"{valor:.0f}"
    if absoluto >= 100:
        return f"{valor:.1f}"
    if absoluto >= 1:
        return f"{valor:.2f}"
    return f"{valor:.3f}"


def formatar_massa(valor_kg: float, unidade: str, por_area: bool) -> str:
    unidade = (unidade or "kg").lower()
    if unidade.startswith("saca"):
        return f"{valor_kg / SACA_PESO_KG:.1f} sacas{'/ha' if por_area else ''}"
    elif unidade == "t":
        numero, sufixo = valor_kg / 1000.0, "t"
    else:
        numero, sufixo = valor_kg, "kg"
    return f"{formatar_numero(numero)} {sufixo}{'/ha' if por_area else ''}"


def _formatar_calcario(valor_kg: float, unidade: str, por_area: bool) -> str:
    unidade = (unidade or "kg").lower()
    if unidade.startswith("saca"):
        unidade = "t"
    elif unidade not in {"kg", "t"}:
        unidade = "kg"
    return formatar_massa(valor_kg, unidade, por_area)


def _formatar_molibdenio(valor_kg: float, por_area: bool) -> str:
    return f"{formatar_numero(valor_kg * 1000.0)} g{'/ha' if por_area else ''}"


def _fertilizantes(sessao) -> dict:
    resultado = sessao.fertilizacao
    produtos = list(resultado.produtos) if resultado is not None else []
    return {
        "produtos": produtos,
        "suplementos": [(nome, qtd) for nome, qtd in produtos if nome in SUPLEMENTOS],
        "alertas": list(getattr(resultado, "alertas", []) or []),
        "faltantes": dict(getattr(resultado, "faltantes", {}) or {}),
        "modo": sessao.modo_fertilizacao,
        "submodo": sessao.submodo,
    }


def coletar_dados(sessao) -> tuple[dict, dict, float]:
    calcario = sessao.calagem_resultado
    if getattr(sessao, "ignorar_calagem", False):
        calcario = {**calcario, "dose_t_ha": 0.0, "kg_ha": 0.0, "kg_total": 0.0, "ignorada": True}
    return calcario, _fertilizantes(sessao), sessao.area


def _formatar_gesso(valor_kg: float, unidade: str, por_area: bool) -> str:
    if not (unidade or "").lower().startswith("saca"):
        return formatar_massa(valor_kg, unidade, por_area)
    sufixo = "/ha" if por_area else ""
    return f"{formatar_numero(valor_kg)} kg{sufixo} ({formatar_numero(valor_kg / 1000.0)} t{sufixo})"


def formatar_produto(nome: str, valor_kg: float, unidade: str, por_area: bool) -> str:
    if nome == MOLIBDATO_PADRAO.nome:
        return _formatar_molibdenio(valor_kg, por_area)
    if nome == GESSO_PADRAO.nome:
        return _formatar_gesso(valor_kg, unidade, por_area)
    return formatar_massa(valor_kg, unidade, por_area)


def _itens(calcario: dict, fertilizantes: dict, unidade: str, por_area: bool, fator: float) -> list[tuple[str, str]]:
    itens = []
    if not calcario.get("ignorada"):
        chave_calcario = "kg_ha" if por_area else "kg_total"
        itens.append(("Calcário", _formatar_calcario(float(calcario.get(chave_calcario, 0.0)), unidade, por_area)))
    for nome, quantidade in fertilizantes.get("produtos", []):
        itens.append((nome, formatar_produto(nome, float(quantidade) * fator, unidade, por_area)))
    return itens


def itens_por_hectare(calcario: dict, fertilizantes: dict, unidade: str) -> list[tuple[str, str]]:
    return _itens(calcario, fertilizantes, unidade, True, 1.0)


def itens_area_total(calcario: dict, fertilizantes: dict, unidade: str, area: float) -> list[tuple[str, str]]:
    return _itens(calcario, fertilizantes, unidade, False, max(area, 0.0))


def texto_calcario(calcario: dict) -> str:
    if calcario.get("ignorada"):
        return "Calagem desconsiderada pelo usuário: o calcário não entra nesta recomendação."
    partes = [str(calcario.get(chave, "")).strip() for chave in ("modo", "epoca", "tipo", "tecnica")]
    partes = [parte for parte in partes if parte]
    if not partes:
        return "Calcule a recomendação de calagem para visualizar orientações específicas."
    return "\n".join(partes)


def texto_fertilizantes(fertilizantes: dict, area: float) -> str:
    partes = []
    modo = normalizar(fertilizantes.get("modo"))
    submodo = normalizar(fertilizantes.get("submodo"))
    if modo.startswith("fertilizantes form"):
        partes.append("Formulado selecionado com complementos calculados automaticamente.")
    elif submodo.startswith("escolha do usuario"):
        partes.append("Fertilizantes individuais definidos pelo usuário.")
    elif modo:
        partes.append("Aplicando fertilizantes individuais sugeridos pelo software.")

    partes.extend(fertilizantes.get("alertas", []) or [])
    for nutriente, restante in (fertilizantes.get("faltantes", {}) or {}).items():
        partes.append(f"Atenção: {nutriente} não atendido ({formatar_numero(float(restante))} kg/ha).")
    for nome, qtd in fertilizantes.get("suplementos", []) or []:
        if nome == MOLIBDATO_PADRAO.nome:
            partes.append(f"Incluir {nome}: {formatar_numero(qtd * 1000)} g/ha.")
        else:
            partes.append(f"Incluir {nome}: {formatar_numero(qtd)} kg/ha.")
    if area <= 0:
        partes.append("Informe a área total na aba de dados para calcular quantidades totais.")

    if not partes:
        return "Calcule a adubação e configure os fertilizantes para visualizar recomendações."
    return "\n".join(partes)
