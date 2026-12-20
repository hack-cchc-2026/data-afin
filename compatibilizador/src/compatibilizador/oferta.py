"""Primera versión de la oferta: lo que la licitación permite llenar sin inventar.

Sale en Excel, con las partidas, los plazos, los requisitos y las consultas. Los precios, los
gastos generales y la utilidad los pone una persona.
"""

from __future__ import annotations

import io
import re
from dataclasses import asdict
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.worksheet import Worksheet

from .config import escribir_atomico
from .itemizado import Partida
from .reglas import Titulo, por_numero

ARCHIVO = "oferta_borrador.xlsx"
IVA = 0.19
NEGRITA = Font(bold=True)
ENCABEZADO = PatternFill("solid", fgColor="0070E4")
POR_LLENAR = PatternFill("solid", fgColor="FFF2CC")
CON_DUDA = PatternFill("solid", fgColor="FBE0D6")


def _de_partidas(partidas: list[Partida]) -> list[dict]:
    campos = ("item", "nombre", "unidad", "cantidad", "precio")
    return [{c: asdict(p)[c] for c in campos} | {"titulo": p.es_titulo} for p in partidas]


def _de_titulos(titulos: list[Titulo]) -> list[dict]:
    unicos = list(por_numero(titulos).values())
    numeros = [t.numero for t in unicos]
    return [
        {
            "item": t.numero,
            "nombre": t.nombre,
            "unidad": "",
            "cantidad": None,
            "precio": None,
            "titulo": any(n.startswith(t.numero + ".") for n in numeros),
        }
        for t in unicos
    ]


def filas(
    itemizados: list[tuple[dict, list[Partida]]], eetts: list[tuple[dict, list[Titulo]]]
) -> dict:
    """Las partidas de los itemizados; si no hay, las que nombran las EETT, sin cantidad.

    Con varios documentos, cada uno parte con una fila de título y sus filas llevan `clave`: dos
    documentos pueden usar el mismo número para partidas distintas.
    """
    grupos = [(d, _de_partidas(partidas)) for d, partidas in itemizados]
    origen = "itemizado" if grupos else "eett"
    grupos = grupos or [(d, _de_titulos(titulos)) for d, titulos in eetts]
    if len(grupos) == 1:
        return {"origen": origen, "filas": grupos[0][1]}
    salida = []
    for documento, suyas in grupos:
        propia = documento["id_documento"][:16]
        rotulo = {"item": "", "nombre": documento["nombre_archivo"], "unidad": ""}
        salida.append(rotulo | {"cantidad": None, "precio": None, "titulo": True, "clave": propia})
        salida += [fila | {"clave": f"{propia}|{fila['item']}"} for fila in suyas]
    return {"origen": origen, "filas": salida}


def clave_de(fila: dict) -> str:
    return fila.get("clave") or fila["item"]


def dudas_por_fila(borrador: dict, hallazgos: list[dict]) -> dict[str, list[dict]]:
    """Los hallazgos de cada fila. Si no se sabe a cuál corresponde, queda solo con su número."""
    claves = {clave_de(f) for f in borrador["filas"]}
    salida: dict[str, list[dict]] = {}
    for h in hallazgos:
        if not (item := partida_de(h)):
            continue
        suyas = {f"{c.get('id_documento', '')[:16]}|{item}" for c in h["citas"]} & claves
        if not suyas:
            con_item = {clave_de(f) for f in borrador["filas"] if f["item"] == item}
            suyas = con_item if len(con_item) == 1 else {item}
        for clave in suyas:
            salida.setdefault(clave, []).append(h)
    return salida


def partida_de(hallazgo: dict) -> str | None:
    """La partida a la que afecta un hallazgo, si afecta a alguna."""
    if calce := re.fullmatch(r"R\d[a-z]?-([\d.]+)(?:-d[\d.]+)?", hallazgo["id"]):
        return calce[1]
    for cita in hallazgo["citas"]:
        if calce := re.search(r"partida ([\d.]+)", cita["etiqueta"]):
            return calce[1]
    return None


def _escribir(hoja: Worksheet, fila: int, valores: list, negrita: bool = False) -> None:
    for columna, valor in enumerate(valores, 1):
        celda = hoja.cell(fila, columna, valor)
        if isinstance(valor, str):
            celda.data_type = "s"  # el texto de un documento nunca se lee como fórmula
        celda.alignment = Alignment(wrap_text=True, vertical="top")
        if negrita:
            celda.font = NEGRITA


def _hoja(libro: openpyxl.Workbook, nombre: str, rotulos: list[str], anchos: list[int]):
    hoja = libro.create_sheet(nombre)
    _escribir(hoja, 1, rotulos)
    for celda in hoja[1]:
        celda.font, celda.fill = Font(bold=True, color="FFFFFF"), ENCABEZADO
    for columna, ancho in enumerate(anchos):
        hoja.column_dimensions["ABCDEFGH"[columna]].width = ancho
    hoja.freeze_panes = "A2"
    return hoja


def _presupuesto(libro: openpyxl.Workbook, borrador: dict, dudas: dict[str, list[str]]) -> None:
    rotulos = ["Ítem", "Partida", "Unidad", "Cantidad", "Precio unitario", "Total", "Revisar antes"]
    hoja = _hoja(libro, "Presupuesto", rotulos, [11, 52, 9, 11, 16, 18, 60])
    n = 1
    for fila in borrador["filas"]:
        n += 1
        duda = "\n".join(dudas.get(clave_de(fila), []))
        valores = [fila["item"], fila["nombre"], fila["unidad"], fila["cantidad"], fila["precio"]]
        _escribir(hoja, n, [*valores, None, duda or None], negrita=fila["titulo"])
        if fila["titulo"]:
            continue
        hoja.cell(n, 6, f'=IF(OR(D{n}="",E{n}=""),"",ROUND(D{n}*E{n},0))').number_format = "#,##0"
        hoja.cell(n, 5).number_format = "#,##0"
        hoja.cell(n, 5).fill = POR_LLENAR
        if fila["cantidad"] is None:
            hoja.cell(n, 4).fill = POR_LLENAR
        if duda:
            hoja.cell(n, 7).fill = CON_DUDA
    ultima, n = n, n + 1
    partidas = sum(not fila["titulo"] for fila in borrador["filas"])
    cierre = (
        ("Costo directo", None, f"=SUM(F2:F{ultima})"),
        ("Gastos generales (%)", "llenar", f"=ROUND(F{n + 1}*E{n + 2}/100,0)"),
        ("Utilidad (%)", "llenar", f"=ROUND(F{n + 1}*E{n + 3}/100,0)"),
        ("Total neto", None, f"=SUM(F{n + 1}:F{n + 3})"),
        ("IVA (19 %)", None, f"=ROUND(F{n + 4}*{IVA},0)"),
        ("Total con IVA", None, f"=F{n + 4}+F{n + 5}"),
        # Los totales suman solo lo que tiene cantidad y precio: se dice cuánto falta.
        ("Partidas sin cantidad o precio (no sumadas)", None, f"={partidas}-COUNT(F2:F{ultima})"),
    )
    for i, (rotulo, llenar, formula) in enumerate(cierre, n + 1):
        _escribir(hoja, i, [None, rotulo], negrita=True)
        hoja.cell(i, 6, formula).number_format = "#,##0"
        if llenar:
            hoja.cell(i, 5).fill = POR_LLENAR
    fuera = {i: t for i, t in dudas.items() if i not in {clave_de(f) for f in borrador["filas"]}}
    if fuera:
        i = n + len(cierre) + 2
        _escribir(hoja, i, [None, "Fuera del itemizado: no está sumado"], negrita=True)
        for item, textos in fuera.items():
            i += 1
            _escribir(hoja, i, [item, None, None, None, None, None, "\n".join(textos)])


def armar(nombre: str, borrador: dict, condiciones: dict, hallazgos: list[dict]) -> bytes:
    dudas = {
        clave: [f"{h['id']}: {h['titulo']}" for h in suyos]
        for clave, suyos in dudas_por_fila(borrador, hallazgos).items()
    }
    libro = openpyxl.Workbook()
    resumen = libro.active
    resumen.title = "Resumen"
    resumen.column_dimensions["A"].width, resumen.column_dimensions["B"].width = 34, 90
    cobradas = [f for f in borrador["filas"] if not f["titulo"]]
    plazos = condiciones.get("plazos") or []
    requisitos = condiciones.get("requisitos") or []
    origen = "itemizado" if borrador["origen"] == "itemizado" else "EETT, sin cantidades"
    lineas = [
        ("Proyecto", nombre),
        ("Estado", "Borrador. Una persona debe completar los precios y revisarlo antes de enviar."),
        ("Partidas", f"{len(cobradas)}, tomadas de: {origen}"),
        ("Sin precio en el documento", sum(f["precio"] is None for f in cobradas)),
        ("Partidas con algo por revisar", len(dudas)),
        ("Requisitos encontrados en las bases", len(requisitos)),
        *(
            (
                p["nombre"],
                f"{p['fecha'].replace('T', ' ') if p['con_hora'] else p['fecha'][:10]} "
                f"({p['cita']['documento']}, pág. {p['cita']['pagina']})",
            )
            for p in plazos
        ),
    ]
    if not plazos:
        lineas.append(("Plazos", "No se encontraron en los documentos: revisar las bases."))
    lineas += [
        ("Celdas amarillas", "Las llena una persona."),
        ("Precios ya escritos", "Vienen del documento. Son una referencia, no una cotización."),
        ("Alcance", "Los requisitos se buscan con reglas: hay que leer las bases completas."),
    ]
    for n, linea in enumerate(lineas, 1):
        _escribir(resumen, n, list(linea))
        resumen.cell(n, 1).font = NEGRITA

    _presupuesto(libro, borrador, dudas)
    hoja = _hoja(
        libro,
        "Requisitos",
        ["N°", "Sección", "Texto de las bases", "Documento", "Página", "Causal", "Listo"],
        [6, 30, 70, 28, 9, 50, 10],
    )
    for n, r in enumerate(requisitos, 1):
        c, causal = r["cita"], r.get("causal")
        datos = [n, r["titulo"], c["texto"], c["documento"], c["pagina"]]
        _escribir(hoja, n + 1, [*datos, causal["texto"] if causal else None, None])
        hoja.cell(n + 1, 7).fill = POR_LLENAR
    hoja = _hoja(
        libro,
        "Consultas",
        ["N°", "Consulta al mandante", "Responde", "Gravedad", "Evidencia"],
        [6, 80, 18, 12, 80],
    )
    for n, h in enumerate(hallazgos, 1):
        evidencia = "\n".join(
            f"{c['documento']}, pág. {c['pagina']}: «{c['texto']}»" for c in h["citas"]
        )
        _escribir(hoja, n + 1, [n, h["consulta"], h["especialidad"], h["severidad"], evidencia])
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def escribir(
    carpeta: Path, nombre: str, borrador: dict | None, condiciones: dict, hallazgos: list[dict]
) -> dict | None:
    """Guarda el Excel junto al paquete y devuelve lo que muestra el sitio."""
    if not borrador or not borrador["filas"]:
        (carpeta / ARCHIVO).unlink(missing_ok=True)
        return None
    escribir_atomico(carpeta / ARCHIVO, armar(nombre, borrador, condiciones, hallazgos))
    dudas = {
        clave: [h["id"] for h in suyos]
        for clave, suyos in dudas_por_fila(borrador, hallazgos).items()
    }
    return borrador | {"archivo": ARCHIVO, "dudas": dudas}
