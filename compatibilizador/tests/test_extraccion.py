import shutil

import docx
import openpyxl
import pymupdf
import pytest

from compatibilizador import extraccion


def crear_pdf(ruta, lineas):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with pymupdf.open() as documento:
        pagina = documento.new_page()
        for n, linea in enumerate(lineas):
            pagina.insert_text((72, 72 + 30 * n), linea)
        documento.save(ruta)
    return ruta


def test_pdf_posiciones_y_cajas(tmp_path):
    doc = extraccion.extraer(crear_pdf(tmp_path / "a.pdf", ["Radier G-25", "Espesor 10 cm"]))
    pagina = doc["paginas"][0]
    assert doc["formato"] == "pdf" and len(doc["id_documento"]) == 64
    assert [pagina["texto"][li["inicio"] : li["fin"]] for li in pagina["lineas"]] == [
        "Radier G-25",
        "Espesor 10 cm",
    ]
    for linea in pagina["lineas"]:
        x0, y0, x1, y1 = linea["caja"]
        assert x0 < x1 and y0 < y1


def test_pagina_solo_con_imagen_requiere_ocr(tmp_path):
    with pymupdf.open() as documento:
        pagina = documento.new_page()
        mapa = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 20, 20))
        mapa.clear_with(200)
        pagina.insert_image(pymupdf.Rect(50, 50, 200, 200), pixmap=mapa)
        documento.save(tmp_path / "escaneado.pdf")
    doc = extraccion.extraer(tmp_path / "escaneado.pdf")
    assert doc["paginas"][0]["requiere_ocr"] is True


def test_xlsx_una_pagina_por_hoja(tmp_path):
    libro = openpyxl.Workbook()
    libro.active.title = "Uno"
    libro.active.append(["ITEM", "PARTIDA"])
    libro.active.append([])
    libro.active.append([1, None, "M3"])
    libro.create_sheet("Dos").append(["x"])
    libro.save(tmp_path / "a.xlsx")
    uno, dos = extraccion.extraer(tmp_path / "a.xlsx")["paginas"]
    assert [li["ubicacion"]["celdas"] for li in uno["lineas"]] == ["A1:B1", "A3:C3"]
    assert uno["texto"] == "ITEM | PARTIDA\n1 |  | M3"
    assert dos["ubicacion"] == {"pagina": 2, "hoja": "Dos", "celdas": None}


def test_docx_parrafos_y_tablas(tmp_path):
    documento = docx.Document()
    documento.add_paragraph("Primero")
    tabla = documento.add_table(rows=1, cols=2)
    tabla.cell(0, 0).text, tabla.cell(0, 1).text = "a", "b"
    documento.save(tmp_path / "a.docx")
    doc = extraccion.extraer(tmp_path / "a.docx")
    assert doc["paginas"][0]["texto"] == "Primero\na | b"
    assert doc["avisos"]


@pytest.mark.parametrize("nombre", ["a.xls", "a.txt", "roto.pdf"])
def test_lo_que_no_se_puede_leer_lanza_error(tmp_path, nombre):
    (tmp_path / nombre).write_text("hola")
    with pytest.raises(extraccion.ErrorExtraccion):
        extraccion.extraer(tmp_path / nombre)


def test_proyecto_no_repite_ni_se_detiene_por_una_falla(datos, monkeypatch):
    base = datos / "raw" / "P1" / "adjuntos"
    crear_pdf(base / "a.pdf", ["uno"])
    crear_pdf(base / "b.pdf", ["dos"])
    shutil.copy(base / "a.pdf", base / "copia.pdf")
    (base / "nota.txt").write_text("x")
    pasos = []
    avisos = extraccion.extraer_proyecto("P1", lambda p, d: pasos.append(d))
    assert len(avisos) == 1 and avisos[0].startswith("No se pudo leer nota.txt:")
    assert pasos[-1] == "3 de 3"
    assert len(extraccion.leer_interim("P1")) == 2

    (base / "nota.txt").unlink()
    monkeypatch.setattr(extraccion, "extraer", lambda ruta: pytest.fail("reextrajo"))
    assert extraccion.extraer_proyecto("P1") == []


def test_el_mismo_documento_en_otro_proyecto_no_se_lee_de_nuevo(datos, monkeypatch):
    crear_pdf(datos / "raw" / "P1" / "adjuntos" / "a.pdf", ["uno"])
    assert extraccion.extraer_proyecto("P1") == []
    otro = datos / "raw" / "P2" / "adjuntos" / "otro nombre.pdf"
    otro.parent.mkdir(parents=True)
    shutil.copy(datos / "raw" / "P1" / "adjuntos" / "a.pdf", otro)

    monkeypatch.setattr(extraccion, "extraer", lambda ruta, avisar: pytest.fail("leyó de nuevo"))
    assert extraccion.extraer_proyecto("P2") == []
    (leido,) = extraccion.leer_interim("P2")
    assert leido["nombre_archivo"] == "otro nombre.pdf"
    assert leido["paginas"][0]["texto"] == "uno"
    assert len(extraccion.leer_interim("P1")) == 1  # lo guardado no se cuenta como proyecto


def test_los_avisos_parecidos_se_juntan_en_uno():
    avisos = extraccion._resumir(
        [
            "13 páginas de Planos.pdf vienen escaneadas: su texto se leyó de la imagen.",
            "56 páginas de EETT.pdf vienen escaneadas: su texto se leyó de la imagen.",
            "No se pudo leer roto.pdf: pdf ilegible",
        ],
        ["planta.dwg", "terreno.shp"],
    )
    assert len(avisos) == 3
    assert any(
        a.startswith("69 páginas vienen escaneadas (13 de Planos.pdf, 56 de EETT.pdf)")
        for a in avisos
    )
    juntos = next(a for a in avisos if a.startswith("No se leyeron 2 archivos"))
    assert "planta.dwg, terreno.shp" in juntos and "exportarlo a PDF" in juntos


def test_si_falla_la_lectura_de_la_imagen_el_documento_se_conserva(tmp_path, monkeypatch):
    ruta = tmp_path / "mixto.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((72, 72), "pagina con texto")
        blanco = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 40, 40), False)
        blanco.clear_with(255)
        pdf.new_page().insert_image(pymupdf.Rect(50, 50, 300, 300), pixmap=blanco)
        pdf.save(ruta)

    def falla(*args):
        raise RuntimeError("sin lector de imágenes")

    monkeypatch.setattr(extraccion.imagen, "leer", falla)
    documento = extraccion.extraer(ruta)
    assert documento["paginas"][0]["texto"] == "pagina con texto"
    assert documento["paginas"][1]["requiere_ocr"]
    assert any(extraccion.SIN_LEER in a for a in documento["avisos"])


def test_la_ubicacion_de_google_earth_se_lee(tmp_path):
    ruta = tmp_path / "doc.kml"
    ruta.write_text(
        '<?xml version="1.0"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document>'
        "<Placemark><name>Sede Lin Lin</name><description><![CDATA[<b>Terreno</b> municipal]]>"
        "</description><Point><coordinates>-73.4,-42.4,0</coordinates></Point></Placemark>"
        "</Document></kml>",
        encoding="utf-8",
    )
    texto = extraccion.extraer(ruta)["paginas"][0]["texto"]
    assert texto.splitlines() == [
        "Nombre: Sede Lin Lin",
        "Descripción: Terreno municipal",
        "Coordenadas: -73.4,-42.4,0",
    ]


def _pdf_con_imagen(ruta, texto):
    with pymupdf.open() as documento:
        hoja = documento.new_page()
        mapa = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 40, 40))
        mapa.clear_with(230)
        hoja.insert_image(hoja.rect, pixmap=mapa)
        if texto:
            hoja.insert_text((50, 820), texto)
        documento.save(ruta)
    return ruta


@pytest.mark.parametrize(
    ("texto", "se_lee_de_imagen"),
    [
        ("", True),
        ("Página 3 de 56", True),  # un pie de página sobre el escaneo no es el texto de la hoja
        ("Las presentes especificaciones técnicas rigen la obra completa.", False),
    ],
)
def test_un_escaneo_con_pie_de_pagina_se_lee_de_la_imagen(
    tmp_path, monkeypatch, texto, se_lee_de_imagen
):
    vistas = []
    monkeypatch.setattr(
        extraccion.imagen, "leer", lambda *a: vistas.append(1) or [("RADIER 10 cm", [1, 1, 9, 9])]
    )
    pagina = extraccion.extraer(_pdf_con_imagen(tmp_path / "eett.pdf", texto))["paginas"][0]
    assert bool(vistas) is se_lee_de_imagen
    assert bool(pagina.get("de_imagen")) is se_lee_de_imagen


def test_un_escaneo_sin_texto_o_que_no_se_dibuja_se_avisa(tmp_path, monkeypatch):
    ruta = _pdf_con_imagen(tmp_path / "plano.pdf", "")
    monkeypatch.setattr(extraccion.imagen, "leer", lambda *a: [])
    (aviso,) = extraccion.extraer(ruta)["avisos"]
    assert "no se encontró texto" in aviso and "vienen escaneadas" not in aviso

    def falla(pagina):
        raise RuntimeError("sin memoria")

    monkeypatch.setattr(extraccion.imagen, "dibujar", falla)
    documento = extraccion.extraer(ruta)  # no bota el documento
    assert extraccion.SIN_LEER in documento["avisos"][0] and documento["paginas"][0]["texto"] == ""
