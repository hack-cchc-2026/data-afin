"""Crea una licitación FICTICIA completa, con errores sembrados, para probar el agente.

Uso: uv run python -X utf8 scripts/crear_ejemplo.py ejemplo/licitacion_ficticia.zip
"""

from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

import openpyxl
import pymupdf

BASES = """BASES ADMINISTRATIVAS - CASO FICTICIO
1. PLAZOS
Cierre del foro de consultas: 28/12/2026 12:00
Publicación de respuestas: 30/12/2026 18:00
Cierre de recepción de ofertas: 08/01/2027 15:00
2. GARANTÍA
El oferente deberá adjuntar una garantía de seriedad de la oferta.
La oferta sin garantía será declarada inadmisible.
3. EXPERIENCIA
El oferente deberá acreditar tres obras similares terminadas."""
EETT = """ESPECIFICACIONES TÉCNICAS - CASO FICTICIO
2.- OBRA GRUESA
2.1.- Hormigón de fundaciones G-25                         M3
Se ejecutará según planos de cálculo.
2.2.- Radier de hormigón G-20                              M2
Espesor de radier 10 cm sobre base compactada.
2.3.- Muro de contención G-30                              M3
Según planos de cálculo.
3.- TERMINACIONES
3.1.- Cielo yeso cartón 15 mm                              M2
Se instalará sobre estructura metálica.
3.2.- Pintura interior                                     M2
Dos manos sobre superficie limpia.
4.- INSTALACIONES
4.1.- Cañería de agua potable PPR 25 mm                    ML
Según plano sanitario."""
ARQUITECTURA = ["RADIER HORMIGON H20", "MURO CONTENCION H30", "SHAFT SANITARIO 60 cm"]
CALCULO = ["RADIER HORMIGON H25", "MURO CONTENCION H30", "FUNDACION CORRIDA H25"]
SANITARIO = ["SHAFT SANITARIO 45 cm", "CAÑERIA PPR 32 mm"]
ITEMIZADO = [
    ["PRESUPUESTO - CASO FICTICIO"],
    ["Nº", "PARTIDAS", "UNIDAD", "CANTIDAD", "PRECIO", "TOTAL"],
    ["2.-", "OBRA GRUESA", None, None, 0, 0],
    ["2.1.-", "HORMIGON DE FUNDACIONES G-20", "M3", 24, 0, 0],
    ["2.2.-", "RADIER DE HORMIGON G-20", "M2", 180, 0, 0],
    ["2.3.-", "MURO DE CONTENCION G-30", "M3", 12, 0, 0],
    ["3.-", "TERMINACIONES", None, None, 0, 0],
    ["3.1.-", "CIELO YESO CARTON 10 MM", "M2", 165, 0, 0],
    ["4.-", "INSTALACIONES", None, None, 0, 0],
    ["4.1.-", "CAÑERIA DE AGUA POTABLE PPR 25 MM", "ML", 90, 0, 0],
]


def texto(contenido: str) -> bytes:
    with pymupdf.open() as documento:
        hoja = documento.new_page()
        for n, linea in enumerate(contenido.split("\n")):
            hoja.insert_text((60, 70 + 20 * n), linea, fontsize=10, fontname="cour")
        return documento.tobytes()


def lamina(titulo: str, rotulos: list[str], giro: int = 0) -> bytes:
    with pymupdf.open() as documento:
        hoja = documento.new_page(width=1191, height=842)
        hoja.draw_rect(pymupdf.Rect(120, 120, 1070, 640))
        hoja.insert_text((120, 90), f"{titulo} - CASO FICTICIO", fontsize=14)
        for n, rotulo in enumerate(rotulos):
            x, y = 200 + 290 * n, 260 + 110 * n
            hoja.draw_rect(pymupdf.Rect(x - 20, y - 60, x + 200, y + 40))
            hoja.insert_text((x, y), rotulo, fontsize=11)
        hoja.set_rotation(giro)
        return documento.tobytes()


def comprimir(archivos: dict[str, bytes]) -> bytes:
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as z:
        for nombre, contenido in archivos.items():
            z.writestr(nombre, contenido)
    return salida.getvalue()


def main() -> None:
    libro = openpyxl.Workbook()
    for fila in ITEMIZADO:
        libro.active.append(fila)
    excel = io.BytesIO()
    libro.save(excel)
    planimetria = comprimir(
        {
            "Plano arquitectura.pdf": lamina("ARQUITECTURA", ARQUITECTURA),
            "Plano cálculo.pdf": lamina("CALCULO", CALCULO, 90),
            "Plano sanitario.pdf": lamina("SANITARIO", SANITARIO, 270),
        }
    )
    destino = Path(sys.argv[1])
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(
        comprimir(
            {
                "Bases administrativas.pdf": texto(BASES),
                "EETT.pdf": texto(EETT),
                "Itemizado.xlsx": excel.getvalue(),
                "Planimetría.zip": planimetria,
            }
        )
    )


if __name__ == "__main__":
    main()
