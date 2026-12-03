from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from app.recursos import ASSETS, LOGO_AUTOR
from app.resultados import consolidacao
from app.util import normalizar

A4_SIZE = (2480, 3508)
DPI = 300
MARGEM = 130

VERDE = '#2E6B3F'
VERDE_ESCURO = '#1F4D2C'
VERDE_CLARO = '#EAF3EC'
VERDE_BORDA = '#3F8A52'
TINTA = '#1E2328'
CINZA = '#5F6B73'
CINZA_CLARO = '#8C969C'
LINHA = '#D9DEE1'
FUNDO_ID = '#F4F6F5'
ZEBRA = '#F8F9F9'
MARCA_DAGUA = '#23753B'

# (texto, fundo) das etiquetas de classificação, pensadas para impressão.
CORES_CLASSE = {
    'muito baixo': ('#A8432F', '#F6E3DE'),
    'baixo': ('#B8661E', '#FAEBDC'),
    'medio': ('#8F7A12', '#F5F0D6'),
    'alto': ('#2F7A45', '#E2F0E5'),
    'muito alto': ('#1D5E86', '#DFEBF3'),
}
CLASSE_NEUTRA = (CINZA, '#EEF0F1')
# Probabilidade de resposta à adubação: quanto maior, pior o teor no solo.
CORES_RESPOSTA = {
    'muito alta': CORES_CLASSE['muito baixo'],
    'alta': CORES_CLASSE['baixo'],
    'media': CORES_CLASSE['medio'],
    'baixa': CORES_CLASSE['alto'],
}


@dataclass
class Tabela:
    chave: str
    titulo: str
    linhas: list[tuple[str, ...]]
    extra: dict = field(default_factory=dict)


TABELAS = (
    ('producao', 'Informações da produção'),
    ('propriedades', 'Propriedades gerais do solo'),
    ('macronutrientes', 'Macronutrientes'),
    ('micronutrientes', 'Micronutrientes'),
    ('calagem', 'Recomendação de calagem'),
    ('necessidades', 'Necessidade bruta de nutrientes'),
    ('estrategia', 'Estratégia de aplicação'),
    ('fertilizantes', 'Escolha dos fertilizantes'),
    ('resultado_ha', 'Resultado final por hectare'),
    ('resultado_total', 'Resultado final na área total'),
)


def _valor(valor, vazio='—'):
    if valor is None:
        return vazio
    texto = str(valor).strip()
    return vazio if texto in ('', '-', '—') else texto


def _br(texto: str) -> str:
    return re.sub(r'(?<=\d)\.(?=\d)', ',', str(texto))


def _cores_classe(classe: str) -> tuple[str, str]:
    chave = normalizar(classe)
    for nome in ('muito baixo', 'muito alto', 'baixo', 'medio', 'alto'):
        if chave.startswith(nome) or chave.startswith(nome[:-1] + 'a'):
            return CORES_CLASSE[nome]
    return CLASSE_NEUTRA


def _classe_curta(classe: str) -> str:
    return classe.split(' (')[0] if classe.lower().startswith('classe') else classe


def coletar_tabelas(sessao):
    entradas = sessao.get_entradas()
    classes = sessao.classificacoes

    def entrada(chave):
        return _valor(entradas.get(chave))

    def classe(chave):
        return _valor(classes.get(chave), '')

    producao = [
        ('Cultura', 'Soja'),
        ('Área', f"{entrada('Area (Ha)')} ha" if entrada('Area (Ha)') != '—' else '—'),
        ('Produtividade esperada', f"{entrada('Produtividade esperada')} t/ha"),
        ('Cultivo', _valor(entradas.get('Cultivo'))),
    ]
    propriedades = [
        ('Índice SMP', entrada('Indice SMP'), '', ''),
        ('pH em água', entrada('pH (Agua)'), '', ''),
        ('Argila', entrada('Argila (%)'), '%', _classe_curta(classe('Classe do teor de Argila'))),
        ('CTC pH 7,0', entrada('CTC (cmolc/dm3)'), 'cmolc/dm³', classe('CTC')),
        ('Matéria orgânica', entrada('M.O. (%)'), '%', classe('M.O.')),
    ]
    macros = [
        ('Fósforo (P)', entrada('P (mg/dm3)'), 'mg/dm³', classe('Fósforo (P)')),
        ('Potássio (K)', entrada('K (mg/dm3)'), 'mg/dm³', classe('Potássio (K)')),
        ('Cálcio (Ca)', entrada('Ca (cmolc/dm3)'), 'cmolc/dm³', classe('Cálcio (Ca)')),
        ('Magnésio (Mg)', entrada('Mg (cmolc/dm3)'), 'cmolc/dm³', classe('Magnésio (Mg)')),
        ('Enxofre (S)', entrada('S (mg/dm3)'), 'mg/dm³', classe('Enxofre (S)')),
    ]
    micros = [
        ('Zinco (Zn)', entrada('Zn (mg/dm3)'), 'mg/dm³', classe('Zinco (Zn)')),
        ('Cobre (Cu)', entrada('Cu (mg/dm3)'), 'mg/dm³', classe('Cobre (Cu)')),
        ('Boro (B)', entrada('B (mg/dm3)'), 'mg/dm³', classe('Boro (B)')),
        ('Manganês (Mn)', entrada('Mn (mg/dm3)'), 'mg/dm³', classe('Manganês (Mn)')),
    ]
    diag = sessao.resumo_diagnostico
    resposta = {'Fósforo': _valor(diag.get('p'), ''), 'Potássio': _valor(diag.get('k'), '')}

    calagem, situacao = _calagem(sessao)

    resumo = sessao.adubacao_resumo
    necessidades = [(rotulo, _valor(resumo.get(chave))) for rotulo, chave in (
        ('P₂O₅', 'P2O5'), ('K₂O', 'K2O'), ('S', 'S'), ('Mo', 'Mo'),
    )]

    metodo = _valor(sessao.metodo)
    titulo_estrategia = f'Estratégia · {metodo.lower()}'
    if normalizar(metodo) == 'correcao':
        titulo_estrategia += ' em duas safras' if 'duas' in normalizar(sessao.tipo_correcao) else ' total'
    estrategia = [('P₂O₅', _valor(sessao.adubacao_metodo.get('P'))), ('K₂O', _valor(sessao.adubacao_metodo.get('K')))]

    fertilizantes = _fertilizantes(sessao)

    calcario, produtos, area = consolidacao.coletar_dados(sessao)
    sem_calcario = not calcario.get('ignorada') and float(calcario.get('dose_t_ha') or 0.0) <= 0

    def resultado(itens):
        return [(nome, 'não necessário' if nome == 'Calcário' and sem_calcario else valor) for nome, valor in itens]

    linhas_ha = resultado(consolidacao.itens_por_hectare(calcario, produtos, sessao.unidade_ha))
    linhas_total = resultado(consolidacao.itens_area_total(calcario, produtos, sessao.unidade_total, area))
    prnt = calcario.get('prnt') or 100.0
    linhas_ha = [(f'Calcário (PRNT {prnt:.0f}%)' if nome == 'Calcário' else nome, valor) for nome, valor in linhas_ha]
    linhas_total = [(f'Calcário (PRNT {prnt:.0f}%)' if nome == 'Calcário' else nome, valor) for nome, valor in linhas_total]

    dados = {
        'producao': (producao, {}),
        'propriedades': (propriedades, {}),
        'macronutrientes': (macros, {'resposta': resposta}),
        'micronutrientes': (micros, {}),
        'calagem': (calagem, situacao),
        'necessidades': (necessidades, {}),
        'estrategia': (estrategia, {'titulo': titulo_estrategia}),
        'fertilizantes': (fertilizantes, {}),
        'resultado_ha': (linhas_ha, {}),
        'resultado_total': (linhas_total, {'area': area}),
    }
    return [Tabela(chave, titulo, *dados[chave]) for chave, titulo in TABELAS]


def _calagem(sessao) -> tuple[list, dict]:
    linhas = [('Sistema de manejo', f'{_valor(sessao.sistema)} · {_valor(sessao.profundidade)}'),
              ('pH de referência', _valor(sessao.ph_alvo)),
              ('PRNT do corretivo', f'{_valor(sessao.prnt)}%')]
    for rotulo, valor, unidade in (('V% atual', sessao.v_pct, '%'), ('Saturação por Al', sessao.al_pct, '%'),
                                   ('Al trocável', sessao.al_trocavel, ' cmolc/dm³'), ('SMP 10-20 cm', sessao.smp_10_20, '')):
        if _valor(valor) != '—':
            linhas.append((rotulo, f'{_valor(valor)}{unidade}'))

    if sessao.ignorar_calagem:
        return [], {'tipo': 'neutro', 'titulo': 'Calagem desconsiderada', 'texto': 'Opção do usuário: o calcário não entra nesta recomendação.'}
    if sessao.calagem_erro:
        return linhas, {'tipo': 'aviso', 'titulo': 'Calagem não calculada', 'texto': sessao.calagem_erro}
    resultado = sessao.calagem
    if resultado is None:
        return linhas, {'tipo': 'aviso', 'titulo': 'Calagem não calculada', 'texto': 'Calcule a recomendação na aba Calagem.'}
    if not resultado.necessaria:
        texto = resultado.tecnica.split('\n')[0].rstrip('.')
        return linhas, {'tipo': 'ok', 'titulo': 'Calagem não indicada', 'texto': texto}
    area = sessao.area
    total = f' · {resultado.dose_ajustada * area:.2f} t na área' if area > 0 else ''
    linhas += [('Modo de aplicação', _valor(resultado.modo)), ('Época', _valor(resultado.epoca)), ('Tipo de corretivo', _valor(resultado.tipo))]
    return linhas, {'tipo': 'dose', 'titulo': f'{resultado.dose_ajustada:.2f} t/ha', 'texto': f'Dose de calcário com PRNT {_valor(sessao.prnt)}%{total}'}


def _fertilizantes(sessao) -> list[tuple[str, str]]:
    modo = _valor(sessao.modo_fertilizacao)
    normal = normalizar(modo)
    linhas = [('Modo', {'fertilizantes formulados': 'Formulado NPK', 'fertilizantes individuais': 'Individuais'}.get(normal, modo))]
    if normal.startswith('fertilizantes form') or normal.startswith('misto'):
        formula = [str(sessao.formula.get(chave) or '').strip() for chave in ('N', 'P2O5', 'K2O')]
        if any(formula):
            linhas.append(('Fórmula', '-'.join(valor or '0' for valor in formula)))
    if normal.startswith('misto') and _valor(sessao.sacos) != '—':
        linhas.append(('Formulado', f'{_valor(sessao.sacos)} sacos/ha'))
    if not normal.startswith('fertilizantes form'):
        if normalizar(sessao.submodo).startswith('escolha do usuario'):
            linhas += [('Fosfatado', _valor(sessao.fosfatado)), ('Potássico', _valor(sessao.potassico))]
        else:
            linhas.append(('Fontes', 'Sugestão automática'))
    resultado = sessao.fertilizacao
    if resultado is None:
        linhas.append(('Produtos', 'Ainda não calculados'))
    elif not resultado.produtos:
        linhas.append(('Produtos', 'Nenhum necessário'))
    else:
        linhas.append(('Produtos', '\n'.join(nome for nome, _ in resultado.produtos)))
        for nutriente, valor in (resultado.faltantes or {}).items():
            linhas.append(('Não atendido', f'{nutriente}: {valor:.2f} kg/ha'))
    return linhas


@lru_cache(maxsize=64)
def _fonte(tamanho: int, peso: str = 'r'):
    windows = {'r': 'segoeui.ttf', 's': 'seguisb.ttf', 'b': 'segoeuib.ttf'}[peso]
    dejavu = 'DejaVuSans.ttf' if peso == 'r' else 'DejaVuSans-Bold.ttf'
    arial = 'arial.ttf' if peso == 'r' else 'arialbd.ttf'
    for caminho in (Path('C:/Windows/Fonts') / windows, ASSETS / dejavu,
                    Path('/usr/share/fonts/truetype/dejavu') / dejavu, Path('C:/Windows/Fonts') / arial,
                    Path('/System/Library/Fonts/Supplemental') / ('Arial.ttf' if peso == 'r' else 'Arial Bold.ttf')):
        if caminho.exists():
            return ImageFont.truetype(str(caminho), tamanho)
    try:
        return ImageFont.truetype(dejavu, tamanho)
    except OSError:
        return ImageFont.load_default(size=tamanho)


def _quebrar(draw, texto, fonte, largura):
    linhas = []
    for paragrafo in str(texto).split('\n'):
        atual = ''
        for palavra in paragrafo.split():
            candidato = f'{atual} {palavra}'.strip()
            if draw.textlength(candidato, font=fonte) <= largura:
                atual = candidato
            else:
                if atual:
                    linhas.append(atual)
                    atual = ''
                while palavra and draw.textlength(palavra, font=fonte) > largura:
                    indice = 1
                    while indice < len(palavra) and draw.textlength(palavra[:indice + 1], font=fonte) <= largura:
                        indice += 1
                    linhas.append(palavra[:indice])
                    palavra = palavra[indice:]
                atual = palavra
        linhas.append(atual or ' ')
    return linhas or ['—']


class _Folha:
    def __init__(self, escala: float):
        self.s = escala
        self.img = Image.new('RGB', A4_SIZE, 'white')
        self.d = ImageDraw.Draw(self.img)
        self.largura, self.altura = A4_SIZE

    def z(self, valor: float) -> int:
        return max(1, int(round(valor * self.s)))

    def f(self, tamanho: float, peso: str = 'r'):
        return _fonte(self.z(tamanho), peso)

    def texto(self, x, y, texto, tamanho=28, peso='r', cor=TINTA, ancora='la'):
        self.d.text((x, y), str(texto), font=self.f(tamanho, peso), fill=cor, anchor=ancora)

    def medir(self, texto, tamanho, peso='r'):
        return self.d.textlength(str(texto), font=self.f(tamanho, peso))

    def cortar(self, texto, tamanho, peso, largura):
        texto = str(texto)
        if self.medir(texto, tamanho, peso) <= largura:
            return texto
        while texto and self.medir(texto + '…', tamanho, peso) > largura:
            texto = texto[:-1]
        return texto.rstrip() + '…'

    def etiqueta(self, x, y, texto, cores, ancora='r'):
        cor, fundo = cores
        largura = self.medir(texto, 23, 's') + self.z(30)
        x0 = x - largura if ancora == 'r' else x
        self.d.rounded_rectangle((x0, y - self.z(20), x0 + largura, y + self.z(20)), self.z(8), fill=fundo)
        self.texto(x0 + self.z(15), y, texto, 23, 's', cor, 'lm')
        return largura

    def secao(self, y, numero, titulo):
        rotulo = f'{numero}   {titulo.upper()}'
        self.texto(MARGEM, y, rotulo, 30, 'b', VERDE_ESCURO)
        fim = MARGEM + self.medir(rotulo, 30, 'b') + self.z(24)
        self.d.line((fim, y + self.z(22), self.largura - MARGEM, y + self.z(22)), fill=LINHA, width=2)
        return y + self.z(66)

    def titulo_bloco(self, x, y, largura, titulo):
        self.texto(x, y, titulo, 27, 's', TINTA)
        y += self.z(50)
        self.d.line((x, y, x + largura, y), fill=TINTA, width=2)
        return y

    def tabela_niveis(self, x, y, largura, titulo, linhas):
        y = self.titulo_bloco(x, y, largura, titulo)
        altura = self.z(58)
        for indice, (nome, valor, unidade, classe) in enumerate(linhas):
            if indice % 2:
                self.d.rectangle((x, y, x + largura, y + altura), fill=ZEBRA)
            meio = y + altura // 2
            self.texto(x + self.z(14), meio, nome, 27, 'r', TINTA, 'lm')
            coluna_valor = x + largura * 0.55
            self.texto(coluna_valor, meio, _br(valor), 28, 's', TINTA, 'rm')
            if unidade and valor != '—':
                self.texto(coluna_valor + self.z(10), meio, unidade, 21, 'r', CINZA_CLARO, 'lm')
            if classe:
                self.etiqueta(x + largura - self.z(8), meio, classe, _cores_classe(classe))
            y += altura
            self.d.line((x, y, x + largura, y), fill=LINHA, width=1)
        return y

    def pares(self, x, y, largura, titulo, linhas, fracao=0.42):
        if titulo:
            y = self.titulo_bloco(x, y, largura, titulo)
        coluna = x + largura * fracao
        largura_valor = x + largura - coluna - self.z(10)
        largura_nome = coluna - x - self.z(24)
        passo = self.z(38)
        for nome, valor in linhas:
            valores = _quebrar(self.d, _br(valor), self.f(27, 's'), largura_valor)
            nomes = _quebrar(self.d, nome, self.f(26), largura_nome)
            altura = self.z(20) + passo * max(len(valores), len(nomes))
            for k, linha in enumerate(nomes):
                self.texto(x + self.z(14), y + self.z(10) + k * passo, linha, 26, 'r', CINZA)
            for k, linha in enumerate(valores):
                self.texto(coluna, y + self.z(10) + k * passo, linha, 27, 's', TINTA)
            y += altura
            self.d.line((x, y, x + largura, y), fill=LINHA, width=1)
        return y


def _desenhar(escala, dados, tabelas, selecionadas):
    folha = _Folha(escala)
    z, L = folha.z, folha.largura
    por_chave = {tabela.chave: tabela for tabela in tabelas}

    def escolhida(chave):
        return chave in selecionadas and chave in por_chave

    # Cabeçalho
    folha.texto(MARGEM, 110, 'FertiSoja', 74, 'b', VERDE)
    folha.texto(MARGEM + 4, 110 + z(96), 'Laudo de recomendação · calagem e adubação · soja', 31, 'r', CINZA)
    folha.texto(L - MARGEM, 132, f'Emitido em {date.today():%d/%m/%Y}', 25, 'r', CINZA, 'ra')
    folha.texto(L - MARGEM, 132 + z(44), 'Manual CQFS-RS/SC 2016', 25, 'r', CINZA, 'ra')
    y = 110 + z(170)
    folha.d.line((MARGEM, y, L - MARGEM, y), fill=VERDE, width=4)
    y += z(38)

    # Identificação
    ident = [('Produtor', dados.get('produtor')), ('Município / UF', dados.get('municipio')), ('Talhão', dados.get('talhao')),
             ('Safra', dados.get('safra')), ('Ano', dados.get('ano'))]
    ident = [(rotulo, str(valor).strip()) for rotulo, valor in ident if str(valor or '').strip()] or [('Identificação', 'Não informada')]
    linhas_id = [ident]
    if escolhida('producao'):
        linhas_id.append(por_chave['producao'].linhas)
    altura_linha = z(108)
    altura_id = z(44) + altura_linha * len(linhas_id)
    folha.d.rounded_rectangle((MARGEM, y, L - MARGEM, y + altura_id), z(14), fill=FUNDO_ID, outline='#C9D3CD', width=2)
    folha.d.rectangle((MARGEM, y + z(14), MARGEM + z(10), y + altura_id - z(14)), fill=VERDE)
    for numero, itens in enumerate(linhas_id):
        colunas = max(4, len(itens))
        largura_coluna = (L - 2 * MARGEM - z(90)) / colunas
        topo = y + z(28) + numero * altura_linha
        if numero:
            folha.d.line((MARGEM + z(50), topo - z(16), L - MARGEM - z(40), topo - z(16)), fill='#DDE3DF', width=2)
        for indice, (rotulo, valor) in enumerate(itens):
            x = MARGEM + z(50) + indice * largura_coluna
            tamanho, peso = (37, 's') if numero == 0 else (31, 'r')
            folha.texto(x, topo, rotulo.upper(), 21, 's', CINZA_CLARO)
            folha.texto(x, topo + z(32), folha.cortar(_br(valor) if numero else valor, tamanho, peso, largura_coluna - z(20)), tamanho, peso, TINTA)
    y += altura_id + z(50)

    numero_secao = 0

    # 1 Análise do solo
    blocos = [chave for chave in ('propriedades', 'macronutrientes', 'micronutrientes') if escolhida(chave)]
    if blocos:
        numero_secao += 1
        y = folha.secao(y, numero_secao, 'Análise do solo')
        espaco = z(80)
        largura = (L - 2 * MARGEM - espaco) / 2
        colunas = [[], []]
        if len(blocos) == 3:
            colunas = [['propriedades'], ['macronutrientes', 'micronutrientes']]
        else:
            colunas = [blocos[:1], blocos[1:]]
        fins = []
        for indice, chaves in enumerate(colunas):
            x = MARGEM + indice * (largura + espaco)
            y_coluna = y
            for chave in chaves:
                tabela = por_chave[chave]
                titulo = {'propriedades': 'Propriedades gerais'}.get(chave, tabela.titulo)
                y_coluna = folha.tabela_niveis(x, y_coluna, largura, titulo, tabela.linhas) + z(30)
                resposta = {k: v for k, v in tabela.extra.get('resposta', {}).items() if v}
                if resposta:
                    folha.texto(x, y_coluna, 'Resposta esperada à adubação', 25, 's', TINTA)
                    cursor = x
                    meio = y_coluna + z(72)
                    for nome, valor in resposta.items():
                        folha.texto(cursor, meio, nome, 25, 'r', CINZA, 'lm')
                        cursor += folha.medir(nome, 25) + z(16)
                        cursor += folha.etiqueta(cursor, meio, valor, CORES_RESPOSTA.get(normalizar(valor), CLASSE_NEUTRA), 'l') + z(50)
                    y_coluna = meio + z(52)
            fins.append(y_coluna)
        y = max(fins) + z(30)

    # 2 Calagem
    if escolhida('calagem'):
        tabela = por_chave['calagem']
        situacao = tabela.extra
        numero_secao += 1
        y = folha.secao(y, numero_secao, 'Calagem')
        cores = {'dose': (VERDE_ESCURO, '#EEF4F0'), 'ok': (VERDE, '#EEF4F0'), 'aviso': ('#9A5B12', '#FBF1E2'), 'neutro': (CINZA, '#F1F3F4')}
        cor, fundo = cores.get(situacao.get('tipo'), cores['neutro'])
        altura = z(88)
        folha.d.rounded_rectangle((MARGEM, y, L - MARGEM, y + altura), z(10), fill=fundo)
        titulo = _br(situacao.get('titulo', ''))
        tamanho_titulo = 34 if situacao.get('tipo') == 'dose' else 30
        folha.texto(MARGEM + z(26), y + altura // 2, titulo, tamanho_titulo, 'b', cor, 'lm')
        inicio = MARGEM + z(26) + folha.medir(titulo, tamanho_titulo, 'b') + z(24)
        texto = folha.cortar(_br(situacao.get('texto', '')), 25, 'r', L - MARGEM - inicio - z(20))
        folha.texto(inicio, y + altura // 2, texto, 25, 'r', CINZA, 'lm')
        y += altura + z(18)
        if tabela.linhas:
            metade = (len(tabela.linhas) + 1) // 2
            espaco = z(80)
            largura = (L - 2 * MARGEM - espaco) / 2
            fim_a = folha.pares(MARGEM, y, largura, None, tabela.linhas[:metade], 0.4)
            fim_b = folha.pares(MARGEM + largura + espaco, y, largura, None, tabela.linhas[metade:], 0.4)
            y = max(fim_a, fim_b)
        y += z(50)

    # 3 Adubação
    blocos = [chave for chave in ('necessidades', 'estrategia', 'fertilizantes') if escolhida(chave)]
    if blocos:
        numero_secao += 1
        y = folha.secao(y, numero_secao, 'Adubação')
        espaco = z(60)
        largura = (L - 2 * MARGEM - espaco * (len(blocos) - 1)) / len(blocos)
        titulos = {'necessidades': 'Necessidade de nutrientes', 'fertilizantes': 'Fertilizantes'}
        fracoes = {'necessidades': 0.3, 'estrategia': 0.24, 'fertilizantes': 0.38}
        fins = []
        for indice, chave in enumerate(blocos):
            tabela = por_chave[chave]
            titulo = tabela.extra.get('titulo') or titulos.get(chave, tabela.titulo)
            titulo = folha.cortar(titulo[:1].upper() + titulo[1:], 27, 's', largura)
            fins.append(folha.pares(MARGEM + indice * (largura + espaco), y, largura, titulo, tabela.linhas, fracoes[chave]))
        y = max(fins) + z(50)

    # 4 Recomendação final
    colunas = [chave for chave in ('resultado_ha', 'resultado_total') if escolhida(chave)]
    if colunas:
        numero_secao += 1
        y = folha.secao(y, numero_secao, 'Recomendação final')
        nomes = [nome for nome, _ in por_chave[colunas[0]].linhas]
        valores = [dict(por_chave[chave].linhas) for chave in colunas]
        area = por_chave['resultado_total'].extra.get('area', 0.0)
        cabecalhos = {'resultado_ha': 'Por hectare', 'resultado_total': f'Área total ({_br(f"{area:g}")} ha)' if area > 0 else 'Área total'}
        linha_alt = z(80)
        cabecalho_alt = z(84)
        altura = cabecalho_alt + linha_alt * max(1, len(nomes)) + z(12)
        x0, x1 = MARGEM, L - MARGEM
        folha.d.rounded_rectangle((x0, y, x1, y + altura), z(14), fill='#FBFDFB', outline=VERDE_BORDA, width=3)
        folha.d.rounded_rectangle((x0, y, x1, y + cabecalho_alt), z(14), fill=VERDE_CLARO)
        folha.d.rectangle((x0 + 2, y + cabecalho_alt - z(20), x1 - 2, y + cabecalho_alt), fill=VERDE_CLARO)
        posicoes = [x1 - z(40)] if len(colunas) == 1 else [x0 + (x1 - x0) * 0.66, x1 - z(40)]
        if len(colunas) == 2:
            folha.d.rectangle((x0 + (x1 - x0) * 0.70, y + cabecalho_alt, x1 - 3, y + altura - z(14)), fill='#F1F7F2')
        folha.texto(x0 + z(34), y + cabecalho_alt // 2, 'Produto', 25, 's', VERDE_ESCURO, 'lm')
        for chave, posicao in zip(colunas, posicoes):
            folha.texto(posicao, y + cabecalho_alt // 2, cabecalhos[chave], 25, 's', VERDE_ESCURO, 'rm')
        cursor = y + cabecalho_alt
        if not nomes:
            folha.texto(x0 + z(34), cursor + linha_alt // 2, 'Nenhum produto a aplicar.', 27, 'r', CINZA, 'lm')
        for indice, nome in enumerate(nomes):
            meio = cursor + linha_alt // 2
            folha.texto(x0 + z(34), meio, folha.cortar(nome, 29, 'r', posicoes[0] - x0 - z(380)), 29, 'r', TINTA, 'lm')
            for numero, (mapa, posicao) in enumerate(zip(valores, posicoes)):
                valor = mapa.get(nome, '—')
                if valor == 'não necessário':
                    folha.texto(posicao, meio, valor, 25, 'r', CINZA_CLARO, 'rm')
                else:
                    destaque = numero == len(valores) - 1 and len(valores) > 1
                    folha.texto(posicao, meio, _br(valor), 33 if destaque else 32, 'b' if destaque else 's', VERDE_ESCURO if destaque else TINTA, 'rm')
            cursor += linha_alt
            if indice < len(nomes) - 1:
                folha.d.line((x0 + z(34), cursor, x1 - z(34), cursor), fill='#E3EBE5', width=1)
        y += altura + z(40)

    usa_sacas = any('saca' in str(valor) for chave in colunas for _, valor in por_chave[chave].linhas)
    return folha, y, usa_sacas


def _rodape(folha: _Folha, usa_sacas: bool = False) -> None:
    largura, altura = folha.largura, folha.altura
    if usa_sacas:
        folha.d.text((largura - MARGEM, altura - 222), f'* {consolidacao.NOTA_SACAS}', font=_fonte(24), fill=CINZA, anchor='ra')
    linha = altura - 250
    folha.d.line((MARGEM, linha, MARGEM + 820, linha), fill=TINTA, width=2)
    folha.d.text((MARGEM, linha + 14), 'Responsável técnico · CREA', font=_fonte(24), fill=CINZA)
    folha.d.line((MARGEM, altura - 150, largura - MARGEM, altura - 150), fill=LINHA, width=2)
    folha.d.text((MARGEM, altura - 112), 'Recomendação gerada pelo FertiSoja com base no Manual de Calagem e Adubação RS/SC (2016). '
                 'Validar com engenheiro agrônomo.', font=_fonte(23), fill=CINZA_CLARO)
    largura_logo = 0
    if LOGO_AUTOR.exists():
        logo = _logo_tingida('#9AA3A8', (400, 46))
        folha.img.paste(logo, (largura - MARGEM - logo.width, altura - 120), logo)
        largura_logo = logo.width + 18
    folha.d.text((largura - MARGEM - largura_logo, altura - 108), 'Thiagoscocco', font=_fonte(23, 's'), fill=CINZA_CLARO, anchor='ra')


def _logo_tingida(cor: str, tamanho: tuple[int, int]) -> Image.Image:
    with Image.open(LOGO_AUTOR) as original:
        alpha = original.convert('RGBA').getchannel('A')
    caixa = alpha.getbbox()
    if caixa:
        alpha = alpha.crop(caixa)
    logo = Image.new('RGBA', alpha.size, cor)
    logo.putalpha(alpha)
    return ImageOps.contain(logo, tamanho)


def _marca_dagua(folha: _Folha) -> None:
    if not LOGO_AUTOR.exists():
        return
    logo = _logo_tingida(MARCA_DAGUA, (1900, 1300))
    logo.putalpha(logo.getchannel('A').point(lambda a: int(a * 0.22)))
    camada = Image.new('RGBA', A4_SIZE, (0, 0, 0, 0))
    camada.paste(logo, ((A4_SIZE[0] - logo.width) // 2, (A4_SIZE[1] - logo.height) // 2), logo)
    folha.img = Image.alpha_composite(folha.img.convert('RGBA'), camada).convert('RGB')


def gerar_laudo(destino, dados, tabelas, selecionadas):
    if not any(tabela.chave in selecionadas for tabela in tabelas):
        raise ValueError('Selecione ao menos uma tabela para o laudo.')
    limite = A4_SIZE[1] - 300
    for escala in (1.0, .94, .88, .82, .76, .7, .64, .58):
        folha, fim, usa_sacas = _desenhar(escala, dados, tabelas, selecionadas)
        if fim <= limite:
            break
    else:
        raise ValueError('As informações selecionadas são extensas demais para uma página A4. Selecione menos tabelas.')
    _rodape(folha, usa_sacas)
    _marca_dagua(folha)
    folha.img.save(destino, format='PNG', dpi=(DPI, DPI))
