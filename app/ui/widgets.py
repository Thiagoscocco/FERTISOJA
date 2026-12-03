from __future__ import annotations

import re
import time
import tkinter as tk
from collections import deque
from typing import Callable, Iterable, Optional, Sequence

import customtkinter as ctk

from app.ui import tema
from app.ui.tema import fonte, icone

PADRAO_NUMERO = re.compile(r"^\d*([.,]\d*)?$")


def escala(widget) -> float:
    return ctk.ScalingTracker.get_widget_scaling(widget)


class _Estabilizador:
    def __init__(self, widget, ajustar: Callable[[], None], limite: int = 6, janela: float = 1.0):
        self._widget = widget
        self._ajustar = ajustar
        self._pendente = False
        self._limite = limite
        self._janela = janela
        self._historico: deque[float] = deque(maxlen=limite)

    def agendar(self, _=None) -> None:
        if not self._pendente:
            self._pendente = True
            self._widget.after_idle(self._executar)

    def _executar(self) -> None:
        self._pendente = False
        if self._widget.winfo_exists():
            self._ajustar()

    def permitir(self) -> bool:
        agora = time.monotonic()
        if len(self._historico) == self._limite and agora - self._historico[0] < self._janela:
            return False
        self._historico.append(agora)
        return True


class TextoAjustavel(ctk.CTkLabel):
    def __init__(self, master, texto: str = "", tamanho: int = 13, peso: str = "normal", cor=tema.TEXTO_SECUNDARIO, **kwargs):
        kwargs.setdefault("anchor", "w")
        kwargs.setdefault("justify", "left")
        super().__init__(master, text=texto, font=fonte(tamanho, peso), text_color=cor, **kwargs)
        self._largura = 0
        self._estabilizador = _Estabilizador(self, self._ajustar)
        self.bind("<Configure>", self._estabilizador.agendar, add="+")

    def _ajustar(self) -> None:
        largura = int(self.winfo_width() / escala(self)) - 8
        if largura > 40 and abs(largura - self._largura) > 12 and self._estabilizador.permitir():
            self._largura = largura
            self.configure(wraplength=largura)


def rotulo(master, texto: str, tamanho: int = 13, peso: str = "normal", cor=tema.TEXTO, **kwargs) -> ctk.CTkLabel:
    kwargs.setdefault("anchor", "w")
    return ctk.CTkLabel(master, text=texto, font=fonte(tamanho, peso), text_color=cor, **kwargs)


def botao(
    master,
    texto: str,
    comando: Callable,
    estilo: str = "primario",
    nome_icone: Optional[str] = None,
    **kwargs,
) -> ctk.CTkButton:
    estilos = {
        "primario": (tema.PRIMARIA, tema.PRIMARIA_HOVER, ("#FFFFFF", "#FFFFFF"), ("#FFFFFF", "#FFFFFF"), 0),
        "secundario": (tema.SUPERFICIE, tema.HOVER, tema.TEXTO, tema.TEXTO_SECUNDARIO, 1),
        "fantasma": ("transparent", tema.HOVER, tema.TEXTO_SECUNDARIO, tema.TEXTO_SECUNDARIO, 0),
    }
    fundo, hover, cor_texto, cor_icone, borda = estilos[estilo]
    kwargs.setdefault("height", 38)
    kwargs.setdefault("corner_radius", tema.RAIO_PEQUENO)
    return ctk.CTkButton(
        master,
        text=texto,
        command=comando,
        fg_color=fundo,
        hover_color=hover,
        text_color=cor_texto,
        border_width=borda,
        border_color=tema.BORDA_FORTE,
        font=fonte(13, "bold"),
        image=icone(nome_icone, 16, cor_icone) if nome_icone else None,
        compound="left",
        **kwargs,
    )


class Card(ctk.CTkFrame):
    def __init__(self, master, titulo: str = "", subtitulo: str = "", nome_icone: Optional[str] = None, **kwargs):
        super().__init__(
            master,
            fg_color=tema.SUPERFICIE,
            border_color=tema.BORDA,
            border_width=1,
            corner_radius=tema.RAIO,
            **kwargs,
        )
        self.grid_columnconfigure(0, weight=1)
        self.cabecalho = ctk.CTkFrame(self, fg_color="transparent")
        self.cabecalho.grid_columnconfigure(1, weight=1)
        if titulo:
            self.cabecalho.grid(row=0, column=0, sticky="ew", padx=tema.ESPACO, pady=(18, 0))
            imagem = icone(nome_icone, 18, tema.PRIMARIA_TEXTO) if nome_icone else None
            if imagem:
                ctk.CTkLabel(self.cabecalho, text="", image=imagem).grid(row=0, column=0, rowspan=2, sticky="n", padx=(0, 10), pady=2)
            rotulo(self.cabecalho, titulo, 15, "bold").grid(row=0, column=1, sticky="w")
            if subtitulo:
                TextoAjustavel(self.cabecalho, subtitulo, 12).grid(row=1, column=1, sticky="ew")
        self.corpo = ctk.CTkFrame(self, fg_color="transparent")
        self.corpo.grid(row=1, column=0, sticky="nsew", padx=tema.ESPACO, pady=(14 if titulo else tema.ESPACO, tema.ESPACO))
        self.corpo.grid_columnconfigure(0, weight=1)


class Grade(ctk.CTkFrame):
    def __init__(self, master, largura_minima: int = 420, maximo_colunas: int = 2, espaco: int = 16, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self._itens: list[tuple[ctk.CTkBaseClass, int]] = []
        self._largura_minima = largura_minima
        self._maximo = maximo_colunas
        self._espaco = espaco
        self._colunas = 0
        self._estabilizador = _Estabilizador(self, self._reorganizar, limite=4)
        self.bind("<Configure>", self._estabilizador.agendar, add="+")

    def adicionar(self, widget, largura: int = 1):
        self._itens.append((widget, largura))
        self._colunas = 0
        self._aplicar(max(self._colunas_para(self.winfo_width()), 1))
        return widget

    def _colunas_para(self, largura_px: int) -> int:
        largura = largura_px / escala(self)
        return max(1, min(self._maximo, int(largura // self._largura_minima)))

    def _reorganizar(self) -> None:
        colunas = self._colunas_para(self.winfo_width())
        if colunas != self._colunas and self._estabilizador.permitir():
            self._aplicar(colunas)

    def _aplicar(self, colunas: int) -> None:
        self._colunas = colunas
        for coluna in range(self._maximo):
            self.grid_columnconfigure(coluna, weight=1 if coluna < colunas else 0, uniform="grade" if coluna < colunas else "")
        linha = coluna = 0
        meio = self._espaco // 2
        for widget, largura in self._itens:
            largura = min(largura, colunas)
            if coluna + largura > colunas:
                linha, coluna = linha + 1, 0
            widget.grid(
                row=linha,
                column=coluna,
                columnspan=largura,
                sticky="nsew",
                padx=(0 if coluna == 0 else meio, 0 if coluna + largura == colunas else meio),
                pady=(0, self._espaco),
            )
            coluna += largura
            if coluna >= colunas:
                linha, coluna = linha + 1, 0


class Campo(ctk.CTkFrame):
    def __init__(
        self,
        master,
        titulo: str,
        unidade: str = "",
        obrigatorio: bool = False,
        valor: str = "",
        numerico: bool = True,
        dica: str = "",
        ao_mudar: Optional[Callable[[str], None]] = None,
        ao_confirmar: Optional[Callable[[], None]] = None,
    ):
        super().__init__(master, fg_color="transparent")
        self.grid_columnconfigure(0, weight=1)
        self.variavel = ctk.StringVar(value=valor)
        self._ao_mudar = ao_mudar
        self._ao_confirmar = ao_confirmar
        self._com_erro = False
        self._habilitado = True

        topo = ctk.CTkFrame(self, fg_color="transparent")
        topo.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        self._titulo = rotulo(topo, titulo, 12, "bold", tema.TEXTO_SECUNDARIO)
        self._titulo.pack(side="left")
        if obrigatorio:
            rotulo(topo, " *", 12, "bold", tema.ERRO).pack(side="left")
        if dica:
            marcador = ctk.CTkLabel(topo, text="", image=icone("info", 13, tema.TEXTO_SUAVE))
            marcador.pack(side="left", padx=(6, 0))
            Dica(marcador, dica)

        self._caixa = ctk.CTkFrame(
            self, fg_color=tema.SUPERFICIE_ALT, border_color=tema.BORDA, border_width=1, corner_radius=tema.RAIO_PEQUENO
        )
        self._caixa.grid(row=1, column=0, sticky="ew")
        self._caixa.grid_columnconfigure(0, weight=1)
        opcoes = {}
        if numerico:
            opcoes = {"validate": "key", "validatecommand": (self.register(self._validar), "%P")}
        self.entrada = ctk.CTkEntry(
            self._caixa,
            textvariable=self.variavel,
            fg_color=tema.SUPERFICIE_ALT,
            border_width=0,
            height=34,
            font=fonte(14),
            text_color=tema.TEXTO,
            **opcoes,
        )
        self.entrada.grid(row=0, column=0, sticky="ew", padx=(6, 2), pady=2)
        if unidade:
            rotulo(self._caixa, unidade, 12, cor=tema.TEXTO_SUAVE).grid(row=0, column=1, padx=(0, 12))

        self._mensagem = rotulo(self, "", 11, cor=tema.ERRO)
        self.entrada.bind("<FocusIn>", lambda _: self._pintar_borda(), add="+")
        self.entrada.bind("<FocusOut>", lambda _: self._sair(), add="+")
        self.entrada.bind("<Return>", lambda _: self._confirmar(), add="+")
        self.variavel.trace_add("write", self._mudou)

    @staticmethod
    def _validar(proposto: str) -> bool:
        return bool(PADRAO_NUMERO.match(proposto))

    def _mudou(self, *_):
        if self._com_erro:
            self.limpar_erro()
        if self._ao_mudar:
            self._ao_mudar(self.variavel.get())

    def _sair(self) -> None:
        self._pintar_borda(focado=False)
        if self._ao_confirmar:
            self._ao_confirmar()

    def _confirmar(self) -> None:
        if self._ao_confirmar:
            self._ao_confirmar()
        proximo = self.entrada._entry.tk_focusNext()
        if proximo is not None:
            proximo.focus_set()

    def _pintar_borda(self, focado: bool = True) -> None:
        if self._com_erro:
            cor = tema.ERRO
        elif focado:
            cor = tema.PRIMARIA
        else:
            cor = tema.BORDA
        self._caixa.configure(border_color=cor)

    def get(self) -> str:
        return self.variavel.get()

    def set(self, valor: str) -> None:
        if self.variavel.get() != valor:
            self.variavel.set(valor)

    def erro(self, mensagem: str) -> None:
        self._com_erro = True
        self._mensagem.configure(text=mensagem)
        self._mensagem.grid(row=2, column=0, sticky="w", pady=(3, 0))
        self._pintar_borda(focado=False)

    def limpar_erro(self) -> None:
        self._com_erro = False
        self._mensagem.grid_remove()
        self._pintar_borda(focado=self.focus_get() == self.entrada._entry)

    def habilitar(self, habilitado: bool) -> None:
        if habilitado == self._habilitado:
            return
        self._habilitado = habilitado
        self.entrada.configure(state="normal" if habilitado else "disabled")
        self._titulo.configure(text_color=tema.TEXTO_SECUNDARIO if habilitado else tema.TEXTO_SUAVE)
        self._caixa.configure(fg_color=tema.SUPERFICIE_ALT if habilitado else tema.FUNDO)
        self.entrada.configure(fg_color=tema.SUPERFICIE_ALT if habilitado else tema.FUNDO)

    def focar(self) -> None:
        self.entrada.focus_set()


class Segmentado(ctk.CTkFrame):
    def __init__(
        self,
        master,
        opcoes: Sequence[tuple[str, str]],
        valor: str,
        ao_mudar: Optional[Callable[[str], None]] = None,
        titulo: str = "",
        dica: str = "",
    ):
        super().__init__(master, fg_color="transparent")
        self._para_valor = {rotulo_opcao: valor_opcao for valor_opcao, rotulo_opcao in opcoes}
        self._para_rotulo = {valor_opcao: rotulo_opcao for valor_opcao, rotulo_opcao in opcoes}
        self._ao_mudar = ao_mudar
        self.grid_columnconfigure(0, weight=1)
        linha = 0
        if titulo:
            topo = ctk.CTkFrame(self, fg_color="transparent")
            topo.grid(row=0, column=0, sticky="w", pady=(0, 4))
            rotulo(topo, titulo, 12, "bold", tema.TEXTO_SECUNDARIO).pack(side="left")
            if dica:
                marcador = ctk.CTkLabel(topo, text="", image=icone("info", 13, tema.TEXTO_SUAVE))
                marcador.pack(side="left", padx=(6, 0))
                Dica(marcador, dica)
            linha = 1
        self.botoes = ctk.CTkSegmentedButton(
            self,
            values=[rotulo_opcao for _, rotulo_opcao in opcoes],
            command=self._selecionado,
            font=fonte(13, "bold"),
            height=34,
            corner_radius=tema.RAIO_PEQUENO,
            border_width=3,
            fg_color=tema.TRILHA_SEGMENTO,
            selected_color=tema.SEGMENTO_ATIVO,
            selected_hover_color=tema.SEGMENTO_ATIVO,
            unselected_color=tema.TRILHA_SEGMENTO,
            unselected_hover_color=tema.SEGMENTO_HOVER,
            text_color=tema.TEXTO,
        )
        self.botoes.grid(row=linha, column=0, sticky="ew")
        self.set(valor)

    def _selecionado(self, rotulo_opcao: str) -> None:
        if self._ao_mudar:
            self._ao_mudar(self._para_valor[rotulo_opcao])

    def set(self, valor: str) -> None:
        rotulo_opcao = self._para_rotulo.get(valor)
        if rotulo_opcao and self.botoes.get() != rotulo_opcao:
            self.botoes.set(rotulo_opcao)

    def get(self) -> str:
        return self._para_valor.get(self.botoes.get(), "")


class Selo(ctk.CTkLabel):
    def __init__(self, master, texto: str = "", cor: Optional[str] = None, largura: int = 0, altura: int = 24, tamanho: int = 12, **kwargs):
        self._largura = largura
        super().__init__(master, text="", font=fonte(tamanho, "bold"), corner_radius=altura // 2 - 2, height=altura, width=largura, **kwargs)
        self.definir(texto, cor)

    def definir(self, texto: str, cor: Optional[str] = None) -> None:
        if not texto:
            self.configure(text="—", fg_color="transparent", text_color=tema.TEXTO_SUAVE)
            return
        cor = cor or tema.cor_atual(tema.TEXTO_SECUNDARIO)
        rotulo_selo = texto if self._largura else f"  {texto}  "
        self.configure(text=rotulo_selo, fg_color=(_misturar(cor, "#FFFFFF", 0.84), _misturar(cor, "#171B21", 0.74)), text_color=cor)


def _misturar(cor: str, fundo: str, proporcao: float) -> str:
    a = [int(cor[i : i + 2], 16) for i in (1, 3, 5)]
    b = [int(fundo[i : i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x * (1 - proporcao) + y * proporcao):02X}" for x, y in zip(a, b))


class Indicador(ctk.CTkFrame):
    def __init__(self, master, titulo: str, nome_icone: Optional[str] = None, tom: Optional[tuple] = None):
        fundo, borda, borda_realce = tom or (tema.SUPERFICIE, tema.BORDA, None)
        super().__init__(master, fg_color=fundo, border_color=borda, border_width=1, corner_radius=tema.RAIO)
        self.grid_columnconfigure(0, weight=1)
        topo = ctk.CTkFrame(self, fg_color="transparent")
        topo.grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 0))
        imagem = icone(nome_icone, 15, tema.TEXTO_SUAVE) if nome_icone else None
        if imagem:
            ctk.CTkLabel(topo, text="", image=imagem).pack(side="left", padx=(0, 6))
        rotulo(topo, titulo, 12, "bold", tema.TEXTO_SECUNDARIO).pack(side="left")
        self.valor = rotulo(self, "—", 26, "bold", tema.TEXTO)
        self.valor.configure(font=fonte(26, "bold", titulo=True))
        self.valor.grid(row=1, column=0, sticky="w", padx=18, pady=(2, 0))
        self.detalhe = rotulo(self, "", 12, cor=tema.TEXTO_SUAVE, justify="left", wraplength=220)
        self.detalhe.grid(row=2, column=0, sticky="ew", padx=18, pady=(0, 16))
        if borda_realce:
            self._bordas = (borda, borda_realce)
            for widget in (self, topo, self.valor, self.detalhe, *topo.winfo_children()):
                widget.bind("<Enter>", self._entrar, add="+")
                widget.bind("<Leave>", self._sair, add="+")

    def _entrar(self, _=None) -> None:
        self.configure(border_color=self._bordas[1], border_width=2)

    def _sair(self, _=None) -> None:
        x, y = self.winfo_pointerxy()
        dentro = self.winfo_rootx() <= x < self.winfo_rootx() + self.winfo_width() and self.winfo_rooty() <= y < self.winfo_rooty() + self.winfo_height()
        if not dentro:
            self.configure(border_color=self._bordas[0], border_width=1)

    def definir(self, valor: str, detalhe: str = "", cor=tema.TEXTO) -> None:
        self.valor.configure(text=valor, text_color=cor)
        self.detalhe.configure(text=detalhe)


class Aviso(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, corner_radius=tema.RAIO_PEQUENO, fg_color=tema.INFO_SUAVE)
        self.grid_columnconfigure(1, weight=1)
        self._icone = ctk.CTkLabel(self, text="")
        self._icone.grid(row=0, column=0, sticky="n", padx=(14, 10), pady=12)
        self._texto = TextoAjustavel(self, "", 13, cor=tema.TEXTO)
        self._texto.grid(row=0, column=1, sticky="ew", pady=10)
        self._acao = None

    def mostrar(self, tipo: str, texto: str, acao: Optional[tuple[str, Callable]] = None) -> None:
        cor, suave = tema.TONS[tipo]
        self.configure(fg_color=suave)
        self._icone.configure(image=icone(tipo, 16, cor))
        self._texto.configure(text=texto)
        if self._acao is not None:
            self._acao.destroy()
            self._acao = None
        if acao:
            self._acao = ctk.CTkButton(
                self,
                text=acao[0],
                command=acao[1],
                fg_color="transparent",
                hover_color=tema.HOVER,
                text_color=cor,
                font=fonte(13, "bold"),
                height=30,
                width=10,
            )
            self._acao.grid(row=0, column=2, padx=(8, 10))
        if not self.winfo_manager():
            self.grid()

    @property
    def visivel(self) -> bool:
        return bool(self.winfo_manager())

    def ocultar(self) -> None:
        if self.winfo_manager():
            self.grid_remove()


class ListaValores(ctk.CTkFrame):
    def __init__(self, master, alinhar_valor: str = "e", largura_valor: int = 340):
        super().__init__(master, fg_color="transparent")
        self.grid_columnconfigure(0, weight=1)
        self._alinhar = alinhar_valor
        self._largura_valor = largura_valor

    def definir(self, linhas: Iterable[tuple[str, str]], vazio: str = "Nenhum item.") -> None:
        for widget in self.winfo_children():
            widget.destroy()
        linhas = list(linhas)
        if not linhas:
            rotulo(self, vazio, 13, cor=tema.TEXTO_SUAVE).grid(row=0, column=0, sticky="w", pady=8)
            return
        for indice, (nome, valor) in enumerate(linhas):
            if indice:
                ctk.CTkFrame(self, height=1, fg_color=tema.BORDA).grid(row=indice * 2 - 1, column=0, columnspan=2, sticky="ew")
            rotulo(self, nome, 13, cor=tema.TEXTO).grid(row=indice * 2, column=0, sticky="w", pady=9)
            rotulo(self, valor, 13, "bold", tema.TEXTO, justify="right", wraplength=self._largura_valor).grid(
                row=indice * 2, column=1, sticky=self._alinhar, padx=(16, 0), pady=9
            )


class ListaMensagens(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color="transparent")
        self.grid_columnconfigure(1, weight=1)

    def definir(self, mensagens: Iterable[str], vazio: str = "Sem observações.") -> None:
        for widget in self.winfo_children():
            widget.destroy()
        mensagens = [m for m in mensagens if m and m.strip()]
        if not mensagens:
            rotulo(self, vazio, 13, cor=tema.TEXTO_SUAVE).grid(row=0, column=0, columnspan=2, sticky="w")
            return
        for indice, mensagem in enumerate(mensagens):
            alerta = mensagem.upper().startswith("ATENÇÃO") or mensagem.startswith("Atenção")
            cor = tema.AVISO if alerta else tema.PRIMARIA_TEXTO
            if alerta:
                marcador = ctk.CTkLabel(self, text="", image=icone("aviso", 14, tema.AVISO))
            else:
                marcador = ctk.CTkFrame(self, width=6, height=6, corner_radius=3, fg_color=cor)
            marcador.grid(row=indice, column=0, sticky="n", padx=(2, 12), pady=(9 if not alerta else 4, 0))
            TextoAjustavel(self, mensagem, 13, cor=tema.AVISO if alerta else tema.TEXTO).grid(
                row=indice, column=1, sticky="ew", pady=(0, 8)
            )


class EstadoVazio(ctk.CTkFrame):
    def __init__(self, master, titulo: str, texto: str, nome_icone: str, acao: Optional[tuple[str, Callable]] = None):
        super().__init__(master, fg_color=tema.SUPERFICIE, border_color=tema.BORDA, border_width=1, corner_radius=tema.RAIO)
        self.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(self, text="", image=icone(nome_icone, 40, tema.TEXTO_SUAVE)).grid(row=0, column=0, pady=(48, 14))
        rotulo(self, titulo, 17, "bold", anchor="center").grid(row=1, column=0)
        self.texto = rotulo(self, texto, 13, cor=tema.TEXTO_SECUNDARIO, anchor="center", justify="center", wraplength=460)
        self.texto.grid(row=2, column=0, pady=(6, 18), padx=24)
        if acao:
            botao(self, acao[0], acao[1], "secundario", "seta").grid(row=3, column=0, pady=(0, 48))
        else:
            ctk.CTkFrame(self, height=30, fg_color="transparent").grid(row=3, column=0)


class Dica:
    def __init__(self, widget, texto: str, atraso: int = 450):
        self.widget = widget
        self.texto = texto
        self.atraso = atraso
        self._agendado = None
        self._janela: Optional[tk.Toplevel] = None
        widget.bind("<Enter>", self._agendar, add="+")
        widget.bind("<Leave>", self._esconder, add="+")
        widget.bind("<ButtonPress>", self._esconder, add="+")

    def _agendar(self, _=None) -> None:
        self._cancelar()
        self._agendado = self.widget.after(self.atraso, self._mostrar)

    def _cancelar(self) -> None:
        if self._agendado:
            self.widget.after_cancel(self._agendado)
            self._agendado = None

    def _mostrar(self) -> None:
        if self._janela or not self.texto:
            return
        x = self.widget.winfo_rootx() + 4
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
        self._janela = janela = tk.Toplevel(self.widget)
        janela.wm_overrideredirect(True)
        janela.wm_geometry(f"+{x}+{y}")
        janela.attributes("-topmost", True)
        escuro = ctk.get_appearance_mode() == "Dark"
        tk.Label(
            janela,
            text=self.texto,
            justify="left",
            wraplength=320,
            background="#2B313A" if escuro else "#1F2630",
            foreground="#F2F4F7",
            padx=10,
            pady=6,
            font=(fonte(12).cget("family"), 10),
        ).pack()

    def _esconder(self, _=None) -> None:
        self._cancelar()
        if self._janela:
            self._janela.destroy()
            self._janela = None


def habilitar_rolagem_linux(raiz: ctk.CTk) -> None:
    def rolar(evento):
        widget = evento.widget
        while widget is not None:
            if isinstance(widget, ctk.CTkScrollableFrame):
                widget._parent_canvas.yview_scroll(-3 if evento.num == 4 else 3, "units")
                return "break"
            widget = getattr(widget, "master", None)
        return None

    raiz.bind_all("<Button-4>", rolar, add="+")
    raiz.bind_all("<Button-5>", rolar, add="+")
