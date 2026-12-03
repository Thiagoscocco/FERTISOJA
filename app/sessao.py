from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from app.adubacao.estrategia import Estrategia, definir_estrategia, demanda_fertilizantes
from app.adubacao.fertilizantes import (
    FertilizacaoResultado,
    calcular_formulado,
    calcular_individual_software,
    calcular_individual_usuario,
    calcular_misto,
    codigo_fosfatado,
    codigo_potassico,
)
from app.adubacao.recomendacao import EntradaSoja, ResultadoAdubacao, solo_restringe_correcao_total
from app.analise.diagnostico import classificacoes_exibicao, diagnosticar_soja, entradas_diagnostico
from app.calagem.recomendacao import (
    COLUNA_PH,
    PROFUNDIDADE_POR_SISTEMA,
    SISTEMA_IMPLANTACAO,
    ParametrosCalagem,
    ResultadoCalagem,
    doses_por_metodo,
    recomendar_calagem,
    validar,
)
from app.util import normalizar, parse_float


@dataclass(frozen=True)
class Campo:
    chave: str
    rotulo: str
    unidade: str
    grupo: str
    padrao: str
    obrigatorio: bool = False


CAMPOS = (
    Campo("Produtividade esperada", "Produtividade esperada", "t/ha", "producao", "6", True),
    Campo("Area (Ha)", "Área", "ha", "producao", "0.63"),
    Campo("Indice SMP", "Índice SMP", "", "solo", "6.6", True),
    Campo("Argila (%)", "Argila", "%", "solo", "30", True),
    Campo("CTC (cmolc/dm3)", "CTC pH 7,0", "cmolc/dm³", "solo", "7.23", True),
    Campo("M.O. (%)", "Matéria orgânica", "%", "solo", "2.1"),
    Campo("pH (Agua)", "pH em água", "", "solo", "5.9", True),
    Campo("P (mg/dm3)", "Fósforo (P)", "mg/dm³", "macro", "7.9"),
    Campo("K (mg/dm3)", "Potássio (K)", "mg/dm³", "macro", "126"),
    Campo("S (mg/dm3)", "Enxofre (S)", "mg/dm³", "macro", "3.4"),
    Campo("Ca (cmolc/dm3)", "Cálcio (Ca)", "cmolc/dm³", "macro", "1.6"),
    Campo("Mg (cmolc/dm3)", "Magnésio (Mg)", "cmolc/dm³", "macro", "6"),
    Campo("Zn (mg/dm3)", "Zinco (Zn)", "mg/dm³", "micro", "2.4"),
    Campo("Cu (mg/dm3)", "Cobre (Cu)", "mg/dm³", "micro", "1.3"),
    Campo("B (mg/dm3)", "Boro (B)", "mg/dm³", "micro", "0.4"),
    Campo("Mn (mg/dm3)", "Manganês (Mn)", "mg/dm³", "micro", "8"),
)
CAMPOS_OBRIGATORIOS = ("Indice SMP", "Produtividade esperada", "Argila (%)", "CTC (cmolc/dm3)", "pH (Agua)")
CULTIVOS = ("1º Cultivo", "2º Cultivo")

METODOS = ("Correção", "Manutenção", "Reposição")
TIPOS_CORRECAO = ("Correção total", "Duas safras")
MODOS_FERTILIZACAO = ("Fertilizantes formulados", "Fertilizantes individuais", "Misto")
SUBMODOS = ("Escolha do usuario", "Escolha do software")
PH_ALVOS = ("5.5", "6.0", "6.5")
UNIDADES = ("kg", "t", "sacas")
NIVEIS_CORRECAO = {"muito baixo", "baixo", "medio"}
DIAGNOSTICO_VAZIO = {"p": "-", "k": "-", "tecnica": "Calcule a análise para ver o diagnóstico."}


def _registro_calagem(dose_t_ha=0.0, area=0.0, modo="", epoca="", tipo="", tecnica="", prnt=None) -> dict:
    dose_t_ha = max(dose_t_ha or 0.0, 0.0)
    kg_ha = dose_t_ha * 1000.0
    return {
        "dose_t_ha": dose_t_ha,
        "kg_ha": kg_ha,
        "kg_total": kg_ha * max(area or 0.0, 0.0),
        "modo": modo,
        "epoca": epoca,
        "tipo": tipo,
        "tecnica": tecnica,
        "prnt": prnt if prnt is None else float(prnt),
    }


class Sessao:
    def __init__(self) -> None:
        self.entradas = {campo.chave: campo.padrao for campo in CAMPOS}
        self.cultivo = CULTIVOS[1]

        self.sistema = SISTEMA_IMPLANTACAO
        self.ph_alvo = "6.0"
        self.v_pct = ""
        self.al_pct = ""
        self.prnt = "100"
        self.al_trocavel = ""
        self.smp_10_20 = ""
        self.ignorar_calagem = False
        self.calagem_pendente = False

        self.metodo = METODOS[0]
        self.tipo_correcao = TIPOS_CORRECAO[0]

        self.modo_fertilizacao = MODOS_FERTILIZACAO[0]
        self.submodo = SUBMODOS[0]
        self.formula = {"N": "", "P2O5": "", "K2O": ""}
        self.sacos = ""
        self.fosfatado = ""
        self.potassico = ""

        self.unidade_ha = "kg"
        self.unidade_total = "kg"
        self.unidade_fertilizantes = "kg"
        self.limpar_resultados()

    def limpar_resultados(self) -> None:
        self.etapas_confirmadas: set[str] = set()
        self.fertilizacao_pendente = False
        self.analise_calculada = False
        self.desatualizado = False
        self.classificacoes: dict[str, str] = {}
        self.diagnostico: Optional[dict] = None
        self.resumo_diagnostico = dict(DIAGNOSTICO_VAZIO)
        self._limpar_calagem()
        self._limpar_adubacao()
        self.fertilizacao: Optional[FertilizacaoResultado] = None
        self.demanda: Optional[dict[str, float]] = None

    def _limpar_calagem(self) -> None:
        self.calagem: Optional[ResultadoCalagem] = None
        self.calagem_erro = ""
        self.calagem_doses: dict[str, float] = {}
        self.calagem_mg: Optional[float] = None
        self.calagem_resumo = {
            "dose": "-",
            "total": "-",
            "mode": "-",
            "epoca": "-",
            "tipo": "-",
            "tecnica": "Informe os dados para calcular.",
        }
        self.calagem_resultado = _registro_calagem(prnt=parse_float(self.prnt, 100.0))

    def _limpar_adubacao(self) -> None:
        self.entrada_base: Optional[EntradaSoja] = None
        self.estrategia: Optional[Estrategia] = None
        self.adubacao_status = ""
        self.adubacao_resumo = dict.fromkeys(("P2O5", "K2O", "S", "Mo"), "-")
        self.adubacao_metodo = {"P": "-", "K": "-"}
        self.adubacao_mensagens: list[str] = []

    @property
    def adubacao(self) -> Optional[ResultadoAdubacao]:
        return None if self.estrategia is None else self.estrategia.resultado

    @property
    def profundidade(self) -> str:
        return PROFUNDIDADE_POR_SISTEMA.get(self.sistema, "0-20 cm")

    @property
    def area(self) -> float:
        return parse_float(self.entradas.get("Area (Ha)"), 0.0)

    def get_entradas(self) -> dict:
        return {**self.entradas, "Cultivo": self.cultivo}

    def confirmar(self, etapa: str, confirmada: bool = True) -> None:
        if confirmada:
            self.etapas_confirmadas.add(etapa)
        else:
            self.etapas_confirmadas.discard(etapa)

    def confirmada(self, etapa: str) -> bool:
        return etapa in self.etapas_confirmadas

    def calcular_tudo(self) -> None:
        self.etapas_confirmadas.clear()
        self.calcular_analise()
        self.atualizar_adubacao()
        self.calcular_calagem()

    def calcular_analise(self) -> None:
        valores = {}
        for chave in CAMPOS_OBRIGATORIOS:
            bruto = str(self.entradas.get(chave) or "").strip().replace(",", ".")
            if bruto == "":
                raise ValueError(f"Campo '{chave}' vazio")
            valores[chave] = float(bruto)
        if valores["Produtividade esperada"] <= 0:
            raise ValueError("Produtividade esperada deve ser maior que zero")

        dados = entradas_diagnostico(self.get_entradas())
        self.classificacoes = classificacoes_exibicao(dados)
        diag = diagnosticar_soja(dados)
        self.diagnostico = diag
        classes = {diag["P"]["classe"].strip().lower(), diag["K"]["classe"].strip().lower()}
        self.resumo_diagnostico = {
            "p": diag["P"]["prob_resposta"] or "-",
            "k": diag["K"]["prob_resposta"] or "-",
            "tecnica": (
                "Repetir a análise na próxima safra para confirmar a correção."
                if classes & NIVEIS_CORRECAO
                else "Repetir a análise na próxima safra para monitoramento."
            ),
        }
        self.analise_calculada = True
        self.desatualizado = False

    def parametros_calagem(self) -> ParametrosCalagem:
        ph_alvo = parse_float(self.ph_alvo, 6.0)
        return ParametrosCalagem(
            sistema=self.sistema,
            ph_alvo=ph_alvo if ph_alvo in COLUNA_PH else 6.0,
            ph_agua=parse_float(self.entradas.get("pH (Agua)")),
            smp=parse_float(self.entradas.get("Indice SMP")),
            smp_10_20=parse_float(self.smp_10_20),
            argila=parse_float(self.entradas.get("Argila (%)")),
            mo=parse_float(self.entradas.get("M.O. (%)")),
            ctc=parse_float(self.entradas.get("CTC (cmolc/dm3)")),
            mg=parse_float(self.entradas.get("Mg (cmolc/dm3)")),
            v_pct=parse_float(self.v_pct),
            al_pct=parse_float(self.al_pct),
            al_trocavel=parse_float(self.al_trocavel),
            prnt=parse_float(self.prnt, 100.0),
        )

    def calcular_calagem(self) -> bool:
        self.calagem_pendente = False
        parametros = self.parametros_calagem()
        try:
            validar(parametros)
            doses = doses_por_metodo(parametros)
            resultado = recomendar_calagem(parametros, doses)
        except Exception as exc:  # noqa: BLE001
            self._limpar_calagem()
            self.calagem_erro = str(exc) if isinstance(exc, ValueError) else f"Erro inesperado: {exc}"
            return False

        area = self.area
        prnt = parametros.prnt
        self.calagem_erro = ""
        self.calagem = resultado
        self.calagem_doses = doses
        self.calagem_mg = parametros.mg
        resumo = self.calagem_resumo
        resumo["tecnica"] = resultado.tecnica
        if resultado.necessaria:
            resumo["dose"] = f"{resultado.dose_ajustada:.2f} t/ha (PRNT {prnt:.0f}%)"
            resumo["total"] = f"{resultado.dose_ajustada * max(0.0, area or 0.0):.2f} t"
            resumo["mode"], resumo["epoca"], resumo["tipo"] = resultado.modo, resultado.epoca, resultado.tipo
            self.calagem_resultado = _registro_calagem(
                resultado.dose_ajustada, area, resultado.modo, resultado.epoca, resultado.tipo, resultado.tecnica, prnt
            )
        else:
            resumo["dose"], resumo["total"] = "0.00 t/ha", "0.00 t"
            resumo["mode"] = resumo["epoca"] = resumo["tipo"] = "-"
            self.calagem_resultado = _registro_calagem(0.0, area, "Sem necessidade", "", "", resultado.tecnica, prnt)
        return True

    def _entrada_base(self) -> Optional[EntradaSoja]:
        diag = self.diagnostico
        if not diag:
            return None
        p_class, k_class = diag["P"]["classe"], diag["K"]["classe"]
        if not p_class or not k_class:
            self.adubacao_status = "Não foi possível identificar as classes de P e K na análise informada."
            return None
        produtividade = parse_float(self.entradas.get("Produtividade esperada")) or 0.0
        if produtividade <= 0:
            self.adubacao_status = "Informe uma produtividade esperada maior que zero para calcular as necessidades."
            return None
        return EntradaSoja(
            p_class=p_class,
            k_class=k_class,
            produtividade=produtividade,
            cultivo=2 if "2" in self.cultivo else 1,
            argila_pct=parse_float(self.entradas.get("Argila (%)")),
            ctc=parse_float(self.entradas.get("CTC (cmolc/dm3)")),
            teor_s_mg_dm3=parse_float(self.entradas.get("S (mg/dm3)")),
            ph_agua=parse_float(self.entradas.get("pH (Agua)")),
        )

    @property
    def solo_restrito(self) -> bool:
        base = self.entrada_base
        return base is not None and solo_restringe_correcao_total(base.argila_pct, base.ctc)

    def atualizar_adubacao(self) -> None:
        self._limpar_adubacao()
        if normalizar(self.metodo) != "correcao":
            self.tipo_correcao = TIPOS_CORRECAO[0]
        self.entrada_base = self._entrada_base()
        if self.entrada_base is None:
            self.calcular_fertilizacao()
            return
        if self.solo_restrito:
            self.tipo_correcao = TIPOS_CORRECAO[1]
        self.aplicar_estrategia()

    def aplicar_estrategia(self) -> None:
        self.adubacao_metodo = {"P": "-", "K": "-"}
        self.adubacao_mensagens = []
        if self.entrada_base is None:
            self.estrategia = None
            self.calcular_fertilizacao()
            return
        try:
            estrategia = definir_estrategia(self.entrada_base, self.metodo, self.tipo_correcao)
        except Exception as exc:  # noqa: BLE001
            self.estrategia = None
            self.adubacao_resumo = dict.fromkeys(self.adubacao_resumo, "Erro")
            self.adubacao_metodo = {"P": "Erro", "K": "Erro"}
            self.adubacao_status = f"Erro ao calcular adubação: {exc}"
            self.calcular_fertilizacao()
            return

        self.estrategia = estrategia
        totais = estrategia.resultado.totais
        cultivo = f"{self.entrada_base.cultivo}º cultivo"
        self.adubacao_resumo = {
            "P2O5": f"{totais['P2O5_total']:.1f} kg/ha ({cultivo})",
            "K2O": f"{totais['K2O_total']:.1f} kg/ha ({cultivo})",
            "S": "Dispensado" if totais["S_SO4"] == 0 else f"{totais['S_SO4']:.1f} kg/ha",
            "Mo": "Dispensado" if totais["Mo_g_ha"] == 0 else f"{totais['Mo_g_ha']:.0f} g/ha (via semente)",
        }
        self.adubacao_metodo = {"P": estrategia.texto_p, "K": estrategia.texto_k}
        self.adubacao_mensagens = list(estrategia.mensagens)
        self.calcular_fertilizacao()

    def calcular_fertilizacao(self) -> None:
        self.fertilizacao_pendente = False
        if self.adubacao is None:
            self.demanda = None
            self.fertilizacao = None
            return
        self.demanda = demanda_fertilizantes(self.adubacao, self.metodo)
        self.fertilizacao = self._gerar_fertilizacao(self.demanda)

    def _gerar_fertilizacao(self, demanda: dict[str, float]) -> FertilizacaoResultado:
        n_txt, p_txt, k_txt = (str(self.formula[chave]).strip() for chave in ("N", "P2O5", "K2O"))
        grade = {"P2O5": parse_float(p_txt, 0.0), "K2O": parse_float(k_txt, 0.0)}
        nome_formulado = f"Formulado N {n_txt or '0'} - P {p_txt or '0'} - K {k_txt or '0'}"
        codigo_p = codigo_fosfatado(self.fosfatado)
        codigo_k = codigo_potassico(self.potassico)

        modo = normalizar(self.modo_fertilizacao)
        if modo.startswith("fertilizantes form"):
            return calcular_formulado(demanda, grade, nome_formulado)
        if modo.startswith("misto"):
            sacos = parse_float(str(self.sacos).strip(), 0.0)
            return calcular_misto(demanda, grade, sacos, nome_formulado, self.submodo, codigo_p, codigo_k)
        if normalizar(self.submodo).startswith("escolha do usuario"):
            return calcular_individual_usuario(demanda, codigo_p, codigo_k)
        return calcular_individual_software(demanda)
