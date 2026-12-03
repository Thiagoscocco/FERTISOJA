from __future__ import annotations

import sys
import tkinter.font as tkfont
from functools import lru_cache
from pathlib import Path

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFont

# Cada cor é um par (tema claro, tema escuro).
FUNDO = ("#F3F5F7", "#0F1216")
SUPERFICIE = ("#FFFFFF", "#171B21")
SUPERFICIE_ALT = ("#F7F9FA", "#1D232B")
LATERAL = ("#FFFFFF", "#13171C")
BORDA = ("#E1E5EA", "#29303A")
BORDA_FORTE = ("#C9D0D8", "#3A4350")
HOVER = ("#EEF1F4", "#222831")

TEXTO = ("#17212B", "#E7EBF0")
TEXTO_SECUNDARIO = ("#5B6675", "#9AA4B4")
TEXTO_SUAVE = ("#8A94A3", "#6C7686")

PRIMARIA = ("#1E8449", "#2FA866")
PRIMARIA_HOVER = ("#176B3A", "#268D55")
PRIMARIA_SUAVE = ("#E6F4EC", "#183025")
PRIMARIA_TEXTO = ("#15693A", "#5DD192")

AVISO = ("#B46A00", "#E8A63C")
AVISO_SUAVE = ("#FFF5E3", "#2D2416")
ERRO = ("#C0392B", "#F06B5E")
ERRO_SUAVE = ("#FDECEA", "#321D1C")
INFO = ("#1F6FEB", "#62A0F7")
INFO_SUAVE = ("#E9F1FE", "#172438")
SUCESSO = PRIMARIA
SUCESSO_SUAVE = PRIMARIA_SUAVE

TRILHA_SEGMENTO = ("#E7EBEF", "#232931")
SEGMENTO_ATIVO = ("#FFFFFF", "#3A434F")
SEGMENTO_HOVER = ("#DCE1E6", "#2E3540")

# Escala de níveis do solo, do mais baixo ao mais alto.
# (fundo, borda, borda em destaque) de cada nutriente nos indicadores de adubação.
TONS_NUTRIENTES = {
    "P2O5": (("#FFF5EA", "#241D16"), ("#F1D9BD", "#4A3624"), ("#E0A868", "#9C6A35")),
    "K2O": (("#F5F1FC", "#1F1C29"), ("#DED3F1", "#3B3350"), ("#A891D8", "#7A66AE")),
    "S": (("#FBF9E8", "#222118"), ("#EAE3B4", "#454026"), ("#CDBE5A", "#958838")),
    "Mo": (("#ECF6F9", "#172126"), ("#C9E3EB", "#2B434D"), ("#7DBFD3", "#4F8EA2")),
}
CORES_NIVEL = ("#D64545", "#E8833A", "#D9A92B", "#3FA463", "#2E8FB8")

TONS = {
    "info": (INFO, INFO_SUAVE),
    "aviso": (AVISO, AVISO_SUAVE),
    "erro": (ERRO, ERRO_SUAVE),
    "sucesso": (SUCESSO, SUCESSO_SUAVE),
}

RAIO = 12
RAIO_PEQUENO = 8
ESPACO = 20
ESPACO_PEQUENO = 10
LARGURA_LATERAL = 256

_FAMILIAS_TEXTO = ("Segoe UI Variable Text", "Segoe UI", "Helvetica Neue", "Ubuntu", "DejaVu Sans")
_FAMILIAS_TITULO = ("Segoe UI Variable Display", "Segoe UI Semibold", "Segoe UI")
_FONTES_ICONE = (
    ("Segoe Fluent Icons", "SegoeIcons.ttf"),
    ("Segoe MDL2 Assets", "segmdl2.ttf"),
)

ICONES = {
    "analise": "\uE8A5",
    "diagnostico": "\uE9D9",
    "calagem": "\uE81E",
    "adubacao": "\uEC0A",
    "fertilizantes": "\uE7B8",
    "resultados": "\uE9D2",
    "laudo": "\uE9F9",
    "calcular": "\uE8EF",
    "claro": "\uE706",
    "escuro": "\uE708",
    "info": "\uE946",
    "aviso": "\uE7BA",
    "erro": "\uE7BA",
    "sucesso": "\uE73E",
    "check": "\uE73E",
    "tela_cheia": "\uE740",
    "sair_tela_cheia": "\uE73F",
    "salvar": "\uE74E",
    "email": "\uE715",
    "visualizar": "\uE8A1",
    "restaurar": "\uE72C",
    "limpar": "\uE894",
    "copiar": "\uE8C8",
    "seta": "\uE72A",
}


@lru_cache(maxsize=None)
def _familia(opcoes: tuple[str, ...]) -> str:
    disponiveis = set(tkfont.families())
    return next((nome for nome in opcoes if nome in disponiveis), "TkDefaultFont")


def fonte(tamanho: int = 13, peso: str = "normal", titulo: bool = False) -> ctk.CTkFont:
    return _fonte_cache(tamanho, peso, titulo)


@lru_cache(maxsize=None)
def _fonte_cache(tamanho: int, peso: str, titulo: bool) -> ctk.CTkFont:
    familia = _familia(_FAMILIAS_TITULO if titulo else _FAMILIAS_TEXTO)
    return ctk.CTkFont(family=familia, size=tamanho, weight=peso)


@lru_cache(maxsize=None)
def _arquivo_fonte_icones() -> Path | None:
    if sys.platform != "win32":
        return None
    pasta = Path(r"C:\Windows\Fonts")
    for _, arquivo in _FONTES_ICONE:
        if (pasta / arquivo).exists():
            return pasta / arquivo
    return None


def _desenhar_icone(glifo: str, tamanho: int, cor: str) -> Image.Image:
    escala = 4
    lado = tamanho * escala
    imagem = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    fonte_pil = ImageFont.truetype(str(_arquivo_fonte_icones()), int(lado * 0.9))
    ImageDraw.Draw(imagem).text((lado / 2, lado / 2), glifo, font=fonte_pil, fill=cor, anchor="mm")
    return imagem.resize((tamanho, tamanho), Image.LANCZOS)


@lru_cache(maxsize=None)
def icone(nome: str, tamanho: int = 18, cor: tuple[str, str] = TEXTO_SECUNDARIO) -> ctk.CTkImage | None:
    if _arquivo_fonte_icones() is None or nome not in ICONES:
        return None
    glifo = ICONES[nome]
    return ctk.CTkImage(
        light_image=_desenhar_icone(glifo, tamanho, cor[0]),
        dark_image=_desenhar_icone(glifo, tamanho, cor[1]),
        size=(tamanho, tamanho),
    )


@lru_cache(maxsize=None)
def imagem_recortada(caminho: str, largura: int, cor: tuple[str, str] | None = None) -> ctk.CTkImage | None:
    try:
        original = Image.open(caminho).convert("RGBA")
    except OSError:
        return None
    caixa = original.getchannel("A").point(lambda a: 255 if a > 16 else 0).getbbox()
    if caixa:
        original = original.crop(caixa)
    altura = round(largura * original.height / original.width)
    if cor is None:
        return ctk.CTkImage(light_image=original, dark_image=original, size=(largura, altura))

    def tingir(hex_cor: str) -> Image.Image:
        tinta = Image.new("RGBA", original.size, hex_cor)
        tinta.putalpha(original.getchannel("A"))
        return tinta

    return ctk.CTkImage(light_image=tingir(cor[0]), dark_image=tingir(cor[1]), size=(largura, altura))


def cor_nivel(posicao: int, total: int) -> str:
    if total <= 1:
        return CORES_NIVEL[3]
    indice = round(posicao * (len(CORES_NIVEL) - 1) / (total - 1))
    return CORES_NIVEL[indice]


def cor_atual(par: tuple[str, str]) -> str:
    return par[1] if ctk.get_appearance_mode() == "Dark" else par[0]
