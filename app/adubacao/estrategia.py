from __future__ import annotations

from dataclasses import dataclass, replace

from app.adubacao.recomendacao import (
    CO_G_HA_MAX,
    K2O_MAX_LINHA,
    EntradaSoja,
    ResultadoAdubacao,
    recomendar_adubacao_soja,
    solo_restringe_correcao_total,
)
from app.util import normalizar

ROTULO_NIVEL = {
    "muito baixo": "Muito baixo",
    "baixo": "Baixo",
    "medio": "Médio",
    "alto": "Alto",
    "muito alto": "Muito alto",
}


@dataclass
class Estrategia:
    resultado: ResultadoAdubacao
    texto_p: str
    texto_k: str
    mensagens: list[str]


def _kg(valor: float) -> str:
    return f"{valor:.1f} kg/ha"


def _nivel_txt(classe: str) -> str:
    return ROTULO_NIVEL.get(classe, classe or "-")


def _mensagens_manutencao(resultado: ResultadoAdubacao) -> list[str]:
    mensagens = [
        "Considerar perdas de 20 a 30% em plantio direto e de 20 a 50% no sistema convencional.",
        'Utilizar em todos os níveis de fertilidade, exceto no "Muito alto", onde a aplicação pode variar de zero até a dose de manutenção.',
        "Ajustar doses em ±10 kg/ha conforme a fórmula comercial disponível.",
    ]
    for nome, classe in (("P", resultado.classe_p), ("K", resultado.classe_k)):
        if classe in {"muito baixo", "baixo", "medio"}:
            mensagens.append(
                f"ATENÇÃO: {nome} está no nível {_nivel_txt(classe)}; a manutenção não eleva o teor do solo. "
                "O Manual indica adubação de correção neste nível."
            )
    return mensagens


def _mensagens_reposicao(resultado: ResultadoAdubacao) -> list[str]:
    mensagens = [
        "Reposição = exportação pelos grãos (soja: 14 kg de P₂O₅ e 20 kg de K₂O por tonelada).",
        "Após dois cultivos, reamostrar o solo para acompanhar a evolução dos teores.",
    ]
    for nome, classe in (("P", resultado.classe_p), ("K", resultado.classe_k)):
        if classe != "muito alto":
            mensagens.append(
                'ATENÇÃO: o Manual prevê a reposição apenas para o nível "Muito alto"; '
                f"{nome} está no nível {_nivel_txt(classe)}."
            )
    return mensagens


def _estrategia_correcao(entrada: EntradaSoja, resultado: ResultadoAdubacao) -> tuple[str, str, list[str]]:
    totais = resultado.totais
    if entrada.correcao_gradual:
        cultivo_1 = recomendar_adubacao_soja(replace(entrada, cultivo=1)).totais
        cultivo_2 = recomendar_adubacao_soja(replace(entrada, cultivo=2)).totais
        texto_p = f"1º cultivo: {_kg(cultivo_1['P2O5_total'])}\n2º cultivo: {_kg(cultivo_2['P2O5_total'])}"
        texto_k = f"1º cultivo: {_kg(cultivo_1['K2O_total'])}\n2º cultivo: {_kg(cultivo_2['K2O_total'])}"
        mensagens = [
            "Correção gradual: 2/3 da correção + manutenção no 1º cultivo e 1/3 da correção + manutenção "
            "no 2º cultivo (níveis Muito baixo e Baixo).",
        ]
        if "medio" in (resultado.classe_p, resultado.classe_k):
            mensagens.append("Nível Médio: a correção não é parcelada; é aplicada integralmente no 1º cultivo.")
    else:
        cultivo_txt = f"{entrada.cultivo}º cultivo"
        texto_p = f"{_kg(totais['P2O5_total'])} ({cultivo_txt})"
        texto_k = f"{_kg(totais['K2O_total'])} ({cultivo_txt})"
        mensagens = [
            "Correção total: correção + manutenção no 1º cultivo; apenas manutenção no 2º cultivo.",
            "Aplicar a correção a lanço com incorporação na camada de 0-20 cm (sistema convencional "
            "ou implantação do plantio direto).",
        ]
        niveis_baixos = {resultado.classe_p, resultado.classe_k} & {"muito baixo", "baixo"}
        if solo_restringe_correcao_total(entrada.argila_pct, entrada.ctc) and niveis_baixos:
            mensagens.append(
                "ATENÇÃO: solo arenoso (< 20% de argila) ou com CTC < 7,5. O Manual indica evitar a correção "
                'total (risco de lixiviação e salinidade); prefira "Duas safras".'
            )
    if totais["K2O_total"] > K2O_MAX_LINHA:
        mensagens.append(
            f"Não ultrapassar {K2O_MAX_LINHA:.0f} kg/ha de K₂O na linha: aplicar {totais['K2O_linha']:.0f} kg/ha "
            f"na linha e {totais['K2O_lanco']:.0f} kg/ha a lanço antes da semeadura ou em cobertura."
        )
    else:
        mensagens.append(f"Não ultrapassar {K2O_MAX_LINHA:.0f} kg/ha de K₂O na linha de semeadura.")
    return texto_p, texto_k, mensagens


def definir_estrategia(entrada_base: EntradaSoja, metodo: str, tipo_correcao: str) -> Estrategia:
    entrada = replace(entrada_base, correcao_gradual=normalizar(tipo_correcao) == "duas safras")
    resultado = recomendar_adubacao_soja(entrada)
    metodo_key = normalizar(metodo)

    if metodo_key == "manutencao":
        texto_p, texto_k = _kg(resultado.manutencao["P2O5"]), _kg(resultado.manutencao["K2O"])
        mensagens = _mensagens_manutencao(resultado)
    elif metodo_key == "reposicao":
        texto_p, texto_k = _kg(resultado.reposicao["P2O5"]), _kg(resultado.reposicao["K2O"])
        mensagens = _mensagens_reposicao(resultado)
    else:
        texto_p, texto_k, mensagens = _estrategia_correcao(entrada, resultado)

    if resultado.totais["Mo_g_ha"] > 0:
        mensagens.append(
            "Molibdênio (pH < 5,5): indicado quando houver amarelecimento por deficiência de N no início do ciclo. "
            "Dose de 12 a 25 g/ha via semente (antes da inoculação) ou 25 a 50 g/ha via foliar, "
            "entre 30 e 45 dias após a emergência."
        )
    mensagens.append(f"Cobalto (opcional, para o rizóbio): no máximo {CO_G_HA_MAX:.0f} g/ha para evitar fitotoxidez.")
    return Estrategia(resultado=resultado, texto_p=texto_p, texto_k=texto_k, mensagens=mensagens)


def demanda_fertilizantes(resultado: ResultadoAdubacao, metodo: str) -> dict[str, float]:
    metodo_key = normalizar(metodo)
    if metodo_key == "manutencao":
        p, k = resultado.manutencao["P2O5"], resultado.manutencao["K2O"]
    elif metodo_key == "reposicao":
        p, k = resultado.reposicao["P2O5"], resultado.reposicao["K2O"]
    else:
        p, k = resultado.totais["P2O5_total"], resultado.totais["K2O_total"]
    return {
        "P2O5": max(p, 0.0),
        "K2O": max(k, 0.0),
        "S": max(resultado.totais["S_SO4"], 0.0),
        "Mo": max(resultado.totais["Mo_g_ha"], 0.0) / 1000.0,
    }
