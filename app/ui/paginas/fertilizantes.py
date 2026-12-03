from __future__ import annotations

import customtkinter as ctk

from app.adubacao.fertilizantes import FOSFATADOS_CHOICES, POTASSICOS_CHOICES
from app.resultados.consolidacao import NOTA_SACAS, formatar_numero, formatar_produto
from app.sessao import MODOS_FERTILIZACAO, SUBMODOS, UNIDADES
from app.ui import tema
from app.ui.paginas.base import Pagina
from app.ui.tema import fonte
from app.ui.widgets import Aviso, Campo, Card, EstadoVazio, Grade, Indicador, ListaValores, Segmentado, botao, rotulo
from app.util import normalizar

ROTULOS_MODO = {
    "Fertilizantes formulados": "Formulado NPK",
    "Fertilizantes individuais": "Individuais",
    "Misto": "Misto",
}
DESCRICOES_MODO = {
    "Fertilizantes formulados": "Um formulado NPK atende a demanda; TSP e KCl completam o que faltar.",
    "Fertilizantes individuais": "Fontes simples de P e K, escolhidas por você ou sugeridas pelo software.",
    "Misto": "Uma quantidade fixa de formulado, completada com fertilizantes individuais.",
}
ROTULOS_SUBMODO = {"Escolha do usuario": "Eu escolho as fontes", "Escolha do software": "Sugestão automática"}
SEM_SELECAO = "Selecione…"


def _menu(master, valores, ao_mudar) -> ctk.CTkOptionMenu:
    return ctk.CTkOptionMenu(
        master,
        values=[SEM_SELECAO, *valores],
        command=ao_mudar,
        height=36,
        corner_radius=tema.RAIO_PEQUENO,
        font=fonte(13),
        dropdown_font=fonte(13),
        fg_color=tema.SUPERFICIE_ALT,
        button_color=tema.SUPERFICIE_ALT,
        button_hover_color=tema.HOVER,
        text_color=tema.TEXTO,
        dropdown_fg_color=tema.SUPERFICIE,
        dropdown_hover_color=tema.HOVER,
        dropdown_text_color=tema.TEXTO,
        dynamic_resizing=False,
    )


class PaginaFertilizantes(Pagina):
    titulo = "Fertilizantes"
    subtitulo = "Transforme a necessidade de nutrientes em produtos comerciais."
    nome_icone = "fertilizantes"

    def construir(self) -> None:
        botao(self.acoes, "Calcular fertilizantes", self._calcular, "primario", "calcular").pack(side="left")
        self.vazio = EstadoVazio(
            self.conteudo,
            "Defina a adubação primeiro",
            "A escolha dos fertilizantes usa as doses da etapa de adubação. Calcule a análise de solo (F5).",
            "fertilizantes",
            ("Ir para a análise", lambda: self.app.navegar(0)),
        )
        self.painel = ctk.CTkFrame(self.conteudo, fg_color="transparent")
        self.painel.grid_columnconfigure(0, weight=1)

        rotulo(self.painel, "DEMANDA A ATENDER", 11, "bold", tema.TEXTO_SUAVE).grid(row=0, column=0, sticky="w", pady=(0, 8))
        demanda = Grade(self.painel, largura_minima=200, maximo_colunas=4)
        demanda.grid(row=1, column=0, sticky="ew")
        self.demanda = {
            chave: demanda.adicionar(Indicador(demanda, titulo, tom=tema.TONS_NUTRIENTES[chave]))
            for chave, titulo in (("P2O5", "P₂O₅"), ("K2O", "K₂O"), ("S", "S-SO₄"), ("Mo", "Mo"))
        }

        grade = Grade(self.painel, largura_minima=500, maximo_colunas=2)
        grade.grid(row=2, column=0, sticky="ew")
        composicao = grade.adicionar(Card(grade, "Composição", "Como a demanda será atendida.", "fertilizantes"))
        corpo = composicao.corpo
        self.modo = Segmentado(corpo, [(m, ROTULOS_MODO[m]) for m in MODOS_FERTILIZACAO], self.sessao.modo_fertilizacao, self._mudou_modo, titulo="Tipo de fertilização")
        self.modo.grid(row=0, column=0, sticky="ew")
        self.descricao_modo = rotulo(corpo, "", 12, cor=tema.TEXTO_SECUNDARIO, wraplength=520, justify="left")
        self.descricao_modo.grid(row=1, column=0, sticky="w", pady=(6, 14))

        self.bloco_formula = ctk.CTkFrame(corpo, fg_color="transparent")
        self.bloco_formula.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="formula")
        rotulo(self.bloco_formula, "Fórmula do formulado (N-P₂O₅-K₂O)", 12, "bold", tema.TEXTO_SECUNDARIO).grid(
            row=0, column=0, columnspan=4, sticky="w", pady=(0, 6)
        )
        self.formula = {}
        for coluna, (chave, titulo) in enumerate((("N", "N"), ("P2O5", "P₂O₅"), ("K2O", "K₂O"))):
            campo = Campo(
                self.bloco_formula,
                titulo,
                "%",
                valor=self.sessao.formula[chave],
                ao_mudar=lambda valor, chave=chave: self._mudou_formula(chave, valor),
            )
            campo.grid(row=1, column=coluna, sticky="ew", padx=(0, 10))
            self.formula[chave] = campo
        self.sacos = Campo(
            self.bloco_formula,
            "Formulado",
            "sacos/ha",
            valor=self.sessao.sacos,
            dica="Quantidade fixa de sacos de 50 kg por hectare.",
            ao_mudar=self._mudou_sacos,
        )

        self.submodo = Segmentado(
            corpo,
            [(s, ROTULOS_SUBMODO[s]) for s in SUBMODOS],
            self.sessao.submodo,
            self._mudou_submodo,
            titulo="Fertilizantes individuais",
        )
        self.bloco_fontes = ctk.CTkFrame(corpo, fg_color="transparent")
        self.bloco_fontes.grid_columnconfigure((0, 1), weight=1, uniform="fontes")
        rotulo(self.bloco_fontes, "Fonte de fósforo", 12, "bold", tema.TEXTO_SECUNDARIO).grid(row=0, column=0, sticky="w", pady=(0, 4))
        rotulo(self.bloco_fontes, "Fonte de potássio", 12, "bold", tema.TEXTO_SECUNDARIO).grid(row=0, column=1, sticky="w", padx=(10, 0), pady=(0, 4))
        self.fosfatado = _menu(self.bloco_fontes, FOSFATADOS_CHOICES, lambda v: self._mudou_fonte("fosfatado", v))
        self.fosfatado.grid(row=1, column=0, sticky="ew")
        self.potassico = _menu(self.bloco_fontes, POTASSICOS_CHOICES, lambda v: self._mudou_fonte("potassico", v))
        self.potassico.grid(row=1, column=1, sticky="ew", padx=(10, 0))

        produtos = grade.adicionar(Card(grade, "Produtos por hectare", "Quantidades calculadas para atender a demanda.", "resultados"))
        self.unidade = Segmentado(produtos.cabecalho, [(u, u) for u in UNIDADES], self.sessao.unidade_fertilizantes, self._mudou_unidade)
        self.unidade.grid(row=0, column=2, rowspan=2, sticky="e")
        self.pendente = Aviso(produtos.corpo)
        self.pendente.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        self.pendente.ocultar()
        self.produtos = ListaValores(produtos.corpo)
        self.produtos.grid(row=1, column=0, sticky="ew")
        self.nota_sacas = rotulo(produtos.corpo, NOTA_SACAS, 12, cor=tema.TEXTO_SUAVE)
        self.avisos = ctk.CTkFrame(produtos.corpo, fg_color="transparent", width=1, height=1)
        self.avisos.grid(row=3, column=0, sticky="ew", pady=(12, 0))
        self.avisos.grid_columnconfigure(0, weight=1)

    def _calcular(self) -> None:
        sessao = self.sessao
        if sessao.adubacao is None:
            self.app.status("Calcule a análise de solo primeiro (F5).")
            return
        sessao.calcular_fertilizacao()
        sessao.confirmar("fertilizantes", sessao.fertilizacao is not None)
        self.app.notificar()
        self.app.status("Fertilizantes calculados.")

    def _recalcular(self) -> None:
        sessao = self.sessao
        if sessao.adubacao is None:
            return
        sessao.fertilizacao_pendente = True
        sessao.confirmar("fertilizantes", False)
        self.app.atualizar_etapas()
        self._atualizar_formulario()
        self._mostrar_pendente()

    def _mostrar_pendente(self) -> None:
        if self.sessao.fertilizacao_pendente:
            self.pendente.mostrar("aviso", "Composição alterada. Os produtos abaixo ainda usam a escolha anterior.", ("Calcular agora", self._calcular))
        else:
            self.pendente.ocultar()

    def _mudou_unidade(self, valor: str) -> None:
        self.sessao.unidade_fertilizantes = valor
        self.atualizar()

    def _mudou_modo(self, valor: str) -> None:
        self.sessao.modo_fertilizacao = valor
        self._recalcular()

    def _mudou_submodo(self, valor: str) -> None:
        self.sessao.submodo = valor
        self._recalcular()

    def _mudou_formula(self, chave: str, valor: str) -> None:
        self.sessao.formula[chave] = valor
        self._recalcular()

    def _mudou_sacos(self, valor: str) -> None:
        self.sessao.sacos = valor
        self._recalcular()

    def _mudou_fonte(self, atributo: str, valor: str) -> None:
        setattr(self.sessao, atributo, "" if valor == SEM_SELECAO else valor)
        self._recalcular()

    def _atualizar_formulario(self) -> None:
        sessao = self.sessao
        modo = normalizar(sessao.modo_fertilizacao)
        formulado = modo.startswith("fertilizantes form")
        misto = modo.startswith("misto")
        self.modo.set(sessao.modo_fertilizacao)
        self.descricao_modo.configure(text=DESCRICOES_MODO.get(sessao.modo_fertilizacao, ""))
        if formulado or misto:
            self.bloco_formula.grid(row=2, column=0, sticky="ew", pady=(0, 14))
        else:
            self.bloco_formula.grid_remove()
        if misto:
            self.sacos.grid(row=1, column=3, sticky="ew")
        else:
            self.sacos.grid_remove()
        if formulado:
            self.submodo.grid_remove()
            self.bloco_fontes.grid_remove()
            return
        self.submodo.set(sessao.submodo)
        self.submodo.grid(row=3, column=0, sticky="ew")
        if normalizar(sessao.submodo).startswith("escolha do usuario"):
            self.fosfatado.set(sessao.fosfatado or SEM_SELECAO)
            self.potassico.set(sessao.potassico or SEM_SELECAO)
            self.bloco_fontes.grid(row=4, column=0, sticky="ew", pady=(14, 0))
        else:
            self.bloco_fontes.grid_remove()

    def atualizar(self) -> None:
        sessao = self.sessao
        if sessao.adubacao is None:
            self.painel.grid_remove()
            self.vazio.grid(row=0, column=0, sticky="ew")
            return
        self.vazio.grid_remove()
        self.painel.grid(row=0, column=0, sticky="ew")
        self._atualizar_formulario()
        self._mostrar_pendente()

        demanda = sessao.demanda or {}
        for chave, indicador in self.demanda.items():
            valor = demanda.get(chave, 0.0)
            if chave == "Mo":
                texto = f"{formatar_numero(valor * 1000)} g/ha" if valor else "—"
            else:
                texto = f"{valor:.0f} kg/ha" if valor else "—"
            indicador.definir(texto, f"Método: {sessao.metodo}" if chave in ("P2O5", "K2O") else ("Dispensado" if not valor else "Complemento"))

        resultado = sessao.fertilizacao
        self.unidade.set(sessao.unidade_fertilizantes)
        linhas = [
            (nome, formatar_produto(nome, quantidade, sessao.unidade_fertilizantes, True))
            for nome, quantidade in (resultado.produtos if resultado else [])
        ]
        self.produtos.definir(linhas, "Nenhum fertilizante necessário nas condições atuais.")
        if sessao.unidade_fertilizantes == "sacas" and linhas:
            self.nota_sacas.grid(row=2, column=0, sticky="w", pady=(10, 0))
        else:
            self.nota_sacas.grid_remove()

        for widget in self.avisos.winfo_children():
            widget.destroy()
        mensagens = [("aviso", alerta) for alerta in (resultado.alertas if resultado else [])]
        for nutriente, valor in (resultado.faltantes if resultado else {}).items():
            mensagens.append(("erro", f"{nutriente} não atendido: faltam {formatar_numero(valor)} kg/ha."))
        for indice, (tipo, texto) in enumerate(mensagens):
            aviso = Aviso(self.avisos)
            aviso.grid(row=indice, column=0, sticky="ew", pady=(0, 8))
            aviso.mostrar(tipo, texto)
