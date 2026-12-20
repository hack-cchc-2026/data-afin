"""Mantiene al día la tabla del listado de licitaciones publicadas."""

from __future__ import annotations

import os
import time
from pathlib import Path

import polars as pl

from licitaciones_mpub.ingesta.publicadas.descarga import (
    descargar_publicadas,
    dir_publicadas,
)
from licitaciones_mpub.ingesta.publicadas.lectura import leer_listado

NOMBRE_TABLA = "listado.parquet"


def ruta_tabla() -> Path:
    return dir_publicadas() / NOMBRE_TABLA


def leer_tabla() -> pl.DataFrame:
    return pl.read_parquet(ruta_tabla())


def actualizar() -> dict:
    """Descarga y, solo si el archivo cambió o falta la tabla, la vuelve a generar."""
    t0 = time.perf_counter()
    descarga = descargar_publicadas()
    t1 = time.perf_counter()
    tabla = ruta_tabla()
    resumen = {
        "cambio": descarga.cambio,
        "bytes": descarga.tamano,
        "s_descarga": round(t1 - t0, 2),
        "tabla": str(tabla),
    }
    if descarga.cambio or not tabla.is_file():
        listado = leer_listado(descarga.ruta)
        tmp = tabla.with_name(f".{tabla.name}.tmp")
        listado.items.write_parquet(tmp)
        os.replace(tmp, tabla)
        resumen |= {
            "s_lectura": round(time.perf_counter() - t1, 2),
            "fecha_listado": str(listado.fecha_listado),
            "filas": listado.items.height,
            "licitaciones": listado.n_licitaciones,
            "declaradas": listado.publicaciones_declaradas,
        }
    return resumen
