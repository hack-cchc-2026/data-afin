"""Criterio de cierre de T03: texto por página y tablas del presupuesto como filas.

Los documentos se crean aquí mismo; falta repetirlo con una licitación real (D4).
"""

import re
import subprocess
import sys
import zipfile

import docx
import openpyxl
import pymupdf
import pytest
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_BREAK
from docx.opc.constants import CONTENT_TYPE, RELATIONSHIP_TYPE
from docx.opc.packuri import PackURI
from docx.opc.part import Part
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

from licitaciones_mpub.extraccion import tablas_pdf
from licitaciones_mpub.extraccion.documento import DocumentoExtraido
from licitaciones_mpub.extraccion.extraer import ErrorExtraccion, extraer
from licitaciones_mpub.modelos import Cita, Pagina, Tabla, Ubicacion

PRESUPUESTO = [
    ["Item", "Partida", "Un", "Cantidad", "P. Unitario"],
    ["1.1", "Hormigón H30 en fundaciones", "m3", "120,5", "98.500"],
    ["1.2", "Acero A630", "kg", "", "1.250"],
    ["1.3", "Moldaje", "m2", "300", "12.000"],
]


def _guardar(carpeta, nombre, documento):
    ruta = carpeta / nombre
    documento.save(ruta)
    return ruta


def _revisar_posiciones(documento):
    """Las líneas cubren todo el texto, y cada una basta para armar una cita."""
    for pagina in documento.paginas:
        assert isinstance(pagina, Pagina)
        trozos = [pagina.texto[x.inicio : x.fin] for x in pagina.lineas]
        assert "\n".join(trozos) == pagina.texto
        for linea, trozo in zip(pagina.lineas, trozos, strict=True):
            Cita(
                id_documento=documento.id_documento,
                ubicacion=linea.ubicacion,
                texto=trozo,
            )
        for tabla in pagina.tablas:
            assert isinstance(tabla, Tabla)
            assert len(tabla.ubicaciones) == len(tabla.filas)


def _filas(tabla):
    return [list(fila) for fila in tabla.filas]


# --- PDF


def _presupuesto_pdf(pagina, con_lineas):
    columnas, alto = (72, 110, 300, 350, 430, 520), 20
    if con_lineas:
        for i in range(len(PRESUPUESTO) + 1):
            pagina.draw_line((72, 100 + alto * i), (520, 100 + alto * i))
        for x in columnas:
            pagina.draw_line((x, 100), (x, 100 + alto * len(PRESUPUESTO)))
    for i, fila in enumerate(PRESUPUESTO):
        for x, celda in zip(columnas, fila, strict=False):
            pagina.insert_text((x + 4, 114 + alto * i), celda or "", fontsize=9)


@pytest.mark.parametrize("con_lineas", [True, False])
def test_pdf(tmp_path, con_lineas):
    pdf = pymupdf.open()
    pdf.new_page().insert_text((72, 72), "Artículo 5: garantía de seriedad")
    _presupuesto_pdf(pdf.new_page(), con_lineas)
    documento = extraer(_guardar(tmp_path, "bases.pdf", pdf))

    assert [p.ubicacion.pagina for p in documento.paginas] == [1, 2]
    assert "garantía de seriedad" in documento.paginas[0].texto
    assert "garantía" not in documento.paginas[1].texto
    assert documento.paginas[0].tablas == ()
    (tabla,) = documento.paginas[1].tablas
    assert _filas(tabla) == PRESUPUESTO
    _revisar_posiciones(documento)


def test_pdf_fondo_de_color_no_crea_columnas(tmp_path):
    pdf = pymupdf.open()
    pagina = pdf.new_page()
    for x0, x1 in [(72, 110), (110, 300), (300, 350), (350, 430), (430, 520)]:
        pagina.draw_rect((x0 + 5, 100, x1 - 5, 120), color=None, fill=(0.8, 0.9, 1))
    _presupuesto_pdf(pagina, True)
    (pagina,) = extraer(_guardar(tmp_path, "bases.pdf", pdf)).paginas
    assert [_filas(t) for t in pagina.tablas] == [PRESUPUESTO]


def test_pdf_la_caja_ubica_el_texto(tmp_path):
    pdf = pymupdf.open()
    pdf.new_page().insert_text((72, 300), "Multa de 5 UTM por día")
    ruta = _guardar(tmp_path, "bases.pdf", pdf)
    (pagina,) = extraer(ruta).paginas
    (linea,) = pagina.lineas
    with pymupdf.open(ruta) as original:
        assert original[0].get_textbox(linea.caja).strip() == pagina.texto


def test_pdf_prosa_sin_tablas(tmp_path):
    pdf = pymupdf.open()
    prosa = "\n\n".join(
        f"{n}. El oferente deberá acompañar los antecedentes señalados en estas bases, "
        "dentro del plazo indicado, bajo sanción de declararse inadmisible su oferta."
        for n in range(1, 12)
    )
    pdf.new_page().insert_textbox((72, 72, 520, 760), prosa, fontsize=11)
    (pagina,) = extraer(_guardar(tmp_path, "bases.pdf", pdf)).paginas
    assert "inadmisible" in pagina.texto
    assert pagina.tablas == ()


def test_pdf_escaneado_se_avisa(tmp_path):
    texto = pymupdf.open()
    texto.new_page().insert_text((72, 72), "BASES ESCANEADAS")
    pdf = pymupdf.open()
    pagina = pdf.new_page()
    pagina.insert_image(pagina.rect, pixmap=texto[0].get_pixmap())
    pdf.new_page().insert_text((72, 72), "Una página con texto de verdad")
    documento = extraer(_guardar(tmp_path, "bases.pdf", pdf))
    assert [p.requiere_ocr for p in documento.paginas] == [True, False]
    assert documento.avisos == ("páginas sin texto, requieren OCR: 1",)


def test_pdf_con_clave(tmp_path):
    pdf = pymupdf.open()
    pdf.new_page()
    ruta = tmp_path / "bases.pdf"
    pdf.save(ruta, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="x", owner_pw="y")
    with pytest.raises(ErrorExtraccion, match="contraseña"):
        extraer(ruta)


def test_pdf_si_cae_la_busqueda_de_tablas_queda_el_texto(tmp_path, monkeypatch):
    pdf = pymupdf.open()
    _presupuesto_pdf(pdf.new_page(), True)
    ruta = _guardar(tmp_path, "bases.pdf", pdf)
    with monkeypatch.context() as m:
        m.setattr(tablas_pdf, "LIMITE_SEGUNDOS", 0)  # corta el proceso al empezar
        documento = extraer(ruta)
    (pagina,) = documento.paginas
    assert "Hormigón H30" in pagina.texto
    assert pagina.tablas == ()
    assert "error al buscarlas: 1" in documento.avisos[0]
    # El siguiente documento parte con un proceso nuevo.
    assert _filas(extraer(ruta).paginas[0].tablas[0]) == PRESUPUESTO


def test_pdf_fila_fundida_se_separa(tmp_path):
    """Falta la línea entre el último subtotal y el costo neto, como en uno real."""
    pdf = pymupdf.open()
    pagina = pdf.new_page()
    for y in (100, 120, 140, 180, 200):
        pagina.draw_line((72, y), (520, y))
    for x in (72, 300, 420, 520):
        pagina.draw_line((x, 100), (x, 200))
    filas = [
        ["Partida", "Detalle", "Total"],
        ["Cámara de inspección", "1,00", "$ 55.000"],
        ["SUBTOTAL", "", "$ 90.760"],
        ["", "COSTO NETO", "$ 23.269.962"],
        ["", "Gastos generales", "$ 3.490.494"],
    ]
    for i, fila in enumerate(filas):
        for x, celda in zip((76, 304, 424), fila, strict=True):
            pagina.insert_text((x, 114 + 20 * i), celda, fontsize=9)
    (pagina,) = extraer(_guardar(tmp_path, "presupuesto.pdf", pdf)).paginas
    assert [_filas(t) for t in pagina.tablas] == [filas]


@pytest.mark.parametrize(
    ("filas", "esperado"),
    [
        ([["Nombre", ""], ["Firma", ""], ["Fecha", ""]], True),  # formulario vacío
        ([["Criterio", "Puntaje", "%"], ["Modo de cálculo", None, None]], True),
        ([["$ 820,8"] + [None] * 9, ["$ 682,6"] + [""] * 9, [""] * 10], False),
        ([[None, None, ""], ["", "", ""]], False),
    ],
)
def test_pdf_distingue_tablas_de_graficos(filas, esperado):
    assert tablas_pdf._parece_tabla(filas) is esperado


def test_pdf_tablas_en_su_pagina(tmp_path):
    """Las páginas se reparten entre procesos: cada tabla vuelve a la suya."""
    pdf = pymupdf.open()
    for n in range(1, 13):
        pagina = pdf.new_page()
        _presupuesto_pdf(pagina, True)
        pagina.insert_text((72, 80), f"Presupuesto {n}")
        if n % 3 == 0:
            pdf.new_page()
    documento = extraer(_guardar(tmp_path, "bases.pdf", pdf))
    for pagina in documento.paginas:
        assert len(pagina.tablas) == ("Presupuesto" in pagina.texto)
    assert len(documento.paginas) == 16


# --- Word


def test_word_saltos_manuales_y_tabla(tmp_path):
    word = docx.Document()
    word.add_paragraph("Bases administrativas")
    word.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
    word.add_paragraph("Antes de la tabla")
    tabla = word.add_table(rows=4, cols=5)
    for i, fila in enumerate(PRESUPUESTO):
        for j, celda in enumerate(fila):
            tabla.cell(i, j).text = celda or ""
    word.add_paragraph("Después de la tabla")
    documento = extraer(_guardar(tmp_path, "bases.docx", word))

    assert not documento.paginas_exactas
    assert documento.paginas[0].texto == "Bases administrativas"
    segunda = documento.paginas[1]
    assert _filas(segunda.tablas[0]) == PRESUPUESTO
    assert segunda.texto.startswith("Antes de la tabla\nItem\tPartida")
    assert segunda.texto.endswith("Después de la tabla")
    _revisar_posiciones(documento)


def _marca_de_word(parrafo, texto):
    tramo = parrafo.add_run()
    tramo._r.append(OxmlElement("w:lastRenderedPageBreak"))
    tramo.add_text(texto)


def test_word_marcas_no_se_cuentan_dos_veces(tmp_path):
    word = docx.Document()
    word.add_paragraph("uno").add_run().add_break(WD_BREAK.PAGE)
    _marca_de_word(word.add_paragraph(), "dos")
    documento = extraer(_guardar(tmp_path, "bases.docx", word))
    assert [p.texto for p in documento.paginas] == ["uno", "dos"]
    # La plantilla de python-docx declara 1 página: la diferencia se avisa.
    assert any("declara 1 páginas y se dedujeron 2" in a for a in documento.avisos)


def test_word_saltos_que_word_no_marco(tmp_path):
    """Con marcas en una parte del documento, los demás saltos también cuentan."""
    word = docx.Document()
    word.add_paragraph("uno")
    _marca_de_word(word.add_paragraph(), "dos")
    word.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
    word.add_paragraph("tres")
    word.add_section(WD_SECTION.NEW_PAGE)
    word.add_paragraph("cuatro")
    word.add_section(WD_SECTION.CONTINUOUS)
    word.add_paragraph("sigue en cuatro")
    documento = extraer(_guardar(tmp_path, "bases.docx", word))
    assert [p.texto for p in documento.paginas] == [
        "uno",
        "dos",
        "tres",
        "cuatro\nsigue en cuatro",
    ]


def test_word_tabla_que_cruza_de_pagina(tmp_path):
    word = docx.Document()
    tabla = word.add_table(rows=2, cols=2)
    tabla.cell(0, 0).text, tabla.cell(0, 1).text = "a", "b"
    for j, texto in enumerate("cd"):  # Word repite la marca en cada celda de la fila
        _marca_de_word(tabla.cell(1, j).paragraphs[0], texto)
    documento = extraer(_guardar(tmp_path, "bases.docx", word))
    assert [_filas(p.tablas[0]) for p in documento.paginas] == [
        [["a", "b"]],
        [["c", "d"]],
    ]


def test_word_celdas_combinadas(tmp_path):
    word = docx.Document()
    tabla = word.add_table(rows=2, cols=3)
    tabla.cell(0, 0).merge(tabla.cell(1, 0)).text = "Obra gruesa"
    tabla.cell(0, 1).merge(tabla.cell(0, 2)).text = "Total"
    tabla.cell(1, 1).text, tabla.cell(1, 2).text = "10", "20"
    (pagina,) = extraer(_guardar(tmp_path, "bases.docx", word)).paginas
    assert _filas(pagina.tablas[0]) == [
        ["Obra gruesa", "Total", ""],
        ["", "10", "20"],
    ]


def test_word_notas_al_pie(tmp_path):
    word = docx.Document()
    parrafo = word.add_paragraph("Garantía del 5%")
    llamada = OxmlElement("w:footnoteReference")
    llamada.set(qn("w:id"), "2")
    parrafo.add_run()._r.append(llamada)
    word.add_paragraph("Siguiente")
    notas = (
        f"<w:footnotes {nsdecls('w')}><w:footnote w:id='2'><w:p><w:r>"
        "<w:t>Salvo contratos bajo 1.000 UTM</w:t></w:r></w:p></w:footnote></w:footnotes>"
    )
    parte = Part(
        PackURI("/word/footnotes.xml"),
        CONTENT_TYPE.WML_FOOTNOTES,
        notas.encode(),
        word.part.package,
    )
    word.part.relate_to(parte, RELATIONSHIP_TYPE.FOOTNOTES)
    (pagina,) = extraer(_guardar(tmp_path, "bases.docx", word)).paginas
    assert pagina.texto.split("\n") == [
        "Garantía del 5%",
        "Salvo contratos bajo 1.000 UTM",
        "Siguiente",
    ]


def test_word_control_de_contenido(tmp_path):
    word = docx.Document()
    word.element.body.insert(
        0,
        parse_xml(
            f"<w:sdt {nsdecls('w')}><w:sdtContent><w:p><w:r><w:t>Plazo: 180 días</w:t>"
            "</w:r></w:p></w:sdtContent></w:sdt>"
        ),
    )
    (pagina,) = extraer(_guardar(tmp_path, "bases.docx", word)).paginas
    assert pagina.texto == "Plazo: 180 días"


# --- Excel


def _con_valor_guardado(ruta, celda, valor):
    """openpyxl no calcula: se agrega a mano el resultado que Excel habría guardado."""
    with zipfile.ZipFile(ruta) as libro:
        partes = {nombre: libro.read(nombre) for nombre in libro.namelist()}
    hoja = "xl/worksheets/sheet1.xml"
    patron = rf'(<c r="{celda}"[^>]*><f>[^<]*</f>)<v\s*(/>|></v>)'
    partes[hoja], cambios = re.subn(
        patron.encode(), rf"\g<1><v>{valor}</v>".encode(), partes[hoja]
    )
    assert cambios == 1
    with zipfile.ZipFile(ruta, "w") as libro:
        for nombre, datos in partes.items():
            libro.writestr(nombre, datos)


def test_excel(tmp_path):
    libro = openpyxl.Workbook()
    hoja = libro.active
    hoja.title = "Presupuesto"
    hoja["A1"] = "Presupuesto oficial"
    hoja.append([])
    for col, valor in zip("ABCDE", ["1.1", "Hormigón\nH30", 120.5, 98500, "=C3*D3"]):
        hoja[f"{col}3"] = valor
    hoja["E4"] = "=SUM(E3:E3)"
    oculta = libro.create_sheet("Costos")
    oculta["B2"] = 0.1 + 0.2
    oculta.sheet_state = "hidden"
    ruta = _guardar(tmp_path, "presupuesto.xlsx", libro)
    _con_valor_guardado(ruta, "E3", 11869250)
    documento = extraer(ruta)

    primera, segunda = documento.paginas
    assert primera.ubicacion == Ubicacion(hoja="Presupuesto")
    (tabla,) = primera.tablas
    assert tabla.filas[1] == ("1.1", "Hormigón H30", "120.5", "98500", "11869250")
    assert tabla.ubicaciones[1] == Ubicacion(hoja="Presupuesto", celdas="A3:E3")
    assert segunda.tablas[0].filas == (("", "0.3"),)
    assert segunda.lineas[0].ubicacion == Ubicacion(hoja="Costos", celdas="B2")
    assert documento.avisos == (
        "hoja «Presupuesto»: fórmulas sin valor guardado en E4",
        "la hoja «Costos» está oculta",
    )
    _revisar_posiciones(documento)


# --- Formato, guardado y comando


@pytest.mark.parametrize(
    ("contenido", "mensaje"),
    [
        (b"\xd0\xcf\x11\xe0resto", "Office antiguo"),
        (b"PK\x03\x04roto", "dañado"),
        (b"hola", "no reconocido"),
        (b"%PDF-1.7 roto", "ilegible"),
    ],
)
def test_lo_ilegible_falla_con_motivo(tmp_path, contenido, mensaje):
    ruta = tmp_path / "bases.pdf"
    ruta.write_bytes(contenido)
    with pytest.raises(ErrorExtraccion, match=mensaje):
        extraer(ruta)


def test_comando_guarda_y_se_vuelve_a_leer(raiz_datos_tmp):
    codigo = "1234-5-LR26"
    entrada, salida = (raiz_datos_tmp / e / codigo for e in ("raw", "interim"))
    adjuntos = entrada / "adjuntos"
    (adjuntos / "anexos").mkdir(parents=True)
    pdf = pymupdf.open()
    _presupuesto_pdf(pdf.new_page(), True)
    # Extensión equivocada a propósito: manda el contenido.
    ruta = _guardar(adjuntos / "anexos", "presupuesto.xlsx", pdf)
    (adjuntos / "malo.txt").write_text("hola")
    (entrada / "ficha.html.gz").write_text("la ficha no es un documento")

    # El comando hereda LICITACIONES_DATA de la fixture.
    comando = [sys.executable, "-X", "utf8", "-m", "licitaciones_mpub.extraccion"]
    resultado = subprocess.run(
        [*comando, codigo],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert resultado.returncode == 1, resultado.stderr
    assert "1 extraídos, 1 fallidos" in resultado.stdout
    (guardado,) = [p for p in salida.rglob("*") if p.is_file()]
    assert guardado == salida / "adjuntos" / "anexos" / "presupuesto.xlsx.json"
    texto = guardado.read_text(encoding="utf-8")
    assert DocumentoExtraido.model_validate_json(texto) == extraer(ruta)
