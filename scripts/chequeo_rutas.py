"""Comprueba que una rama solo toca las rutas de su track (docs/tracks.toml).

Uso, desde la raíz del worktree:
    uv run python -X utf8 scripts/chequeo_rutas.py            # rama actual contra master
    uv run python -X utf8 scripts/chequeo_rutas.py --tabla    # coherencia de tracks.toml

Sale con código 1 si hay archivos fuera de las rutas del track o si la rama no es de ningún track.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tomllib
from fnmatch import fnmatchcase
from itertools import combinations
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def git(*args: str) -> list[str]:
    salida = subprocess.run(
        ["git", "-c", "core.quotepath=off", *args],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    ).stdout
    return [linea for linea in salida.splitlines() if linea.strip()]


def cargar() -> dict:
    with open(RAIZ / "docs" / "tracks.toml", "rb") as f:
        return tomllib.load(f)


def permitido(archivo: str, patrones: list[str]) -> bool:
    return any(fnmatchcase(archivo, p) for p in patrones)


def archivos_de_la_rama(base: str) -> list[str]:
    confirmados = git("diff", "--name-only", f"{base}...HEAD")
    sin_confirmar = [
        linea[3:].split(" -> ")[-1] for linea in git("status", "--porcelain", "-uall")
    ]
    return sorted(set(confirmados) | set(sin_confirmar))


def chequear_tabla(cfg: dict) -> int:
    """Dos tracks no pueden declarar el mismo patrón, ni un track una ruta del integrador."""
    errores = []
    tracks = cfg["tracks"]
    ramas = [t["rama"] for t in tracks.values()]
    if len(ramas) != len(set(ramas)):
        errores.append("hay ramas repetidas")
    for (a, ta), (b, tb) in combinations(tracks.items(), 2):
        comunes = set(ta["rutas"]) & set(tb["rutas"])
        if comunes:
            errores.append(f"{a} y {b} comparten patrones: {sorted(comunes)}")
    for ident, t in tracks.items():
        for ruta in cfg["integrador"]["rutas"]:
            if "*" not in ruta and permitido(ruta, t["rutas"]):
                errores.append(f"{ident} alcanza una ruta del integrador: {ruta}")
    for e in errores:
        print("ERROR:", e)
    print(f"tracks: {len(tracks)} · errores: {len(errores)}")
    return 1 if errores else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="master")
    ap.add_argument("--rama", help="rama a evaluar (por defecto, la actual)")
    ap.add_argument(
        "--archivos", nargs="*", help="lista de archivos a evaluar, en vez de git"
    )
    ap.add_argument("--tabla", action="store_true", help="solo revisar tracks.toml")
    args = ap.parse_args()

    cfg = cargar()
    if args.tabla:
        return chequear_tabla(cfg)

    rama = args.rama or git("branch", "--show-current")[0]
    if rama == args.base:
        print(f"{rama}: rama de integración, sin restricción de rutas")
        return 0

    track = next(((i, t) for i, t in cfg["tracks"].items() if t["rama"] == rama), None)
    if track is None:
        print(
            f"ERROR: la rama '{rama}' no corresponde a ningún track de docs/tracks.toml"
        )
        return 1
    ident, datos = track

    archivos = (
        args.archivos if args.archivos is not None else archivos_de_la_rama(args.base)
    )
    fuera = [a for a in archivos if not permitido(a.replace("\\", "/"), datos["rutas"])]
    print(
        f"{ident} ({rama}): {len(archivos)} archivos tocados, {len(fuera)} fuera de sus rutas"
    )
    for a in fuera:
        print("  FUERA:", a)
    return 1 if fuera else 0


if __name__ == "__main__":
    sys.exit(main())
