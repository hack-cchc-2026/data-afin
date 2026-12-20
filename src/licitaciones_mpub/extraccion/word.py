"""Word (.docx) a texto por página y tablas.

Un .docx no guarda páginas. Se deducen de los saltos manuales, los de sección y las marcas
que Word deja al guardar (`lastRenderedPageBreak`). Por eso el número es estimado.
"""

import io
import re
import zipfile

import docx
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import parse_xml
from docx.oxml.ns import qn

from licitaciones_mpub.modelos import Ubicacion

from .documento import Borrador, en_una_linea, unir_celdas

SALTO = "\f"  # salto manual o de sección
MARCA = "\v"  # marca de Word: aquí empezaba una página la última vez que se guardó
# pPr: formato, no contenido. Fallback: copia de un cuadro de texto que ya viene en Choice.
OMITIR = {
    qn("w:pPr"),
    "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback",
}


def extraer(contenido: bytes) -> tuple[list[Borrador], list[str]]:
    documento = docx.Document(io.BytesIO(contenido))
    cuerpo = documento.element.body
    lector = _Lector(
        [_abre_pagina(s) for s in cuerpo.iter(qn("w:sectPr"))], _notas(documento.part)
    )
    lector.recorrer(cuerpo)

    avisos = []
    if next(cuerpo.iter(qn("w:lastRenderedPageBreak")), None) is not None:
        avisos.append("páginas estimadas con las marcas que dejó Word")
        declaradas = _paginas_declaradas(contenido)
        if declaradas not in (None, len(lector.paginas)):
            avisos.append(
                f"Word declara {declaradas} páginas y se dedujeron "
                f"{len(lector.paginas)}: el número de página puede estar corrido"
            )
    elif len(lector.paginas) > 1:
        avisos.append("páginas estimadas solo con los saltos manuales")
    else:
        avisos.append("sin marcas de página: todo el texto queda en la página 1")
    if next(cuerpo.iter(qn("w:drawing"), qn("w:pict")), None) is not None:
        avisos.append("tiene imágenes o dibujos, cuyo contenido no se lee")
    return lector.paginas, avisos


def _paginas_declaradas(contenido: bytes) -> int | None:
    """Cuántas páginas tenía el documento la última vez que Word lo guardó."""
    with zipfile.ZipFile(io.BytesIO(contenido)) as paquete:
        if "docProps/app.xml" not in paquete.namelist():
            return None
        total = re.search(rb"<Pages>(\d+)</Pages>", paquete.read("docProps/app.xml"))
    return int(total[1]) if total else None


def _abre_pagina(seccion) -> bool:
    tipo = seccion.find(qn("w:type"))
    return tipo is None or tipo.get(qn("w:val")) not in ("continuous", "nextColumn")


def _notas(parte) -> dict[tuple[str, str], object]:
    """Notas al pie y al final, por la etiqueta que las llama y su número."""
    notas = {}
    for relacion in parte.rels.values():
        if relacion.reltype == RELATIONSHIP_TYPE.FOOTNOTES:
            llamada, etiqueta = qn("w:footnoteReference"), qn("w:footnote")
        elif relacion.reltype == RELATIONSHIP_TYPE.ENDNOTES:
            llamada, etiqueta = qn("w:endnoteReference"), qn("w:endnote")
        else:
            continue
        for nota in parse_xml(relacion.target_part.blob).iter(etiqueta):
            notas[llamada, nota.get(qn("w:id"))] = nota
    return notas


class _Lector:
    def __init__(self, secciones: list[bool], notas: dict[tuple[str, str], object]):
        self.notas = notas
        self.paginas: list[Borrador] = []
        self._pagina_nueva()
        # Cada sección dice si empieza en página nueva; la primera no cuenta.
        self.secciones = iter(secciones[1:])
        # Tras un salto manual, Word suele repetir su marca: es la misma página.
        self.tras_salto = False

    def recorrer(self, elemento) -> None:
        """Párrafos y tablas en orden, también dentro de controles de contenido."""
        for hijo in elemento.iterchildren():
            if hijo.tag == qn("w:p"):
                self._parrafo(hijo)
            elif hijo.tag == qn("w:tbl"):
                self._tabla(hijo)
            elif isinstance(hijo.tag, str) and hijo.tag not in OMITIR:
                self.recorrer(hijo)

    def _parrafo(self, parrafo) -> None:
        for tramo in re.split(f"([{SALTO}{MARCA}])", self._texto(parrafo)):
            if tramo == SALTO:
                self._salto()
            elif tramo == MARCA:
                self._marca()
            else:
                for linea in tramo.split("\n"):
                    self._agregar(linea)
        self._agregar_notas(parrafo)
        cierra_seccion = parrafo.find(f"{qn('w:pPr')}/{qn('w:sectPr')}") is not None
        if cierra_seccion and next(self.secciones, False):
            self._salto()

    def _tabla(self, tabla) -> None:
        pagina = None
        for fila in tabla.iterchildren(qn("w:tr")):
            celdas, saltos, parte_en_otra = self._fila(fila)
            if parte_en_otra:
                self._marca()
            if any(celdas):
                if pagina is not self.paginas[-1]:  # la tabla empieza o sigue aquí
                    pagina = self.paginas[-1]
                    pagina.tablas.append([])
                pagina.tablas[-1].append((celdas, pagina.ubicacion))
                self._agregar(unir_celdas(celdas))
                self._agregar_notas(fila)
            for _ in range(saltos - parte_en_otra):
                self._marca()

    def _fila(self, fila) -> tuple[list[str], int, bool]:
        """Celdas, páginas que avanza la fila y si empieza ya en la página siguiente."""
        celdas: list[str] = []
        saltos, parte_en_otra = 0, False
        for celda in fila.iter(qn("w:tc")):
            if next(celda.iterancestors(qn("w:tr"))) is not fila:
                continue  # celda de una tabla anidada: su texto va en la celda que la tiene
            texto = "\n".join(self._texto(p) for p in celda.iter(qn("w:p")))
            # Cada celda trae sus propias marcas del mismo salto: cuenta la que más tenga.
            saltos = max(saltos, texto.count(SALTO) + texto.count(MARCA))
            parte_en_otra |= texto.lstrip(" \t\n").startswith((SALTO, MARCA))
            combinada = celda.find(f"{qn('w:tcPr')}/{qn('w:vMerge')}")
            sigue = combinada is not None and combinada.get(qn("w:val")) != "restart"
            celdas.append("" if sigue else en_una_linea(texto))
            ancho = celda.find(f"{qn('w:tcPr')}/{qn('w:gridSpan')}")
            if ancho is not None:
                celdas += [""] * (int(ancho.get(qn("w:val"))) - 1)
        return celdas, saltos, parte_en_otra

    def _agregar_notas(self, elemento) -> None:
        """El texto de las notas va justo después de donde se las llama."""
        for llamada in elemento.iter(
            qn("w:footnoteReference"), qn("w:endnoteReference")
        ):
            nota = self.notas.get((llamada.tag, llamada.get(qn("w:id"))))
            if nota is not None:
                for parrafo in nota.iter(qn("w:p")):
                    self._agregar(re.sub(f"[{SALTO}{MARCA}]", "", self._texto(parrafo)))

    def _agregar(self, texto: str) -> None:
        self.paginas[-1].agregar(texto)
        if texto.strip():
            self.tras_salto = False

    def _pagina_nueva(self) -> None:
        self.paginas.append(Borrador(Ubicacion(pagina=len(self.paginas) + 1)))

    def _salto(self) -> None:
        self._pagina_nueva()
        self.tras_salto = True

    def _marca(self) -> None:
        if not self.tras_salto:
            self._pagina_nueva()
        self.tras_salto = False

    def _texto(self, parrafo) -> str:
        """Texto del párrafo, con SALTO o MARCA donde empieza otra página."""
        antes = parrafo.find(f"{qn('w:pPr')}/{qn('w:pageBreakBefore')}")
        activo = antes is not None and antes.get(qn("w:val")) not in ("0", "false")
        partes = [SALTO] if activo else []
        self._juntar(parrafo, partes)
        return "".join(partes)

    def _juntar(self, elemento, partes: list[str]) -> None:
        for hijo in elemento.iterchildren():
            if hijo.tag == qn("w:t"):
                partes.append(hijo.text or "")
            elif hijo.tag == qn("w:tab"):
                partes.append("\t")
            elif hijo.tag == qn("w:noBreakHyphen"):
                partes.append("-")
            elif hijo.tag == qn("w:lastRenderedPageBreak"):
                partes.append(MARCA)
            elif hijo.tag in (qn("w:br"), qn("w:cr")):
                partes.append(SALTO if hijo.get(qn("w:type")) == "page" else "\n")
            elif isinstance(hijo.tag, str) and hijo.tag not in OMITIR:
                if hijo.tag == qn("w:p") and partes:  # párrafo de un cuadro de texto
                    partes.append("\n")
                self._juntar(hijo, partes)
