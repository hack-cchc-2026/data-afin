"""Descarga de fichas de licitaciones, varias a la vez y sin repetir trabajo.

Eficiencia:
- Las fichas ya guardadas no se vuelven a pedir (salvo `refrescar=True`).
- Un solo cliente con conexiones reutilizadas y un número acotado de solicitudes simultáneas.
- El servidor entrega la página comprimida (unos 80 KB en vez de 445 KB) y así se guarda en disco.
- Reintentos con espera creciente solo ante fallas de red o errores 5xx.
- El trabajo diario es incremental: solo se piden las fichas de las licitaciones nuevas.

Moderación: `concurrencia` solicitudes a la vez como máximo y una `pausa` tras cada una. Si el
servidor rechaza una solicitud (403 o 429), se deja de pedir en esa ejecución.
"""

from __future__ import annotations

import asyncio
import gzip
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import httpx
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential_jitter,
)

from licitaciones_mpub.config import dir_raw, escribir_atomico
from licitaciones_mpub.ingesta.ficha.lectura import Ficha, FichaInesperada, leer_ficha
from licitaciones_mpub.mercado_publico.sitio import AGENTE, es_reintentable, url_ficha

DESCARGADA = "descargada"
EN_CACHE = "en_cache"
ERROR = "error"
RECHAZADA = "rechazada"
OMITIDA = "omitida"

# Ritmo por defecto. Medido el 2026-12-19: a unas 4,5 fichas por segundo el sitio empezó a
# responder 403 tras unas 220 solicitudes. Se baja a una solicitud a la vez con un segundo de
# pausa; no se verificó qué ritmo tolera el sitio.
CONCURRENCIA = 1
PAUSA = 1.0
ESTADOS_DE_RECHAZO = (403, 429)


@dataclass(frozen=True)
class ResultadoFicha:
    codigo: str
    estado: str
    detalle: str | None = None
    bytes_html: int = 0


def ruta_html(codigo: str) -> Path:
    return dir_raw(codigo) / "ficha.html.gz"


def ruta_json(codigo: str) -> Path:
    return dir_raw(codigo) / "ficha.json"


def leer_ficha_guardada(codigo: str) -> Ficha:
    return Ficha.model_validate_json(ruta_json(codigo).read_text(encoding="utf-8"))


def nuevo_cliente(concurrencia: int) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=httpx.Timeout(30, read=60),
        follow_redirects=True,
        headers={"User-Agent": AGENTE},
        limits=httpx.Limits(
            max_connections=concurrencia, max_keepalive_connections=concurrencia
        ),
    )


@retry(
    retry=retry_if_exception(es_reintentable),
    stop=stop_after_attempt(4),
    wait=wait_exponential_jitter(multiplier=2, max=30),
    reraise=True,
)
async def _pedir(cliente: httpx.AsyncClient, codigo: str) -> bytes:
    r = await cliente.get(url_ficha(codigo))
    r.raise_for_status()
    return r.content


async def descargar_fichas(
    codigos: Iterable[str],
    *,
    concurrencia: int = CONCURRENCIA,
    pausa: float = PAUSA,
    refrescar: bool = False,
    cliente: httpx.AsyncClient | None = None,
) -> list[ResultadoFicha]:
    """Baja y lee la ficha de cada código. Devuelve un resultado por código, en el mismo orden.

    Si el servidor rechaza una solicitud (403 o 429), la ejecución se detiene: las fichas que
    faltaban quedan como `omitida` y no se le sigue pidiendo nada.
    """
    semaforo = asyncio.Semaphore(concurrencia)
    bloqueado = asyncio.Event()
    propio = cliente is None
    cliente = cliente or nuevo_cliente(concurrencia)

    async def una(codigo: str) -> ResultadoFicha:
        if (
            not refrescar
            and ruta_html(codigo).is_file()
            and ruta_json(codigo).is_file()
        ):
            return ResultadoFicha(codigo, EN_CACHE)
        async with semaforo:
            if bloqueado.is_set():
                return ResultadoFicha(
                    codigo, OMITIDA, "detenido por rechazo del servidor"
                )
            try:
                html = await _pedir(cliente, codigo)
            except httpx.HTTPStatusError as e:
                estado = e.response.status_code
                if estado in ESTADOS_DE_RECHAZO:
                    bloqueado.set()
                    return ResultadoFicha(codigo, RECHAZADA, f"HTTP {estado}")
                return ResultadoFicha(codigo, ERROR, f"HTTP {estado}")
            except httpx.HTTPError as e:
                return ResultadoFicha(codigo, ERROR, f"{type(e).__name__}: {e}")
            finally:
                await asyncio.sleep(pausa)
        try:
            ficha = leer_ficha(html, codigo)
        except FichaInesperada as e:
            return ResultadoFicha(codigo, ERROR, str(e), len(html))
        escribir_atomico(ruta_html(codigo), gzip.compress(html, 6, mtime=0))
        escribir_atomico(ruta_json(codigo), ficha.model_dump_json(indent=1))
        return ResultadoFicha(codigo, DESCARGADA, None, len(html))

    try:
        return list(await asyncio.gather(*(una(c) for c in codigos)))
    finally:
        if propio:
            await cliente.aclose()
