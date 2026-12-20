"""Configuración común: raíz de datos, carpetas por etapa, secretos y escritura atómica."""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path

from dotenv import load_dotenv

from licitaciones_mpub.modelos import PATRON_CODIGO

VAR_DATOS = "LICITACIONES_DATA"
RAIZ_PROYECTO = Path(__file__).resolve().parents[2]

_CODIGO = re.compile(PATRON_CODIGO)
_TRACK = re.compile(r"^T\d\d$")


def cargar_entorno() -> None:
    """Lee el `.env` de la raíz del proyecto, sin pisar variables ya definidas."""
    load_dotenv(RAIZ_PROYECTO / ".env", override=False)


def secreto(nombre: str) -> str:
    """Devuelve una credencial desde el entorno. El error nombra la variable, nunca su valor."""
    valor = os.environ.get(nombre)
    if not valor:
        raise RuntimeError(f"falta la variable de entorno {nombre} (definirla en .env)")
    return valor


def raiz_datos() -> Path:
    """Raíz de datos: la variable LICITACIONES_DATA o, si no está, `data/` del proyecto."""
    valor = os.environ.get(VAR_DATOS)
    return Path(valor).resolve() if valor else RAIZ_PROYECTO / "data"


def _validar_codigo(codigo: str) -> str:
    if not _CODIGO.fullmatch(codigo):
        raise ValueError(f"código de licitación no válido para una ruta: {codigo!r}")
    return codigo


def dir_raw(codigo: str) -> Path:
    """Descargas tal como llegan. Escriben solo los tracks de ingesta y monitoreo."""
    return raiz_datos() / "raw" / _validar_codigo(codigo)


def dir_interim(codigo: str) -> Path:
    """Texto y tablas extraídos. Escribe solo el track de extracción."""
    return raiz_datos() / "interim" / _validar_codigo(codigo)


def dir_processed(track: str, codigo: str) -> Path:
    """Resultados de un track: cada uno escribe solo en la subcarpeta con su identificador."""
    if not _TRACK.fullmatch(track):
        raise ValueError(f"identificador de track no válido: {track!r}")
    return raiz_datos() / "processed" / track / _validar_codigo(codigo)


def escribir_atomico(ruta: Path, contenido: bytes | str) -> Path:
    """Escribe a un temporal en la misma carpeta y lo renombra: nunca deja un archivo a medias."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    datos = contenido.encode("utf-8") if isinstance(contenido, str) else contenido
    fd, tmp = tempfile.mkstemp(dir=ruta.parent, prefix=f".{ruta.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(datos)
        os.replace(tmp, ruta)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return ruta
