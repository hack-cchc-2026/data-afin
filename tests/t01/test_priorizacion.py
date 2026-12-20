import json
from typing import ClassVar

import httpx
import polars as pl
import pytest

from licitaciones_mpub.ingesta import priorizacion
from licitaciones_mpub.ingesta.asistida import Sesion
from licitaciones_mpub.ingesta.priorizacion import (
    RespuestaInvalida,
    leer_prioridad,
    leer_respuesta,
    priorizar,
    resumen_ficha,
)


class FichaFalsa:
    campos: ClassVar = {
        "Ficha1Nombre": "REPOSICIÓN SEDE SOCIAL",
        "Ficha1Descripcion": "x" * 2000,
        "Ficha7NombreResponsablePago": "Persona Con Nombre",
        "Ficha7EmailResponsablePago": "persona@example.cl",
        "Ficha2RUT": "11.111.111-1",
    }
    grillas: ClassVar = {
        "grvProducto": [{"Producto": "Obras civiles", "Descripcion": "Sede"}],
        "grvCriterios": [{"NombreCriterio": "Oferta económica", "Ponderacion": "60%"}],
    }


def test_el_resumen_no_lleva_datos_de_personas_y_acorta_textos():
    resumen = resumen_ficha(FichaFalsa(), "100-1-LP26")
    texto = json.dumps(resumen, ensure_ascii=False)
    assert resumen["nombre"] == "REPOSICIÓN SEDE SOCIAL"
    assert resumen["criterios"] == ["Oferta económica (60%)"]
    assert (
        "Persona" not in texto and "example.cl" not in texto and "11.111" not in texto
    )
    assert len(resumen["descripcion"]) <= priorizacion.LARGO_TEXTO + 1


def test_la_respuesta_se_valida():
    buena = json.dumps(
        {
            "evaluaciones": [
                {
                    "codigo": "A",
                    "puntaje": 80,
                    "tipo_obra": "sede",
                    "razon": "edificio",
                },
                {
                    "codigo": "A",
                    "puntaje": 10,
                    "tipo_obra": "sede",
                    "razon": "repetida",
                },
                {
                    "codigo": "Z",
                    "puntaje": 99,
                    "tipo_obra": "?",
                    "razon": "no se envió",
                },
            ]
        }
    )
    (unica,) = leer_respuesta(buena, {"A", "B"})
    assert (unica.codigo, unica.puntaje) == ("A", 80)
    for mala in (
        "no es json",
        '{"otra": 1}',
        '{"evaluaciones": [{"codigo": "A", "puntaje": 500, "tipo_obra": "", "razon": ""}]}',
    ):
        with pytest.raises(RespuestaInvalida):
            leer_respuesta(mala, {"A"})


def test_priorizar_guarda_por_lote_y_no_repite(raiz_datos_tmp, monkeypatch):
    codigos = ["100-1-LP26", "200-2-LP26", "300-3-LP26"]
    monkeypatch.setattr(priorizacion.Path, "is_file", lambda self: True, raising=False)
    monkeypatch.setattr(priorizacion, "leer_ficha_guardada", lambda c: FichaFalsa())
    monkeypatch.setattr(priorizacion, "leer_prioridad", lambda: dict(guardado))
    guardado: dict = {}

    def escribir(ruta, contenido):
        guardado.clear()
        guardado.update(json.loads(contenido))

    monkeypatch.setattr(priorizacion, "escribir_atomico", escribir)
    pedidos = []

    def responder(request: httpx.Request) -> httpx.Response:
        enviados = json.loads(json.loads(request.content)["messages"][1]["content"])
        pedidos.append([e["codigo"] for e in enviados])
        evaluaciones = [
            {"codigo": e["codigo"], "puntaje": 70, "tipo_obra": "sede", "razon": "ok"}
            for e in enviados
        ]
        cuerpo = {
            "choices": [
                {"message": {"content": json.dumps({"evaluaciones": evaluaciones})}}
            ]
        }
        return httpx.Response(200, json=cuerpo)

    cliente = httpx.Client(transport=httpx.MockTransport(responder))
    resultado = priorizar(codigos, cliente=cliente, lote=2)
    assert pedidos == [codigos[:2], codigos[2:]]
    assert set(resultado) == set(codigos) and resultado[codigos[0]]["puntaje"] == 70
    priorizar(codigos, cliente=cliente, lote=2)
    assert len(pedidos) == 2  # ya evaluadas: no se vuelve a preguntar


def test_sin_prioridad_guardada_devuelve_vacio(raiz_datos_tmp):
    assert leer_prioridad() == {}


def test_la_app_ordena_por_puntaje(tmp_path):
    tabla = pl.DataFrame(
        {"codigo": ["A-1-LP26", "B-1-LP26", "C-1-LP26"], "nombre": ["a", "b", "c"]}
    )
    prioridad = {
        "B-1-LP26": {"puntaje": 90, "razon": "sede"},
        "C-1-LP26": {"puntaje": 0, "razon": "vial"},
    }
    sesion = Sesion.desde_tabla(tabla, tmp_path, prioridad)
    assert [f["codigo"] for f in sesion.licitaciones] == [
        "B-1-LP26",
        "C-1-LP26",
        "A-1-LP26",
    ]
    assert sesion.licitaciones[0]["razon"] == "sede"
