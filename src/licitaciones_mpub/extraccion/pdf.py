"""PDF a texto por página y tablas."""

import threading

import pymupdf

from licitaciones_mpub.modelos import Ubicacion

from . import tablas_pdf
from .documento import Borrador, Caja, en_una_linea

# Las ligaduras (ﬁ, ﬂ) se separan en letras: si no, "oficina" no aparece al buscarla.
OPCIONES = pymupdf.TEXTFLAGS_DICT & ~(
    pymupdf.TEXT_PRESERVE_LIGATURES | pymupdf.TEXT_PRESERVE_IMAGES
)
# Con menos letras que esto y alguna imagen, la página se toma por escaneada.
MINIMO_LETRAS = 20


# PyMuPDF no admite varios hilos a la vez, y el comando lee varios archivos en paralelo.
_turno = threading.Lock()


def extraer(contenido: bytes) -> tuple[list[Borrador], list[str]]:
    with _turno, pymupdf.open(stream=contenido, filetype="pdf") as pdf:
        if pdf.needs_pass:
            raise ValueError("el PDF está protegido con contraseña")
        paginas = [_pagina(pagina) for pagina in pdf]

    con_texto = [i for i, p in enumerate(paginas) if p.texto and not p.requiere_ocr]
    sin_buscar = []
    for i, tablas in tablas_pdf.buscar(contenido, con_texto).items():
        if tablas is None:
            sin_buscar.append(paginas[i])
        else:
            _agregar_tablas(paginas[i], tablas)

    avisos = []
    if escaneadas := [p for p in paginas if p.requiere_ocr]:
        avisos.append(f"páginas sin texto, requieren OCR: {_numeros(escaneadas)}")
    if sin_buscar:
        avisos.append(
            f"páginas con texto pero sin tablas, por un error al buscarlas: "
            f"{_numeros(sin_buscar)}"
        )
    return paginas, avisos


def _pagina(original: pymupdf.Page) -> Borrador:
    pagina = Borrador(Ubicacion(pagina=original.number + 1))
    for bloque in original.get_text("dict", flags=OPCIONES)["blocks"]:
        for linea in bloque.get("lines", []):
            texto = "".join(tramo["text"] for tramo in linea["spans"])
            pagina.agregar(texto, caja=_caja(linea["bbox"]))
    letras = sum(c.isalnum() for c in pagina.texto)
    pagina.requiere_ocr = letras < MINIMO_LETRAS and bool(original.get_images())
    return pagina


def _agregar_tablas(pagina: Borrador, tablas: list[tablas_pdf.TablaCruda]) -> None:
    for tabla in tablas:
        filas = [[en_una_linea(c) for c in fila] for fila in tabla]
        filas = [(f, pagina.ubicacion) for f in filas if any(f)]
        if filas:
            pagina.tablas.append(filas)


def _numeros(paginas: list[Borrador]) -> str:
    return ", ".join(str(p.ubicacion.pagina) for p in paginas)


def _caja(bbox) -> Caja:
    x0, y0, x1, y1 = (round(v, 1) for v in bbox)
    return x0, y0, x1, y1
