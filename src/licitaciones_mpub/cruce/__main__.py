"""Cruza las EETT con el itemizado y con los planos de una licitación.

uv run python -X utf8 -m licitaciones_mpub.cruce 2732-46-LP26 [--sin-ia]

Lee los documentos ya extraídos (`data/interim/<código>/`) y el itemizado `.xls` de
`data/raw/<código>/`. Escribe en `data/processed/T07/<código>/`: `documentos/<itemizado>.json` (el
itemizado en forma citable) y `candidatos.json`.

- EETT contra itemizado: reglas de código (`reglas.py`).
- EETT contra planos: DeepSeek (`planos.py`), si está definida `DEEPSEEK_API_KEY`.

Lo que falte (itemizado, planos con texto, clave del modelo) queda como aviso y se sigue con lo
que haya.
"""

from __future__ import annotations

import argparse
import json
import os
import re
from collections import Counter

from licitaciones_mpub.config import (
    cargar_entorno,
    dir_interim,
    dir_processed,
    dir_raw,
    escribir_atomico,
)
from licitaciones_mpub.cruce import itemizado, planos, reglas

ES_EETT = re.compile(r"eett|especificaci", re.IGNORECASE)
ES_ITEMIZADO = re.compile(r"itemizado|presupuesto|econ[oó]mico", re.IGNORECASE)
VAR_CLAVE_IA = "DEEPSEEK_API_KEY"


def _json(dato: object) -> str:
    return json.dumps(dato, ensure_ascii=False, indent=1)


def _extraidos(codigo: str) -> list[dict]:
    """Documentos extraídos, uno por contenido."""
    vistos: dict[str, dict] = {}
    for ruta in sorted(dir_interim(codigo).rglob("*.json")):
        doc = json.loads(ruta.read_text(encoding="utf-8"))
        if "id_documento" in doc and "paginas" in doc:
            vistos.setdefault(doc["id_documento"], doc)
    return list(vistos.values())


def cruzar(codigo: str, con_ia: bool = True, cliente=None) -> dict:
    """Corre los cruces posibles y deja los candidatos. Nunca falla por falta de insumos."""
    documentos = _extraidos(codigo)
    eett = next(
        (d for d in documentos if ES_EETT.search(d.get("nombre_archivo", ""))), None
    )
    salida = dir_processed("T07", codigo)
    candidatos: list[dict] = []
    avisos: list[str] = []
    resumen = {"partidas": 0, "titulos_eett": 0}
    if eett is None:
        avisos.append(
            "Sin cruces: no se encontraron las especificaciones técnicas (EETT)."
        )
    else:
        titulos = reglas.titulos_eett(eett)
        resumen["titulos_eett"] = len(titulos)
        planilla = next(
            (
                r
                for r in sorted(dir_raw(codigo).rglob("*.xls*"))
                if r.suffix.lower() in (".xls", ".xlsx") and ES_ITEMIZADO.search(r.name)
            ),
            None,
        )
        if planilla is None:
            avisos.append(
                "Sin cruce con itemizado: no se encontró un itemizado en Excel."
            )
            candidatos += reglas.titulo_contra_cuerpo(eett, titulos)
            candidatos += reglas.medida_contra_cuerpo(eett, titulos)
        else:
            documento, partidas = itemizado.leer(planilla)
            resumen["partidas"] = len(partidas)
            escribir_atomico(
                salida / "documentos" / f"{planilla.name}.json", _json(documento)
            )
            candidatos += reglas.aplicar(eett, documento, partidas)

        laminas = [
            d
            for d in documentos
            if d is not eett and planos.ES_PLANO.search(d.get("nombre_archivo", ""))
        ]
        clave = os.environ.get(VAR_CLAVE_IA, "")
        if not laminas:
            avisos.append("Sin cruce con planos: no se encontraron planos.")
        else:
            propio = con_ia and cliente is None and bool(clave)
            if propio:
                cliente = planos.nuevo_cliente(clave)
            try:
                nuevos, mas = planos.cruzar_planos(
                    eett, titulos, laminas, cliente if con_ia else None
                )
            finally:
                if propio:
                    cliente.close()
            candidatos += nuevos
            avisos += mas
    candidatos.sort(key=lambda c: c["id"])
    escribir_atomico(salida / "candidatos.json", _json(candidatos))
    return resumen | {"candidatos": candidatos, "avisos": avisos}


def main() -> None:
    ap = argparse.ArgumentParser(prog="licitaciones_mpub.cruce")
    ap.add_argument("codigos", nargs="+")
    ap.add_argument(
        "--sin-ia", action="store_true", help="solo reglas, sin llamar al modelo"
    )
    args = ap.parse_args()
    cargar_entorno()
    for codigo in args.codigos:
        r = cruzar(codigo, con_ia=not args.sin_ia)
        por_tipo = Counter(c["tipo"] for c in r["candidatos"])
        print(
            f"{codigo}: {r['partidas']} filas del itemizado · {r['titulos_eett']} títulos de EETT "
            f"· {len(r['candidatos'])} candidatos"
        )
        for tipo, n in sorted(por_tipo.items()):
            print(f"  {n:3d} {tipo}")
        for c in r["candidatos"]:
            print(f"  {c['id']:14s} [{c['severidad']}] {c['titulo']}")
        for aviso in r["avisos"]:
            print(f"  aviso: {aviso}")


if __name__ == "__main__":
    main()
