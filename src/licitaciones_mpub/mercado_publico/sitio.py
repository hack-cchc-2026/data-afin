"""Direcciones del sitio de Mercado Público y reglas comunes para pedirle páginas."""

from __future__ import annotations

import httpx

AGENTE = "Mozilla/5.0 (compatible; monitoreo-licitaciones)"
URL_PUBLICADAS = "https://www.mercadopublico.cl/Portal/att.ashx?id=5"
_URL_FICHA = (
    "https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx"
)


def url_ficha(codigo: str) -> str:
    """Página pública de la ficha de una licitación. No pide sesión ni captcha."""
    return f"{_URL_FICHA}?idlicitacion={codigo}"


def es_reintentable(error: BaseException) -> bool:
    """Solo se reintenta ante fallas de red o errores del servidor (5xx)."""
    if isinstance(error, httpx.HTTPStatusError):
        return error.response.status_code >= 500
    return isinstance(error, httpx.TransportError)
