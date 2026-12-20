"""Único lugar que sabe dónde están los datos y las credenciales."""

from __future__ import annotations

import os
import re
import tempfile
import time
from pathlib import Path

VAR_DATOS = "LICITACIONES_DATA"
RAIZ_PROYECTO = Path(__file__).resolve().parents[2]
PATRON_CODIGO = r"^[A-Za-z0-9][A-Za-z0-9._-]*$"
PATRON_MODULO = r"^[a-z]+$"


def cargar_entorno() -> None:
    """Define las variables de `.env` que no estén ya en el entorno."""
    ruta = RAIZ_PROYECTO / ".env"
    if not ruta.is_file():
        return
    for linea in ruta.read_text(encoding="utf-8-sig").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        nombre, valor = linea.split("=", 1)
        os.environ.setdefault(nombre.strip(), valor.strip())


def secreto(nombre: str) -> str:
    valor = os.environ.get(nombre)
    if not valor:
        raise RuntimeError(f"falta la variable de entorno {nombre}")
    return valor


def raiz_datos() -> Path:
    valor = os.environ.get(VAR_DATOS)
    return Path(valor) if valor else RAIZ_PROYECTO / "data"


def _validar(valor: str, patron: str, que: str) -> str:
    # fullmatch: "$" aceptaría un salto de línea al final.
    if not re.fullmatch(patron, valor):
        raise ValueError(f"{que} no válido: {valor!r}")
    return valor


def dir_raw(codigo: str) -> Path:
    return raiz_datos() / "raw" / _validar(codigo, PATRON_CODIGO, "código")


def dir_interim(codigo: str) -> Path:
    return raiz_datos() / "interim" / _validar(codigo, PATRON_CODIGO, "código")


def dir_processed(modulo: str, codigo: str) -> Path:
    _validar(modulo, PATRON_MODULO, "módulo")
    return raiz_datos() / "processed" / modulo / _validar(codigo, PATRON_CODIGO, "código")


def renombrar(origen: Path | str, destino: Path, intentos: int = 8) -> None:
    """Renombra con reintentos: en Windows el antivirus o la sincronización pueden tener tomado
    un archivo recién escrito durante un instante."""
    for intento in range(intentos):
        try:
            os.replace(origen, destino)
            return
        except PermissionError:
            if intento == intentos - 1:
                raise
            time.sleep(0.05 * 2**intento)


def escribir_atomico(ruta: Path, contenido: bytes | str) -> Path:
    """Escribe en un temporal de la misma carpeta y lo renombra sobre el destino."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    datos = contenido.encode("utf-8") if isinstance(contenido, str) else contenido
    descriptor, temporal = tempfile.mkstemp(dir=ruta.parent, suffix=".tmp")
    try:
        with os.fdopen(descriptor, "wb") as f:
            f.write(datos)
        renombrar(temporal, ruta)
    except BaseException:
        Path(temporal).unlink(missing_ok=True)
        raise
    return ruta
