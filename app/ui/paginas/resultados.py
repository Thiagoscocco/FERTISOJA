from __future__ import annotations

import customtkinter as ctk

from app.resultados import consolidacao
from app.sessao import UNIDADES
from app.ui import tema
from app.ui.paginas.base import Pagina
from app.ui.tema import TEXTO_SUAVE
from app.ui.widgets import Card, EstadoVazio, Grade, Indicador, ListaMensagens, ListaValores, Segmentado, botao, rotulo

ROTULOS_UNIDADE = tuple((unidade, unidade) for unidade in UNIDADES)


class PaginaResultados(Pagina):
    titulo = "Resultados"
    subtitulo = "Quantidades por hectare e para a área total, com as orientações de aplicação."
    nome_icone = "resultados"

    def construir(self) -> None:
        botao(self.acoes, "Copiar resumo", self._copiar, "secundario", "copiar").pack(side="left")
        self.vazio = EstadoVazio(
            self.conteudo,
            "Sem resultados para mostrar",
            "Calcule a análise de solo (F5) para consolidar calcário e fertilizantes.",
            "resultados",
            ("Ir para a análise", lambda: self.app.navegar(0)),
        )
        self.painel = ctk.CTkFrame(self.conteudo, fg_color="transparent")
        self.painel.grid_columnconfigure(0, weight=1)

        indicadores = Grade(self.painel, largura_minima=260, maximo_colunas=3)
        indicadores.grid(row=0, column=0, sticky="ew")
        self.area = indicadores.adicionar(Indicador(indicadores, "Área"))
        self.calcario = indicadores.adicionar(Indicador(indicadores, "Calcário"))
        self.total_produtos = indicadores.adicionar(Indicador(indicadores, "Fertilizantes"))

        grade = Grade(self.painel, largura_minima=500, maximo_colunas=2)
        grade.grid(row=1, column=0, sticky="ew")
        self.card_ha = grade.adicionar(Card(grade, "Por hectare", "", "resultados"))
        self.unidade_ha = Segmentado(self.card_ha.cabecalho, ROTULOS_UNIDADE, self.sessao.unidade_ha, self._mudou_unidade_ha)
        self.unidade_ha.grid(row=0, column=2, rowspan=2, sticky="e")
        self.lista_ha = ListaValores(self.card_ha.corpo)
        self.lista_ha.grid(row=0, column=0, sticky="ew")
        self.nota_ha = rotulo(self.card_ha.corpo, consolidacao.NOTA_SACAS, 12, cor=TEXTO_SUAVE)

        self.card_total = grade.adicionar(Card(grade, "Área total", "", "resultados"))
        self.unidade_total = Segmentado(self.card_total.cabecalho, ROTULOS_UNIDADE, self.sessao.unidade_total, self._mudou_unidade_total)
        self.unidade_total.grid(row=0, column=2, rowspan=2, sticky="e")
        self.lista_total = ListaValores(self.card_total.corpo)
        self.lista_total.grid(row=0, column=0, sticky="ew")
        self.nota_total = rotulo(self.card_total.corpo, consolidacao.NOTA_SACAS, 12, cor=TEXTO_SUAVE)

        card = grade.adicionar(Card(grade, "Orientações · calcário", "", "calagem"))
        self.orientacao_calcario = ListaMensagens(card.corpo)
        self.orientacao_calcario.grid(row=0, column=0, sticky="ew")
        card = grade.adicionar(Card(grade, "Orientações · fertilizantes", "", "fertilizantes"))
        self.orientacao_fertilizantes = ListaMensagens(card.corpo)
        self.orientacao_fertilizantes.grid(row=0, column=0, sticky="ew")

    def _mudou_unidade_ha(self, valor: str) -> None:
        self.sessao.unidade_ha = valor
        self.atualizar()

    def _mudou_unidade_total(self, valor: str) -> None:
        self.sessao.unidade_total = valor
        self.atualizar()

    def atualizar(self) -> None:
        sessao = self.sessao
        if not sessao.analise_calculada:
            self.painel.grid_remove()
            self.vazio.grid(row=0, column=0, sticky="ew")
            return
        self.vazio.grid_remove()
        self.painel.grid(row=0, column=0, sticky="ew")

        calcario, fertilizantes, area = consolidacao.coletar_dados(sessao)
        self.area.definir(f"{area:g} ha" if area > 0 else "—", "Informada na análise de solo." if area > 0 else "Informe a área para obter os totais.")
        dose = calcario.get("dose_t_ha", 0.0)
        if calcario.get("ignorada"):
            self.calcario.definir("Desconsiderado", "Calagem ignorada na aba Calagem.", tema.cor_atual(tema.TEXTO_SUAVE))
        else:
            self.calcario.definir(f"{dose:.2f} t/ha" if dose else "Não indicado", "Dose ajustada ao PRNT." if dose else "Sem necessidade ou não calculado.")
        quantidade = len(fertilizantes["produtos"])
        self.total_produtos.definir(str(quantidade), "produto por hectare" if quantidade == 1 else "produtos por hectare")

        self.unidade_ha.set(sessao.unidade_ha)
        self.unidade_total.set(sessao.unidade_total)
        self.lista_ha.definir(consolidacao.itens_por_hectare(calcario, fertilizantes, sessao.unidade_ha))
        self.lista_total.definir(consolidacao.itens_area_total(calcario, fertilizantes, sessao.unidade_total, area))
        for nota, unidade in ((self.nota_ha, sessao.unidade_ha), (self.nota_total, sessao.unidade_total)):
            if unidade == "sacas":
                nota.grid(row=1, column=0, sticky="w", pady=(10, 0))
            else:
                nota.grid_remove()
        self.orientacao_calcario.definir(consolidacao.texto_calcario(calcario).split("\n"))
        self.orientacao_fertilizantes.definir(consolidacao.texto_fertilizantes(fertilizantes, area).split("\n"))

    def _copiar(self) -> None:
        sessao = self.sessao
        if not sessao.analise_calculada:
            self.app.status("Nada para copiar: calcule a análise primeiro.")
            return
        calcario, fertilizantes, area = consolidacao.coletar_dados(sessao)
        linhas = ["FertiSoja — resultados", "", "Por hectare:"]
        linhas += [f"  {nome}: {valor}" for nome, valor in consolidacao.itens_por_hectare(calcario, fertilizantes, sessao.unidade_ha)]
        linhas += ["", f"Área total ({area:g} ha):"]
        linhas += [f"  {nome}: {valor}" for nome, valor in consolidacao.itens_area_total(calcario, fertilizantes, sessao.unidade_total, area)]
        linhas += ["", "Calcário:", consolidacao.texto_calcario(calcario), "", "Fertilizantes:", consolidacao.texto_fertilizantes(fertilizantes, area)]
        self.clipboard_clear()
        self.clipboard_append("\n".join(linhas))
        self.app.status("Resumo copiado para a área de transferência.")
