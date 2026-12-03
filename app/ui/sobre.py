from __future__ import annotations

import customtkinter as ctk

from app.recursos import IMAGEM_PRINCIPAL, LOGO_AUTOR
from app.ui import tema
from app.ui.widgets import TextoAjustavel, botao, rotulo

PASSOS = (
    ("Análise de solo", "informe os resultados do laudo e pressione Calcular (F5)."),
    ("Diagnóstico", "veja a classe de cada nutriente e os alertas técnicos."),
    ("Calagem", "escolha o sistema de manejo e o corretivo; a dose é recalculada na hora."),
    ("Adubação", "defina correção, manutenção ou reposição de P e K."),
    ("Fertilizantes", "converta a demanda em formulados ou fertilizantes simples."),
    ("Resultados e laudo", "confira os totais da área e gere o laudo em PNG A4."),
)


class JanelaSobre(ctk.CTkToplevel):
    def __init__(self, master):
        super().__init__(master, fg_color=tema.SUPERFICIE)
        self.title("Sobre o FertiSoja")
        largura, altura = 620, 720
        x = master.winfo_rootx() + (master.winfo_width() - largura) // 2
        y = master.winfo_rooty() + max(20, (master.winfo_height() - altura) // 2)
        self.geometry(f"{largura}x{altura}+{max(x, 0)}+{max(y, 0)}")
        self.resizable(False, False)
        self.transient(master)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        corpo = ctk.CTkScrollableFrame(self, fg_color="transparent")
        corpo.grid(row=0, column=0, sticky="nsew", padx=8, pady=(8, 0))
        corpo.grid_columnconfigure(0, weight=1)

        logo = tema.imagem_recortada(str(IMAGEM_PRINCIPAL), 96)
        if logo:
            ctk.CTkLabel(corpo, text="", image=logo).grid(row=0, column=0, pady=(20, 10))
        rotulo(corpo, "FertiSoja", 24, "bold", anchor="center").grid(row=1, column=0)
        TextoAjustavel(
            corpo,
            "Interpretação de análises de solo e recomendação de calagem e adubação para soja, "
            "conforme o Manual de Calagem e Adubação para os Estados do RS e de SC (CQFS-RS/SC, 2016).",
            13,
            justify="center",
            anchor="center",
        ).grid(row=2, column=0, sticky="ew", padx=36, pady=(6, 18))

        passos = ctk.CTkFrame(corpo, fg_color=tema.SUPERFICIE_ALT, corner_radius=tema.RAIO)
        passos.grid(row=3, column=0, sticky="ew", padx=28)
        passos.grid_columnconfigure(1, weight=1)
        rotulo(passos, "Como usar", 14, "bold").grid(row=0, column=0, columnspan=2, sticky="w", padx=18, pady=(14, 8))
        for indice, (titulo, texto) in enumerate(PASSOS, start=1):
            ctk.CTkLabel(
                passos,
                text=str(indice),
                width=24,
                height=24,
                corner_radius=12,
                fg_color=tema.PRIMARIA_SUAVE,
                text_color=tema.PRIMARIA_TEXTO,
                font=tema.fonte(12, "bold"),
            ).grid(row=indice, column=0, sticky="n", padx=(18, 10), pady=4)
            TextoAjustavel(passos, f"{titulo}: {texto}", 13, cor=tema.TEXTO).grid(row=indice, column=1, sticky="ew", padx=(0, 18), pady=4)
        ctk.CTkFrame(passos, height=10, fg_color="transparent").grid(row=len(PASSOS) + 1, column=0)

        TextoAjustavel(
            corpo,
            "As recomendações assumem manejo padrão. Revise os resultados com um engenheiro agrônomo "
            "e adapte-os à realidade da propriedade.",
            12,
            cor=tema.TEXTO_SUAVE,
            justify="center",
            anchor="center",
        ).grid(row=4, column=0, sticky="ew", padx=36, pady=(16, 6))
        rotulo(corpo, "UFRGS · GEAD · DEPLAV · SOLOS · colaboradores do campo", 12, "bold", tema.TEXTO_SECUNDARIO, anchor="center").grid(
            row=5, column=0, pady=(4, 14)
        )

        autor = ctk.CTkFrame(corpo, fg_color="transparent")
        autor.grid(row=6, column=0, pady=(0, 16))
        logo_autor = tema.imagem_recortada(str(LOGO_AUTOR), 72, (tema.TEXTO_SUAVE[0], "#6C7686"))
        if logo_autor:
            ctk.CTkLabel(autor, text="", image=logo_autor).pack(side="left", padx=(0, 12))
        rotulo(autor, "Desenvolvido por Thiagoscocco\nUFRGS 2025", 12, cor=tema.TEXTO_SECUNDARIO, justify="left").pack(side="left")

        rodape = ctk.CTkFrame(self, fg_color="transparent")
        rodape.grid(row=1, column=0, sticky="ew", padx=24, pady=16)
        botao(rodape, "Começar", self.destroy, "primario", width=140).pack(side="right")

        self.bind("<Escape>", lambda _: self.destroy())
        self.after(150, self._focar)

    def _focar(self) -> None:
        self.lift()
        self.focus_force()
