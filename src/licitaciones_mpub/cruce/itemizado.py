"""Lee el itemizado (presupuesto por partidas) de una planilla Excel (`.xls` o `.xlsx`).

Devuelve las partidas y, además, el documento en la misma forma que produce la extracción (texto
por hoja y una línea por fila, con sus celdas), para que cada partida se pueda citar y verificar.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

import openpyxl
import xlrd
from openpyxl.utils import get_column_letter

NUMERO = re.compile(r"^\d+(\.\d+)*$")
SEPARADOR = " | "


@dataclass(frozen=True)
class Partida:
    item: str
    nombre: str
    unidad: str
    cantidad: float | None
    pagina: int  # hoja, contada desde 1
    linea: str  # la fila tal como queda en el texto citable

    @property
    def es_titulo(self) -> bool:
        """Fila que agrupa partidas: no tiene unidad ni cantidad."""
        return not self.unidad and self.cantidad is None


def _texto(valor: object) -> str:
    if valor is None:
        return ""
    if isinstance(valor, float):
        valor = int(valor) if valor.is_integer() else round(valor, 4)
        return str(valor).replace(".", ",") if isinstance(valor, float) else str(valor)
    return " ".join(str(valor).split())


def _item(valor: object) -> str:
    """El número de partida: `2.0` es el capítulo 2 y `1.10` no es `1.1`."""
    if isinstance(valor, float):
        return str(int(valor)) if valor.is_integer() else str(valor)
    if valor is None:
        return ""
    texto = re.sub(r"[\s.\-]+$", "", str(valor).strip())  # «2.4.1.-» es 2.4.1
    return texto[:-2] if re.fullmatch(r"\d+\.0", texto) else texto


ROTULOS = {
    "item": {"ITEM", "ÍTEM", "Nº", "N°", "NRO", "N"},
    "nombre": {
        "PARTIDA",
        "PARTIDAS",
        "DESIGNACION",
        "DESIGNACIÓN",
        "DESCRIPCION",
        "DESCRIPCIÓN",
    },
    "unidad": {"UNIDAD", "UNID", "UN", "UD"},
    "cantidad": {"CANTIDAD", "CANT"},
}


def _hojas(ruta: Path) -> list[tuple[str, list[list]]]:
    """Nombre y filas de cada hoja, sea cual sea el formato de la planilla."""
    if ruta.suffix.lower() == ".xls":
        libro = xlrd.open_workbook(ruta)
        return [
            (h.name, [h.row_values(f) for f in range(h.nrows)]) for h in libro.sheets()
        ]
    libro = openpyxl.load_workbook(ruta, data_only=True, read_only=True)
    try:
        return [
            (h.title, [list(fila) for fila in h.iter_rows(values_only=True)])
            for h in libro
        ]
    finally:
        libro.close()


def _columnas(filas: list[list]) -> tuple[int, dict[str, int]] | None:
    """Fila del encabezado y en qué columna está cada dato."""
    for f, valores in enumerate(filas[:40]):
        rotulos = {
            str(v).strip().upper().rstrip("."): c for c, v in enumerate(valores) if v
        }
        donde = {
            dato: next((rotulos[n] for n in nombres if n in rotulos), -1)
            for dato, nombres in ROTULOS.items()
        }
        if donde["item"] >= 0 and donde["nombre"] >= 0:
            return f, donde
    return None


def leer(ruta: Path) -> tuple[dict, list[Partida]]:
    """El itemizado como documento citable y como lista de partidas."""
    paginas, partidas = [], []
    for n, (nombre_hoja, filas) in enumerate(_hojas(ruta), start=1):
        encabezado = _columnas(filas)
        textos, lineas, cursor = [], [], 0
        for f, valores in enumerate(filas):
            celdas = [_texto(v) for v in valores]
            if not any(celdas):
                continue
            ultima = max(c for c, v in enumerate(celdas) if v)
            linea = SEPARADOR.join(celdas[: ultima + 1])
            lineas.append(
                {
                    "inicio": cursor,
                    "fin": cursor + len(linea),
                    "ubicacion": {
                        "pagina": n,
                        "hoja": nombre_hoja,
                        "celdas": f"A{f + 1}:{get_column_letter(ultima + 1)}{f + 1}",
                    },
                    "caja": None,
                }
            )
            textos.append(linea)
            cursor += len(linea) + 1
            if encabezado is None or f <= encabezado[0]:
                continue
            col = encabezado[1]
            item = _item(valores[col["item"]])
            if not NUMERO.fullmatch(item) or not celdas[col["nombre"]]:
                continue
            cantidad = valores[col["cantidad"]] if col["cantidad"] >= 0 else ""
            partidas.append(
                Partida(
                    item=item,
                    nombre=celdas[col["nombre"]],
                    unidad=celdas[col["unidad"]].upper().rstrip(".")
                    if col["unidad"] >= 0
                    else "",
                    cantidad=float(cantidad)
                    if isinstance(cantidad, (int, float)) and celdas[col["unidad"]]
                    else None,
                    pagina=n,
                    linea=linea,
                )
            )
        paginas.append(
            {
                "ubicacion": {"pagina": n, "hoja": nombre_hoja, "celdas": None},
                "texto": "\n".join(textos),
                "lineas": lineas,
                "tablas": [],
                "requiere_ocr": False,
            }
        )
    documento = {
        "id_documento": hashlib.sha256(ruta.read_bytes()).hexdigest(),
        "nombre_archivo": ruta.name,
        "formato": ruta.suffix.lower().lstrip("."),
        "paginas_exactas": True,
        "avisos": [],
        "paginas": paginas,
    }
    return documento, partidas
