"""Lectura de la ficha HTML de una licitación a datos estructurados.

La ficha es una página de formulario cuyos valores están en elementos con identificadores
estables: `lblFicha<sección><Campo>` para los datos sueltos (con su rótulo en
`lblFicha<sección>Titulo<Campo>`) y `grv<Grilla>_ctl<fila>_<campo>` para las tablas (productos,
criterios de evaluación, garantías, antecedentes a incluir, etc.). Se leen todos de forma
genérica, sin una lista fija de campos, para no perder los que no se conocen de antemano.
"""

from __future__ import annotations

import hashlib
import re
from datetime import datetime
from decimal import Decimal

import lxml.html
from pydantic import BaseModel, ConfigDict

from licitaciones_mpub.mercado_publico.sitio import url_ficha
from licitaciones_mpub.modelos import Licitacion

_CAMPO = re.compile(r"^lblFicha(\d+)([A-Za-z]\w*)$")
_FILA = re.compile(r"^(grv[A-Za-z]+)_ctl(\d+)_(\w+)$")
_NUMERO = re.compile(r"^\d+(?:[.,]\d+)?$")
_SIN_DATO = {"", "No hay información"}
_BOTONES_ANEXO = ("grvDescargar", "grvDescargarLink")


class FichaInesperada(ValueError):
    """La página no es la ficha de la licitación pedida, o cambió de forma."""


class Ficha(BaseModel):
    """Contenido de una ficha: datos tipados, campos sueltos y grillas tal como vienen."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    licitacion: Licitacion
    campos: dict[str, str]
    etiquetas: dict[str, str]
    grillas: dict[str, list[dict[str, str]]]
    tiene_adjuntos: bool
    sha256_html: str


def _texto(elemento) -> str:
    return " ".join(elemento.text_content().split())


def _fecha(valor: str | None) -> datetime | None:
    if not valor:
        return None
    for formato in ("%d-%m-%Y %H:%M:%S", "%d-%m-%Y"):
        try:
            return datetime.strptime(valor, formato)
        except ValueError:
            continue
    return None


def _monto(valor: str | None) -> Decimal | None:
    if valor and _NUMERO.fullmatch(valor):
        return Decimal(valor.replace(",", "."))
    return None


def leer_ficha(html: bytes, codigo: str) -> Ficha:
    """Extrae los datos de la ficha. Falla si la página no corresponde a `codigo`."""
    # El sitio sirve UTF-8; se fija aquí para no depender de que la página lo declare.
    doc = lxml.html.document_fromstring(
        html, parser=lxml.html.HTMLParser(encoding="utf-8")
    )
    campos: dict[str, str] = {}
    etiquetas: dict[str, str] = {}
    filas: dict[str, dict[str, dict[str, str]]] = {}
    cabecera: dict[str, str] = {}
    tiene_adjuntos = False

    for e in doc.iter("span", "a", "input"):
        ident = e.get("id")
        if not ident:
            continue
        if e.tag == "input":
            if ident == "imgAdjuntos":
                tiene_adjuntos = True
            m = _FILA.match(ident)
            if m and m.group(3) in _BOTONES_ANEXO:
                filas.setdefault(m.group(1), {}).setdefault(m.group(2), {})[
                    "tiene_anexo"
                ] = "1"
            continue

        m = _FILA.match(ident)
        if m:
            valor = _texto(e)
            if valor:
                campo = m.group(3).removeprefix("lbl")
                filas.setdefault(m.group(1), {}).setdefault(m.group(2), {})[campo] = (
                    valor
                )
            continue

        m = _CAMPO.match(ident)
        if m:
            seccion, nombre = m.groups()
            valor = _texto(e)
            if nombre.startswith("Titulo"):
                etiquetas[f"Ficha{seccion}{nombre.removeprefix('Titulo')}"] = (
                    valor.rstrip(":")
                )
            elif valor not in _SIN_DATO:
                campos[f"Ficha{seccion}{nombre}"] = valor
        elif ident in ("lblNumLicitacion", "lnkFicha2Razon"):
            cabecera[ident] = _texto(e)

    if cabecera.get("lblNumLicitacion") != codigo:
        raise FichaInesperada(
            f"la página no es la ficha de {codigo}: "
            f"trae {cabecera.get('lblNumLicitacion')!r}"
        )

    grillas = {
        grilla: [fila for _, fila in sorted(por_fila.items())]
        for grilla, por_fila in filas.items()
    }
    licitacion = Licitacion(
        codigo=codigo,
        nombre=campos.get("Ficha1Nombre"),
        organismo=cabecera.get("lnkFicha2Razon") or None,
        estado=campos.get("Ficha1Estado"),
        url=url_ficha(codigo),
        fecha_publicacion=_fecha(campos.get("Ficha3Publicacion")),
        fecha_cierre_consultas=_fecha(campos.get("Ficha3Fin")),
        fecha_cierre_ofertas=_fecha(campos.get("Ficha3Cierre")),
        monto_estimado=_monto(campos.get("Ficha7MontoEstimado")),
        moneda=campos.get("Ficha1Moneda"),
    )
    return Ficha(
        licitacion=licitacion,
        campos=campos,
        etiquetas=etiquetas,
        grillas=grillas,
        tiene_adjuntos=tiene_adjuntos,
        sha256_html=hashlib.sha256(html).hexdigest(),
    )
