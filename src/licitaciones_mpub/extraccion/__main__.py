"""Extrae los documentos de una licitación: de `data/raw/<código>/` a `data/interim/<código>/`.

uv run python -X utf8 -m licitaciones_mpub.extraccion 1234-56-LR26
"""

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

from licitaciones_mpub.config import (
    cargar_entorno,
    dir_interim,
    dir_raw,
    escribir_atomico,
)

from .extraer import ErrorExtraccion, extraer
from .tablas_pdf import PROCESOS


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("codigo", help="código de la licitación")
    codigo = parser.parse_args().codigo

    cargar_entorno()
    origen, destino = dir_raw(codigo), dir_interim(codigo)
    # La ingesta deja los documentos en `adjuntos/`, y al lado la ficha y sus registros.
    adjuntos = origen / "adjuntos"
    carpeta = adjuntos if adjuntos.is_dir() else origen
    archivos = sorted(
        p for p in carpeta.rglob("*") if p.is_file() and p.suffix.lower() != ".json"
    )
    if not archivos:
        print(f"No hay documentos en {origen}")
        return 1

    # Varios archivos a la vez, para que los PDF cortos también ocupen todos los núcleos.
    with ThreadPoolExecutor(PROCESOS) as grupo:
        resultados = grupo.map(partial(_procesar, origen, destino), archivos)
        fallidos = 0
        for salio_bien, informe in resultados:
            fallidos += not salio_bien
            print(informe, flush=True)
    print(f"{len(archivos) - fallidos} extraídos, {fallidos} fallidos")
    return 1 if fallidos else 0


def _procesar(origen: Path, destino: Path, archivo: Path) -> tuple[bool, str]:
    """Extrae y guarda un archivo. Devuelve si salió bien y qué contarle al usuario."""
    relativa = archivo.relative_to(origen)
    try:
        documento = extraer(archivo)
    except (ErrorExtraccion, OSError) as error:
        return False, f"FALLÓ  {relativa}: {error}"
    # Conserva la extensión original: bases.pdf y bases.docx no se pisan.
    escribir_atomico(
        destino / relativa.with_name(f"{archivo.name}.json"),
        documento.model_dump_json(),
    )
    tablas = sum(len(p.tablas) for p in documento.paginas)
    lineas = [f"ok     {relativa}: {len(documento.paginas)} páginas, {tablas} tablas"]
    lineas += [f"       aviso: {aviso}" for aviso in documento.avisos]
    return True, "\n".join(lineas)


if __name__ == "__main__":
    sys.exit(main())
