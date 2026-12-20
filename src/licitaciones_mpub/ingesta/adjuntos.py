"""Descarga asistida de adjuntos.

La página de adjuntos de Mercado Público está protegida por un captcha, y aquí no se evade. El
flujo es: `pendientes` lista las licitaciones que faltan, con su enlace; una persona baja los
adjuntos en su navegador y los deja en `data/raw/<código>/adjuntos/`; `registrar_adjuntos` los
identifica por su hash y deja `documentos.json` para el resto del flujo.
"""

from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path, PurePosixPath

import polars as pl

from licitaciones_mpub.config import dir_raw, escribir_atomico
from licitaciones_mpub.ingesta.ficha.descarga import ruta_json
from licitaciones_mpub.mercado_publico.sitio import url_ficha
from licitaciones_mpub.modelos import Documento

SUFIJO_EXTRAIDO = ".extraido"
MAX_BYTES_ZIP = 2 * 1024**3
MAX_MIEMBROS_ZIP = 5000
TROZO = 1 << 20


class ZipInseguro(ValueError):
    """El ZIP trae rutas que salen de su carpeta, o es demasiado grande para extraerlo."""


def dir_adjuntos(codigo: str) -> Path:
    return dir_raw(codigo) / "adjuntos"


def ruta_documentos(codigo: str) -> Path:
    return dir_raw(codigo) / "documentos.json"


def _sha256(ruta: Path) -> str:
    sha = hashlib.sha256()
    with ruta.open("rb") as f:
        while trozo := f.read(TROZO):
            sha.update(trozo)
    return sha.hexdigest()


def _extraer_zip(ruta: Path) -> Path | None:
    """Extrae un ZIP a `<nombre>.extraido/` junto a él, una sola vez, validando cada miembro."""
    destino = ruta.with_name(ruta.name + SUFIJO_EXTRAIDO)
    if destino.exists():
        return None
    with zipfile.ZipFile(ruta) as z:
        miembros = [m for m in z.infolist() if not m.is_dir()]
        if len(miembros) > MAX_MIEMBROS_ZIP:
            raise ZipInseguro(f"{ruta.name}: {len(miembros)} archivos")
        if sum(m.file_size for m in miembros) > MAX_BYTES_ZIP:
            raise ZipInseguro(f"{ruta.name}: demasiado grande al descomprimir")
        for m in miembros:
            partes = PurePosixPath(m.filename.replace("\\", "/")).parts
            if not partes or ".." in partes or ":" in m.filename or partes[0] == "/":
                raise ZipInseguro(f"{ruta.name}: ruta no permitida {m.filename!r}")
        temporal = destino.with_name(destino.name + ".tmp")
        for m in miembros:
            salida = temporal.joinpath(
                *PurePosixPath(m.filename.replace("\\", "/")).parts
            )
            salida.parent.mkdir(parents=True, exist_ok=True)
            with z.open(m) as origen, salida.open("wb") as f:
                while trozo := origen.read(TROZO):
                    f.write(trozo)
        temporal.rename(destino)
    return destino


def registrar_adjuntos(codigo: str) -> tuple[list[Documento], list[str]]:
    """Identifica los archivos dejados en la carpeta de adjuntos y escribe `documentos.json`.

    Devuelve los documentos (uno por contenido distinto) y las advertencias (ZIP no extraídos).
    """
    carpeta = dir_adjuntos(codigo)
    advertencias: list[str] = []
    if not carpeta.is_dir():
        return [], advertencias

    # un ZIP puede traer otros (planos, anexos): se abren hasta tres niveles
    vistos: set[Path] = set()
    for _ in range(3):
        nuevos = [
            r
            for r in sorted(carpeta.rglob("*.zip"))
            if r not in vistos and not any(p.endswith(".tmp") for p in r.parts)
        ]
        if not nuevos:
            break
        for ruta in nuevos:
            vistos.add(ruta)
            try:
                _extraer_zip(ruta)
            except (ZipInseguro, zipfile.BadZipFile) as e:
                advertencias.append(f"no se extrajo: {e}")

    documentos: dict[str, Documento] = {}
    for ruta in sorted(p for p in carpeta.rglob("*") if p.is_file()):
        relativa = ruta.relative_to(carpeta).as_posix()
        if any(parte.startswith(".") or parte.endswith(".tmp") for parte in ruta.parts):
            continue
        sha = _sha256(ruta)
        documentos.setdefault(
            sha,
            Documento(sha256=sha, codigo_licitacion=codigo, nombre_archivo=relativa),
        )

    lista = list(documentos.values())
    escribir_atomico(
        ruta_documentos(codigo),
        json.dumps(
            [d.model_dump(mode="json") for d in lista], ensure_ascii=False, indent=1
        ),
    )
    return lista, advertencias


def leer_documentos(codigo: str) -> list[Documento]:
    try:
        crudo = json.loads(ruta_documentos(codigo).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    return [Documento.model_validate(d) for d in crudo]


def _n_archivos(codigo: str) -> int:
    carpeta = dir_adjuntos(codigo)
    if not carpeta.is_dir():
        return 0
    return sum(1 for p in carpeta.iterdir() if not p.name.startswith("."))


def pendientes(seleccion: pl.DataFrame) -> pl.DataFrame:
    """Estado de cada licitación seleccionada: si tiene ficha y cuántos adjuntos se han dejado.

    Conserva el orden de `seleccion` y agrega el enlace a la ficha para bajar los adjuntos.
    """
    codigos = seleccion["codigo"].to_list()
    return seleccion.select(
        "codigo", "nombre", "organismo", "region", "fecha_cierre", "n_items"
    ).with_columns(
        pl.Series("ficha", [ruta_json(c).is_file() for c in codigos], dtype=pl.Boolean),
        pl.Series("n_adjuntos", [_n_archivos(c) for c in codigos], dtype=pl.Int64),
        pl.Series("url_ficha", [url_ficha(c) for c in codigos], dtype=pl.String),
    )
