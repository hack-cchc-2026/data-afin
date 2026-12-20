from decimal import Decimal

import pytest
from pydantic import ValidationError

from licitaciones_mpub.modelos import (
    Cita,
    Documento,
    Hallazgo,
    Licitacion,
    Pagina,
    Tabla,
    TipoDocumento,
    TipoHallazgo,
    Ubicacion,
)

SHA = "a" * 64


def cita(**cambios) -> Cita:
    base = {
        "id_documento": SHA,
        "ubicacion": Ubicacion(pagina=3),
        "texto": "El plazo es de 90 días.",
    }
    return Cita(**(base | cambios))


def hallazgo(**cambios) -> Hallazgo:
    base = {
        "codigo_licitacion": "1234-56-LP24",
        "tipo": TipoHallazgo.REQUISITO_OBLIGATORIO,
        "descripcion": "Plazo de ejecución",
        "citas": (cita(),),
        "origen": "T05",
    }
    return Hallazgo(**(base | cambios))


def test_cita_exige_documento_ubicacion_y_texto():
    for campo in ("id_documento", "ubicacion", "texto"):
        datos = cita().model_dump()
        del datos[campo]
        with pytest.raises(ValidationError):
            Cita(**datos)


@pytest.mark.parametrize("texto", ["", "   ", "\n\t"])
def test_cita_rechaza_texto_vacio(texto):
    with pytest.raises(ValidationError):
        cita(texto=texto)


def test_cita_rechaza_documento_que_no_es_sha256():
    with pytest.raises(ValidationError):
        cita(id_documento="bases.pdf")


def test_ubicacion_exige_pagina_u_hoja():
    with pytest.raises(ValidationError):
        Ubicacion()
    assert Ubicacion(pagina=1).pagina == 1
    assert Ubicacion(hoja="Presupuesto", celdas="B12:D12").celdas == "B12:D12"


def test_ubicacion_rechaza_pagina_cero_y_celdas_sin_hoja():
    with pytest.raises(ValidationError):
        Ubicacion(pagina=0)
    with pytest.raises(ValidationError):
        Ubicacion(pagina=2, celdas="A1")


def test_hallazgo_exige_al_menos_una_cita():
    with pytest.raises(ValidationError):
        hallazgo(citas=())
    assert len(hallazgo().citas) == 1


def test_modelos_rechazan_campos_desconocidos_y_son_inmutables():
    with pytest.raises(ValidationError):
        Licitacion(codigo="1234-56-LP24", inventado=1)
    lic = Licitacion(codigo="1234-56-LP24")
    with pytest.raises(ValidationError):
        lic.nombre = "otro"


@pytest.mark.parametrize(
    "codigo", ["../x", "a/b", "a\\b", "", ".oculto", "con espacio"]
)
def test_codigo_de_licitacion_no_admite_rutas(codigo):
    with pytest.raises(ValidationError):
        Licitacion(codigo=codigo)


def test_documento_se_identifica_por_su_hash():
    doc = Documento(
        sha256=SHA, codigo_licitacion="1234-56-LP24", nombre_archivo="bases.pdf"
    )
    assert doc.id == SHA
    assert doc.tipo is TipoDocumento.DESCONOCIDO


def test_ida_y_vuelta_por_json():
    h = hallazgo(
        monto_expuesto=Decimal("1500000.50"), moneda="CLP", datos={"partida": "2.1"}
    )
    assert Hallazgo.model_validate_json(h.model_dump_json()) == h

    pagina = Pagina(id_documento=SHA, ubicacion=Ubicacion(pagina=1), texto="texto")
    assert Pagina.model_validate_json(pagina.model_dump_json()) == pagina

    tabla = Tabla(
        id_documento=SHA, ubicacion=Ubicacion(hoja="H1"), filas=(("a", "b"), ("1", "2"))
    )
    assert Tabla.model_validate_json(tabla.model_dump_json()) == tabla
