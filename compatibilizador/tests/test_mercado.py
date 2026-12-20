import os
import time
from datetime import UTC, datetime

import httpx
import pytest
from test_recepcion import armar_zip
from test_servidor import esperar, levantar

from compatibilizador import extraccion, mercado, recepcion, servidor

OBRAS = "Servicios de construcción y mantenimiento"
CIVILES = "Construcción de obras civiles e infraestructuras"
CAMPOS = (
    "Textbox36,TipoLC,Textbox37,Textbox38,Textbox39,citName,Textbox40,FechaCierre1,"
    "rbiDescription,rbiGoodAndService,Unidad_de_Medida,Cantidad,ProductoName,Level1,Level2,Level3"
)
ORDEN = {"Content-Type": "application/json"}


def fila(
    codigo, nombre, rubro=OBRAS, cierre="31/12/2099 15:00:00", region="Los Lagos", tres=CIVILES
):
    return f"{codigo},LP,{nombre},x,Municipio,{region},,{cierre},i,1,UN,1,p,{rubro},n2,{tres}"


def listado(*filas):
    cabeza = 'a,b\nListado de Licitaciones Publicadas al 19/12/2026 07:00," 9"\n\n'
    return armar_zip({"lista.csv": "\ufeff" + cabeza + "\n".join([CAMPOS, *filas]) + "\n"})


def pagina(codigo="10-1-LP26", adjuntos="../Attachment/ViewAttachment.aspx?enc=a%2bb"):
    return (
        f'<span id="lblNumLicitacion">{codigo}</span>'
        '<span id="lblFicha1Nombre">Sede &amp; patio</span>'
        '<a id="lnkFicha2Razon">Municipio</a><span id="lblFicha3Cierre">05-01-2099 15:00:00</span>'
        '<span id="lblFicha7NombreResponsablePago">Juana Pérez</span>'
        f'<input type="image" id="imgAdjuntos" onclick="open(&#39;{adjuntos}&#39;,&#39;x&#39;);" />'
    )


def sitio(filas, pedidos=None, estado=200, ficha=None):
    def responder(pedido):
        if pedidos is not None:
            pedidos.append(pedido.url.path)
        if pedido.url.path.endswith("att.ashx"):
            return httpx.Response(estado, content=listado(*filas))
        return httpx.Response(estado, text=ficha or pagina(pedido.url.params["idlicitacion"]))

    return mercado.Mercado(httpx.Client(transport=httpx.MockTransport(responder)))


@pytest.fixture(autouse=True)
def datos(tmp_path, monkeypatch):
    monkeypatch.setenv("LICITACIONES_DATA", str(tmp_path / "datos"))
    monkeypatch.delenv(mercado.VAR_DESCARGAS, raising=False)


def test_solo_llegan_obras_de_construccion_abiertas():
    m = sitio(
        [
            fila("10-1-LP26", "Construcción sede social"),
            fila("10-2-LP26", "Reposición veredas calle Prat"),
            fila("10-3-LP26", "Equipo de rayos", rubro="Equipamiento y suministros médicos"),
            fila("10-4-LP26", "Actualización de PLADECO 2027"),
            fila("10-5-LP26", "Diseño de escuela rural"),
            fila("10-6-LP26", "Diseño y ejecución piscina escuela"),
            fila("10-7-LP26", "Construcción posta", cierre="01/01/2020 10:00:00"),
            fila("10-8-LP26", "Sanitización de escuela", tres="Control de plagas"),
            fila("10-9-O126", "Ampliación liceo", rubro="Obras MINVU"),
        ]
    )
    r = m.buscar()
    assert [x["codigo"] for x in r["licitaciones"]] == [
        "10-1-LP26",
        "10-9-O126",
        "10-6-LP26",
        "10-2-LP26",
    ]
    assert (r["publicadas"], r["construccion"], r["fecha"]) == (9, 4, "2026-12-19T07:00")


def test_busca_sin_tildes_por_palabras_y_region():
    m = sitio(
        [
            fila("10-1-LP26", "Construcción sede social"),
            fila("10-2-LP26", "Construcción sede vecinal", region="Biobío"),
        ]
    )
    assert m.buscar("CONSTRUCCION social")["halladas"] == 1
    assert m.buscar(region="Biobío")["licitaciones"][0]["codigo"] == "10-2-LP26"


def test_el_listado_y_la_ficha_se_piden_una_vez():
    pedidos = []
    m = sitio([fila("10-1-LP26", "Construcción sede")], pedidos)
    for _ in range(2):
        m.buscar()
        ficha = m.ficha("10-1-LP26")
    assert len(pedidos) == 2
    assert ficha["nombre"] == "Sede & patio"
    assert ficha["cierre"] == "2099-01-05T15:00"
    assert ficha["url_adjuntos"].endswith("/RFB/../Attachment/ViewAttachment.aspx?enc=a%2bb") or (
        ficha["url_adjuntos"]
        == "https://www.mercadopublico.cl/Procurement/Modules/Attachment/ViewAttachment.aspx?enc=a%2bb"
    )
    assert "Juana" not in str(ficha)


def test_no_abre_una_licitacion_de_otro_rubro():
    m = sitio([fila("10-3-LP26", "Equipo de rayos", rubro="Equipamiento y suministros médicos")])
    for codigo in ("10-3-LP26", "../../x", ""):
        with pytest.raises(mercado.NoEsConstruccion):
            m.ficha(codigo)


def test_un_enlace_de_adjuntos_a_otro_sitio_no_se_usa():
    ajeno = pagina(adjuntos="https://malo.example/x")
    assert mercado.leer_ficha(ajeno, "10-1-LP26")["url_adjuntos"] is None


def test_un_rechazo_se_explica_y_no_se_insiste():
    pedidos = []
    with pytest.raises(mercado.SinRespuesta, match="exceso de pedidos"):
        sitio([], pedidos, estado=403).buscar()
    assert len(pedidos) == 1


def test_tras_una_falla_no_se_vuelve_a_pedir_de_inmediato(monkeypatch):
    pedidos = []
    m = sitio([], pedidos, estado=403)
    for _ in range(3):  # buscar es abierto: nadie puede usarlo para insistirle al sitio
        with pytest.raises(mercado.SinRespuesta):
            m.listado()
    assert len(pedidos) == 1
    monkeypatch.setattr(mercado, "PAUSA_TRAS_FALLA", 0)
    with pytest.raises(mercado.SinRespuesta):
        m.listado()
    assert len(pedidos) == 2


def test_espera_recoge_solo_lo_descargado_despues(tmp_path):
    inicio = time.time() - 100
    e = mercado.Espera({"codigo": "x"}, tmp_path, desde=inicio)

    def dejar(nombre, cuando, datos=None):
        ruta = tmp_path / nombre
        ruta.write_bytes(datos or armar_zip({"a.txt": "x"}))
        os.utime(ruta, (cuando, cuando))

    dejar("Licitaciones_1.zip", inicio - 50)
    dejar("fotos.zip", inicio + 10)
    dejar("Licitaciones_2.zip", inicio + 10, b"a medias")
    e.mirar(inicio + 20)
    assert not e.zips
    dejar("Licitaciones_3 (1).zip", inicio + 10)
    e.mirar(inicio + 20)
    assert list(e.zips) == ["Licitaciones_3 (1).zip"]
    assert not e.lista(inicio + 30)
    dejar("Licitaciones_4.zip", inicio + 40)
    e.mirar(inicio + 50)
    assert not e.lista(inicio + 80)  # la segunda tanda reinicia la espera
    assert e.falta() == ["especificaciones", "planos", "presupuesto"]
    assert not e.lista(inicio + 50 + mercado.QUIETUD)  # falta lo necesario: espera más
    assert e.lista(inicio + 50 + mercado.QUIETUD_LARGA)
    completa = armar_zip({"EETT.pdf": "x", "PLANIMETRÍA.pdf": "x", "PPTO sede.xlsx": "x"})
    dejar("Licitaciones_5.zip", inicio + 60, completa)
    assert [r.name for r in e.mirar(inicio + 70)] == ["Licitaciones_5.zip"]
    assert e.falta() == [] and e.lista(inicio + 70 + mercado.QUIETUD)
    assert (tmp_path / "Licitaciones_4.zip").exists()


def test_del_listado_a_la_revision_sin_tocar_nada_mas(tmp_path, monkeypatch):
    descargas = tmp_path / "descargas"
    descargas.mkdir()
    monkeypatch.setenv(mercado.VAR_DESCARGAS, str(descargas))
    monkeypatch.setattr(mercado, "QUIETUD_LARGA", 0)
    falso = sitio([fila("10-1-LP26", "Construcción sede")])
    monkeypatch.setattr(servidor.mercado, "Mercado", lambda: falso)
    vistos = []

    def procesar(codigo, destino, licitacion, avisar):
        vistos.append(licitacion)
        return {"hallazgos": 1, "avisos": []}

    with levantar(tmp_path, procesar) as cliente:
        assert cliente.get("/api/licitaciones").json()["halladas"] == 1
        assert cliente.post("/api/licitaciones/99-9-LP26", headers=ORDEN).status_code == 404
        r = cliente.post("/api/licitaciones/10-1-LP26", headers=ORDEN)
        assert r.status_code == 200 and r.json()["vigila"]
        assert cliente.post("/api/espera/revisar", headers=ORDEN).status_code == 409
        ruta = descargas / "Licitaciones_9.zip"
        ruta.write_bytes(armar_zip({"a.txt": "x"}))
        luego = time.time() + 1
        os.utime(ruta, (luego, luego))
        for _ in range(100):
            if vistos:
                break
            time.sleep(0.1)
        assert esperar(cliente)["nombre"] == "Sede & patio (10-1-LP26)"
        assert vistos[0]["origen"]["codigo"] == "10-1-LP26"
        assert cliente.get("/api/espera").json() == {"espera": None}

        # La segunda vez no hay que descargar, ni depender del sitio.
        monkeypatch.setattr(mercado, "QUIETUD_GUARDADOS", 0)
        assert cliente.get("/api/licitaciones").json()["guardadas"][0]["codigo"] == "10-1-LP26"
        ruta.unlink()
        falso.ficha = lambda codigo: pytest.fail("no debía consultar el sitio")
        r = cliente.post("/api/licitaciones/10-1-LP26", headers=ORDEN).json()
        assert r["guardados"] and r["zips"] == ["documentos_1.zip"]
        for _ in range(100):
            if len(vistos) == 2:
                break
            time.sleep(0.1)
        assert vistos[1]["origen"]["codigo"] == "10-1-LP26"


def test_del_listado_a_la_revision_subiendo_el_zip_a_mano(tmp_path, monkeypatch):
    falso = sitio([fila("10-1-LP26", "Construcción sede")])
    monkeypatch.setattr(servidor.mercado, "Mercado", lambda: falso)
    vistos = []

    def procesar(codigo, destino, licitacion, avisar):
        vistos.append(licitacion)
        return {"hallazgos": 1, "avisos": []}

    with levantar(tmp_path, procesar) as cliente:
        assert cliente.get("/api/licitaciones").json()["halladas"] == 1
        assert cliente.post("/api/licitaciones/99-9-LP26", headers=ORDEN).status_code == 404
        r = cliente.post("/api/licitaciones/10-1-LP26", headers=ORDEN)
        # Sin carpeta de descargas indicada no se mira ninguna: la persona sube el ZIP.
        assert r.status_code == 200 and not r.json()["vigila"] and r.json()["zips"] == []
        assert cliente.post("/api/espera/revisar", headers=ORDEN).status_code == 409
        # El ZIP entra solo si el navegador nombra la obra que está en espera.
        otra = cliente.post(
            "/api/proyectos",
            params={"licitacion": "99-9-LP26"},
            content=armar_zip({"a.txt": "x"}),
            headers={"Content-Type": "application/zip"},
        )
        assert otra.status_code == 409 and cliente.get("/api/espera").json()["espera"]
        subido = cliente.post(
            "/api/proyectos",
            params={"licitacion": "10-1-LP26"},
            content=armar_zip({"a.txt": "x"}),
            headers={"Content-Type": "application/zip"},
        )
        assert subido.status_code == 202
        assert esperar(cliente)["nombre"] == "Sede & patio (10-1-LP26)"
        assert vistos[0]["origen"]["codigo"] == "10-1-LP26"
        assert cliente.get("/api/espera").json() == {"espera": None}
        assert mercado.guardada("10-1-LP26")


def test_una_descarga_nueva_reemplaza_la_guardada():
    ficha = {"codigo": "10-1-LP26", "nombre": "x", "organismo": "", "region": "", "cierre": None}
    mercado.guardar(ficha, [b"a", b"b"])
    mercado.guardar(ficha, [b"c"])
    assert [z.read_bytes() for z in mercado.guardada("10-1-LP26")[1]] == [b"c"]
    assert len(mercado.guardadas()) == 1
    assert mercado.guardada("../../x") is None
    with pytest.raises(ValueError):
        mercado.guardar(ficha | {"codigo": "../x"}, [b"a"])


def test_mirar_es_libre_y_abrir_una_obra_exige_permiso(tmp_path, monkeypatch):
    vacio = sitio([fila("10-1-LP26", "Construcción sede")])
    monkeypatch.setattr(servidor.mercado, "Mercado", lambda: vacio)
    tunel = {"Cf-Connecting-Ip": "203.0.113.7"}
    ficha = {"codigo": "10-1-LP26", "nombre": "x", "organismo": "", "region": "", "cierre": None}
    mercado.guardar(ficha, [b"a"])
    with levantar(tmp_path, clave="secreta") as cliente:
        de_fuera = cliente.get("/api/licitaciones", headers=tunel)
        assert de_fuera.status_code == 200 and de_fuera.json()["halladas"] == 1
        # Lo que ya descargó el equipo solo lo ve el equipo.
        assert de_fuera.json()["guardadas"] == []
        assert len(cliente.get("/api/licitaciones").json()["guardadas"]) == 1
        assert cliente.post("/api/licitaciones/1-1-LP26", headers=ORDEN | tunel).status_code == 401
        # El tipo exigido impide que la orden la envíe otra página.
        assert cliente.post("/api/licitaciones/1-1-LP26").status_code == 415


def test_una_tanda_se_lee_una_sola_vez(tmp_path, monkeypatch):
    leidos = []

    def lector(ruta):
        leidos.append(ruta.name)
        return [], []

    monkeypatch.setitem(extraccion.LECTORES, "docx", lector)
    tanda = tmp_path / "Licitaciones_1.zip"
    tanda.write_bytes(armar_zip({"EETT.docx": "x", "foto.jpg": "x"}))
    extraccion.adelantar(tanda)
    recepcion.guardar_subido("P20261219-000001", tanda.read_bytes())
    extraccion.extraer_proyecto("P20261219-000001")
    assert leidos == ["EETT.docx"]
    assert len(extraccion.leer_interim("P20261219-000001")) == 1
    # Si el mismo documento llega en otro proyecto, tampoco se lee de nuevo.
    recepcion.guardar_subido("P20261219-000002", tanda.read_bytes())
    extraccion.extraer_proyecto("P20261219-000002")
    assert leidos == ["EETT.docx"]


def test_la_hora_de_chile_cambia_en_invierno():
    verano = datetime(2026, 12, 19, 15, tzinfo=UTC)
    invierno = datetime(2026, 7, 19, 15, tzinfo=UTC)
    assert mercado.ahora_chile(verano) == datetime(2026, 12, 19, 12)
    assert mercado.ahora_chile(invierno) == datetime(2026, 7, 19, 11)
