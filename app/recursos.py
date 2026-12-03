import sys
from pathlib import Path

RAIZ = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
ASSETS = RAIZ / "assets"
CONFIG = RAIZ / "config"

IMAGEM_PRINCIPAL = ASSETS / "imagem.png"
LOGO_AUTOR = ASSETS / "Logo Thiago.png"
EMAIL_ENV = CONFIG / ".env"
ICONE_JANELA = ASSETS / "novo.ico"
