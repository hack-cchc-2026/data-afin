import asyncio
import gzip
from datetime import datetime
from decimal import Decimal

import httpx
import pytest
from tenacity import wait_none

from licitaciones_mpub.ingesta import ficha as paquete
from licitaciones_mpub.ingesta.ficha import (
    DESCARGADA,
    EN_CACHE,
    ERROR,
    FichaInesperada,
    descarga,
    descargar_fichas,
    leer_ficha,
    leer_ficha_guardada,
    ruta_html,
    ruta_json,
)

CODIGO = "100-1-LP26"


def html_ficha(codigo: str = CODIGO, monto: str = "650000000") -> bytes:
    return f"""<html><body><form>
    <span id="lblNumLicitacion">{codigo}</span>
    <span id="lblFicha1">1. Características de la licitación</span>
    <span id="lblFicha1TituloNombre">Nombre de la licitación:</span>
    <span id="lblFicha1Nombre">OBRA   ESCUELA</span>
    <span id="lblFicha1TituloEstado">Estado:</span><span id="lblFicha1Estado">Publicada</span>
    <span id="lblFicha1Moneda">Peso Chileno</span>
    <a id="lnkFicha2Razon">MUNICIPALIDAD X</a>
    <span id="lblFicha3Cierre">18-01-2027 15:00:00</span>
    <span id="lblFicha3Publicacion">18-12-2026 17:46:48</span>
    <span id="lblFicha3Fin">04-01-2027 9:00:00</span>
    <span id="lblFicha3SoporteFisico">No hay información</span>
    <span id="lblFicha7MontoEstimado">{monto}</span>
    <span id="lblFicha10">10. Demandas</span>
    <input id="imgAdjuntos" type="image" onclick="open('../Attachment/ViewAttachment.aspx?enc=x')">
    <table id="grvCriterios">
      <tr><td><span id="grvCriterios_ctl02_lblNumero">1</span>
          <span id="grvCriterios_ctl02_lblNombreCriterio">Precio</span>
          <span id="grvCriterios_ctl02_lblPonderacion">50%</span></td></tr>
      <tr><td><span id="grvCriterios_ctl03_lblNumero">2</span>
          <span id="grvCriterios_ctl03_lblNombreCriterio">TÉCNICOS</span>
          <span id="grvCriterios_ctl03_lblPonderacion">50%</span></td></tr>
    </table>
    <table id="grvAdministrativo">
      <tr><td><span id="grvAdministrativo_ctl02_lblDescripcion">Anexo N°1 (Obligatorio)</span>
          <input id="grvAdministrativo_ctl02_grvDescargar" type="image"></td></tr>
      <tr><td><span id="grvAdministrativo_ctl03_lblDescripcion">Antecedentes legales</span></td></tr>
    </table>
    <script>var x = "<span id='lblFicha1Falso'>no</span>";</script>
    </form></body></html>""".encode()


def test_lee_datos_tipados():
    f = leer_ficha(html_ficha(), CODIGO)
    lic = f.licitacion
    assert (lic.codigo, lic.nombre, lic.organismo) == (
        CODIGO,
        "OBRA ESCUELA",
        "MUNICIPALIDAD X",
    )
    assert lic.estado == "Publicada"
    assert lic.fecha_cierre_ofertas == datetime(2027, 1, 18, 15, 0)
    assert lic.fecha_publicacion == datetime(2026, 12, 18, 17, 46, 48)
    assert lic.fecha_cierre_consultas == datetime(2027, 1, 4, 9, 0)
    assert lic.monto_estimado == Decimal(650000000)
    assert lic.url.endswith(f"idlicitacion={CODIGO}")
    assert f.tiene_adjuntos is True
    assert len(f.sha256_html) == 64


def test_campos_etiquetas_y_valores_sin_dato():
    f = leer_ficha(html_ficha(), CODIGO)
    assert f.campos["Ficha1Estado"] == "Publicada"
    assert f.etiquetas["Ficha1Estado"] == "Estado"
    assert "Ficha3SoporteFisico" not in f.campos  # «No hay información» no es un dato
    assert not any(k.startswith("Ficha10") or k == "Ficha1" for k in f.campos)


def test_grillas_por_fila_y_marca_de_anexo():
    f = leer_ficha(html_ficha(), CODIGO)
    assert f.grillas["grvCriterios"] == [
        {"Numero": "1", "NombreCriterio": "Precio", "Ponderacion": "50%"},
        {"Numero": "2", "NombreCriterio": "TÉCNICOS", "Ponderacion": "50%"},
    ]
    assert f.grillas["grvAdministrativo"] == [
        {"Descripcion": "Anexo N°1 (Obligatorio)", "tiene_anexo": "1"},
        {"Descripcion": "Antecedentes legales"},
    ]


def test_monto_no_numerico_queda_vacio():
    assert (
        leer_ficha(html_ficha(monto="Reservado"), CODIGO).licitacion.monto_estimado
        is None
    )


def test_pagina_de_otra_licitacion_o_sin_ficha_falla():
    with pytest.raises(FichaInesperada):
        leer_ficha(html_ficha("999-9-LP26"), CODIGO)
    with pytest.raises(FichaInesperada):
        leer_ficha(
            b"<html><body>En estos momentos no podemos atender</body></html>", CODIGO
        )


# --- descarga ---


@pytest.fixture(autouse=True)
def _sin_esperas(monkeypatch):
    monkeypatch.setattr(descarga._pedir.retry, "wait", wait_none())


def bajar(manejador, codigos, **kw):
    async def correr():
        async with httpx.AsyncClient(transport=httpx.MockTransport(manejador)) as c:
            return await descargar_fichas(codigos, cliente=c, pausa=0, **kw)

    return asyncio.run(correr())


def test_descarga_guarda_html_comprimido_y_json(raiz_datos_tmp):
    pedidos = []

    def manejador(request):
        codigo = request.url.params["idlicitacion"]
        pedidos.append(codigo)
        return httpx.Response(200, content=html_ficha(codigo))

    codigos = ["100-1-LP26", "200-2-LE26", "300-3-LR26"]
    resultados = bajar(manejador, codigos)
    assert [(r.codigo, r.estado) for r in resultados] == [
        (c, DESCARGADA) for c in codigos
    ]
    assert sorted(pedidos) == codigos
    assert gzip.decompress(ruta_html("200-2-LE26").read_bytes()) == html_ficha(
        "200-2-LE26"
    )
    assert leer_ficha_guardada("300-3-LR26").licitacion.codigo == "300-3-LR26"

    # segunda pasada: nada se vuelve a pedir
    pedidos.clear()
    assert {r.estado for r in bajar(manejador, codigos)} == {EN_CACHE}
    assert pedidos == []
    # salvo que se pida refrescar
    assert {r.estado for r in bajar(manejador, codigos, refrescar=True)} == {DESCARGADA}
    assert len(pedidos) == 3


def test_respeta_el_maximo_de_solicitudes_simultaneas(raiz_datos_tmp):
    activas = maximo = 0

    async def manejador(request):
        nonlocal activas, maximo
        activas += 1
        maximo = max(maximo, activas)
        await asyncio.sleep(0.01)
        activas -= 1
        return httpx.Response(
            200, content=html_ficha(request.url.params["idlicitacion"])
        )

    codigos = [f"{n}-1-LP26" for n in range(100, 112)]
    resultados = bajar(manejador, codigos, concurrencia=3)
    assert {r.estado for r in resultados} == {DESCARGADA}
    assert maximo == 3


def test_un_error_no_detiene_a_las_demas_ni_deja_archivos(raiz_datos_tmp):
    def manejador(request):
        codigo = request.url.params["idlicitacion"]
        if codigo == "200-2-LE26":
            return httpx.Response(404)
        if codigo == "300-3-LR26":
            return httpx.Response(200, content=b"<html>no podemos atender</html>")
        return httpx.Response(200, content=html_ficha(codigo))

    r = {
        x.codigo: x
        for x in bajar(manejador, ["100-1-LP26", "200-2-LE26", "300-3-LR26"])
    }
    assert r["100-1-LP26"].estado == DESCARGADA
    assert r["200-2-LE26"].estado == ERROR and "404" in r["200-2-LE26"].detalle
    assert r["300-3-LR26"].estado == ERROR
    assert not ruta_html("200-2-LE26").exists() and not ruta_json("300-3-LR26").exists()


@pytest.mark.parametrize("estado", [403, 429])
def test_ante_un_rechazo_deja_de_pedir(raiz_datos_tmp, estado):
    pedidos = []

    def manejador(request):
        codigo = request.url.params["idlicitacion"]
        pedidos.append(codigo)
        if len(pedidos) >= 3:
            return httpx.Response(estado)
        return httpx.Response(200, content=html_ficha(codigo))

    codigos = [f"{n}-1-LP26" for n in range(100, 110)]
    resultados = bajar(manejador, codigos, concurrencia=1)
    assert [r.estado for r in resultados] == (
        [DESCARGADA, DESCARGADA, paquete.RECHAZADA] + [paquete.OMITIDA] * 7
    )
    assert len(pedidos) == 3  # tras el rechazo no se pide nada más
    assert not ruta_html(codigos[2]).exists()


def test_reintenta_ante_error_del_servidor(raiz_datos_tmp):
    respuestas = iter([httpx.Response(503), httpx.Response(200, content=html_ficha())])
    assert bajar(lambda request: next(respuestas), [CODIGO])[0].estado == DESCARGADA


def test_el_paquete_exporta_lo_necesario():
    assert set(paquete.__all__) >= {"descargar_fichas", "leer_ficha", "Ficha"}
