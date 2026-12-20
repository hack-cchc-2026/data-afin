"""Descarga del archivo «Licitaciones publicadas» de Mercado Público.

Eficiencia:
- Una sola solicitud, en streaming a disco: el archivo nunca se carga entero en memoria.
- El hash se calcula mientras se escribe; si coincide con la descarga anterior, se descarta y no
  se vuelve a procesar nada.
- Si el servidor entrega validadores (ETag o Last-Modified), la siguiente solicitud es condicional
  y un 304 evita bajar el archivo.
- Reintentos con espera creciente solo ante fallas de red o errores 5xx.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import httpx
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential_jitter,
)

from licitaciones_mpub.config import escribir_atomico, raiz_datos
from licitaciones_mpub.mercado_publico.sitio import (
    AGENTE,
    URL_PUBLICADAS,
    es_reintentable,
)

NOMBRE_ARCHIVO = "Licitacion_Publicada.zip"
TROZO = 1 << 16


@dataclass(frozen=True)
class Descarga:
    """Resultado de una pasada. `cambio` es falso si el archivo es igual al anterior."""

    ruta: Path
    sha256: str
    tamano: int
    cambio: bool
    descargado: bool
    momento: datetime


def dir_publicadas() -> Path:
    return raiz_datos() / "raw" / "_publicadas"


def _ruta_estado() -> Path:
    return dir_publicadas() / "descarga.json"


def leer_estado() -> dict:
    try:
        return json.loads(_ruta_estado().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def _cabeceras_condicionales(estado: dict, hay_archivo: bool) -> dict[str, str]:
    cabeceras = {}
    if hay_archivo:
        if estado.get("etag"):
            cabeceras["If-None-Match"] = estado["etag"]
        if estado.get("last_modified"):
            cabeceras["If-Modified-Since"] = estado["last_modified"]
    return cabeceras


@retry(
    retry=retry_if_exception(es_reintentable),
    stop=stop_after_attempt(4),
    wait=wait_exponential_jitter(multiplier=2, max=30),
    reraise=True,
)
def _bajar(
    cliente: httpx.Client, url: str, cabeceras: dict, destino: Path
) -> dict | None:
    """Baja `url` a un temporal junto a `destino`. Devuelve None si el servidor responde 304."""
    with cliente.stream("GET", url, headers=cabeceras) as r:
        if r.status_code == 304:
            return None
        r.raise_for_status()
        sha = hashlib.sha256()
        tamano = 0
        fd, tmp = tempfile.mkstemp(
            dir=destino.parent, prefix=".descarga.", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "wb") as f:
                for trozo in r.iter_bytes(TROZO):
                    f.write(trozo)
                    sha.update(trozo)
                    tamano += len(trozo)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise
        esperado = r.headers.get("content-length")
        if esperado is not None and int(esperado) != tamano:
            Path(tmp).unlink(missing_ok=True)
            raise httpx.ReadError(f"descarga incompleta: {tamano} de {esperado} bytes")
        return {
            "tmp": tmp,
            "sha256": sha.hexdigest(),
            "tamano": tamano,
            "etag": r.headers.get("etag"),
            "last_modified": r.headers.get("last-modified"),
        }


def descargar_publicadas(
    cliente: httpx.Client | None = None, url: str = URL_PUBLICADAS
) -> Descarga:
    """Deja en disco la última versión del archivo y dice si cambió respecto de la anterior."""
    carpeta = dir_publicadas()
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / NOMBRE_ARCHIVO
    estado = leer_estado()
    ahora = datetime.now(UTC)
    cabeceras = _cabeceras_condicionales(estado, destino.is_file())

    propio = cliente is None
    cliente = cliente or httpx.Client(
        timeout=httpx.Timeout(30, read=120),
        follow_redirects=True,
        headers={"User-Agent": AGENTE},
    )
    try:
        bajada = _bajar(cliente, url, cabeceras, destino)
    finally:
        if propio:
            cliente.close()

    if bajada is None:  # 304: el servidor confirma que no cambió
        return Descarga(
            destino, estado["sha256"], estado["tamano"], False, False, ahora
        )

    cambio = bajada["sha256"] != estado.get("sha256") or not destino.is_file()
    if cambio:
        os.replace(bajada["tmp"], destino)
    else:
        Path(bajada["tmp"]).unlink(missing_ok=True)

    nuevo = {
        "sha256": bajada["sha256"],
        "tamano": bajada["tamano"],
        "etag": bajada["etag"],
        "last_modified": bajada["last_modified"],
        "ultima_revision": ahora.isoformat(),
        "ultimo_cambio": ahora.isoformat() if cambio else estado.get("ultimo_cambio"),
    }
    escribir_atomico(_ruta_estado(), json.dumps(nuevo, indent=2))
    return Descarga(destino, bajada["sha256"], bajada["tamano"], cambio, True, ahora)
