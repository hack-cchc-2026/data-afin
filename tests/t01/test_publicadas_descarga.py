import json

import httpx
import pytest
from tenacity import wait_none

from licitaciones_mpub.ingesta.publicadas import descarga


@pytest.fixture(autouse=True)
def _sin_esperas(monkeypatch):
    monkeypatch.setattr(descarga._bajar.retry, "wait", wait_none())


def cliente(manejador) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(manejador))


def sirve(contenido: bytes, cabeceras: dict | None = None):
    def manejador(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=contenido, headers=cabeceras or {})

    return manejador


def archivos(carpeta) -> list[str]:
    return sorted(p.name for p in carpeta.iterdir())


def test_primera_descarga_guarda_archivo_y_estado(raiz_datos_tmp):
    d = descarga.descargar_publicadas(cliente(sirve(b"contenido-1")))
    assert (d.cambio, d.descargado, d.tamano) == (True, True, 11)
    assert d.ruta.read_bytes() == b"contenido-1"
    assert d.ruta.parent == raiz_datos_tmp.resolve() / "raw" / "_publicadas"
    estado = json.loads((d.ruta.parent / "descarga.json").read_text(encoding="utf-8"))
    assert estado["sha256"] == d.sha256
    assert archivos(d.ruta.parent) == ["Licitacion_Publicada.zip", "descarga.json"]


def test_mismo_contenido_no_es_cambio_ni_reescribe(raiz_datos_tmp):
    c = cliente(sirve(b"igual"))
    primera = descarga.descargar_publicadas(c)
    mtime = primera.ruta.stat().st_mtime_ns
    segunda = descarga.descargar_publicadas(c)
    assert (segunda.cambio, segunda.descargado) == (False, True)
    assert segunda.ruta.stat().st_mtime_ns == mtime
    assert archivos(segunda.ruta.parent) == [
        "Licitacion_Publicada.zip",
        "descarga.json",
    ]
    estado = descarga.leer_estado()
    assert estado["ultimo_cambio"] == primera.momento.isoformat()
    assert estado["ultima_revision"] == segunda.momento.isoformat()


def test_contenido_distinto_reemplaza_el_archivo(raiz_datos_tmp):
    descarga.descargar_publicadas(cliente(sirve(b"viejo")))
    d = descarga.descargar_publicadas(cliente(sirve(b"nuevo")))
    assert d.cambio is True
    assert d.ruta.read_bytes() == b"nuevo"


def test_con_etag_la_segunda_solicitud_es_condicional(raiz_datos_tmp):
    vistas = []

    def manejador(request: httpx.Request) -> httpx.Response:
        vistas.append(request.headers.get("if-none-match"))
        if request.headers.get("if-none-match") == '"v1"':
            return httpx.Response(304)
        return httpx.Response(200, content=b"datos", headers={"ETag": '"v1"'})

    c = cliente(manejador)
    primera = descarga.descargar_publicadas(c)
    segunda = descarga.descargar_publicadas(c)
    assert vistas == [None, '"v1"']
    assert (segunda.cambio, segunda.descargado) == (False, False)
    assert segunda.sha256 == primera.sha256


def test_reintenta_ante_error_del_servidor(raiz_datos_tmp):
    respuestas = iter([httpx.Response(503), httpx.Response(200, content=b"ok")])
    d = descarga.descargar_publicadas(cliente(lambda request: next(respuestas)))
    assert d.ruta.read_bytes() == b"ok"


def test_error_del_cliente_no_reintenta_ni_deja_restos(raiz_datos_tmp):
    llamadas = []

    def manejador(request: httpx.Request) -> httpx.Response:
        llamadas.append(1)
        return httpx.Response(404)

    with pytest.raises(httpx.HTTPStatusError):
        descarga.descargar_publicadas(cliente(manejador))
    assert len(llamadas) == 1
    assert archivos(descarga.dir_publicadas()) == []


def test_falla_de_red_agota_reintentos_sin_dejar_restos(raiz_datos_tmp):
    llamadas = []

    def manejador(request: httpx.Request) -> httpx.Response:
        llamadas.append(1)
        raise httpx.ConnectError("sin red")

    with pytest.raises(httpx.ConnectError):
        descarga.descargar_publicadas(cliente(manejador))
    assert len(llamadas) == 4
    assert archivos(descarga.dir_publicadas()) == []
