import http.client
import threading
import time
from contextlib import contextmanager

import httpx
import pytest
from test_recepcion import armar_zip

from compatibilizador import servidor

ZIP = {"Content-Type": "application/zip"}
TUNEL = {"Cf-Connecting-Ip": "203.0.113.7"}


@contextmanager
def levantar(tmp_path, procesar=lambda *a: {"hallazgos": 0, "avisos": []}, clave=""):
    sitio = tmp_path / "web"
    sitio.mkdir(exist_ok=True)
    (sitio / "index.html").write_text("hola", encoding="utf-8")
    (sitio / "nota.txt").write_text("privado", encoding="utf-8")
    (tmp_path / "secreto.json").write_text("{}", encoding="utf-8")
    s = servidor.crear_servidor(0, sitio=sitio, clave=clave, procesar=procesar)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{s.server_port}") as cliente:
            yield cliente
    finally:
        s.shutdown()
        s.server_close()


def subir(cliente, cuerpo=None, nombre="Sede", **cabeceras):
    cuerpo = armar_zip({"a.txt": "x"}) if cuerpo is None else cuerpo
    return cliente.post(
        "/api/proyectos", params={"nombre": nombre}, content=cuerpo, headers=ZIP | cabeceras
    )


def esperar(cliente):
    for _ in range(200):
        ultimo = cliente.get("/api/trabajos").json()["trabajos"][-1]
        if not ultimo["estado"].startswith("en "):
            return ultimo
        time.sleep(0.01)
    raise AssertionError("no terminó")


def test_un_proyecto_a_la_vez_y_los_demas_en_fila(tmp_path, monkeypatch):
    monkeypatch.setattr(servidor, "TOPE_FILA", 2)
    orden = []
    seguir = threading.Event()

    def procesar(codigo, destino, licitacion, avisar):
        orden.append(licitacion["nombre"])
        avisar("Leyendo documentos", "1 de 2")
        assert seguir.wait(5)
        return {"hallazgos": 3, "avisos": ["falta algo"]}

    with levantar(tmp_path, procesar) as cliente:
        primera = subir(cliente, nombre="  Sede \n social ")
        assert primera.status_code == 202
        assert primera.json()["nombre"] == "Sede social"
        while not orden:  # el primero ya salió de la fila
            time.sleep(0.01)
        assert subir(cliente, nombre="B").json()["estado"] == "en espera"
        assert subir(cliente, nombre="C").status_code == 202
        assert subir(cliente, nombre="D").status_code == 409  # la fila está llena
        estados = [t["estado"] for t in cliente.get("/api/trabajos").json()["trabajos"]]
        assert estados == ["en curso", "en espera", "en espera"]
        seguir.set()
        final = esperar(cliente)
        assert orden == ["Sede social", "B", "C"]
        assert (final["estado"], final["detalle"]) == ("listo", "3 hallazgos verificados")
        assert final["avisos"] == ["falta algo"]


def test_una_falla_no_expone_el_mensaje_y_libera_el_turno(tmp_path):
    def procesar(*args):
        raise RuntimeError("ruta interna secreta")

    with levantar(tmp_path, procesar) as cliente:
        assert subir(cliente).status_code == 202
        final = esperar(cliente)
        assert (final["estado"], final["detalle"]) == ("error", "RuntimeError")
        assert "secreta" not in cliente.get("/api/trabajos").text
        assert subir(cliente).status_code == 202


def test_rechazos(tmp_path):
    with levantar(tmp_path, clave="ñandú") as cliente:
        cliente.headers.update(TUNEL)
        assert cliente.get("/api/trabajos").json()["pide_clave"] is True
        assert subir(cliente).status_code == 401
        assert subir(cliente, **{"X-Clave": "otra"}).status_code == 401
        buena = {"X-Clave": "%C3%B1and%C3%BA"}
        assert subir(cliente, b"no es zip", **buena).status_code == 400
        otro_tipo = buena | {"Content-Type": "text/plain"}
        assert cliente.post("/api/proyectos", content=b"x", headers=otro_tipo).status_code == 415
        assert cliente.post("/api/otra", content=b"x").status_code == 404
        assert subir(cliente, **buena).status_code == 202


@pytest.mark.parametrize(
    "ruta",
    ["/../secreto.json", "/%2e%2e/secreto.json", "/..%5csecreto.json", "/nota.txt", "/nada.html"],
)
def test_no_sirve_lo_que_esta_fuera_ni_otras_extensiones(tmp_path, ruta):
    with levantar(tmp_path) as cliente:
        assert cliente.get("/").text == "hola"
        # http.client manda la ruta tal cual; httpx la normalizaría.
        directa = http.client.HTTPConnection("127.0.0.1", cliente.base_url.port)
        directa.request("GET", ruta)
        assert directa.getresponse().status == 404
        directa.close()


def test_fuera_de_la_maquina_exige_clave():
    with pytest.raises(ValueError, match="LICITACIONES_CLAVE"):
        servidor.crear_servidor(0, escuchar="0.0.0.0", clave="")


@pytest.mark.parametrize(
    "cabeceras",
    [TUNEL, {"X-Forwarded-For": "203.0.113.7"}, {"Host": "algo.trycloudflare.com"}],
)
def test_la_clave_se_pide_solo_a_quien_llega_de_fuera(tmp_path, cabeceras):
    with levantar(tmp_path, clave="abc") as cliente:
        assert subir(cliente, **cabeceras).status_code == 401
        estado = cliente.get("/api/trabajos", headers=cabeceras).json()
        assert (estado["pide_clave"], estado["protegido"]) == (True, True)
        estado = cliente.get("/api/trabajos").json()
        assert (estado["pide_clave"], estado["protegido"]) == (False, True)
        assert subir(cliente).status_code == 202
        esperar(cliente)


def test_el_enlace_comun_no_muestra_lo_que_se_esta_subiendo(tmp_path):
    with levantar(tmp_path, clave="abc") as cliente:
        assert subir(cliente, nombre="Proyecto reservado").status_code == 202
        esperar(cliente)
        assert cliente.get("/api/trabajos", headers=TUNEL).json()["trabajos"] == []
        assert cliente.get("/api/espera", headers=TUNEL).json() == {"espera": None}
        con_clave = TUNEL | {"X-Clave": "abc"}
        assert len(cliente.get("/api/trabajos", headers=con_clave).json()["trabajos"]) == 1


def test_sin_espacio_en_disco_se_explica_y_no_se_corta_la_conexion(tmp_path, monkeypatch):
    import errno

    def lleno(*_):
        raise OSError(errno.ENOSPC, "No space left on device")

    with levantar(tmp_path) as cliente:
        monkeypatch.setattr(servidor.recepcion, "guardar_subido", lleno)
        r = cliente.post(
            "/api/proyectos",
            content=armar_zip({"a.txt": "x"}),
            headers={"Content-Type": "application/zip"},
        )
        assert r.status_code == 507 and "espacio" in r.json()["error"]


def test_el_enlace_con_permiso_se_entrega_solo_en_este_computador(tmp_path, monkeypatch):
    monkeypatch.setattr(servidor, "RAIZ_PROYECTO", tmp_path)
    with levantar(tmp_path, clave="abc") as cliente:
        assert cliente.get("/api/enlace").json() == {"enlace": None}
        (tmp_path / "MI_ENLACE.url").write_text(
            "[InternetShortcut]\nURL=https://x.trycloudflare.com/#clave=abc\n", encoding="ascii"
        )
        enlace = "https://x.trycloudflare.com/#clave=abc"
        assert cliente.get("/api/enlace").json() == {"enlace": enlace}
        for cabeceras in (TUNEL, TUNEL | {"X-Clave": "abc"}, {"Host": "otro.example"}):
            assert cliente.get("/api/enlace", headers=cabeceras).status_code == 404
        # Una clave vieja no da permiso, y el sitio lo sabe antes de intentar subir.
        vieja = cliente.get("/api/trabajos", headers=TUNEL | {"X-Clave": "vieja"}).json()
        assert vieja["pide_clave"] and not vieja["permiso"]


def test_con_la_subida_abierta_cualquiera_sube_pero_no_decide(tmp_path, monkeypatch):
    monkeypatch.setenv(servidor.VAR_ABIERTA, "1")
    monkeypatch.setattr(servidor, "TOPE_ABIERTAS", 2)
    with levantar(tmp_path, clave="abc") as cliente:
        assert subir(cliente, nombre="Del equipo").status_code == 202
        assert subir(cliente, nombre="De afuera", **TUNEL).status_code == 202
        esperar(cliente)
        visto = cliente.get("/api/trabajos", headers=TUNEL).json()
        assert visto["subida_abierta"] and not visto["permiso"]
        assert [t["nombre"] for t in visto["trabajos"]] == ["De afuera"]
        # Lo demás sigue pidiendo permiso.
        orden = TUNEL | {"Content-Type": "application/json"}
        assert cliente.post("/api/decisiones/P1", headers=orden, content="{}").status_code == 401
        assert cliente.post("/api/licitaciones/1-1-LP26", headers=orden).status_code == 401
        de_obra = cliente.post(
            "/api/proyectos", params={"licitacion": "1-1-LP26"}, content=b"x", headers=ZIP | TUNEL
        )
        assert de_obra.status_code == 401
        # Los topes son solo para quien llega sin permiso.
        assert subir(cliente, **TUNEL).status_code == 202
        assert subir(cliente, **TUNEL).status_code == 429
        assert subir(cliente).status_code == 202


def test_sin_espacio_no_se_aceptan_subidas_de_afuera(tmp_path, monkeypatch):
    monkeypatch.setenv(servidor.VAR_ABIERTA, "1")
    monkeypatch.setattr(servidor, "DISCO_LIBRE", 2**70)
    with levantar(tmp_path, clave="abc") as cliente:
        assert subir(cliente, **TUNEL).status_code == 429
        assert subir(cliente).status_code == 202
