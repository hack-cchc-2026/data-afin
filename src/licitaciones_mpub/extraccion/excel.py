"""Excel (.xlsx, .xlsm) a texto y tablas: cada hoja es una página y una tabla."""

import io
import re
import zipfile
from datetime import date, datetime, time
from itertools import zip_longest

import openpyxl
from openpyxl.utils import get_column_letter

from licitaciones_mpub.modelos import Ubicacion

from .documento import Borrador, en_una_linea, unir_celdas


def extraer(contenido: bytes) -> tuple[list[Borrador], list[str]]:
    valores = openpyxl.load_workbook(
        io.BytesIO(contenido), read_only=True, data_only=True
    )
    # Una segunda lectura, solo si hay fórmulas: la primera no distingue una celda vacía
    # de una fórmula cuyo resultado no se guardó.
    formulas = (
        openpyxl.load_workbook(io.BytesIO(contenido), read_only=True)
        if _tiene_formulas(contenido)
        else None
    )
    paginas, avisos = [], []
    for nombre in valores.sheetnames:
        pagina = Borrador(Ubicacion(hoja=nombre))
        paginas.append(pagina)
        hoja = valores[nombre]
        if hoja.sheet_state != "visible":
            avisos.append(f"la hoja «{nombre}» está oculta")
        if not hasattr(hoja, "iter_rows"):
            avisos.append(f"la hoja «{nombre}» es un gráfico y no se lee")
            continue
        sin_valor = _leer_hoja(hoja, formulas and formulas[nombre], pagina)
        if sin_valor:
            avisos.append(
                f"hoja «{nombre}»: fórmulas sin valor guardado en {_resumir(sin_valor)}"
            )
    valores.close()
    if formulas:
        formulas.close()
    return paginas, avisos


def _tiene_formulas(contenido: bytes) -> bool:
    with zipfile.ZipFile(io.BytesIO(contenido)) as libro:
        return any(
            re.search(rb"<(\w+:)?f[\s/>]", libro.read(nombre))
            for nombre in libro.namelist()
            if nombre.startswith("xl/worksheets/") and nombre.endswith(".xml")
        )


def _leer_hoja(hoja, con_formulas, pagina: Borrador) -> list[str]:
    """Llena la página y devuelve las celdas con fórmula pero sin resultado."""
    filas, sin_valor = [], []
    valores = hoja.iter_rows(min_row=1, min_col=1, values_only=True)
    originales = (
        con_formulas.iter_rows(min_row=1, min_col=1, values_only=True)
        if con_formulas
        else ()
    )
    for n, (fila, original) in enumerate(
        zip_longest(valores, originales, fillvalue=()), 1
    ):
        if original:
            for col, (valor, formula) in enumerate(zip_longest(fila, original), 1):
                if valor is None and formula is not None:
                    sin_valor.append(f"{get_column_letter(col)}{n}")
        celdas = [_texto(v) for v in fila]
        usadas = [i for i, c in enumerate(celdas, 1) if c]
        if usadas:
            desde, hasta = (get_column_letter(i) for i in (usadas[0], usadas[-1]))
            rango = f"{desde}{n}" if desde == hasta else f"{desde}{n}:{hasta}{n}"
            donde = Ubicacion(hoja=pagina.ubicacion.hoja, celdas=rango)
            filas.append((celdas, donde))
            pagina.agregar(unir_celdas(celdas), donde)
    if filas:
        pagina.tablas.append(filas)
    return sin_valor


def _texto(valor) -> str:
    """El valor guardado, sin formato de celda: 0.19 y no «19%»."""
    if valor is None:
        return ""
    if isinstance(valor, str):
        return en_una_linea(valor)
    if isinstance(valor, bool):
        return "VERDADERO" if valor else "FALSO"
    if isinstance(valor, float):
        # 15 cifras, las que maneja Excel: 0.1 + 0.2 es 0.3 y no 0.30000000000000004.
        return str(int(valor)) if valor.is_integer() else f"{valor:.15g}"
    if isinstance(valor, datetime) and valor.time() == time():
        valor = valor.date()
    if isinstance(valor, date | time):
        return valor.isoformat()
    return str(valor)


def _resumir(celdas: list[str]) -> str:
    resto = len(celdas) - 5
    return ", ".join(celdas[:5]) + (f" y {resto} más" if resto > 0 else "")
