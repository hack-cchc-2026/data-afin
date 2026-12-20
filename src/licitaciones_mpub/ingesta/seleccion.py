"""Selección de las licitaciones de construcción dentro del listado de publicadas."""

from __future__ import annotations

from collections.abc import Iterable

import polars as pl

from licitaciones_mpub.ingesta.publicadas.lectura import licitaciones

# Supuesto: «construcción» es el rubro de primer nivel de cada ítem. Hay otros rubros relacionados
# (p. ej. «Obras MINVU»); cuáles incluir es una decisión abierta, por eso es un parámetro.
RUBROS_CONSTRUCCION = ("Servicios de construcción y mantenimiento",)


def seleccionar(
    items: pl.DataFrame, rubros: Iterable[str] = RUBROS_CONSTRUCCION
) -> pl.DataFrame:
    """Una fila por licitación que tenga al menos un ítem en alguno de los rubros.

    Ordenadas por fecha de cierre, de la más próxima a la más lejana.
    """
    rubros = list(rubros)
    return (
        licitaciones(items)
        .filter(pl.col("rubros_1").list.eval(pl.element().is_in(rubros)).list.any())
        .sort("fecha_cierre", nulls_last=True)
    )
