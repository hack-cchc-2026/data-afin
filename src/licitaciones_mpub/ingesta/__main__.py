"""Ingesta de licitaciones de construcción desde Mercado Público.

Uso: uv run python -X utf8 -m licitaciones_mpub.ingesta <paso>

  listado      baja el listado de licitaciones publicadas y actualiza la tabla
  fichas       baja la ficha de cada licitación de construcción que aún no esté guardada
  pendientes   escribe pendientes.csv: qué licitaciones no tienen adjuntos, con su enlace
  adjuntos     registra los adjuntos dejados a mano en data/raw/<código>/adjuntos/
  asistida     abre la app web: la persona descarga en su navegador y sube el ZIP; la app registra
  priorizar    pide a DeepSeek un puntaje por licitación, a partir de la ficha guardada
"""

from __future__ import annotations

import argparse
import asyncio
import os
import time
from collections import Counter
from pathlib import Path

import polars as pl

from licitaciones_mpub.config import raiz_datos
from licitaciones_mpub.ingesta.adjuntos import pendientes, registrar_adjuntos
from licitaciones_mpub.ingesta.asistida import Sesion, servir
from licitaciones_mpub.ingesta.ficha import (
    ERROR,
    RECHAZADA,
    descargar_fichas,
    ruta_json,
)
from licitaciones_mpub.ingesta.ficha.descarga import CONCURRENCIA, PAUSA
from licitaciones_mpub.ingesta.priorizacion import (
    leer_prioridad,
    priorizar,
    ruta_prioridad,
)
from licitaciones_mpub.ingesta.publicadas.descarga import dir_publicadas
from licitaciones_mpub.ingesta.publicadas.tabla import actualizar, leer_tabla
from licitaciones_mpub.ingesta.seleccion import seleccionar


def paso_listado(args) -> None:
    for clave, valor in actualizar().items():
        print(f"{clave}: {valor}")


def paso_fichas(args) -> None:
    codigos = seleccionar(leer_tabla())["codigo"].to_list()
    total = len(codigos)
    if not args.refrescar:
        codigos = [c for c in codigos if not ruta_json(c).is_file()]
    print(f"licitaciones de construcción: {total} · sin ficha: {len(codigos)}")
    if args.max:
        codigos = codigos[: args.max]
    t = time.perf_counter()
    resultados = asyncio.run(
        descargar_fichas(
            codigos,
            concurrencia=args.concurrencia,
            pausa=args.pausa,
            refrescar=args.refrescar,
        )
    )
    segundos = time.perf_counter() - t
    conteo = Counter(r.estado for r in resultados)
    print(f"pedidas: {len(codigos)} · {dict(conteo)} · {segundos:.1f} s")
    for r in resultados:
        if r.estado == ERROR:
            print(f"  error {r.codigo}: {r.detalle}")
    if conteo[RECHAZADA]:
        print(
            "El servidor rechazó una solicitud y la ejecución se detuvo. "
            "Volver a correr más tarde: continúa desde donde quedó."
        )


def paso_pendientes(args) -> None:
    tabla = pendientes(seleccionar(leer_tabla()))
    ruta = dir_publicadas() / "pendientes.csv"
    tabla.write_csv(ruta, include_bom=True)
    sin_adjuntos = tabla.filter(tabla["n_adjuntos"] == 0).height
    print(f"licitaciones de construcción: {tabla.height}")
    print(f"con ficha: {int(tabla['ficha'].sum())} · sin adjuntos: {sin_adjuntos}")
    print(f"lista: {ruta}")


def paso_priorizar(args) -> None:
    codigos = seleccionar(leer_tabla())["codigo"].to_list()
    codigos = [c for c in codigos if ruta_json(c).is_file()]
    if args.max:
        codigos = codigos[: args.max]
    print(f"licitaciones con ficha: {len(codigos)}")
    prioridad = priorizar(codigos, refrescar=args.refrescar, avisar=print)
    orden = sorted(prioridad.items(), key=lambda p: -p[1]["puntaje"])
    print(f"evaluadas: {len(prioridad)} · guardado en {ruta_prioridad()}")
    for codigo, p in orden[:15]:
        print(f"  {p['puntaje']:3} {codigo:18} {p['tipo_obra']} · {p['razon']}")


def paso_asistida(args) -> None:
    candidatas = dir_publicadas() / "candidatas.csv"
    prioridad = leer_prioridad()
    if args.lista:
        tabla = pl.read_csv(args.lista, infer_schema_length=0)
    elif prioridad:
        # Las mejor evaluadas, más las candidatas elegidas a mano.
        orden = sorted(prioridad, key=lambda c: -prioridad[c]["puntaje"])
        codigos = set(orden[: args.top])
        if candidatas.is_file():
            codigos |= set(pl.read_csv(candidatas, infer_schema_length=0)["codigo"])
        tabla = seleccionar(leer_tabla())
        tabla = tabla.filter(pl.col("codigo").is_in(sorted(codigos)))
    elif candidatas.is_file():
        tabla = pl.read_csv(candidatas, infer_schema_length=0)
    else:
        tabla = seleccionar(leer_tabla())
    carpeta = args.descargas or os.environ.get("LICITACIONES_DESCARGAS")
    descargas = Path(carpeta) if carpeta else None
    hosts = tuple(h for h in (args.host or "").split(",") if h)
    servir(
        Sesion.desde_tabla(tabla, descargas, prioridad),
        args.puerto,
        args.escuchar,
        hosts,
    )


def paso_adjuntos(args) -> None:
    if args.codigo:
        codigos = [args.codigo]
    else:
        raw = raiz_datos() / "raw"
        codigos = sorted(p.parent.name for p in raw.glob("*/adjuntos") if p.is_dir())
    total = 0
    for codigo in codigos:
        documentos, advertencias = registrar_adjuntos(codigo)
        total += len(documentos)
        print(f"{codigo}: {len(documentos)} documentos")
        for a in advertencias:
            print(f"  {a}")
    print(f"licitaciones con adjuntos: {len(codigos)} · documentos: {total}")


def main() -> None:
    ap = argparse.ArgumentParser(prog="licitaciones_mpub.ingesta")
    pasos = ap.add_subparsers(dest="paso", required=True)
    pasos.add_parser("listado").set_defaults(fn=paso_listado)
    p = pasos.add_parser("fichas")
    p.add_argument(
        "--max", type=int, help="pedir como máximo N, las de cierre más próximo"
    )
    p.add_argument("--concurrencia", type=int, default=CONCURRENCIA)
    p.add_argument("--pausa", type=float, default=PAUSA)
    p.add_argument(
        "--refrescar", action="store_true", help="volver a bajar las ya guardadas"
    )
    p.set_defaults(fn=paso_fichas)
    pasos.add_parser("pendientes").set_defaults(fn=paso_pendientes)
    p = pasos.add_parser("adjuntos")
    p.add_argument(
        "codigo", nargs="?", help="una licitación; sin él, todas las que tengan carpeta"
    )
    p.set_defaults(fn=paso_adjuntos)
    p = pasos.add_parser("asistida")
    p.add_argument(
        "--lista", help="CSV con columna codigo; por defecto, candidatas.csv"
    )
    p.add_argument(
        "--descargas",
        help="opcional, solo en un equipo personal: carpeta de descargas del navegador a "
        "vigilar (o variable LICITACIONES_DESCARGAS). Sin ella, los ZIP se suben en la app",
    )
    p.add_argument("--escuchar", default="127.0.0.1", help="dirección en que escucha")
    p.add_argument("--host", help="nombres públicos de la app, separados por coma")
    p.add_argument("--puerto", type=int, default=8765)
    p.add_argument("--top", type=int, default=40, help="cuántas de las mejor evaluadas")
    p.set_defaults(fn=paso_asistida)
    p = pasos.add_parser("priorizar")
    p.add_argument("--max", type=int, help="evaluar como máximo N")
    p.add_argument("--refrescar", action="store_true", help="volver a evaluar")
    p.set_defaults(fn=paso_priorizar)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
