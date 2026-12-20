"""Descarga asistida: la persona descarga en su navegador y aquí se recoge lo descargado.

El sitio entrega los adjuntos seleccionados como un ZIP `Licitaciones_<fecha>.zip`, sin el código
de la licitación en el nombre. Por eso la app recuerda cuál licitación abrió la persona por última
vez y le asigna el siguiente ZIP que aparezca en la carpeta de descargas.
"""

from __future__ import annotations

import gzip
import io
import re
import shutil
import threading
import time
import zipfile
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urljoin

import lxml.etree
import lxml.html
import polars as pl

from licitaciones_mpub.config import escribir_atomico
from licitaciones_mpub.ingesta.adjuntos import (
    dir_adjuntos,
    leer_documentos,
    registrar_adjuntos,
)
from licitaciones_mpub.ingesta.ficha.descarga import ruta_html
from licitaciones_mpub.mercado_publico.sitio import url_ficha

PATRON_ZIP = re.compile(r"^Licitaciones_\d+( \(\d+\))?\.zip$", re.IGNORECASE)
TOPE_SUBIDA = 64 * 1024 * 1024  # el sitio entrega como máximo 20 MB por descarga
REPOSO = 1.0  # segundos sin cambios antes de tomar un archivo recién aparecido


PATRON_ADJUNTOS = re.compile(r"open\('([^']*ViewAttachment\.aspx\?enc=[^']+)'")


def url_adjuntos(codigo: str) -> str | None:
    """Enlace a la página de adjuntos, leído de la ficha ya guardada. No pide nada al sitio."""
    ruta = ruta_html(codigo)
    if not ruta.is_file():
        return None
    try:
        html = gzip.decompress(ruta.read_bytes())
        boton = lxml.html.document_fromstring(html).get_element_by_id("imgAdjuntos")
    except (OSError, KeyError, ValueError, lxml.etree.LxmlError):
        return None
    hallado = PATRON_ADJUNTOS.search(boton.get("onclick") or "")
    return urljoin(url_ficha(codigo), hallado.group(1)) if hallado else None


def zips_nuevos(carpeta: Path, desde: float, ahora: float | None = None) -> list[Path]:
    """ZIP de adjuntos aparecidos en `carpeta` después de `desde`, ya completos, del más antiguo."""
    ahora = time.time() if ahora is None else ahora
    if not carpeta.is_dir():
        return []
    encontrados = []
    for ruta in carpeta.iterdir():
        if not (ruta.is_file() and PATRON_ZIP.match(ruta.name)):
            continue
        modificado = ruta.stat().st_mtime
        if modificado >= desde and ahora - modificado >= REPOSO:
            encontrados.append((modificado, ruta))
    return [ruta for _, ruta in sorted(encontrados)]


def recoger(ruta_zip: Path, codigo: str) -> dict:
    """Mueve el ZIP a la carpeta de adjuntos de la licitación y registra sus documentos."""
    destino = dir_adjuntos(codigo)
    destino.mkdir(parents=True, exist_ok=True)
    final = destino / ruta_zip.name
    if final.exists():
        final = destino / f"{ruta_zip.stem}_{int(time.time())}{ruta_zip.suffix}"
    shutil.move(str(ruta_zip), final)
    documentos, advertencias = registrar_adjuntos(codigo)
    return {
        "codigo": codigo,
        "archivo": final.name,
        "documentos": len(documentos),
        "advertencias": advertencias,
    }


class ArchivoInvalido(ValueError):
    """Lo subido no es un ZIP o supera el tamaño permitido."""


def guardar_subido(codigo: str, datos: bytes) -> dict:
    """Guarda un ZIP subido desde el navegador en los adjuntos de la licitación y lo registra."""
    if len(datos) > TOPE_SUBIDA:
        raise ArchivoInvalido("el archivo supera el tamaño permitido")
    if not zipfile.is_zipfile(io.BytesIO(datos)):
        raise ArchivoInvalido("el archivo no es un ZIP")
    destino = dir_adjuntos(codigo)
    destino.mkdir(parents=True, exist_ok=True)
    # El nombre lo pone la app: el del navegador no se usa como ruta.
    sello = datetime.now(UTC).strftime("%Y%m%d%H%M%S%f")
    escribir_atomico(destino / f"Licitaciones_{sello}.zip", datos)
    documentos, advertencias = registrar_adjuntos(codigo)
    return {
        "codigo": codigo,
        "archivo": f"Licitaciones_{sello}.zip",
        "documentos": len(documentos),
        "advertencias": advertencias,
    }


def resumen_documentos(codigo: str) -> dict:
    documentos = leer_documentos(codigo)
    tipos: dict[str, int] = {}
    for d in documentos:
        extension = Path(d.nombre_archivo).suffix.lower().lstrip(".") or "sin extensión"
        tipos[extension] = tipos.get(extension, 0) + 1
    return {"documentos": len(documentos), "tipos": dict(sorted(tipos.items()))}


@dataclass
class Sesion:
    """Estado de la app: la lista, la licitación abierta y lo recogido."""

    licitaciones: list[dict]
    descargas: Path | None = None
    activa: str | None = None
    abierta_en: float = 0.0
    eventos: list[dict] = field(default_factory=list)
    _candado: threading.Lock = field(default_factory=threading.Lock, repr=False)

    @classmethod
    def desde_tabla(
        cls,
        tabla: pl.DataFrame,
        descargas: Path | None = None,
        prioridad: dict | None = None,
    ) -> Sesion:
        """Arma la lista. Con `prioridad` (código -> puntaje y razón), ordena de mayor a menor."""
        prioridad = prioridad or {}
        filas = []
        for f in tabla.iter_rows(named=True):
            cierre = f.get("fecha_cierre")
            evaluacion = prioridad.get(f["codigo"], {})
            filas.append(
                {
                    "codigo": f["codigo"],
                    "nombre": f.get("nombre") or "",
                    "organismo": f.get("organismo") or "",
                    "cierre": str(cierre)[:16].replace("T", " ") if cierre else "",
                    "url_ficha": url_ficha(f["codigo"]),
                    "url_adjuntos": url_adjuntos(f["codigo"]),
                    "puntaje": evaluacion.get("puntaje"),
                    "razon": evaluacion.get("razon") or "",
                }
            )
        filas.sort(key=lambda f: (f["puntaje"] is None, -(f["puntaje"] or 0)))
        return cls(licitaciones=filas, descargas=descargas)

    def codigos(self) -> set[str]:
        return {f["codigo"] for f in self.licitaciones}

    def abrir(self, codigo: str, ahora: float | None = None) -> str:
        """Marca la licitación que la persona va a descargar y devuelve el enlace a abrir.

        Si la ficha está guardada, es la página de adjuntos; si no, la ficha.
        """
        fila = next((f for f in self.licitaciones if f["codigo"] == codigo), None)
        if fila is None:
            raise KeyError(codigo)
        with self._candado:
            self.activa = codigo
            self.abierta_en = time.time() if ahora is None else ahora
        return fila["url_adjuntos"] or fila["url_ficha"]

    def revisar_descargas(self, ahora: float | None = None) -> list[dict]:
        """Recoge los ZIP nuevos y los asigna a la licitación abierta. Sin licitación, no toca nada."""
        with self._candado:
            if self.activa is None or self.descargas is None:
                return []
            nuevos = []
            for ruta in zips_nuevos(self.descargas, self.abierta_en, ahora):
                evento = recoger(ruta, self.activa)
                self.eventos.append(evento)
                nuevos.append(evento)
            return nuevos

    def subir(self, codigo: str, datos: bytes) -> dict:
        """Recibe un ZIP subido para una licitación de la lista."""
        if codigo not in self.codigos():
            raise KeyError(codigo)
        with self._candado:
            evento = guardar_subido(codigo, datos)
            self.eventos.append(evento)
        return evento

    def estado(self) -> dict:
        filas = []
        for f in self.licitaciones:
            resumen = resumen_documentos(f["codigo"])
            if resumen["documentos"]:
                situacion = "registrada"
            elif f["codigo"] == self.activa:
                situacion = "esperando descarga"
            else:
                situacion = "pendiente"
            filas.append(f | resumen | {"situacion": situacion})
        return {
            "activa": self.activa,
            "vigila_descargas": self.descargas is not None,
            "licitaciones": filas,
            "eventos": self.eventos[-5:],
        }
