import unicodedata


def normalizar(texto: str | None) -> str:
    return unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower().strip()


def parse_float(valor, padrao: float | None = None) -> float | None:
    if valor is None:
        return padrao
    if isinstance(valor, (int, float)):
        return float(valor)
    texto = str(valor).strip().replace(",", ".")
    if not texto:
        return padrao
    try:
        return float(texto)
    except ValueError:
        return padrao
