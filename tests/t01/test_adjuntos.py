import zipfile
from datetime import datetime

import polars as pl

from licitaciones_mpub.config import escribir_atomico
from licitaciones_mpub.ingesta.adjuntos import (
    dir_adjuntos,
    leer_documentos,
    pendientes,
    registrar_adjuntos,
    ruta_documentos,
)
from licitaciones_mpub.ingesta.ficha import ruta_json
from licitaciones_mpub.ingesta.seleccion import RUBROS_CONSTRUCCION, seleccionar

CODIGO = "100-1-LP26"


def test_sin_carpeta_no_hay_documentos(raiz_datos_tmp):
    assert registrar_adjuntos(CODIGO) == ([], [])
    assert leer_documentos(CODIGO) == []


def test_registra_por_contenido_y_omite_duplicados_y_ocultos(raiz_datos_tmp):
    carpeta = dir_adjuntos(CODIGO)
    escribir_atomico(carpeta / "bases.pdf", b"bases")
    escribir_atomico(carpeta / "copia de bases.pdf", b"bases")
    escribir_atomico(carpeta / "sub" / "eett.docx", b"eett")
    escribir_atomico(carpeta / ".oculto", b"x")

    documentos, advertencias = registrar_adjuntos(CODIGO)
    assert advertencias == []
    assert sorted(d.nombre_archivo for d in documentos) == [
        "bases.pdf",
        "sub/eett.docx",
    ]
    assert all(
        d.codigo_licitacion == CODIGO and len(d.sha256) == 64 for d in documentos
    )
    assert leer_documentos(CODIGO) == documentos
    assert ruta_documentos(CODIGO).is_file()


def test_extrae_zip_una_sola_vez(raiz_datos_tmp):
    carpeta = dir_adjuntos(CODIGO)
    carpeta.mkdir(parents=True)
    with zipfile.ZipFile(carpeta / "todo.zip", "w") as z:
        z.writestr("planos/planta.pdf", b"planta")
        z.writestr("presupuesto.xlsx", b"presupuesto")

    documentos, advertencias = registrar_adjuntos(CODIGO)
    nombres = sorted(d.nombre_archivo for d in documentos)
    assert advertencias == []
    assert nombres == [
        "todo.zip",
        "todo.zip.extraido/planos/planta.pdf",
        "todo.zip.extraido/presupuesto.xlsx",
    ]
    # registrar de nuevo no duplica ni vuelve a extraer
    assert sorted(d.nombre_archivo for d in registrar_adjuntos(CODIGO)[0]) == nombres


def test_zip_con_ruta_que_sale_de_la_carpeta_no_se_extrae(raiz_datos_tmp):
    carpeta = dir_adjuntos(CODIGO)
    carpeta.mkdir(parents=True)
    with zipfile.ZipFile(carpeta / "malo.zip", "w") as z:
        z.writestr("../../fuera.txt", b"x")
    escribir_atomico(carpeta / "roto.zip", b"esto no es un zip")

    documentos, advertencias = registrar_adjuntos(CODIGO)
    assert sorted(d.nombre_archivo for d in documentos) == ["malo.zip", "roto.zip"]
    assert len(advertencias) == 2
    assert not (raiz_datos_tmp / "raw" / "fuera.txt").exists()
    assert not (raiz_datos_tmp / "fuera.txt").exists()
    assert not any(carpeta.glob("*.extraido*"))


def items() -> pl.DataFrame:
    base = {
        "tipo": "LP",
        "descripcion": "d",
        "organismo": "ORG",
        "region": "Región X",
        "fecha_publicacion": datetime(2026, 12, 1),
    }
    filas = [
        {
            "codigo": "300-3-LR26",
            "nombre": "TARDE",
            "fecha_cierre": datetime(2027, 3, 1),
            "rubro_1": RUBROS_CONSTRUCCION[0],
        },
        {
            "codigo": "100-1-LP26",
            "nombre": "PRONTO",
            "fecha_cierre": datetime(2026, 12, 29),
            "rubro_1": "Otro rubro",
        },
        {
            "codigo": "100-1-LP26",
            "nombre": "PRONTO",
            "fecha_cierre": datetime(2026, 12, 29),
            "rubro_1": RUBROS_CONSTRUCCION[0],
        },
        {
            "codigo": "200-2-LE26",
            "nombre": "SEGUROS",
            "fecha_cierre": datetime(2026, 12, 20),
            "rubro_1": "Servicios financieros",
        },
        {
            "codigo": "400-4-LE26",
            "nombre": "SIN CIERRE",
            "fecha_cierre": None,
            "rubro_1": RUBROS_CONSTRUCCION[0],
        },
    ]
    return pl.DataFrame([base | f for f in filas])


def test_seleccion_filtra_por_rubro_y_ordena_por_cierre():
    sel = seleccionar(items())
    assert sel["codigo"].to_list() == ["100-1-LP26", "300-3-LR26", "400-4-LE26"]
    assert sel["n_items"].to_list() == [2, 1, 1]
    assert seleccionar(items(), rubros=["Servicios financieros"])[
        "codigo"
    ].to_list() == ["200-2-LE26"]


def test_pendientes_informa_ficha_adjuntos_y_enlace(raiz_datos_tmp):
    escribir_atomico(ruta_json("100-1-LP26"), "{}")
    escribir_atomico(dir_adjuntos("300-3-LR26") / "bases.pdf", b"x")
    escribir_atomico(dir_adjuntos("300-3-LR26") / "eett.pdf", b"y")

    tabla = pendientes(seleccionar(items()))
    assert tabla["codigo"].to_list() == ["100-1-LP26", "300-3-LR26", "400-4-LE26"]
    assert tabla["ficha"].to_list() == [True, False, False]
    assert tabla["n_adjuntos"].to_list() == [0, 2, 0]
    assert tabla["url_ficha"][0].endswith("idlicitacion=100-1-LP26")


def test_extrae_un_zip_dentro_de_otro(raiz_datos_tmp):
    import io
    import zipfile

    interno = io.BytesIO()
    with zipfile.ZipFile(interno, "w") as z:
        z.writestr("LAMINA 1.pdf", b"plano")
    externo = io.BytesIO()
    with zipfile.ZipFile(externo, "w") as z:
        z.writestr("eett.pdf", b"eett")
        z.writestr("planimetria.zip", interno.getvalue())
        z.writestr("roto.zip", b"esto no es un zip")
    escribir_atomico(dir_adjuntos(CODIGO) / "todo.zip", externo.getvalue())

    documentos, advertencias = registrar_adjuntos(CODIGO)
    nombres = [d.nombre_archivo for d in documentos]
    assert "todo.zip.extraido/planimetria.zip.extraido/LAMINA 1.pdf" in nombres
    assert len(advertencias) == 1 and "no se extrajo" in advertencias[0]
    assert registrar_adjuntos(CODIGO)[0] == documentos  # repetir no cambia nada
