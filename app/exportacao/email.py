from __future__ import annotations

import re
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path

from app.recursos import EMAIL_ENV

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
CAMPOS_OBRIGATORIOS = ("EMAIL_FROM", "SMTP_PASS", "SMTP_HOST", "SMTP_PORT")


def separar_destinatarios(texto: str) -> list[str]:
    destinatarios = [item.strip() for item in re.split(r"[;,]", texto) if item.strip()]
    if not destinatarios or any(not EMAIL_REGEX.fullmatch(item) for item in destinatarios):
        raise ValueError("Informe um e-mail válido para cada destinatário.")
    return destinatarios


def carregar_config(caminho: Path = EMAIL_ENV) -> dict[str, str]:
    if not caminho.exists():
        raise ValueError("Configurações de e-mail não encontradas em config/.env.")
    config = {}
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if linha and not linha.startswith("#") and "=" in linha:
            chave, valor = linha.split("=", 1)
            config[chave.strip()] = valor.strip().strip('"').strip("'")
    if any(not config.get(chave) for chave in CAMPOS_OBRIGATORIOS):
        raise ValueError("Configurações de e-mail incompletas em config/.env.")
    return config


def enviar_laudo(config: dict[str, str], destinatarios: list[str], arquivo: Path) -> None:
    mensagem = EmailMessage()
    mensagem["Subject"] = "Laudo de adubação e calagem — FertiSoja"
    mensagem["From"] = config["EMAIL_FROM"]
    mensagem["To"] = ", ".join(destinatarios)
    mensagem.set_content(
        "Olá! Segue em anexo o laudo selecionado no FertiSoja. Consulte um engenheiro agrônomo antes da aplicação."
    )
    mensagem.add_attachment(arquivo.read_bytes(), maintype="image", subtype="png", filename=arquivo.name)

    host = config["SMTP_HOST"]
    porta = int(config["SMTP_PORT"])
    usuario = config.get("SMTP_USER") or config["EMAIL_FROM"]
    tls = config.get("SMTP_USE_TLS", "true").lower() not in {"0", "false", "no", "n"}
    contexto = ssl.create_default_context()
    if tls and porta != 465:
        with smtplib.SMTP(host, porta, timeout=30) as servidor:
            servidor.ehlo()
            servidor.starttls(context=contexto)
            servidor.login(usuario, config["SMTP_PASS"])
            servidor.send_message(mensagem)
    else:
        with smtplib.SMTP_SSL(host, porta, timeout=30, context=contexto) as servidor:
            servidor.login(usuario, config["SMTP_PASS"])
            servidor.send_message(mensagem)
