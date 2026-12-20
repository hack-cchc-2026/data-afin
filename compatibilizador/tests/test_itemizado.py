from types import SimpleNamespace

import openpyxl
import pytest

from compatibilizador import itemizado

FILAS = [
    ["OBRA: SEDE SOCIAL", "", "", "", "", ""],
    ["", "", "", "", "", ""],
    ["ITEM", "PARTIDA", "UNIDAD", "CANTIDAD", "P.UNITARIO", "P.TOTAL"],
    [2.0, "OBRA GRUESA", "", "", "", ""],
    ["2.6.4", "HORMIGON DE RADIER,  GRADO G-25", "m3.", 10.1, "", ""],
    ["1.10", "ASEO", "GL", 1.0, "", ""],
    ["", "TOTAL", "", "", "", ""],
]


def libro(filas, nombre="Presupuesto"):
    hoja = SimpleNamespace(name=nombre, nrows=len(filas), row_values=lambda f: filas[f])
    return SimpleNamespace(sheets=lambda: [hoja])


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [(5.0, "5"), (311.6, "311,6"), (3.8000000000000003, "3,8"), ("  a   b ", "a b"), ("", "")],
)
def test_texto_de_celda(valor, esperado):
    assert itemizado._texto(valor) == esperado


@pytest.mark.parametrize(
    ("valor", "esperado"), [(2.0, "2"), (1.1, "1.1"), ("1.10", "1.10"), ("4.1.1.", "4.1.1")]
)
def test_numero_de_partida(valor, esperado):
    assert itemizado._item(valor) == esperado


def test_leer_partidas_y_lineas_literales(tmp_path, monkeypatch):
    monkeypatch.setattr(itemizado.xlrd, "open_workbook", lambda ruta: libro(FILAS))
    (tmp_path / "itemizado.xls").write_bytes(b"x")
    documento, partidas = itemizado.leer(tmp_path / "itemizado.xls")

    assert [p.item for p in partidas] == ["2", "2.6.4", "1.10"]
    assert [p.es_titulo for p in partidas] == [True, False, False]
    radier = partidas[1]
    assert (radier.unidad, radier.cantidad) == ("M3", 10.1)
    assert radier.linea == "2.6.4 | HORMIGON DE RADIER, GRADO G-25 | m3. | 10,1"

    pagina = documento["paginas"][0]
    textos = [pagina["texto"][li["inicio"] : li["fin"]] for li in pagina["lineas"]]
    assert all(p.linea in textos for p in partidas)
    fila = pagina["lineas"][textos.index(radier.linea)]
    assert fila["ubicacion"] == {"pagina": 1, "hoja": "Presupuesto", "celdas": "A5:D5"}
    assert fila["caja"] is None
    assert documento["formato"] == "xls"


def test_lee_xlsx_con_otro_encabezado(tmp_path):
    libro_nuevo = openpyxl.Workbook()
    for fila in (
        ["PRESUPUESTO"],
        ["Nº", "PARTIDAS", "UNIDAD", "CANTIDAD", "PRECIO", "TOTAL"],
        ["2.4.-", "FUNDACIONES", None, 0, 0, 0],
        ["2.4.1.-", "EMPLANTILLADO", "M3", None, 0, 0],
        ["3.1-", "TABIQUERÍA DE MADERA", "M2", 12.5, 0, 0],
    ):
        libro_nuevo.active.append(fila)
    libro_nuevo.save(tmp_path / "itemizado.xlsx")
    documento, partidas = itemizado.leer(tmp_path / "itemizado.xlsx")
    assert [(p.item, p.nombre, p.unidad, p.cantidad) for p in partidas] == [
        ("2.4", "FUNDACIONES", "", None),
        ("2.4.1", "EMPLANTILLADO", "M3", None),
        ("3.1", "TABIQUERÍA DE MADERA", "M2", 12.5),
    ]
    assert partidas[0].es_titulo and not partidas[2].es_titulo
    assert documento["formato"] == "xlsx"
    assert all(p.linea in documento["paginas"][0]["texto"] for p in partidas)


def test_numero_de_partida_con_guion_y_vacio():
    assert itemizado._item("10.10-.") == "10.10"
    assert itemizado._item(None) == ""


@pytest.mark.parametrize(
    "encabezado",
    [[None, "DESCRIPCIÓN", "UNIDAD", "CANTIDAD"], ["DESCRIPCIÓN", None, "UNIDAD", "CANTIDAD"]],
)
def test_numeracion_sin_rotulo(tmp_path, encabezado):
    libro_nuevo = openpyxl.Workbook()
    for fila in (
        [None, "UBICACIÓN: CALLE 1", None, None],
        encabezado,
        ["A", "OBRAS CIVILES", None, None],
        ["1.01.01", "Despeje del terreno", "m3", 289.77],
        ["1.01.02", "Remoción de árboles", "gl", 1],
    ):
        libro_nuevo.active.append(fila)
    libro_nuevo.save(tmp_path / "presupuesto.xlsx")
    _, partidas = itemizado.leer(tmp_path / "presupuesto.xlsx")
    assert [(p.item, p.nombre) for p in partidas] == [
        ("1.01.01", "Despeje del terreno"),
        ("1.01.02", "Remoción de árboles"),
    ]
