import json
import os
import threading
import urllib.error
import urllib.request
import zipfile

import polars as pl
import pytest

from licitaciones_mpub.ingesta.adjuntos import dir_adjuntos, leer_documentos
from licitaciones_mpub.ingesta.asistida import Sesion, crear_servidor, zips_nuevos

CODIGO = "100-1-LP26"
OTRO = "200-2-LP26"


def tabla() -> pl.DataFrame:
    return pl.DataFrame(
        {
            "codigo": [CODIGO, OTRO],
            "nombre": ["SEDE SOCIAL", "ESCUELA"],
            "organismo": ["MUNI A", "MUNI B"],
            "fecha_cierre": ["2027-01-05 10:05:00", None],
        }
    )


def dejar_zip(carpeta, nombre="Licitaciones_20261219100558.zip", momento=1000.0):
    ruta = carpeta / nombre
    with zipfile.ZipFile(ruta, "w") as z:
        z.writestr("1-EETT.pdf", b"eett")
        z.writestr("2-Planos.pdf", b"planos")
    os.utime(ruta, (momento, momento))
    return ruta


@pytest.fixture
def descargas(tmp_path):
    carpeta = tmp_path / "Descargas"
    carpeta.mkdir()
    return carpeta


def test_solo_toma_zip_de_adjuntos_nuevos_y_completos(descargas):
    dejar_zip(descargas, momento=1000.0)
    dejar_zip(descargas, "Licitaciones_20261219100700 (1).zip", momento=1010.0)
    dejar_zip(descargas, "otra_cosa.zip", momento=1010.0)
    (descargas / "Licitaciones_20261219100800.zip.crdownload").write_bytes(b"a medias")

    nombres = [r.name for r in zips_nuevos(descargas, desde=900.0, ahora=1100.0)]
    assert nombres == [
        "Licitaciones_20261219100558.zip",
        "Licitaciones_20261219100700 (1).zip",
    ]
    assert zips_nuevos(descargas, desde=1005.0, ahora=1100.0)[0].name.endswith(
        "(1).zip"
    )
    assert zips_nuevos(descargas, desde=900.0, ahora=1010.5) == [
        descargas / "Licitaciones_20261219100558.zip"
    ]  # el más reciente aún no reposa


def test_sin_licitacion_abierta_no_toca_las_descargas(raiz_datos_tmp, descargas):
    ruta = dejar_zip(descargas)
    sesion = Sesion.desde_tabla(tabla(), descargas)
    assert sesion.revisar_descargas(ahora=2000.0) == []
    assert ruta.exists()


def test_asigna_el_zip_a_la_licitacion_abierta_y_lo_registra(raiz_datos_tmp, descargas):
    sesion = Sesion.desde_tabla(tabla(), descargas)
    viejo = dejar_zip(descargas, "Licitaciones_20200101000000.zip", momento=500.0)
    assert sesion.abrir(CODIGO, ahora=900.0).endswith(f"idlicitacion={CODIGO}")
    dejar_zip(descargas, momento=1000.0)

    (evento,) = sesion.revisar_descargas(ahora=1100.0)
    assert (evento["codigo"], evento["documentos"]) == (CODIGO, 3)
    assert viejo.exists()  # anterior a la apertura: no es de esta licitación
    assert not (descargas / "Licitaciones_20261219100558.zip").exists()
    assert (dir_adjuntos(CODIGO) / "Licitaciones_20261219100558.zip").is_file()
    assert len(leer_documentos(CODIGO)) == 3
    assert leer_documentos(OTRO) == []

    estado = {f["codigo"]: f for f in sesion.estado()["licitaciones"]}
    assert estado[CODIGO]["situacion"] == "registrada"
    assert estado[CODIGO]["tipos"] == {"pdf": 2, "zip": 1}
    assert estado[OTRO]["situacion"] == "pendiente"
    assert sesion.revisar_descargas(ahora=1200.0) == []  # no se recoge dos veces


def test_abrir_una_licitacion_fuera_de_la_lista_falla(descargas):
    with pytest.raises(KeyError):
        Sesion.desde_tabla(tabla(), descargas).abrir("999-9-LP26")


def test_con_la_ficha_guardada_abre_directo_la_pagina_de_adjuntos(
    raiz_datos_tmp, descargas
):
    import gzip

    from licitaciones_mpub.ingesta.ficha.descarga import ruta_html

    html = (
        '<html><body><input type="image" id="imgAdjuntos" '
        "onclick=\"open('../Attachment/ViewAttachment.aspx?enc=AbC%2f1','MP');return false;\">"
        "</body></html>"
    )
    ruta = ruta_html(CODIGO)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(gzip.compress(html.encode()))

    sesion = Sesion.desde_tabla(tabla(), descargas)
    assert sesion.abrir(CODIGO) == (
        "https://www.mercadopublico.cl/Procurement/Modules/Attachment/"
        "ViewAttachment.aspx?enc=AbC%2f1"
    )
    assert sesion.abrir(OTRO).endswith(
        f"idlicitacion={OTRO}"
    )  # sin ficha: va a la ficha


def zip_en_memoria() -> bytes:
    import io

    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w") as z:
        z.writestr("1-EETT.pdf", b"eett")
    return memoria.getvalue()


def test_sin_carpeta_de_descargas_no_vigila_y_recibe_por_subida(raiz_datos_tmp):
    sesion = Sesion.desde_tabla(tabla())
    sesion.abrir(CODIGO)
    assert sesion.revisar_descargas() == []
    assert sesion.estado()["vigila_descargas"] is False

    evento = sesion.subir(OTRO, zip_en_memoria())
    assert (evento["codigo"], evento["documentos"]) == (OTRO, 2)
    assert len(leer_documentos(OTRO)) == 2 and leer_documentos(CODIGO) == []
    with pytest.raises(KeyError):
        sesion.subir("999-9-LP26", zip_en_memoria())
    with pytest.raises(ValueError, match="no es un ZIP"):
        sesion.subir(OTRO, b"no soy un zip")


def test_el_servidor_recibe_un_zip_y_rechaza_lo_demas(servidor):
    base, _ = servidor

    def subir(codigo, datos, tipo="application/zip"):
        req = urllib.request.Request(
            f"{base}/api/subir?codigo={codigo}",
            data=datos,
            headers={"Content-Type": tipo},
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    estado, datos = subir(CODIGO, zip_en_memoria())
    assert estado == 200 and datos["documentos"] == 2
    assert subir("999-9-LP26", zip_en_memoria())[0] == 404
    assert subir(CODIGO, b"no soy un zip")[0] == 400
    assert subir(CODIGO, zip_en_memoria(), "multipart/form-data")[0] == 400


# --- servidor ---


@pytest.fixture
def servidor(raiz_datos_tmp, descargas):
    sesion = Sesion.desde_tabla(tabla(), descargas)
    srv = crear_servidor(sesion, puerto=0)
    hilo = threading.Thread(target=srv.serve_forever, daemon=True)
    hilo.start()
    yield f"http://127.0.0.1:{srv.server_port}", sesion
    srv.shutdown()
    srv.server_close()


def pedir(url, datos=None, cabeceras=None):
    cuerpo = json.dumps(datos).encode() if datos is not None else None
    cab = {"Content-Type": "application/json"} if datos is not None else {}
    req = urllib.request.Request(url, data=cuerpo, headers=cab | (cabeceras or {}))
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def test_pagina_y_estado(servidor):
    base, _ = servidor
    estado, html = pedir(base + "/")
    assert estado == 200 and "Descarga asistida" in html.decode()
    estado, cuerpo = pedir(base + "/api/estado")
    datos = json.loads(cuerpo)
    assert estado == 200 and datos["activa"] is None
    assert [f["codigo"] for f in datos["licitaciones"]] == [CODIGO, OTRO]


def test_abrir_devuelve_la_ficha_y_marca_la_activa(servidor):
    base, sesion = servidor
    estado, cuerpo = pedir(base + "/api/abrir", {"codigo": OTRO})
    assert estado == 200
    assert json.loads(cuerpo)["url"].endswith(f"idlicitacion={OTRO}")
    assert sesion.activa == OTRO
    assert pedir(base + "/api/abrir", {"codigo": "999-9-LP26"})[0] == 404


def test_rechaza_otro_host_y_pedidos_que_no_son_json(servidor):
    base, sesion = servidor
    assert pedir(base + "/api/estado", cabeceras={"Host": "malo.example"})[0] == 403
    req = urllib.request.Request(
        base + "/api/abrir",
        data=b"codigo=" + CODIGO.encode(),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(req, timeout=5)
    assert e.value.code == 400
    assert sesion.activa is None
