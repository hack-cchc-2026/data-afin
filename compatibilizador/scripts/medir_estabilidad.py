"""Repite el cruce con DeepSeek y cuenta cuántas veces sale cada hallazgo.

Uso: uv run python -X utf8 scripts/medir_estabilidad.py <código> [<código> ...]
"""

from __future__ import annotations

import os
import sys
import time
from collections import Counter

from compatibilizador import cruce, planos
from compatibilizador.config import cargar_entorno, secreto
from compatibilizador.extraccion import leer_interim

CORRIDAS = 5


def medir(codigo: str) -> None:
    documentos = leer_interim(codigo)
    eetts, _ = cruce._leer_eett(documentos)
    laminas = [
        d
        for d in documentos
        if planos.es_plano(d["nombre_archivo"])
        and not cruce.ES_ITEMIZADO.search(d["nombre_archivo"])
    ]
    if not eetts or not laminas:
        print(f"{codigo}: sin EETT o sin planos, no hay nada que medir")
        return
    totales, segundos, veces, detalle = [], [], Counter(), {}
    avisos = Counter()
    with planos.nuevo_cliente(secreto(cruce.VAR_CLAVE)) as cliente:
        for _ in range(CORRIDAS):
            inicio = time.monotonic()
            candidatos, nuevos = planos.cruzar_planos(eetts, laminas, cliente)
            segundos.append(time.monotonic() - inicio)
            del_modelo = {c["id"]: c for c in candidatos if c["id"].startswith("IA-")}
            totales.append(len(del_modelo))
            veces.update(del_modelo.keys())
            avisos.update(nuevos)
            detalle |= del_modelo
    print(f"{codigo}: {', '.join(map(str, totales))} hallazgos por corrida")
    print(f"  segundos: {', '.join(f'{s:.1f}' for s in segundos)}")
    for identificador, n in veces.most_common():
        c = detalle[identificador]
        print(f"  {n}/{CORRIDAS}  {identificador}  {c['titulo']}")
        for cita in c["citas"]:
            print(f"         p. {cita['pagina']}: {' / '.join(cita['texto'].split(chr(10)))}")
    for aviso, n in avisos.items():
        print(f"  aviso en {n} corridas: {aviso}")


def main() -> None:
    cargar_entorno()
    if not os.environ.get(cruce.VAR_CLAVE):
        sys.exit(f"Falta la variable {cruce.VAR_CLAVE}")
    for codigo in sys.argv[1:]:
        medir(codigo)


if __name__ == "__main__":
    main()
