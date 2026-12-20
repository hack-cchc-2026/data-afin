"""Corre los cruces posibles de un proyecto. Si falta un insumo, avisa y sigue."""

from __future__ import annotations

import argparse
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from zipfile import BadZipFile

import httpx
import xlrd
from openpyxl.utils.exceptions import InvalidFileException

from . import condiciones, itemizado, oferta, planos, reglas
from .config import cargar_entorno, dir_processed, dir_raw, escribir_atomico, secreto
from .extraccion import leer_interim

ES_ITEMIZADO = re.compile(r"itemizado|presupuesto|ppto|econ[oó]mico", re.IGNORECASE)
MIN_PARA_CALZAR = 10
VAR_CLAVE = "DEEPSEEK_API_KEY"
ILEGIBLE = (
    xlrd.XLRDError,
    BadZipFile,
    InvalidFileException,
    OSError,
    ValueError,
    KeyError,
    IndexError,
    AssertionError,
)
Itemizado = tuple[dict, list[itemizado.Partida]]
Especificacion = tuple[dict, list[reglas.Titulo]]


def _leer_itemizados(codigo: str) -> tuple[list[Itemizado], list[str]]:
    """Cada itemizado con partidas, y los avisos de lo que no se pudo usar."""
    rutas = [
        r
        for r in sorted(dir_raw(codigo).rglob("*"))
        if r.suffix.lower() in (".xls", ".xlsx") and ES_ITEMIZADO.search(r.name)
    ]
    if not rutas:
        return [], ["Sin cruce con itemizado: no se encontró un itemizado en Excel."]
    leidos: list[Itemizado] = []
    vistos: set[str] = set()
    avisos = []
    for ruta in rutas:
        try:
            documento, partidas = itemizado.leer(ruta)
        except ILEGIBLE as error:
            avisos.append(
                f"Sin cruce con itemizado: {ruta.name} no se pudo leer ({type(error).__name__})."
            )
            continue
        if documento["id_documento"] in vistos:
            continue  # el mismo archivo en dos carpetas
        vistos.add(documento["id_documento"])
        contenido = [(p.item, p.nombre, p.cantidad) for p in partidas]
        igual = next(
            (d for d, ps in leidos if contenido == [(p.item, p.nombre, p.cantidad) for p in ps]),
            None,
        )
        if not partidas:
            avisos.append(f"Sin cruce con itemizado: en {ruta.name} no se reconocieron partidas.")
        elif igual:
            avisos.append(f"{ruta.name} repite las partidas de {igual['nombre_archivo']}.")
        else:
            leidos.append((documento, partidas))
    return leidos, avisos


def _leer_eett(documentos: list[dict]) -> tuple[list[Especificacion], list[str]]:
    """Todas las EETT con sus títulos. La misma en Word y en PDF se revisa una sola vez."""
    halladas = [d for d in documentos if planos.ES_EETT.search(d["nombre_archivo"])]
    # Primero los PDF: de ellos sale el recorte de la evidencia.
    halladas.sort(key=lambda d: not d["nombre_archivo"].lower().endswith(".pdf"))
    salida: list[Especificacion] = []
    avisos = []
    for documento in halladas:
        titulos = reglas.titulos_eett(documento)
        suyos = {(t.numero, t.nombre) for t in titulos}
        repetida = next(
            (
                previo["nombre_archivo"]
                for previo, otros in salida
                if suyos and len(suyos & {(t.numero, t.nombre) for t in otros}) >= 0.9 * len(suyos)
            ),
            None,
        )
        if repetida:
            avisos.append(f"{documento['nombre_archivo']} repite las partidas de {repetida}.")
        else:
            salida.append((documento, titulos))
    return salida, avisos


def _calzan(titulos: list[reglas.Titulo], partidas: list[itemizado.Partida]) -> bool:
    """Si la EETT y el itemizado hablan de las mismas partidas. La numeración sola no basta."""
    de_eett = reglas.por_numero(titulos)
    de_item = {p.item: p for p in reversed(partidas)}
    comunes = sum(
        reglas.parecido(de_eett[n].nombre, de_item[n].nombre) >= 0.6
        for n in de_eett.keys() & de_item.keys()
    )
    return comunes > 0 and comunes >= 0.2 * min(len(de_eett), len(de_item))


def _por_hoja(itemizados: list[Itemizado]) -> list[Itemizado]:
    """Cada hoja con partidas por separado: obras civiles y electricidad traen otra numeración."""
    salida: list[Itemizado] = []
    for documento, partidas in itemizados:
        hojas = sorted({p.pagina for p in partidas})
        if len(hojas) == 1:
            salida.append((documento, partidas))
            continue
        for n in hojas:
            hoja = documento["paginas"][n - 1]["ubicacion"]["hoja"]
            nombre = f"{documento['nombre_archivo']} (hoja «{hoja}»)"
            suyas = [p for p in partidas if p.pagina == n]
            salida.append((documento | {"nombre_archivo": nombre}, suyas))
    return salida


def _contra_itemizados(
    eetts: list[Especificacion],
    itemizados: list[Itemizado],
    incompletas: set[int],
    descartados: list[dict],
) -> tuple[list[dict], list[str]]:
    """Cada EETT contra los itemizados que le corresponden.

    Una partida falta solo si falta en todos los documentos con que se comparó.
    """
    # Con pocas partidas no hay cómo saber si calzan; con muchas, se exige.
    unica = (
        len(eetts) == len(itemizados) == 1
        and min(len(eetts[0][1]), len(itemizados[0][1])) < MIN_PARA_CALZAR
    )
    pares = [
        (i, j)
        for i, (_, titulos) in enumerate(eetts)
        for j, (_, partidas) in enumerate(itemizados)
        if unica or _calzan(titulos, partidas)
    ]
    salida: list[dict] = []
    faltantes: dict[tuple[str, int, str], list[dict]] = {}
    for i, j in pares:
        for c in reglas.eett_contra_itemizado(*eetts[i], *itemizados[j]):
            regla, numero = c["id"].split("-", 1)
            if regla == "R3":
                faltantes.setdefault((regla, j, numero), []).append(c)
            elif regla == "R4":
                faltantes.setdefault((regla, i, numero), []).append(c)
            else:
                salida.append(_con_sufijo(c, "" if i == j == 0 else f"-d{i + 1}.{j + 1}"))
    avisos, sin_base = [], 0
    for (regla, propio, numero), veces in faltantes.items():
        lado = 1 if regla == "R3" else 0
        contrarios = [par[1 - lado] for par in pares if par[lado] == propio]
        if len(veces) < len(contrarios):
            continue
        if regla == "R3" and incompletas & set(contrarios):
            # Si casi no se leyeron títulos, «no está en las EETT» no se puede afirmar.
            sin_base += 1
            planos._anotar(
                descartados,
                _con_sufijo(veces[0], f"-d{propio + 1}" if propio else ""),
                "Se leyeron muy pocos títulos de las EETT para asegurar que falta.",
            )
            continue
        nombre = (
            next(p.nombre for p in itemizados[propio][1] if p.item == numero)
            if regla == "R3"
            else reglas.por_numero(eetts[propio][1])[numero].nombre
        )
        otros = [
            x.nombre
            for k, (_, lista) in enumerate(eetts if regla == "R3" else itemizados)
            if k not in contrarios
            for x in lista
        ]
        if any(reglas.parecido(nombre, otro) >= 0.8 for otro in otros):
            continue
        mejor = min(veces, key=lambda c: c["severidad"] != "baja")
        salida.append(_con_sufijo(mejor, f"-d{propio + 1}" if propio else ""))
    if sin_base:
        avisos.append(
            f"No se informan {sin_base} partidas del itemizado que no se hallaron en las "
            "EETT: se leyeron muy pocos títulos para asegurar que faltan."
        )
    if itemizados:
        sueltos = [d for i, (d, _) in enumerate(eetts) if i not in {par[0] for par in pares}]
        sueltos += [d for j, (d, _) in enumerate(itemizados) if j not in {p[1] for p in pares}]
        avisos += [
            f"{d['nombre_archivo']} no se comparó entre EETT e itemizado: sus partidas no calzan "
            "con las de ningún otro documento."
            for d in sueltos
        ]
    return salida, avisos


def _con_sufijo(candidato: dict, sufijo: str) -> dict:
    return candidato | {"id": candidato["id"] + sufijo}


def _guardar(codigo: str, partes: tuple[str, ...], contenido: object) -> None:
    ruta = dir_processed("cruce", codigo).joinpath(*partes)
    escribir_atomico(ruta, json.dumps(contenido, ensure_ascii=False, indent=2) + "\n")


def _cruzar_planos(
    eetts: list[Especificacion],
    documentos: list[dict],
    con_ia: bool,
    cliente: httpx.Client | None,
    descartados: list[dict],
) -> tuple[list[dict], list[str]]:
    """Los planos contra las EETT y entre especialidades."""
    laminas = [
        d
        for d in documentos
        if planos.es_plano(d["nombre_archivo"]) and not ES_ITEMIZADO.search(d["nombre_archivo"])
    ]
    if not laminas:
        return [], ["Sin cruce con planos: no se encontraron planos."]
    propio = None
    if cliente is None and con_ia and os.environ.get(VAR_CLAVE):
        cliente = propio = planos.nuevo_cliente(secreto(VAR_CLAVE))
    cliente = cliente if con_ia else None
    candidatos, avisos, propios = [], [], []
    try:
        # El cruce entre láminas no depende del de las EETT: corre a la vez y se une al final,
        # así el resultado es el mismo y se espera una sola tanda de respuestas del modelo.
        with ThreadPoolExecutor(max_workers=1) as aparte:
            entre_laminas = aparte.submit(planos.cruzar_laminas, laminas, cliente, propios)
            if eetts:
                candidatos, avisos = planos.cruzar_planos(eetts, laminas, cliente, descartados)
            entre, de_laminas = entre_laminas.result()
    finally:
        if propio:
            propio.close()
    unicos = planos._sin_repetir(candidatos, descartados)
    descartados += propios
    avisos += de_laminas
    if cliente is None and not any("sin modelo" in a for a in avisos):
        avisos.append("Cruce con planos solo por reglas, sin modelo de lenguaje.")
    return unicos + entre, avisos


def cruzar(codigo: str, con_ia: bool = True, cliente: httpx.Client | None = None) -> dict:
    documentos = leer_interim(codigo)
    bases = [
        d
        for d in documentos
        if condiciones.ES_BASES.search(d["nombre_archivo"])
        and not planos.ES_EETT.search(d["nombre_archivo"])
    ]
    _guardar(codigo, ("condiciones.json",), condiciones.de_todas(bases))
    eetts, avisos = _leer_eett(documentos)
    itemizados, de_itemizado = _leer_itemizados(codigo)
    todas = [p for _, partidas in itemizados for p in partidas]

    incompletas: set[int] = set()
    for n, (eett, titulos) in enumerate(eetts):
        if len(titulos) < len(eett["paginas"]):
            incompletas.add(n)
            cual = f" ({eett['nombre_archivo']})" if len(eetts) > 1 else ""
            avisos.append(
                f"Revisión incompleta de las EETT{cual}: solo se reconocieron {len(titulos)} "
                f"títulos de partida en {len(eett['paginas'])} páginas. Que no haya hallazgos no "
                "significa que no existan inconsistencias."
            )
        if any(p.get("de_imagen") for p in eett["paginas"]):
            suyas = [p for _, ps in itemizados if _calzan(titulos, ps) for p in ps] or todas
            eetts[n] = (eett, reglas.ajustar_escaneo(eett, titulos, suyas))

    candidatos: list[dict] = []
    descartados: list[dict] = []
    if eetts:
        for n, (eett, titulos) in enumerate(eetts):
            sufijo = f"-d{n + 1}" if n else ""
            candidatos += [_con_sufijo(c, sufijo) for c in reglas.solo_eett(eett, titulos)]
        avisos += de_itemizado
        for documento, _ in itemizados:
            nombre = f"{documento['id_documento'][:16]}.json"
            _guardar(codigo, ("documentos", nombre), documento)
        nuevos, de_cruce = _contra_itemizados(
            eetts, _por_hoja(itemizados), incompletas, descartados
        )
        candidatos += nuevos
        avisos += de_cruce
    else:
        avisos.append("Sin cruce con especificaciones técnicas: no se encontraron las EETT.")
        # No hay cruce, pero lo que no se pudo leer del itemizado se dice igual.
        avisos += de_itemizado

    nuevos, de_planos = _cruzar_planos(eetts, documentos, con_ia, cliente, descartados)
    candidatos = reglas.ordenar(candidatos + nuevos)
    avisos += de_planos
    quedan = {c["id"] for c in candidatos}
    _guardar(codigo, ("oferta.json",), oferta.filas(itemizados, eetts))
    _guardar(codigo, ("candidatos.json",), candidatos)
    _guardar(
        codigo,
        ("descartados.json",),
        reglas.ordenar([d for d in descartados if d["id"] not in quedan]),
    )
    return {
        "partidas": len(todas),
        "titulos_eett": sum(len(titulos) for _, titulos in eetts),
        "candidatos": len(candidatos),
        "avisos": avisos,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Cruza los documentos ya extraídos de un proyecto")
    ap.add_argument("codigo")
    ap.add_argument("--sin-ia", action="store_true")
    args = ap.parse_args()
    cargar_entorno()
    resumen = cruzar(args.codigo, con_ia=not args.sin_ia)
    print(
        f"{args.codigo}: {resumen['titulos_eett']} títulos de EETT, {resumen['partidas']} "
        f"partidas, {resumen['candidatos']} candidatos"
    )
    ruta = dir_processed("cruce", args.codigo) / "candidatos.json"
    for c in json.loads(ruta.read_text(encoding="utf-8")):
        print(f"  {c['id']}  {c['severidad']}  {c['titulo']}")
    for aviso in resumen["avisos"]:
        print(f"  aviso: {aviso}")


if __name__ == "__main__":
    main()
