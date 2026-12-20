"""Lee el itemizado en Excel (`.xls` o `.xlsx`) como partidas y como documento citable."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import openpyxl
import xlrd

from .extraccion import armar_pagina, rango_fila, ubicacion, unir_celdas
from .recepcion import sha256_archivo

NUMERO = r"^\d+(\.\d+)*$"
FILAS_ENCABEZADO = 40
ROTULOS = {
    "ITEM": r"(ITEM|CODIGO|COD|N[°º]|NRO|N)( PARTIDA)?",
    "PARTIDA": r"PARTIDAS?|(DESCRIPCION|DESIGNACION|DENOMINACION)( DE (LA |LAS )?PARTIDAS?)?",
    "UNIDAD": r"UNIDAD|UNID|UND|UN|UD",
    "CANTIDAD": r"CANTIDAD|CANT|CUBICACION",
    "PRECIO": r"(P|PRECIO|VALOR|COSTO) ?(UNITARIO|UNIT|UN)|PU|PRECIO",
}


@dataclass(frozen=True)
class Partida:
    item: str
    nombre: str
    unidad: str
    cantidad: float | None
    pagina: int
    linea: str
    precio: float | None = None
    celdas: str = ""

    @property
    def es_titulo(self) -> bool:
        return not self.unidad and self.cantidad is None


def _texto(valor: object) -> str:
    if isinstance(valor, float):
        redondo = round(valor, 4)
        if redondo == int(redondo):
            return str(int(redondo))
        return f"{redondo:.4f}".rstrip("0").replace(".", ",")
    return " ".join(str(valor if valor is not None else "").split())


def _item(valor: object) -> str:
    if isinstance(valor, float):
        valor = _texto(valor).replace(",", ".")
    return re.sub(r"[\s.\-]+$", "", " ".join(str(valor if valor is not None else "").split()))


def _cantidad(valor: object) -> float | None:
    if isinstance(valor, int | float) and not isinstance(valor, bool):
        return float(valor)
    texto = _texto(valor)
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    return float(texto) if re.fullmatch(r"\d+(\.\d+)?", texto) else None


def _rotulo(valor: object) -> str:
    """El encabezado sin tildes, puntos ni lo que venga entre paréntesis."""
    texto = re.sub(r"\([^)]*\)", " ", _texto(valor)).upper().replace("°", "º").replace("º", "@")
    texto = unicodedata.normalize("NFKD", texto).replace("@", "º")
    sin_tildes = "".join(c for c in texto if not unicodedata.combining(c))
    return " ".join(re.sub(r"[.$:]", " ", sin_tildes).split())


def _encabezado(filas: list[list]) -> tuple[int, dict[str, int]] | None:
    for numero, fila in enumerate(filas[:FILAS_ENCABEZADO]):
        columnas: dict[str, int] = {}
        for posicion, valor in enumerate(fila):
            rotulo = _rotulo(valor)
            for nombre, patron in ROTULOS.items():
                if nombre not in columnas and re.fullmatch(patron, rotulo):
                    columnas[nombre] = posicion
        if "ITEM" in columnas and "PARTIDA" not in columnas:
            # «N° | ITEM | UNIDAD»: la segunda columna con rótulo de ítem trae los nombres.
            otras = [
                n
                for n, v in enumerate(fila)
                if n != columnas["ITEM"] and re.fullmatch(ROTULOS["ITEM"], _rotulo(v))
            ]
            if otras and "UNIDAD" in columnas:
                columnas["PARTIDA"] = otras[0]
        if "ITEM" not in columnas and {"PARTIDA", "UNIDAD"} <= columnas.keys():
            columnas |= _numeracion_sin_rotulo(filas[numero + 1 :], columnas)
        if "ITEM" in columnas and "PARTIDA" in columnas:
            return numero, columnas
    return None


def _numeracion_sin_rotulo(filas: list[list], columnas: dict[str, int]) -> dict[str, int]:
    """Dónde va el número si ninguna columna lo dice: bajo «DESCRIPCIÓN» o a su izquierda."""
    partida = columnas["PARTIDA"]
    for posible, nombre in ((partida, partida + 1), (partida - 1, partida)):
        if posible < 0 or nombre in set(columnas.values()) - {partida}:
            continue
        llenas = [v for f in filas if len(f) > posible and (v := _item(f[posible]))]
        if sum(bool(re.fullmatch(NUMERO, v)) for v in llenas) > len(llenas) / 2:
            return {"ITEM": posible, "PARTIDA": nombre}
    return {}


def _hojas(ruta: Path) -> list[tuple[str, list[list]]]:
    if ruta.suffix.lower() != ".xls":
        libro = openpyxl.load_workbook(ruta, data_only=True, read_only=True)
        try:
            return [(h.title, [list(f) for f in h.iter_rows(values_only=True)]) for h in libro]
        finally:
            libro.close()
    libro = xlrd.open_workbook(str(ruta))
    return [(h.name, [h.row_values(f) for f in range(h.nrows)]) for h in libro.sheets()]


def leer(ruta: Path) -> tuple[dict, list[Partida]]:
    ruta = Path(ruta)
    formato = ruta.suffix.lower().lstrip(".")
    paginas, partidas = [], []
    for pagina, (titulo_hoja, filas) in enumerate(_hojas(ruta), 1):
        encontrado = _encabezado(filas)
        lineas = []
        for numero, fila in enumerate(filas):
            linea, columnas = unir_celdas([_texto(v) for v in fila])
            if not linea:
                continue
            lugar = ubicacion(pagina, titulo_hoja, rango_fila(numero + 1, columnas))
            lineas.append((linea, lugar, None))
            if encontrado is None or numero <= encontrado[0]:
                continue

            def celda(rotulo: str, fila=fila, columnas_de=encontrado[1]) -> object:
                posicion = columnas_de.get(rotulo)
                return fila[posicion] if posicion is not None and posicion < len(fila) else ""

            item, nombre = _item(celda("ITEM")), _texto(celda("PARTIDA"))
            if re.fullmatch(NUMERO, item) and nombre:
                unidad = _texto(celda("UNIDAD")).upper().rstrip(".")
                partidas.append(
                    Partida(
                        item=item,
                        nombre=nombre,
                        unidad=unidad,
                        # Las filas de capítulo suelen traer un 0: sin unidad no hay cantidad.
                        cantidad=_cantidad(celda("CANTIDAD")) if unidad else None,
                        pagina=pagina,
                        linea=linea,
                        # Un 0 es un formulario sin llenar, no una partida gratis.
                        precio=_cantidad(celda("PRECIO")) or None,
                        celdas=lugar["celdas"],
                    )
                )
        paginas.append(armar_pagina(ubicacion(pagina, titulo_hoja), lineas))
    documento = {
        "id_documento": sha256_archivo(ruta),
        "nombre_archivo": ruta.name,
        "formato": formato,
        "avisos": [],
        "paginas": paginas,
    }
    return documento, partidas
