from __future__ import annotations

import customtkinter as ctk

from app.calagem.recomendacao import SISTEMA_PD_COM, SISTEMAS
from app.sessao import PH_ALVOS
from app.ui import tema
from app.ui.paginas.base import Pagina
from app.ui.tema import fonte, icone
from app.ui.widgets import (
    Aviso,
    Campo,
    Card,
    EstadoVazio,
    Grade,
    Indicador,
    ListaMensagens,
    ListaValores,
    Segmentado,
    TextoAjustavel,
    botao,
    rotulo,
)

NOMES_METODOS = {
    "SMP": "Tabela SMP",
    "V%": "Saturação por bases (V%)",
    "Polinomial": "Equação polinomial (MO e Al)",
}
CAMPOS = (
    ("v_pct", "V% atual", "%", False, "Saturação por bases atual. Usada no método V% e no critério do PD consolidado."),
    ("al_pct", "Saturação por Al", "%", False, "No PD consolidado com restrições, use a camada de 10-20 cm."),
    ("al_trocavel", "Al trocável", "cmolc/dm³", False, "Usado na equação polinomial para solos de baixo poder tampão."),
    ("prnt", "PRNT do corretivo", "%", True, "Poder relativo de neutralização total. A dose é ajustada para este PRNT."),
    ("smp_10_20", "SMP 10-20 cm", "", False, "Apenas para PD consolidado com restrições: a dose usa a média do SMP das duas camadas."),
)


class PaginaCalagem(Pagina):
    titulo = "Calagem"
    subtitulo = "Necessidade de calcário conforme o sistema de manejo (Tabela 5.3)."
    nome_icone = "calagem"

    def construir(self) -> None:
        self.botao_calcular = botao(self.acoes, "Calcular calagem", self._calcular, "primario", "calcular")
        self.botao_calcular.pack(side="left")
        grade = Grade(self.conteudo, largura_minima=500, maximo_colunas=2)
        grade.grid(row=0, column=0, sticky="ew")

        parametros = grade.adicionar(Card(grade, "Manejo e corretivo", "Os demais dados vêm da análise de solo.", "calagem"))
        self.ignorar = ctk.BooleanVar(value=self.sessao.ignorar_calagem)
        ctk.CTkSwitch(
            parametros.corpo,
            text="Desconsiderar a calagem",
            variable=self.ignorar,
            command=self._mudou_ignorar,
            font=fonte(13, "bold"),
            text_color=tema.TEXTO,
            progress_color=tema.PRIMARIA,
            button_color=("#FFFFFF", "#E6E9ED"),
            button_hover_color=("#F2F4F5", "#FFFFFF"),
            fg_color=tema.BORDA_FORTE,
            switch_width=40,
            switch_height=20,
        ).grid(row=0, column=0, sticky="w")
        TextoAjustavel(
            parametros.corpo,
            "Quando ativado, o calcário não entra nos resultados nem no laudo.",
            12,
            cor=tema.TEXTO_SUAVE,
        ).grid(row=1, column=0, sticky="ew", pady=(2, 12))
        ctk.CTkFrame(parametros.corpo, height=1, fg_color=tema.BORDA).grid(row=2, column=0, sticky="ew", pady=(0, 14))

        rotulo(parametros.corpo, "Sistema de manejo", 12, "bold", tema.TEXTO_SECUNDARIO).grid(row=3, column=0, sticky="w")
        self.sistema = ctk.StringVar(value=self.sessao.sistema)
        opcoes = ctk.CTkFrame(parametros.corpo, fg_color="transparent")
        opcoes.grid(row=4, column=0, sticky="ew", pady=(6, 4))
        for indice, sistema in enumerate(SISTEMAS):
            ctk.CTkRadioButton(
                opcoes,
                text=sistema,
                value=sistema,
                variable=self.sistema,
                command=self._mudou_sistema,
                font=fonte(13),
                text_color=tema.TEXTO,
                fg_color=tema.PRIMARIA,
                hover_color=tema.PRIMARIA_HOVER,
                border_color=tema.BORDA_FORTE,
                radiobutton_width=18,
                radiobutton_height=18,
            ).grid(row=indice, column=0, sticky="w", pady=4)
        self.profundidade = rotulo(parametros.corpo, "", 12, cor=tema.INFO)
        self.profundidade.grid(row=5, column=0, sticky="w", pady=(2, 14))

        self.ph_alvo = Segmentado(
            parametros.corpo,
            [(valor, valor.replace(".", ",")) for valor in PH_ALVOS],
            self.sessao.ph_alvo,
            self._mudou_ph,
            titulo="pH de referência",
            dica="Para soja, o Manual usa pH de referência 6,0.",
        )
        self.ph_alvo.grid(row=6, column=0, sticky="ew", pady=(0, 16))

        campos = Grade(parametros.corpo, largura_minima=190, maximo_colunas=2, espaco=14)
        campos.grid(row=7, column=0, sticky="ew")
        self.campos: dict[str, Campo] = {}
        for atributo, titulo, unidade, obrigatorio, dica in CAMPOS:
            campo = Campo(
                campos,
                titulo,
                unidade,
                obrigatorio,
                getattr(self.sessao, atributo),
                dica=dica,
                ao_mudar=lambda valor, atributo=atributo: self._mudou_campo(atributo, valor),
            )
            campos.adicionar(campo)
            self.campos[atributo] = campo

        coluna = grade.adicionar(ctk.CTkFrame(grade, fg_color="transparent"))
        coluna.grid_columnconfigure(0, weight=1)
        self.vazio = EstadoVazio(
            coluna,
            "Aguardando a análise",
            "A dose de calcário usa o pH, o SMP, a argila e a MO da análise de solo. Calcule a análise primeiro (F5).",
            "calagem",
            ("Ir para a análise", lambda: self.app.navegar(0)),
        )
        self.resultado = Card(coluna, "Recomendação", "", "check")
        self.pendente = Aviso(self.resultado.corpo)
        self.pendente.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        self.aviso = Aviso(self.resultado.corpo)
        self.aviso.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        indicadores = Grade(self.resultado.corpo, largura_minima=200, maximo_colunas=2, espaco=12)
        indicadores.grid(row=2, column=0, sticky="ew")
        self.dose = indicadores.adicionar(Indicador(indicadores, "Dose por hectare"))
        self.total = indicadores.adicionar(Indicador(indicadores, "Quantidade na área"))
        self.detalhes = ListaValores(self.resultado.corpo)
        self.detalhes.grid(row=3, column=0, sticky="ew")
        rotulo(self.resultado.corpo, "Observações técnicas", 13, "bold").grid(row=4, column=0, sticky="w", pady=(16, 8))
        self.observacoes = ListaMensagens(self.resultado.corpo)
        self.observacoes.grid(row=5, column=0, sticky="ew")

        self.comparativo_card = Card(coluna, "Comparativo entre métodos", "Doses para PRNT 100%, antes dos ajustes do sistema de manejo.", "resultados")
        self.comparativo = ListaValores(self.comparativo_card.corpo)
        self.comparativo.grid(row=0, column=0, sticky="ew")
        self.magnesio = TextoAjustavel(self.comparativo_card.corpo, "", 12, cor=tema.TEXTO_SECUNDARIO)
        self.magnesio.grid(row=1, column=0, sticky="ew", pady=(10, 0))

    def _mudou_sistema(self) -> None:
        self.sessao.sistema = self.sistema.get()
        self._atualizar_parametros()
        self._marcar_pendente()

    def _mudou_ph(self, valor: str) -> None:
        self.sessao.ph_alvo = valor
        self._marcar_pendente()

    def _mudou_campo(self, atributo: str, valor: str) -> None:
        if getattr(self.sessao, atributo) == valor:
            return
        setattr(self.sessao, atributo, valor)
        self._marcar_pendente()

    def _mudou_ignorar(self) -> None:
        self.sessao.ignorar_calagem = self.ignorar.get()
        self.sessao.confirmar("calagem", self.sessao.ignorar_calagem)
        self._atualizar_botao()
        self.app.notificar()
        self.app.status("Calagem desconsiderada nos resultados." if self.sessao.ignorar_calagem else "Calagem considerada nos resultados.")

    def _marcar_pendente(self) -> None:
        if self.sessao.analise_calculada and not self.sessao.calagem_pendente:
            self.sessao.calagem_pendente = True
            if not self.sessao.ignorar_calagem:
                self.sessao.confirmar("calagem", False)
            self._mostrar_pendente()
            self.app.atualizar_etapas()

    def _atualizar_botao(self) -> None:
        if self.sessao.ignorar_calagem:
            self.botao_calcular.configure(
                state="disabled",
                fg_color=tema.SUPERFICIE_ALT,
                text_color_disabled=tema.TEXTO_SUAVE,
                image=icone("calcular", 16, tema.TEXTO_SUAVE),
            )
        else:
            self.botao_calcular.configure(state="normal", fg_color=tema.PRIMARIA, image=icone("calcular", 16, ("#FFFFFF", "#FFFFFF")))

    def _mostrar_pendente(self) -> None:
        if self.sessao.calagem_pendente and not self.sessao.ignorar_calagem:
            self.pendente.mostrar("aviso", "Parâmetros alterados. A recomendação abaixo ainda usa os valores anteriores.", ("Calcular agora", self._calcular))
        else:
            self.pendente.ocultar()

    def _calcular(self) -> None:
        if self.sessao.ignorar_calagem:
            return
        if not self.sessao.analise_calculada:
            self.app.status("Calcule a análise de solo primeiro (F5).")
            return
        sucesso = self.sessao.calcular_calagem()
        self.sessao.confirmar("calagem", sucesso)
        self.app.notificar()
        self.app.status("Calagem calculada." if sucesso else "Revise os parâmetros da calagem.")

    def _atualizar_parametros(self) -> None:
        self.profundidade.configure(text=f"Amostragem do solo: {self.sessao.profundidade}")
        self.campos["smp_10_20"].habilitar(self.sessao.sistema == SISTEMA_PD_COM)

    def atualizar(self) -> None:
        sessao = self.sessao
        self.ignorar.set(sessao.ignorar_calagem)
        self._atualizar_botao()
        self.sistema.set(sessao.sistema)
        self.ph_alvo.set(sessao.ph_alvo)
        for atributo, campo in self.campos.items():
            if campo.focus_get() != campo.entrada._entry:
                campo.set(getattr(sessao, atributo))
        self._atualizar_parametros()

        if not sessao.analise_calculada:
            self.resultado.grid_remove()
            self.comparativo_card.grid_remove()
            self.vazio.grid(row=0, column=0, sticky="ew")
            return
        self.vazio.grid_remove()
        self.resultado.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        self.comparativo_card.grid(row=1, column=0, sticky="ew")

        self._mostrar_pendente()
        resultado = sessao.calagem
        if sessao.ignorar_calagem:
            self.aviso.mostrar("info", "Calagem desconsiderada: o calcário não entra nos resultados nem no laudo.")
        elif sessao.calagem_erro:
            self.aviso.mostrar("erro", sessao.calagem_erro)
        elif resultado is not None and not resultado.necessaria:
            self.aviso.mostrar("sucesso", "Calagem não indicada para as condições informadas.")
        else:
            self.aviso.ocultar()

        resumo = sessao.calagem_resumo
        if resultado is None:
            self.dose.definir("—", "Revise os parâmetros.")
            self.total.definir("—", "")
        else:
            prnt = sessao.calagem_resultado.get("prnt") or 100.0
            self.dose.definir(f"{resultado.dose_ajustada:.2f} t/ha", f"Calcário com PRNT {prnt:.0f}%", tema.cor_atual(tema.PRIMARIA_TEXTO))
            area = sessao.area
            self.total.definir(
                f"{resultado.dose_ajustada * max(area, 0.0):.2f} t",
                f"Área de {area:g} ha" if area > 0 else "Informe a área na análise de solo.",
            )
        self.detalhes.definir(
            [
                ("Método utilizado", resultado.metodo[:1].upper() + resultado.metodo[1:] if resultado else "—"),
                ("Modo de aplicação", resumo["mode"]),
                ("Época", resumo["epoca"]),
                ("Tipo de corretivo", resumo["tipo"]),
            ]
        )
        self.observacoes.definir(resumo["tecnica"].split("\n") if resultado else [])

        linhas = []
        for chave, nome in NOMES_METODOS.items():
            valor = sessao.calagem_doses.get(chave)
            linhas.append((nome, f"{valor:.2f} t/ha" if valor is not None else "dados insuficientes"))
        self.comparativo.definir(linhas)
        mg = sessao.calagem_mg
        self.magnesio.configure(
            text=f"Mg trocável: {mg:.2f} cmolc/dm³. Abaixo de 1,0 prefira calcário dolomítico." if mg is not None else "Mg trocável: sem dados."
        )
