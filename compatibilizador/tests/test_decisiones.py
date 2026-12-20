import json

import pytest
from test_servidor import TUNEL, levantar

from compatibilizador import decisiones

JSON = {"Content-Type": "application/json"}
DESCARTE = {"estado": "descartado", "motivo": "Son equivalentes", "consulta": ""}


def publicar(tmp_path, codigo, texto="EMPLANTILLADO 5 CM", documento="a"):
    cita = {"id_documento": documento * 64, "pagina": 3, "texto": texto}
    hallazgo = {"id": "R1", "tipo": "Dimensión distinta", "citas": [cita]}
    carpeta = tmp_path / "web" / "datos" / codigo
    carpeta.mkdir(parents=True)
    (carpeta / "paquete.json").write_text(json.dumps({"hallazgos": [hallazgo]}), encoding="utf-8")


def test_la_decision_se_comparte_y_vale_para_otra_revision(tmp_path):
    publicar(tmp_path, "P1")
    publicar(tmp_path, "P2")
    publicar(tmp_path, "P3", documento="b")
    with levantar(tmp_path) as cliente:
        orden = {"id": "R1", "cambio": DESCARTE}
        r = cliente.post("/api/decisiones/P1", json=orden)
        assert r.status_code == 200 and r.json()["R1"]["de_otra"] is False
        otra = cliente.get("/api/decisiones/P2").json()["R1"]
        assert (otra["estado"], otra["motivo"], otra["de_otra"]) == (
            "descartado",
            "Son equivalentes",
            True,
        )
        assert cliente.get("/api/decisiones/P3").json() == {}  # otro documento: se decide de nuevo
        assert cliente.post("/api/decisiones/P2", json={"id": "R1", "cambio": None}).json() == {}
        assert cliente.get("/api/decisiones/P1").json() == {}


@pytest.mark.parametrize(
    "cambio",
    [
        {"estado": "nuevo"},
        {"estado": "descartado", "motivo": " "},
        {"estado": "aprobado", "consulta": "x" * 6000},
        {"estado": "aprobado", "consulta": 3},
        "aprobado",
    ],
)
def test_no_guarda_una_decision_invalida(tmp_path, cambio):
    publicar(tmp_path, "P1")
    with levantar(tmp_path) as cliente:
        r = cliente.post("/api/decisiones/P1", json={"id": "R1", "cambio": cambio})
        assert r.status_code == 400 and r.json()["error"]
        assert cliente.get("/api/decisiones/P1").json() == {}


def test_decidir_exige_permiso_y_un_hallazgo_que_exista(tmp_path):
    publicar(tmp_path, "P1")
    orden = {"id": "R1", "cambio": DESCARTE}
    with levantar(tmp_path, clave="abc") as cliente:
        assert cliente.post("/api/decisiones/P1", json=orden, headers=TUNEL).status_code == 401
        assert cliente.get("/api/decisiones/P1", headers=TUNEL).status_code == 200
        con_clave = TUNEL | {"X-Clave": "abc"}
        assert cliente.post("/api/decisiones/P1", json=orden, headers=con_clave).status_code == 200
        assert cliente.post("/api/decisiones/P1", json=orden | {"id": "R9"}).status_code == 404
        assert cliente.get("/api/decisiones/..%2f..").status_code == 404
        assert cliente.post("/api/decisiones/P1", content="{", headers=JSON).status_code == 400
        assert cliente.post("/api/decisiones/P1", content="{}").status_code == 415


def test_la_huella_no_depende_del_orden_ni_de_los_espacios():
    a = {"id_documento": "a", "pagina": 1, "texto": "uno  dos"}
    b = {"id_documento": "b", "pagina": 2, "texto": "tres"}
    una = decisiones.huella({"tipo": "t", "citas": [a, b]})
    assert una == decisiones.huella({"tipo": "t", "citas": [b, a | {"texto": "uno dos"}]})
    assert una != decisiones.huella({"tipo": "t", "citas": [b, a | {"pagina": 9}]})
