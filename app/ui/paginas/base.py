from __future__ import annotations

from typing import TYPE_CHECKING, Callable

import customtkinter as ctk

from app.ui import tema
from app.ui.widgets import escala

if TYPE_CHECKING:
    from app.ui.aplicacao import Aplicacao

LARGURA_MAXIMA = 1480
MARGEM = 32


class Pagina(ctk.CTkFrame):
    titulo = ""
    subtitulo = ""
    nome_icone = ""

    def __init__(self, master, app: "Aplicacao", barra_acoes: ctk.CTkFrame):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.sessao = app.sessao
        self.sujo = True
        self._margem = MARGEM
        self._agendamentos: dict[str, str] = {}
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.rolagem = ctk.CTkScrollableFrame(
            self,
            fg_color="transparent",
            scrollbar_button_color=tema.BORDA,
            scrollbar_button_hover_color=tema.BORDA_FORTE,
        )
        self.rolagem.grid(row=0, column=0, sticky="nsew")
        self.conteudo = ctk.CTkFrame(self.rolagem, fg_color="transparent")
        self.conteudo.pack(fill="both", expand=True, padx=MARGEM, pady=(6, MARGEM))
        self.conteudo.grid_columnconfigure(0, weight=1)
        self.rolagem.bind("<Configure>", self._limitar_largura, add="+")

        self.acoes = ctk.CTkFrame(barra_acoes, fg_color="transparent", width=1, height=1)
        self.construir()

    def _limitar_largura(self, evento) -> None:
        largura = evento.width / escala(self)
        margem = MARGEM + int(max(0, (largura - LARGURA_MAXIMA - 2 * MARGEM) / 2))
        if margem != self._margem:
            self._margem = margem
            self.conteudo.pack_configure(padx=margem)

    def construir(self) -> None:
        raise NotImplementedError

    def atualizar(self) -> None:
        pass

    def exibir(self) -> None:
        if self.sujo:
            self.sujo = False
            self.atualizar()

    def agendar(self, chave: str, funcao: Callable[[], None], atraso: int = 350) -> None:
        anterior = self._agendamentos.pop(chave, None)
        if anterior:
            self.after_cancel(anterior)

        def executar():
            self._agendamentos.pop(chave, None)
            funcao()

        self._agendamentos[chave] = self.after(atraso, executar)

    def rolar_ao_topo(self) -> None:
        self.rolagem._parent_canvas.yview_moveto(0)
