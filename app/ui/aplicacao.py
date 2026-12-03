from __future__ import annotations

import sys
from datetime import datetime
from typing import Callable

import customtkinter as ctk

from app import preferencias
from app.recursos import ICONE_JANELA, IMAGEM_PRINCIPAL, LOGO_AUTOR
from app.sessao import Sessao
from app.ui import tema
from app.ui.paginas.adubacao import PaginaAdubacao
from app.ui.paginas.analise import PaginaAnalise
from app.ui.paginas.calagem import PaginaCalagem
from app.ui.paginas.diagnostico import PaginaDiagnostico
from app.ui.paginas.fertilizantes import PaginaFertilizantes
from app.ui.paginas.laudo import PaginaLaudo
from app.ui.paginas.resultados import PaginaResultados
from app.ui.sobre import JanelaSobre
from app.ui.tema import fonte, icone
from app.ui.widgets import Dica, Segmentado, botao, habilitar_rolagem_linux, rotulo

PAGINAS = (
    PaginaAnalise,
    PaginaDiagnostico,
    PaginaCalagem,
    PaginaAdubacao,
    PaginaFertilizantes,
    PaginaResultados,
    PaginaLaudo,
)
TEMAS = (("Light", "Claro"), ("Dark", "Escuro"), ("System", "Sistema"))


class ItemNavegacao(ctk.CTkFrame):
    def __init__(self, master, numero: int, titulo: str, nome_icone: str, comando: Callable[[], None]):
        super().__init__(master, fg_color="transparent", corner_radius=tema.RAIO_PEQUENO, height=44)
        self.grid_propagate(False)
        self.grid_columnconfigure(2, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._comando = comando
        self._ativo = False
        self._nome_icone = nome_icone

        self._marca = ctk.CTkFrame(self, width=3, height=20, corner_radius=2, fg_color="transparent")
        self._marca.grid(row=0, column=0, padx=(4, 8))
        self._icone = ctk.CTkLabel(self, text="", width=22)
        self._icone.grid(row=0, column=1, padx=(0, 12))
        self._texto = rotulo(self, titulo, 13)
        self._texto.grid(row=0, column=2, sticky="w")
        self._estado = ctk.CTkLabel(self, text="", width=20)
        self._estado.grid(row=0, column=3, padx=(4, 10))
        self._numero = numero

        for widget in (self, self._icone, self._texto, self._estado, self._marca):
            widget.bind("<Button-1>", lambda _: self._comando(), add="+")
            widget.bind("<Enter>", lambda _: self._hover(True), add="+")
            widget.bind("<Leave>", lambda _: self._hover(False), add="+")
        self.definir(False, False)

    def _hover(self, dentro: bool) -> None:
        if not self._ativo:
            self.configure(fg_color=tema.HOVER if dentro else "transparent")

    def definir(self, ativo: bool, concluido: bool) -> None:
        self._ativo = ativo
        cor = tema.PRIMARIA_TEXTO if ativo else tema.TEXTO_SECUNDARIO
        self.configure(fg_color=tema.PRIMARIA_SUAVE if ativo else "transparent")
        self._marca.configure(fg_color=tema.PRIMARIA if ativo else "transparent")
        self._icone.configure(image=icone(self._nome_icone, 18, cor))
        self._texto.configure(text_color=tema.PRIMARIA_TEXTO if ativo else tema.TEXTO, font=fonte(13, "bold" if ativo else "normal"))
        self._estado.configure(image=icone("check", 14, tema.PRIMARIA_TEXTO) if concluido else None)


class Aplicacao(ctk.CTk):
    def __init__(self) -> None:
        self.preferencias = preferencias.carregar()
        ctk.set_appearance_mode(self.preferencias["tema"])
        super().__init__(fg_color=tema.FUNDO)
        self.sessao = Sessao()
        self.indice_atual = -1
        self._tela_cheia = False

        self.title("FertiSoja — Recomendação de calagem e adubação para soja")
        if sys.platform == "win32" and ICONE_JANELA.exists():
            self.iconbitmap(str(ICONE_JANELA))
        self._posicionar_janela()

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._construir_lateral()
        self._construir_principal()
        self.paginas = [classe(self.area_paginas, self, self.area_acoes) for classe in PAGINAS]
        self._configurar_atalhos()
        habilitar_rolagem_linux(self)
        self.navegar(0)
        self.status("Pronto. Preencha a análise de solo e pressione Calcular (F5).")
        if not self.preferencias["boas_vindas_vistas"]:
            self.after(400, self._boas_vindas)

    def _posicionar_janela(self) -> None:
        largura, altura = 1360, 860
        x = max(0, (self.winfo_screenwidth() - largura) // 2)
        y = max(0, (self.winfo_screenheight() - altura) // 3)
        self.geometry(f"{largura}x{altura}+{x}+{y}")
        self.minsize(1120, 700)
        if sys.platform == "win32":
            self.after(50, lambda: self.state("zoomed"))
        else:
            self.after(50, lambda: self.attributes("-zoomed", True))

    def _construir_lateral(self) -> None:
        lateral = ctk.CTkFrame(self, width=tema.LARGURA_LATERAL, corner_radius=0, fg_color=tema.LATERAL)
        lateral.grid(row=0, column=0, rowspan=2, sticky="nsw")
        lateral.grid_propagate(False)
        lateral.grid_columnconfigure(0, weight=1)
        lateral.grid_rowconfigure(3, weight=1)
        ctk.CTkFrame(self, width=1, corner_radius=0, fg_color=tema.BORDA).grid(row=0, column=0, rowspan=2, sticky="nse")

        marca = ctk.CTkFrame(lateral, fg_color="transparent")
        marca.grid(row=0, column=0, sticky="ew", padx=18, pady=(22, 18))
        logo = tema.imagem_recortada(str(IMAGEM_PRINCIPAL), 42)
        if logo:
            ctk.CTkLabel(marca, text="", image=logo).grid(row=0, column=0, rowspan=2, padx=(0, 12))
        rotulo(marca, "FertiSoja", 19, "bold").grid(row=0, column=1, sticky="sw")
        rotulo(marca, "Calagem e adubação · soja", 11, cor=tema.TEXTO_SUAVE).grid(row=1, column=1, sticky="nw")

        rotulo(lateral, "FLUXO DE TRABALHO", 11, "bold", tema.TEXTO_SUAVE).grid(row=1, column=0, sticky="w", padx=24, pady=(4, 6))
        navegacao = ctk.CTkFrame(lateral, fg_color="transparent")
        navegacao.grid(row=2, column=0, sticky="ew", padx=12)
        navegacao.grid_columnconfigure(0, weight=1)
        self.itens_navegacao = []
        for indice, classe in enumerate(PAGINAS):
            item = ItemNavegacao(navegacao, indice + 1, classe.titulo, classe.nome_icone, lambda i=indice: self.navegar(i))
            item.grid(row=indice, column=0, sticky="ew", pady=1)
            self.itens_navegacao.append(item)

        rodape = ctk.CTkFrame(lateral, fg_color="transparent")
        rodape.grid(row=4, column=0, sticky="ew", padx=18, pady=(10, 18))
        rodape.grid_columnconfigure(0, weight=1)
        rotulo(rodape, "APARÊNCIA", 11, "bold", tema.TEXTO_SUAVE).grid(row=0, column=0, sticky="w", pady=(0, 6))
        self.seletor_tema = Segmentado(rodape, TEMAS, self.preferencias["tema"], self._mudar_tema)
        self.seletor_tema.grid(row=1, column=0, sticky="ew")

        acoes = ctk.CTkFrame(rodape, fg_color="transparent")
        acoes.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        acoes.grid_columnconfigure((0, 1), weight=1)
        botao(acoes, "Sobre", self._abrir_sobre, "fantasma", "info", height=32).grid(row=0, column=0, sticky="ew", padx=(0, 4))
        self.botao_tela_cheia = botao(acoes, "Tela cheia", self.alternar_tela_cheia, "fantasma", "tela_cheia", height=32)
        self.botao_tela_cheia.grid(row=0, column=1, sticky="ew", padx=(4, 0))
        Dica(self.botao_tela_cheia, "Alternar tela cheia (F11)")

        ctk.CTkFrame(rodape, height=1, fg_color=tema.BORDA).grid(row=3, column=0, sticky="ew", pady=14)
        autor = ctk.CTkFrame(rodape, fg_color="transparent")
        autor.grid(row=4, column=0, sticky="ew")
        autor.grid_columnconfigure(1, weight=1)
        logo_autor = tema.imagem_recortada(str(LOGO_AUTOR), 58, (tema.TEXTO_SUAVE[0], "#5E6878"))
        if logo_autor:
            ctk.CTkLabel(autor, text="", image=logo_autor).grid(row=0, column=0, rowspan=2, padx=(0, 10))
        rotulo(autor, "Desenvolvido por", 10, cor=tema.TEXTO_SUAVE).grid(row=0, column=1, sticky="sw")
        rotulo(autor, "Thiagoscocco · UFRGS 2025", 11, "bold", tema.TEXTO_SECUNDARIO).grid(row=1, column=1, sticky="nw")

    def _construir_principal(self) -> None:
        principal = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        principal.grid(row=0, column=1, sticky="nsew")
        principal.grid_columnconfigure(0, weight=1)
        principal.grid_rowconfigure(1, weight=1)

        cabecalho = ctk.CTkFrame(principal, fg_color="transparent")
        cabecalho.grid(row=0, column=0, sticky="ew", padx=32, pady=(26, 14))
        cabecalho.grid_columnconfigure(1, weight=1)
        self.icone_pagina = ctk.CTkLabel(cabecalho, text="", width=48, height=48, corner_radius=12, fg_color=tema.PRIMARIA_SUAVE)
        self.icone_pagina.grid(row=0, column=0, rowspan=2, padx=(0, 16))
        self.titulo_pagina = rotulo(cabecalho, "", 24, "bold")
        self.titulo_pagina.configure(font=fonte(24, "bold", titulo=True))
        self.titulo_pagina.grid(row=0, column=1, sticky="sw")
        self.subtitulo_pagina = rotulo(cabecalho, "", 13, cor=tema.TEXTO_SECUNDARIO)
        self.subtitulo_pagina.grid(row=1, column=1, sticky="nw")

        direita = ctk.CTkFrame(cabecalho, fg_color="transparent")
        direita.grid(row=0, column=2, rowspan=2, sticky="e")
        self.alerta_desatualizado = ctk.CTkButton(
            direita,
            text="Dados alterados · recalcular",
            command=self.calcular,
            image=icone("aviso", 15, tema.AVISO),
            compound="left",
            fg_color=tema.AVISO_SUAVE,
            hover_color=tema.HOVER,
            text_color=tema.AVISO,
            font=fonte(12, "bold"),
            height=32,
            corner_radius=16,
        )
        Dica(self.alerta_desatualizado, "A análise foi alterada depois do último cálculo. Clique ou pressione F5.")
        self.area_acoes = ctk.CTkFrame(direita, fg_color="transparent", width=1, height=1)
        self.area_acoes.grid(row=0, column=1)

        self.area_paginas = ctk.CTkFrame(principal, fg_color="transparent")
        self.area_paginas.grid(row=1, column=0, sticky="nsew")
        self.area_paginas.grid_columnconfigure(0, weight=1)
        self.area_paginas.grid_rowconfigure(0, weight=1)

        barra = ctk.CTkFrame(principal, height=30, corner_radius=0, fg_color=tema.LATERAL)
        barra.grid(row=2, column=0, sticky="ew")
        barra.grid_columnconfigure(0, weight=1)
        ctk.CTkFrame(barra, height=1, corner_radius=0, fg_color=tema.BORDA).place(relx=0, rely=0, relwidth=1)
        self.texto_status = rotulo(barra, "", 12, cor=tema.TEXTO_SECUNDARIO)
        self.texto_status.grid(row=0, column=0, sticky="w", padx=20, pady=5)
        rotulo(barra, "F5 calcular   ·   Ctrl+1…7 navegar   ·   Ctrl+S salvar laudo   ·   F11 tela cheia", 11, cor=tema.TEXTO_SUAVE).grid(
            row=0, column=1, sticky="e", padx=20
        )

    def _configurar_atalhos(self) -> None:
        self.bind("<F5>", lambda _: self.calcular())
        self.bind("<F11>", lambda _: self.alternar_tela_cheia())
        self.bind("<Escape>", lambda _: self._tela_cheia and self.alternar_tela_cheia())
        self.bind("<Control-s>", lambda _: self.paginas[-1].salvar_png())
        self.bind("<Control-S>", lambda _: self.paginas[-1].salvar_png())
        for indice in range(len(PAGINAS)):
            self.bind(f"<Control-Key-{indice + 1}>", lambda _, i=indice: self.navegar(i))

    def navegar(self, indice: int) -> None:
        if indice == self.indice_atual:
            return
        if 0 <= self.indice_atual < len(self.paginas):
            atual = self.paginas[self.indice_atual]
            atual.grid_remove()
            atual.acoes.pack_forget()
        self.indice_atual = indice
        pagina = self.paginas[indice]
        pagina.grid(row=0, column=0, sticky="nsew")
        pagina.acoes.pack(side="left")
        self.titulo_pagina.configure(text=pagina.titulo)
        self.subtitulo_pagina.configure(text=pagina.subtitulo)
        self.icone_pagina.configure(image=icone(pagina.nome_icone, 24, tema.PRIMARIA_TEXTO))
        pagina.exibir()
        pagina.rolar_ao_topo()
        self._atualizar_navegacao()

    def _atualizar_navegacao(self) -> None:
        sessao = self.sessao
        etapas = [sessao.confirmada(etapa) for etapa in ("calagem", "adubacao", "fertilizantes")]
        concluidos = (
            sessao.analise_calculada,
            sessao.analise_calculada,
            *etapas,
            sessao.analise_calculada and all(etapas),
            sessao.confirmada("laudo"),
        )
        for indice, item in enumerate(self.itens_navegacao):
            item.definir(indice == self.indice_atual, concluidos[indice])
        if sessao.desatualizado:
            self.alerta_desatualizado.grid(row=0, column=0, padx=(0, 12))
        else:
            self.alerta_desatualizado.grid_remove()

    def atualizar_etapas(self) -> None:
        self._atualizar_navegacao()

    def notificar(self) -> None:
        for pagina in self.paginas:
            pagina.sujo = True
        self.paginas[self.indice_atual].exibir()
        self._atualizar_navegacao()

    def marcar_desatualizado(self) -> None:
        if self.sessao.analise_calculada and not self.sessao.desatualizado:
            self.sessao.desatualizado = True
            self._atualizar_navegacao()

    def calcular(self) -> None:
        analise = self.paginas[0]
        if not analise.validar():
            self.navegar(0)
            self.status("Revise os campos destacados na análise de solo.")
            return
        try:
            self.sessao.calcular_tudo()
        except ValueError as exc:
            self.navegar(0)
            analise.aviso.mostrar("erro", f"Entrada inválida: {exc}")
            return
        analise.calculo_concluido()
        self.notificar()
        self.status("Recomendação calculada.")

    def status(self, mensagem: str) -> None:
        self.texto_status.configure(text=f"{datetime.now():%H:%M}   {mensagem}")

    def alternar_tela_cheia(self) -> None:
        self._tela_cheia = not self._tela_cheia
        self.attributes("-fullscreen", self._tela_cheia)
        self.botao_tela_cheia.configure(
            text="Janela" if self._tela_cheia else "Tela cheia",
            image=icone("sair_tela_cheia" if self._tela_cheia else "tela_cheia", 16, tema.TEXTO_SECUNDARIO),
        )

    def _mudar_tema(self, valor: str) -> None:
        ctk.set_appearance_mode(valor)
        self.preferencias["tema"] = valor
        preferencias.salvar(self.preferencias)

    def _abrir_sobre(self) -> None:
        JanelaSobre(self)

    def _boas_vindas(self) -> None:
        self.preferencias["boas_vindas_vistas"] = True
        preferencias.salvar(self.preferencias)
        self._abrir_sobre()
