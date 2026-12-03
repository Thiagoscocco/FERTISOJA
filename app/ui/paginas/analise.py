from __future__ import annotations

from tkinter import messagebox

from app.sessao import CAMPOS, CULTIVOS
from app.ui import tema
from app.ui.paginas.base import Pagina
from app.ui.widgets import Aviso, Campo, Card, Grade, Segmentado, botao, rotulo
from app.util import parse_float

GRUPOS = (
    ("producao", "Produção", "Expectativa de rendimento, área e posição na sequência de cultivos.", "resultados"),
    ("solo", "Propriedades do solo", "Base para a interpretação de P e K e para a necessidade de calcário.", "calagem"),
    ("macro", "Macronutrientes", "Teores disponíveis no solo.", "adubacao"),
    ("micro", "Micronutrientes", "Teores disponíveis no solo.", "diagnostico"),
)

DICAS = {
    "Produtividade esperada": "Rendimento esperado de grãos. Acima de 3 t/ha, a dose de manutenção aumenta.",
    "Area (Ha)": "Usada para calcular as quantidades totais de calcário e fertilizantes.",
    "Indice SMP": "Estima a necessidade de calcário (Tabela 5.2 do Manual).",
    "Argila (%)": "Define a classe textural usada na interpretação do fósforo (Tabela 6.4).",
    "CTC (cmolc/dm3)": "Define a interpretação do potássio (Tabela 6.9).",
    "pH (Agua)": "Abaixo de 5,5 indica calagem e uso de molibdênio.",
    "S (mg/dm3)": "Para leguminosas, o teor crítico de enxofre é 10 mg/dm³.",
}


class PaginaAnalise(Pagina):
    titulo = "Análise de solo"
    subtitulo = "Informe os resultados do laudo laboratorial e calcule a recomendação."
    nome_icone = "analise"

    def construir(self) -> None:
        botao(self.acoes, "Restaurar exemplo", self._restaurar, "fantasma", "restaurar").pack(side="left", padx=(0, 6))
        botao(self.acoes, "Limpar", self._limpar, "fantasma", "limpar").pack(side="left", padx=(0, 10))
        botao(self.acoes, "Calcular", self.app.calcular, "primario", "calcular", width=132).pack(side="left")

        self.aviso = Aviso(self.conteudo)
        self.aviso.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        self.aviso.ocultar()

        grade = Grade(self.conteudo, largura_minima=520, maximo_colunas=2)
        grade.grid(row=1, column=0, sticky="ew")
        self.campos: dict[str, Campo] = {}
        for grupo, titulo, subtitulo, nome_icone in GRUPOS:
            card = grade.adicionar(Card(grade, titulo, subtitulo, nome_icone))
            campos_card = Grade(card.corpo, largura_minima=150, maximo_colunas=3, espaco=14)
            campos_card.grid(row=0, column=0, sticky="ew")
            for definicao in (c for c in CAMPOS if c.grupo == grupo):
                campo = Campo(
                    campos_card,
                    definicao.rotulo,
                    definicao.unidade,
                    definicao.obrigatorio,
                    self.sessao.entradas[definicao.chave],
                    dica=DICAS.get(definicao.chave, ""),
                    ao_mudar=lambda valor, chave=definicao.chave: self._mudou(chave, valor),
                )
                campos_card.adicionar(campo)
                self.campos[definicao.chave] = campo
            if grupo == "producao":
                self.cultivo = Segmentado(
                    campos_card,
                    [(valor, valor.replace("Cultivo", "cultivo")) for valor in CULTIVOS],
                    self.sessao.cultivo,
                    self._mudou_cultivo,
                    titulo="Cultivo",
                    dica="No 1º cultivo entra a correção; no 2º, a manutenção (ou a 2ª parcela da correção).",
                )
                campos_card.adicionar(self.cultivo, largura=3)

        rodape = rotulo(self.conteudo, "* campos obrigatórios   ·   Enter avança para o próximo campo", 12, cor=tema.TEXTO_SUAVE)
        rodape.grid(row=2, column=0, sticky="w", pady=(0, 4))

    def _mudou(self, chave: str, valor: str) -> None:
        self.sessao.entradas[chave] = valor
        self.app.marcar_desatualizado()

    def _mudou_cultivo(self, valor: str) -> None:
        self.sessao.cultivo = valor
        self.app.marcar_desatualizado()

    def validar(self) -> bool:
        primeiro = None
        for definicao in CAMPOS:
            campo = self.campos[definicao.chave]
            texto = campo.get().strip()
            if not texto:
                mensagem = "Campo obrigatório" if definicao.obrigatorio else ""
            elif parse_float(texto) is None:
                mensagem = "Valor inválido"
            elif definicao.chave == "Produtividade esperada" and parse_float(texto) <= 0:
                mensagem = "Informe um valor maior que zero"
            else:
                mensagem = ""
            if mensagem:
                campo.erro(mensagem)
                primeiro = primeiro or campo
            else:
                campo.limpar_erro()
        if primeiro:
            self.aviso.mostrar("erro", "Revise os campos destacados antes de calcular.")
            primeiro.focar()
            return False
        return True

    def calculo_concluido(self) -> None:
        self.aviso.mostrar(
            "sucesso",
            "Recomendação calculada. Os resultados de todas as etapas foram atualizados.",
            ("Ver diagnóstico", lambda: self.app.navegar(1)),
        )

    def atualizar(self) -> None:
        for chave, campo in self.campos.items():
            campo.set(self.sessao.entradas.get(chave, ""))
        self.cultivo.set(self.sessao.cultivo)

    def _restaurar(self) -> None:
        for definicao in CAMPOS:
            self.campos[definicao.chave].set(definicao.padrao)
        self.cultivo.set(CULTIVOS[1])
        self._mudou_cultivo(CULTIVOS[1])
        self.aviso.mostrar("info", "Valores do exemplo restaurados. Pressione Calcular (F5) para atualizar a recomendação.")

    def _limpar(self) -> None:
        if not messagebox.askyesno("Limpar análise", "Apagar todos os valores da análise de solo?", parent=self):
            return
        for campo in self.campos.values():
            campo.set("")
            campo.limpar_erro()
        self.aviso.ocultar()
        self.campos["Produtividade esperada"].focar()
