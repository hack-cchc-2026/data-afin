"""Flujo completo de un proyecto ya recibido: extraer, cruzar y armar el paquete."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from . import paquete
from .cruce import cruzar
from .extraccion import extraer_proyecto


def procesar(
    codigo: str,
    destino: Path,
    licitacion: dict | None = None,
    avisar: Callable[[str, str], None] = lambda paso, detalle: None,
) -> dict:
    # Los avisos de la recepción (comprimidos que no se abrieron) van también al paquete.
    licitacion = dict(licitacion or {})
    avisos = list(licitacion.pop("avisos_recepcion", []))
    avisar("Leyendo documentos", "")
    avisos += extraer_proyecto(codigo, avisar)
    avisar("Cruzando especificaciones, itemizado y planos", "")
    avisos += cruzar(codigo)["avisos"]
    avisar("Verificando citas y armando la evidencia", "")
    resumen = paquete.armar(codigo, destino, licitacion or None, avisos)
    nombre = licitacion.get("nombre", codigo)
    paquete.actualizar_indice(
        destino, {"codigo": codigo, "nombre": nombre, "hallazgos": resumen["hallazgos"]}
    )
    return resumen | {"avisos": avisos}
