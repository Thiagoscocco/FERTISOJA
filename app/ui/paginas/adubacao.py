from __future__ import annotations

import customtkinter as ctk

from app.sessao import METODOS, TIPOS_CORRECAO
from app.ui import tema
from app.ui.paginas.base import Pagina
from app.ui.widgets import Aviso, Card, EstadoVazio, Grade, Indicador, ListaMensagens, ListaValores, Segmentado, TextoAjustavel, botao
from app.util import normalizar

DESCRICOES = {
    "Correção": "Eleva os teores de P e K ao nível adequado: correção somada à manutenção.",
    "Manutenção": "Repõe a exportação e as perdas, mantendo o teor atual. Indicada no nível Alto.",
    "Reposição": "Devolve apenas o que os grãos exportam. Prevista para o nível Muito alto.",
}
NUTRIENTES = (
    ("P2O5", "Fósforo · P₂O₅"),
    ("K2O", "Potássio · K₂O"),
    ("S", "Enxofre · S-SO₄"),
    ("Mo", "Molibdênio · Mo"),
)


def _separar(texto: str) -> tuple[str, str]:
    if " (" in texto and texto.endswith(")"):
        valor, detalhe = texto.split(" (", 1)
        return valor, detalhe[:-1]
    return texto, ""


class PaginaAdubacao(Pagina):
    titulo = "Adubação"
    subtitulo = "Doses de P₂O₅, K₂O, S e Mo e estratégia de aplicação."
    nome_icone = "adubacao"

    def construir(self) -> None:
        botao(self.acoes, "Calcular adubação", self._calcular, "primario", "calcular").pack(side="left")
        self.escolha_metodo = self.sessao.metodo
        self.escolha_tipo = self.sessao.tipo_correcao
        self._sincronizado = (self.sessao.metodo, self.sessao.tipo_correcao)
        self.vazio = EstadoVazio(
            self.conteudo,
            "Nenhuma recomendação de adubação",
            "Calcule a análise de solo (F5) para obter as necessidades de nutrientes.",
            "adubacao",
            ("Ir para a análise", lambda: self.app.navegar(0)),
        )
        self.painel = ctk.CTkFrame(self.conteudo, fg_color="transparent")
        self.painel.grid_columnconfigure(0, weight=1)
        self.aviso = Aviso(self.painel)
        self.aviso.grid(row=0, column=0, sticky="ew", pady=(0, 16))

        indicadores = Grade(self.painel, largura_minima=230, maximo_colunas=4)
        indicadores.grid(row=1, column=0, sticky="ew")
        self.indicadores = {chave: indicadores.adicionar(Indicador(indicadores, titulo, tom=tema.TONS_NUTRIENTES[chave])) for chave, titulo in NUTRIENTES}

        grade = Grade(self.painel, largura_minima=500, maximo_colunas=2)
        grade.grid(row=2, column=0, sticky="ew")
        estrategia = grade.adicionar(Card(grade, "Estratégia de aplicação", "Escolha como aplicar P e K e clique em Calcular adubação.", "fertilizantes"))
        self.pendente = Aviso(estrategia.corpo)
        self.pendente.grid(row=6, column=0, sticky="ew", pady=(14, 0))
        self.pendente.ocultar()
        self.metodo = Segmentado(estrategia.corpo, [(m, m) for m in METODOS], self.sessao.metodo, self._mudou_metodo, titulo="Método")
        self.metodo.grid(row=0, column=0, sticky="ew")
        self.descricao = TextoAjustavel(estrategia.corpo, "", 12, cor=tema.TEXTO_SECUNDARIO)
        self.descricao.grid(row=1, column=0, sticky="ew", pady=(6, 14))
        self.tipo = Segmentado(
            estrategia.corpo,
            [(t, t) for t in TIPOS_CORRECAO],
            self.sessao.tipo_correcao,
            self._mudou_tipo,
            titulo="Tipo de correção",
            dica="Duas safras: 2/3 da correção no 1º cultivo e 1/3 no 2º (níveis Muito baixo e Baixo).",
        )
        self.aviso_solo = Aviso(estrategia.corpo)
        self.doses = ListaValores(estrategia.corpo)
        self.doses.grid(row=5, column=0, sticky="ew", pady=(14, 0))

        recomendacoes = grade.adicionar(Card(grade, "Recomendações técnicas", "", "info"))
        self.mensagens = ListaMensagens(recomendacoes.corpo)
        self.mensagens.grid(row=0, column=0, sticky="ew")

    @property
    def _pendente(self) -> bool:
        sessao = self.sessao
        mudou_tipo = normalizar(self.escolha_metodo) == "correcao" and self.escolha_tipo != sessao.tipo_correcao
        return self.escolha_metodo != sessao.metodo or mudou_tipo

    def _mudou_metodo(self, valor: str) -> None:
        self.escolha_metodo = valor
        self._mudou_escolha()

    def _mudou_tipo(self, valor: str) -> None:
        self.escolha_tipo = valor
        self._mudou_escolha()

    def _mudou_escolha(self) -> None:
        if self._pendente:
            self.sessao.confirmar("adubacao", False)
            self.app.atualizar_etapas()
        self._atualizar_escolha()

    def _calcular(self) -> None:
        sessao = self.sessao
        if sessao.entrada_base is None:
            self.app.status("Calcule a análise de solo primeiro (F5).")
            return
        demanda_anterior = sessao.demanda
        sessao.metodo = self.escolha_metodo
        sessao.tipo_correcao = self.escolha_tipo if normalizar(self.escolha_metodo) == "correcao" else sessao.tipo_correcao
        sessao.aplicar_estrategia()
        self._sincronizado = (sessao.metodo, sessao.tipo_correcao)
        self.escolha_metodo, self.escolha_tipo = self._sincronizado
        sessao.confirmar("adubacao", sessao.estrategia is not None)
        if sessao.demanda != demanda_anterior:
            sessao.confirmar("fertilizantes", False)
        self.app.notificar()
        self.app.status("Adubação calculada." if sessao.estrategia is not None else "Revise os dados da adubação.")

    def _atualizar_escolha(self) -> None:
        self.metodo.set(self.escolha_metodo)
        self.descricao.configure(text=DESCRICOES.get(self.escolha_metodo, ""))
        if normalizar(self.escolha_metodo) == "correcao":
            self.tipo.set(self.escolha_tipo)
            self.tipo.grid(row=2, column=0, sticky="ew")
            if self.sessao.solo_restrito:
                self.aviso_solo.mostrar("info", "Solo arenoso ou com CTC menor que 7,5: o Manual recomenda a correção em duas safras.")
                self.aviso_solo.grid(row=3, column=0, sticky="ew", pady=(10, 0))
            else:
                self.aviso_solo.ocultar()
        else:
            self.tipo.grid_remove()
            self.aviso_solo.ocultar()
        if self._pendente:
            self.pendente.mostrar("aviso", "Estratégia alterada. As doses ainda usam a escolha anterior.", ("Calcular agora", self._calcular))
        else:
            self.pendente.ocultar()

    def atualizar(self) -> None:
        sessao = self.sessao
        if not sessao.analise_calculada:
            self.painel.grid_remove()
            self.vazio.grid(row=0, column=0, sticky="ew")
            return
        self.vazio.grid_remove()
        self.painel.grid(row=0, column=0, sticky="ew")

        if sessao.adubacao_status:
            self.aviso.mostrar("erro" if sessao.adubacao_status.startswith("Erro") else "aviso", sessao.adubacao_status)
        else:
            self.aviso.ocultar()

        for chave, indicador in self.indicadores.items():
            valor, detalhe = _separar(sessao.adubacao_resumo[chave])
            if valor == "Dispensado":
                indicador.definir("Dispensado", "Teor adequado no solo.", tema.cor_atual(tema.TEXTO_SUAVE))
            else:
                indicador.definir(valor, f"Necessidade total · {detalhe}" if detalhe else "Necessidade total")

        atual = (sessao.metodo, sessao.tipo_correcao)
        if atual != self._sincronizado:
            self._sincronizado = atual
            self.escolha_metodo, self.escolha_tipo = atual
        self._atualizar_escolha()
        self.doses.definir([("P₂O₅", sessao.adubacao_metodo["P"]), ("K₂O", sessao.adubacao_metodo["K"])])
        self.mensagens.definir(sessao.adubacao_mensagens)
