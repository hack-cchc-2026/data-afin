"""Lectura del listado de licitaciones publicadas a una tabla.

El ZIP trae el mismo listado en `.xlsx` y en `.csv`. Se lee el `.csv`, directamente desde el ZIP
y en memoria: medido el 2026-12-19 sobre 14.536 filas, 31 ms contra 6,8 s del `.xlsx`.

El listado tiene una fila por ítem: una licitación con varios ítems ocupa varias filas.
"""

from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import polars as pl

# Nombres de columna del reporte → nombres propios. El significado de las columnas «TextboxNN» se
# dedujo de sus valores (no hay documentación del reporte).
COLUMNAS = {
    "Textbox36": "codigo",
    "TipoLC": "tipo",
    "Textbox37": "nombre",
    "Textbox38": "descripcion",
    "Textbox39": "organismo",
    "citName": "region",
    "Textbox40": "fecha_publicacion",
    "FechaCierre1": "fecha_cierre",
    "rbiDescription": "item_descripcion",
    "rbiGoodAndService": "codigo_producto",
    "Unidad_de_Medida": "unidad",
    "Cantidad": "cantidad",
    "ProductoName": "producto",
    "Level1": "rubro_1",
    "Level2": "rubro_2",
    "Level3": "rubro_3",
}
DE_LICITACION = (
    "tipo",
    "nombre",
    "descripcion",
    "organismo",
    "region",
    "fecha_publicacion",
    "fecha_cierre",
)
FORMATO_FECHA = "%d/%m/%Y %H:%M:%S"

_PRIMERA = next(iter(COLUMNAS)).encode()
_FECHA_LISTADO = re.compile(r"al (\d{2}/\d{2}/\d{4} \d{2}:\d{2})")
_DECLARADAS = re.compile(r"([\d.,]+)\s+Publicaciones")


class FormatoInesperado(ValueError):
    """El archivo no tiene la forma conocida: el reporte de origen cambió."""


@dataclass(frozen=True)
class Listado:
    """Tabla de ítems, con la fecha del listado y el total que el propio archivo declara.

    Las fechas vienen sin zona horaria: son hora local de Chile, tal como las publica el sitio.
    """

    items: pl.DataFrame
    fecha_listado: datetime | None
    publicaciones_declaradas: int | None

    @property
    def n_licitaciones(self) -> int:
        return self.items["codigo"].n_unique()


def _csv_del_zip(ruta: Path) -> bytes:
    with zipfile.ZipFile(ruta) as z:
        nombres = [n for n in z.namelist() if n.lower().endswith(".csv")]
        if not nombres:
            raise FormatoInesperado(f"el ZIP no trae un .csv: {z.namelist()}")
        return z.read(nombres[0])


def _inicio_de_tabla(crudo: bytes) -> int:
    """Posición del encabezado de la tabla; antes vienen el título y una línea en blanco."""
    marca = _PRIMERA + b","
    if crudo.removeprefix(b"\xef\xbb\xbf").startswith(marca):
        return crudo.index(marca)
    pos = crudo.find(b"\n" + marca)
    if pos < 0:
        raise FormatoInesperado("no se encontró el encabezado de la tabla")
    return pos + 1


def _titulo(crudo: bytes, inicio: int) -> tuple[datetime | None, int | None]:
    texto = crudo[:inicio].decode("utf-8-sig", "replace")
    fecha = _FECHA_LISTADO.search(texto)
    declaradas = _DECLARADAS.search(texto)
    return (
        datetime.strptime(fecha.group(1), "%d/%m/%Y %H:%M") if fecha else None,
        int(re.sub(r"\D", "", declaradas.group(1))) if declaradas else None,
    )


def leer_listado(ruta_zip: Path) -> Listado:
    """Lee el ZIP descargado y devuelve la tabla de ítems, con tipos y nombres propios."""
    crudo = _csv_del_zip(ruta_zip)
    inicio = _inicio_de_tabla(crudo)
    fecha_listado, declaradas = _titulo(crudo, inicio)

    df = pl.read_csv(io.BytesIO(crudo[inicio:]), infer_schema=False)
    faltan = [c for c in COLUMNAS if c not in df.columns]
    if faltan:
        raise FormatoInesperado(f"faltan columnas en el listado: {faltan}")

    items = (
        df.rename(COLUMNAS)
        .select(COLUMNAS.values())
        .with_columns(pl.all().str.strip_chars())
        .filter(pl.col("codigo").is_not_null() & (pl.col("codigo") != ""))
        .with_columns(
            pl.col("fecha_publicacion", "fecha_cierre").str.to_datetime(
                FORMATO_FECHA, strict=False
            ),
            pl.col("cantidad").cast(pl.Float64, strict=False),
        )
    )
    return Listado(items, fecha_listado, declaradas)


def licitaciones(items: pl.DataFrame) -> pl.DataFrame:
    """Una fila por licitación: sus datos, cuántos ítems tiene y en qué rubros cae."""
    return items.group_by("codigo", maintain_order=True).agg(
        pl.col(DE_LICITACION).first(),
        pl.len().alias("n_items"),
        pl.col("rubro_1").drop_nulls().unique(maintain_order=True).alias("rubros_1"),
    )
