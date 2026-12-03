from __future__ import annotations

import tempfile
import threading
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Callable

import customtkinter as ctk
from PIL import Image

from app.exportacao.email import carregar_config, enviar_laudo, separar_destinatarios
from app.exportacao.laudo import TABELAS, coletar_tabelas, gerar_laudo
from app.ui import tema
from app.ui.paginas.base import Pagina
from app.ui.tema import fonte
from app.ui.widgets import Aviso, Campo, Card, Grade, botao, rotulo

PRODUTOR = (
    ("produtor", "Produtor"),
    ("municipio", "Município / UF"),
    ("talhao", "Talhão"),
    ("ano", "Ano"),
    ("safra", "Safra"),
)
NOME_ARQUIVO = "Laudo_FertiSoja.png"


class PaginaLaudo(Pagina):
    titulo = "Laudo"
    subtitulo = "Gere o laudo em PNG A4, pré-visualize e envie por e-mail."
    nome_icone = "laudo"

    def construir(self) -> None:
        botao(self.acoes, "Pré-visualizar", self.pre_visualizar, "secundario", "visualizar").pack(side="left", padx=(0, 10))
        botao(self.acoes, "Salvar PNG", self.salvar_png, "primario", "salvar").pack(side="left")
        self._ocupado = False

        self.aviso = Aviso(self.conteudo)
        self.aviso.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        self.aviso.ocultar()

        grade = Grade(self.conteudo, largura_minima=500, maximo_colunas=2)
        grade.grid(row=1, column=0, sticky="ew")
        identificacao = grade.adicionar(Card(grade, "Identificação", "Dados impressos no cabeçalho do laudo.", "analise"))
        campos = Grade(identificacao.corpo, largura_minima=200, maximo_colunas=2, espaco=14)
        campos.grid(row=0, column=0, sticky="ew")
        self.campos = {}
        for chave, titulo in PRODUTOR:
            self.campos[chave] = campos.adicionar(Campo(campos, titulo, numerico=False))

        conteudo = grade.adicionar(Card(grade, "Conteúdo", "Escolha as tabelas que farão parte do laudo.", "laudo"))
        atalhos = ctk.CTkFrame(conteudo.cabecalho, fg_color="transparent")
        atalhos.grid(row=0, column=2, rowspan=2, sticky="e")
        botao(atalhos, "Todas", lambda: self._marcar(True), "fantasma", height=28, width=60).pack(side="left")
        botao(atalhos, "Nenhuma", lambda: self._marcar(False), "fantasma", height=28, width=70).pack(side="left")
        lista = ctk.CTkFrame(conteudo.corpo, fg_color="transparent")
        lista.grid(row=0, column=0, sticky="ew")
        lista.grid_columnconfigure((0, 1), weight=1, uniform="tabelas")
        self.tabelas = {}
        for indice, (chave, titulo) in enumerate(TABELAS):
            variavel = ctk.BooleanVar(value=True)
            ctk.CTkCheckBox(
                lista,
                text=titulo,
                variable=variavel,
                font=fonte(13),
                text_color=tema.TEXTO,
                fg_color=tema.PRIMARIA,
                hover_color=tema.PRIMARIA_HOVER,
                border_color=tema.BORDA_FORTE,
                checkbox_width=20,
                checkbox_height=20,
                corner_radius=5,
            ).grid(row=indice // 2, column=indice % 2, sticky="w", pady=6)
            self.tabelas[chave] = variavel

        envio = grade.adicionar(Card(grade, "Enviar por e-mail", "Requer a configuração SMTP em config/.env.", "email"), largura=2)
        envio.corpo.grid_columnconfigure(0, weight=1)
        self.email = Campo(envio.corpo, "Destinatários", numerico=False, dica="Separe vários endereços com vírgula ou ponto e vírgula.")
        self.email.grid(row=0, column=0, sticky="ew", padx=(0, 12))
        self.botao_email = botao(envio.corpo, "Enviar", self.enviar_email, "secundario", "email", width=120)
        self.botao_email.grid(row=0, column=1, sticky="s")

    def atualizar(self) -> None:
        sessao = self.sessao
        faltando = [nome for etapa, nome in (("calagem", "Calagem"), ("adubacao", "Adubação"), ("fertilizantes", "Fertilizantes"))
                    if sessao.analise_calculada and not sessao.confirmada(etapa)]
        if not sessao.analise_calculada:
            self.aviso.mostrar("aviso", "Calcule a análise de solo (F5) antes de gerar o laudo.")
        elif faltando:
            self.aviso.mostrar("aviso", f"Etapas ainda não calculadas: {', '.join(faltando)}. O laudo usará os valores atuais dessas etapas.")
        else:
            self.aviso.ocultar()

    def _marcar(self, valor: bool) -> None:
        for variavel in self.tabelas.values():
            variavel.set(valor)

    def _dados(self):
        selecionadas = {chave for chave, variavel in self.tabelas.items() if variavel.get()}
        if not selecionadas:
            raise ValueError("Selecione pelo menos uma tabela para exportar.")
        dados = {chave: campo.get().strip() for chave, campo in self.campos.items()}
        return dados, selecionadas, coletar_tabelas(self.sessao)

    def _em_segundo_plano(self, mensagem: str, tarefa: Callable[[], object], concluir: Callable[[object], None]) -> None:
        if self._ocupado:
            return
        self._ocupado = True
        self.aviso.mostrar("info", mensagem)
        self.app.configure(cursor="watch")
        resultado: dict = {}

        def executar():
            try:
                resultado["valor"] = tarefa()
            except Exception as exc:  # noqa: BLE001
                resultado["erro"] = exc

        linha = threading.Thread(target=executar, daemon=True)
        linha.start()

        def verificar():
            if linha.is_alive():
                self.after(100, verificar)
                return
            self._ocupado = False
            self.app.configure(cursor="")
            if "erro" in resultado:
                self.aviso.mostrar("erro", str(resultado["erro"]))
                messagebox.showerror("Laudo", str(resultado["erro"]), parent=self)
            else:
                concluir(resultado.get("valor"))

        self.after(100, verificar)

    def salvar_png(self) -> None:
        try:
            dados, selecionadas, tabelas = self._dados()
        except ValueError as exc:
            self.app.navegar(len(self.app.paginas) - 1)
            self.aviso.mostrar("erro", str(exc))
            return
        destino = filedialog.asksaveasfilename(
            parent=self,
            title="Salvar laudo FertiSoja em PNG",
            initialfile=NOME_ARQUIVO,
            defaultextension=".png",
            filetypes=[("Imagem PNG", "*.png")],
        )
        if not destino:
            return

        def concluir(_):
            self.aviso.mostrar("sucesso", f"Laudo salvo em {destino}")
            self.app.status("Laudo PNG salvo.")
            self.sessao.confirmar("laudo")
            self.app.atualizar_etapas()

        self._em_segundo_plano("Gerando o laudo…", lambda: gerar_laudo(destino, dados, tabelas, selecionadas), concluir)

    def pre_visualizar(self) -> None:
        try:
            dados, selecionadas, tabelas = self._dados()
        except ValueError as exc:
            self.aviso.mostrar("erro", str(exc))
            return
        def gerar():
            with tempfile.TemporaryDirectory() as pasta:
                arquivo = Path(pasta) / NOME_ARQUIVO
                gerar_laudo(arquivo, dados, tabelas, selecionadas)
                with Image.open(arquivo) as imagem:
                    return imagem.copy()

        def concluir(imagem):
            self.aviso.ocultar()
            JanelaPrevia(self, imagem)

        self._em_segundo_plano("Gerando a pré-visualização…", gerar, concluir)

    def enviar_email(self) -> None:
        try:
            dados, selecionadas, tabelas = self._dados()
            destinatarios = separar_destinatarios(self.email.get())
            config = carregar_config()
        except ValueError as exc:
            self.aviso.mostrar("erro", str(exc))
            messagebox.showerror("Laudo", str(exc), parent=self)
            return

        def enviar():
            with tempfile.TemporaryDirectory() as pasta:
                arquivo = Path(pasta) / NOME_ARQUIVO
                gerar_laudo(arquivo, dados, tabelas, selecionadas)
                enviar_laudo(config, destinatarios, arquivo)

        def concluir(_):
            self.aviso.mostrar("sucesso", f"Laudo enviado para {', '.join(destinatarios)}.")
            self.app.status("E-mail enviado com o laudo PNG.")
            self.sessao.confirmar("laudo")
            self.app.atualizar_etapas()

        self._em_segundo_plano("Enviando o e-mail…", enviar, concluir)


class JanelaPrevia(ctk.CTkToplevel):
    def __init__(self, master, imagem: Image.Image):
        super().__init__(master, fg_color=tema.FUNDO)
        self.title("Pré-visualização do laudo")
        altura = int(self.winfo_screenheight() * 0.85)
        largura = int(altura * imagem.width / imagem.height) + 60
        self.geometry(f"{largura}x{altura}+{(self.winfo_screenwidth() - largura) // 2}+20")
        self.transient(master.winfo_toplevel())
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        topo = ctk.CTkFrame(self, fg_color="transparent")
        topo.grid(row=0, column=0, sticky="ew", padx=16, pady=(12, 8))
        rotulo(topo, "Pré-visualização · A4", 14, "bold").pack(side="left")
        botao(topo, "Fechar", self.destroy, "secundario", width=90, height=32).pack(side="right")

        rolagem = ctk.CTkScrollableFrame(self, fg_color="transparent")
        rolagem.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))
        largura_imagem = largura - 90
        self._imagem = ctk.CTkImage(light_image=imagem, dark_image=imagem, size=(largura_imagem, int(largura_imagem * imagem.height / imagem.width)))
        ctk.CTkLabel(rolagem, text="", image=self._imagem).pack()
        self.bind("<Escape>", lambda _: self.destroy())
        self.after(150, self.focus_force)
