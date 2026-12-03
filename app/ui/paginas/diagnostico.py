from __future__ import annotations

import re
from typing import Optional

import customtkinter as ctk

from app.ui import tema
from app.ui.paginas.base import Pagina
from app.ui.widgets import Card, EstadoVazio, Grade, Indicador, ListaMensagens, Selo, TextoAjustavel, rotulo
from app.util import normalizar

ESCALA_5 = ("muito baixo", "baixo", "medio", "alto", "muito alto")
ESCALA_3 = ("baixo", "medio", "alto")
ESCALA_CTC = ("baixa", "media", "alta", "muito alta")
PROBABILIDADES = ("muito alta", "alta", "media", "baixa")

# (rótulo, chave da entrada, unidade, chave da classificação, escala)
PROPRIEDADES = (
    ("Argila", "Argila (%)", "%", "Classe do teor de Argila", None),
    ("CTC pH 7,0", "CTC (cmolc/dm3)", "cmolc/dm³", "CTC", ESCALA_CTC),
    ("Matéria orgânica", "M.O. (%)", "%", "M.O.", ESCALA_3),
    ("pH em água", "pH (Agua)", "", None, None),
)
MACRONUTRIENTES = (
    ("Fósforo (P)", "P (mg/dm3)", "mg/dm³", "Fósforo (P)", ESCALA_5),
    ("Potássio (K)", "K (mg/dm3)", "mg/dm³", "Potássio (K)", ESCALA_5),
    ("Cálcio (Ca)", "Ca (cmolc/dm3)", "cmolc/dm³", "Cálcio (Ca)", ESCALA_3),
    ("Magnésio (Mg)", "Mg (cmolc/dm3)", "cmolc/dm³", "Magnésio (Mg)", ESCALA_3),
    ("Enxofre (S)", "S (mg/dm3)", "mg/dm³", "Enxofre (S)", ESCALA_3),
)
MICRONUTRIENTES = (
    ("Zinco (Zn)", "Zn (mg/dm3)", "mg/dm³", "Zinco (Zn)", ESCALA_3),
    ("Cobre (Cu)", "Cu (mg/dm3)", "mg/dm³", "Cobre (Cu)", ESCALA_3),
    ("Boro (B)", "B (mg/dm3)", "mg/dm³", "Boro (B)", ESCALA_3),
    ("Manganês (Mn)", "Mn (mg/dm3)", "mg/dm³", "Manganês (Mn)", ESCALA_3),
)
TITULO_ALERTA = re.compile(r"^([A-ZÁÉÍÓÚÃÕÇ%\s]+):\s*(.*)$")


def _posicao(classe: str, escala) -> Optional[int]:
    chave = normalizar(classe)
    return escala.index(chave) if escala and chave in escala else None


LARGURA_SELO = 140


class TabelaNiveis(ctk.CTkFrame):
    def __init__(self, master, linhas):
        super().__init__(master, fg_color="transparent")
        self.grid_columnconfigure(0, weight=3, uniform="niveis")
        self.grid_columnconfigure(1, weight=2, uniform="niveis")
        self.grid_columnconfigure(2, weight=3, uniform="niveis")
        self._linhas = linhas
        self._widgets = []
        for indice, (nome, *_) in enumerate(linhas):
            if indice:
                ctk.CTkFrame(self, height=1, fg_color=tema.BORDA).grid(row=indice * 2 - 1, column=0, columnspan=3, sticky="ew")
            rotulo(self, nome, 13).grid(row=indice * 2, column=0, sticky="w", pady=9)
            valor = rotulo(self, "—", 13, "bold", anchor="e")
            valor.grid(row=indice * 2, column=1, sticky="e")
            selo = Selo(self, largura=LARGURA_SELO, altura=30, tamanho=13)
            selo.grid(row=indice * 2, column=2)
            self._widgets.append((valor, selo))

    def definir(self, entradas: dict, classificacoes: dict) -> None:
        for (nome, chave, unidade, chave_classe, escala), (valor, selo) in zip(self._linhas, self._widgets):
            bruto = str(entradas.get(chave) or "").strip()
            valor.configure(text=f"{bruto} {unidade}".strip() if bruto else "—")
            classe = classificacoes.get(chave_classe, "") if chave_classe else ""
            classe = "" if classe in ("-", "—") else classe
            posicao = _posicao(classe, escala)
            cor = tema.cor_nivel(posicao, len(escala)) if posicao is not None else tema.cor_atual(tema.INFO)
            selo.definir(classe, cor if classe else None)


class PaginaDiagnostico(Pagina):
    titulo = "Diagnóstico do solo"
    subtitulo = "Interpretação dos teores conforme o Manual CQFS-RS/SC 2016."
    nome_icone = "diagnostico"

    def construir(self) -> None:
        self.vazio = EstadoVazio(
            self.conteudo,
            "Nenhuma análise calculada",
            "Preencha os dados da análise de solo e pressione Calcular (F5) para ver a interpretação.",
            "diagnostico",
            ("Ir para a análise", lambda: self.app.navegar(0)),
        )
        self.painel = ctk.CTkFrame(self.conteudo, fg_color="transparent")
        self.painel.grid_columnconfigure(0, weight=1)

        indicadores = Grade(self.painel, largura_minima=280, maximo_colunas=3)
        indicadores.grid(row=0, column=0, sticky="ew")
        self.resposta_p = indicadores.adicionar(Indicador(indicadores, "Resposta à adubação com P", "adubacao"))
        self.resposta_k = indicadores.adicionar(Indicador(indicadores, "Resposta à adubação com K", "adubacao"))
        self.total_alertas = indicadores.adicionar(Indicador(indicadores, "Pontos de atenção", "aviso"))

        grade = Grade(self.painel, largura_minima=520, maximo_colunas=2)
        grade.grid(row=1, column=0, sticky="ew")
        card = grade.adicionar(Card(grade, "Propriedades gerais", "Textura, CTC, matéria orgânica e acidez.", "calagem"))
        self.propriedades = TabelaNiveis(card.corpo, PROPRIEDADES)
        self.propriedades.grid(row=0, column=0, sticky="ew")
        card = grade.adicionar(Card(grade, "Macronutrientes", "P pela Tabela 6.4 · K pela Tabela 6.9 · Ca, Mg e S pela Tabela 6.11.", "adubacao"))
        self.macros = TabelaNiveis(card.corpo, MACRONUTRIENTES)
        self.macros.grid(row=0, column=0, sticky="ew")
        card = grade.adicionar(Card(grade, "Micronutrientes", "Faixas da Tabela 6.12.", "diagnostico"))
        self.micros = TabelaNiveis(card.corpo, MICRONUTRIENTES)
        self.micros.grid(row=0, column=0, sticky="ew")
        card = grade.adicionar(Card(grade, "Alertas e orientações", "", "aviso"))
        self.alertas = ctk.CTkFrame(card.corpo, fg_color="transparent", width=1, height=1)
        self.alertas.grid(row=0, column=0, sticky="ew")
        self.alertas.grid_columnconfigure(0, weight=1)
        self.orientacao = ListaMensagens(card.corpo)
        self.orientacao.grid(row=1, column=0, sticky="ew", pady=(12, 0))

    def atualizar(self) -> None:
        sessao = self.sessao
        if not sessao.analise_calculada:
            self.painel.grid_remove()
            self.vazio.grid(row=0, column=0, sticky="ew")
            return
        self.vazio.grid_remove()
        self.painel.grid(row=0, column=0, sticky="ew")

        diag = sessao.diagnostico
        entradas = sessao.get_entradas()
        for indicador, nutriente, chave in ((self.resposta_p, "P", "Fósforo (P)"), (self.resposta_k, "K", "Potássio (K)")):
            probabilidade = sessao.resumo_diagnostico[nutriente.lower()]
            posicao = _posicao(probabilidade, PROBABILIDADES)
            cor = tema.cor_nivel(posicao, len(PROBABILIDADES)) if posicao is not None else tema.cor_atual(tema.TEXTO)
            classe = sessao.classificacoes.get(chave, "-")
            indicador.definir(_rotulo_probabilidade(probabilidade), f"Teor de {nutriente} no solo: {classe}", cor)
        alertas = diag["alertas"]
        self.total_alertas.definir(
            str(len(alertas)),
            "alerta técnico identificado" if len(alertas) == 1 else ("alertas técnicos identificados" if alertas else "Nenhum alerta técnico"),
            tema.cor_atual(tema.AVISO) if alertas else tema.cor_atual(tema.PRIMARIA_TEXTO),
        )

        self.propriedades.definir(entradas, sessao.classificacoes)
        self.macros.definir(entradas, sessao.classificacoes)
        self.micros.definir(entradas, sessao.classificacoes)

        for widget in self.alertas.winfo_children():
            widget.destroy()
        if not alertas:
            rotulo(self.alertas, "Nenhum alerta específico identificado.", 13, cor=tema.TEXTO_SECUNDARIO).grid(row=0, column=0, sticky="w")
        for indice, alerta in enumerate(alertas):
            caixa = ctk.CTkFrame(self.alertas, fg_color=tema.AVISO_SUAVE, corner_radius=tema.RAIO_PEQUENO)
            caixa.grid(row=indice, column=0, sticky="ew", pady=(0, 8))
            caixa.grid_columnconfigure(0, weight=1)
            correspondencia = TITULO_ALERTA.match(alerta.lstrip("- ").strip())
            titulo, texto = (correspondencia.group(1).strip().capitalize(), correspondencia.group(2)) if correspondencia else ("Atenção", alerta)
            rotulo(caixa, titulo, 13, "bold", tema.AVISO).grid(row=0, column=0, sticky="w", padx=14, pady=(10, 0))
            TextoAjustavel(caixa, texto[:1].upper() + texto[1:], 13, cor=tema.TEXTO).grid(row=1, column=0, sticky="ew", padx=14, pady=(0, 10))
        self.orientacao.definir([sessao.resumo_diagnostico["tecnica"]])


def _rotulo_probabilidade(valor: str) -> str:
    return {"Media": "Média"}.get(valor, valor)
