import zipfile
from datetime import datetime

import polars as pl
import pytest

from licitaciones_mpub.ingesta.publicadas import (
    FormatoInesperado,
    leer_listado,
    licitaciones,
)
from licitaciones_mpub.ingesta.publicadas.lectura import COLUMNAS

TITULO = (
    "Textbox69,ReportTitle\r\n"
    'Listado de Licitaciones Publicadas al 19/12/2026 07:00," 2  Publicaciones"\r\n'
    "\r\n"
)
ENCABEZADO = ",".join(COLUMNAS) + "\r\n"
FILAS = (
    # licitación de construcción con dos ítems y una descripción con salto de línea y comas
    '100-1-LP26,Licitación Pública,OBRA ESCUELA,"Construcción de escuela,\r\ncon patio",'
    "MUNICIPALIDAD X,Región de Valparaíso ,18/12/2026 23:56:12,29/12/2026 15:30:00,"
    "Obra gruesa,72131601,Global,1,Construcción de edificios,"
    "Servicios de construcción y mantenimiento,Construcción de edificios en general,Obras\r\n"
    '100-1-LP26,Licitación Pública,OBRA ESCUELA,"Construcción de escuela,\r\ncon patio",'
    "MUNICIPALIDAD X,Región de Valparaíso ,18/12/2026 23:56:12,29/12/2026 15:30:00,"
    "Terminaciones,72131602,Global,2,Terminaciones,"
    "Servicios de construcción y mantenimiento,Construcción de edificios en general,Obras\r\n"
    # licitación sin fecha de cierre y con cantidad no numérica
    "200-2-LE26,Licitación Pública,SEGUROS,Seguros de flota,SERVICIO Y,Región del Biobío ,"
    "18/12/2026 10:00:00,,Seguro,84131503,Unidad,n/d,Seguro de automóviles,"
    "Servicios financieros,Seguros y jubilación,Seguros\r\n"
    # fila final vacía, como trae el archivo real
    ",,,,,,,,,,,,,,,\r\n"
)


def crear_zip(ruta, csv: str | None, extra: dict | None = None):
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("Licitacion_Publicada.xlsx", b"no se lee")
        if csv is not None:
            z.writestr(
                "Licitacion_Publicada.csv", b"\xef\xbb\xbf" + csv.encode("utf-8")
            )
        for nombre, datos in (extra or {}).items():
            z.writestr(nombre, datos)
    return ruta


@pytest.fixture
def listado(tmp_path):
    return leer_listado(crear_zip(tmp_path / "l.zip", TITULO + ENCABEZADO + FILAS))


def test_lee_titulo_y_descarta_la_fila_vacia(listado):
    assert listado.fecha_listado == datetime(2026, 12, 19, 7, 0)
    assert listado.publicaciones_declaradas == 2
    assert listado.items.height == 3
    assert listado.n_licitaciones == listado.publicaciones_declaradas
    assert listado.items.columns == list(COLUMNAS.values())


def test_tipos_y_limpieza(listado):
    items = listado.items
    assert items.schema["fecha_publicacion"] == pl.Datetime
    assert items["fecha_publicacion"][0] == datetime(2026, 12, 18, 23, 56, 12)
    assert items["fecha_cierre"].to_list()[2] is None
    assert items["cantidad"].to_list() == [1.0, 2.0, None]
    assert items["region"][0] == "Región de Valparaíso"
    assert items["descripcion"][0] == "Construcción de escuela,\r\ncon patio"
    assert items["codigo_producto"][0] == "72131601"


def test_una_fila_por_licitacion(listado):
    lic = licitaciones(listado.items)
    assert lic["codigo"].to_list() == ["100-1-LP26", "200-2-LE26"]
    assert lic["n_items"].to_list() == [2, 1]
    assert lic["rubros_1"].to_list()[0] == ["Servicios de construcción y mantenimiento"]
    assert lic["organismo"].to_list() == ["MUNICIPALIDAD X", "SERVICIO Y"]


def test_miles_con_coma_en_el_total_declarado(tmp_path):
    titulo = TITULO.replace(" 2  Publicaciones", " 4,104  Publicaciones")
    ruta = crear_zip(tmp_path / "l.zip", titulo + ENCABEZADO + FILAS)
    assert leer_listado(ruta).publicaciones_declaradas == 4104


def test_tabla_sin_titulo_previo(tmp_path):
    ruta = crear_zip(tmp_path / "l.zip", ENCABEZADO + FILAS)
    listado = leer_listado(ruta)
    assert listado.items.height == 3
    assert listado.fecha_listado is None
    assert listado.publicaciones_declaradas is None


def test_zip_sin_csv_es_formato_inesperado(tmp_path):
    with pytest.raises(FormatoInesperado, match="no trae un .csv"):
        leer_listado(crear_zip(tmp_path / "l.zip", None))


def test_sin_encabezado_conocido_es_formato_inesperado(tmp_path):
    with pytest.raises(FormatoInesperado, match="encabezado"):
        leer_listado(crear_zip(tmp_path / "l.zip", TITULO + "a,b,c\r\n1,2,3\r\n"))


def test_columna_faltante_es_formato_inesperado(tmp_path):
    encabezado = ENCABEZADO.replace(",Level3", "")
    fila = "100-1-LP26" + "," * (len(COLUMNAS) - 2) + "\r\n"
    with pytest.raises(FormatoInesperado, match="Level3"):
        leer_listado(crear_zip(tmp_path / "l.zip", TITULO + encabezado + fila))
