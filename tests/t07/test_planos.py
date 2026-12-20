"""Cruce de EETT con planos: el código empareja y compara; el modelo solo propone parejas."""

from __future__ import annotations

import json

import httpx

from licitaciones_mpub.cruce import planos, reglas

EETT = """2.3.2. HORMIGÓN DE FUNDACIONES GRADO G-15:
El hormigón será G15 con 20% de bolón desplazador.
2.6.4.  HORMIGÓN DE RADIER, GRADO G-25:
El hormigón a ejecutar será del grado G-15, de un espesor de 10 cm.
2.7.3. PLACA OSB ESTRUCTURAL DE PINO 11,1 MM
Placa sobre costaneras.
2.7.5 CUBIERTA ZINC ALUM ONDA ESTÁNDAR 0.4 MM:
Plancha ondulada.
3.5.3. REVESTIMIENTO YESO CARTON RH 15MM:
Para cielos de baños.
3.5.4. REVESTIMIENTO YESO CARTON STD 10MM:
Para el resto de los cielos.
"""
PLANO = """CIMIENTO H20
Según cálculo
PLACA OSB
Estructural  e = 11,5mm
PLANCHA DE ZINCALUM
e = 0,40 mm
CIELO YESO-CARTON
10 mm.
RADIER AFINADO H25
7 cm (+ Impermeabilizante)
ARQUITECTO: NOMBRE APELLIDO 12.345.678-9 OFICINA 25 mm
"""


def _doc(texto: str, sha: str, nombre: str) -> dict:
    return {
        "id_documento": sha * 64,
        "nombre_archivo": nombre,
        "paginas": [{"ubicacion": {"pagina": 1}, "texto": texto}],
    }


E = _doc(EETT, "a", "EETT.pdf")
P = _doc(PLANO, "b", "Planos_de_Arquitectura.pdf")
TITULOS = reglas.titulos_eett(E)


def _fragmentos() -> dict[str, planos.Fragmento]:
    todos = planos.fragmentos_eett(E, TITULOS) + planos.fragmentos_planos([P])
    return {f.id: f for f in todos}


def _id(texto: str) -> str:
    return next(f.id for f in _fragmentos().values() if texto in f.texto)


def test_fragmentos_de_planos_sin_datos_personales_y_con_su_rotulo():
    textos = [f.texto for f in planos.fragmentos_planos([P])]
    assert "PLACA OSB\nEstructural  e = 11,5mm" in textos
    assert "RADIER AFINADO H25" in textos
    assert not any("12.345.678" in t for t in textos)


def test_diferencia_compara_solo_lo_comparable():
    assert planos.diferencia("G-15", "H20") == "grado de hormigón"
    assert (
        planos.diferencia("G-25", "H25") is None
    )  # misma resistencia, otra nomenclatura
    assert planos.diferencia("7 cm", "0,07 m") is None
    assert planos.diferencia("11,1 MM", "11,5mm") == "dimensión"
    assert planos.diferencia("15 lb", "10 lbs") == "medida"
    assert (
        planos.diferencia("hormigón de 5cm de espesor", "H5") is None
    )  # espesor contra grado
    assert planos.diferencia("PLACA OSB", "CIMIENTO") is None


def test_el_codigo_empareja_por_nombre_y_no_marca_lo_consistente():
    candidatos = planos.cruzar_por_nombre(
        planos.fragmentos_eett(E, TITULOS), planos.fragmentos_planos([P])
    )
    assert [c["titulo"] for c in candidatos] == [
        "Partida 2.7.3: dimensión distinta en EETT y plano"
    ]
    assert candidatos[0]["id"].startswith("RP-")
    assert [c["texto"] for c in candidatos[0]["citas"]] == [
        "2.7.3. PLACA OSB ESTRUCTURAL DE PINO 11,1 MM",
        "PLACA OSB\nEstructural  e = 11,5mm",
    ]


def test_el_modelo_solo_empareja_y_el_codigo_decide():
    f = _fragmentos()
    rotulos = {
        i: x
        for i, x in f.items()
        if i.startswith("P") and planos._de_clase(x.texto, "grado")
    }
    eett = {
        i: x
        for i, x in f.items()
        if i.startswith("E") and planos._de_clase(x.texto, "grado")
    }
    respuesta = {
        "parejas": [
            # cimiento y fundaciones son lo mismo y el grado difiere: hallazgo
            {
                "p": _id("CIMIENTO H20"),
                "elemento": "cimiento",
                "e": [_id("FUNDACIONES GRADO G-15")],
            },
            # el plano coincide con el título de la partida (G-25 = H25): no hay hallazgo,
            # aunque el texto de la partida diga otra cosa (eso lo marca la regla R1a)
            {
                "p": _id("RADIER AFINADO H25"),
                "elemento": "radier",
                "e": [_id("RADIER, GRADO G-25"), _id("será del grado G-15"), "E999"],
            },
            {
                "p": "P999",
                "elemento": "inventado",
                "e": [_id("FUNDACIONES GRADO G-15")],
            },
            "basura",
        ]
    }
    candidatos, sin_respuesta = planos.leer_parejas(
        json.dumps(respuesta), rotulos, eett, "grado"
    )
    assert sin_respuesta == 1  # «RADIER AFINADO H25 / 7 cm» quedó sin entrada
    (c,) = candidatos
    assert c["id"].startswith("IA-")
    assert c["tipo"] == "Especificación contradictoria" and c["severidad"] == "alta"
    assert c["titulo"] == "Cimiento: G-15 en EETT y H20 en plano"
    assert [x["texto"] for x in c["citas"]] == [
        "2.3.2. HORMIGÓN DE FUNDACIONES GRADO G-15:",
        "CIMIENTO H20",
    ]
    assert planos.leer_parejas("no es json", rotulos, eett, "grado") == (
        [],
        len(rotulos),
    )
    assert planos.leer_parejas('{"parejas": []}', rotulos, eett, "grado") == (
        [],
        len(rotulos),
    )


def test_un_largo_solo_se_compara_si_el_texto_trae_uno():
    def largos(texto, es_rotulo=False):
        return planos._de_clase(texto, "largo", es_rotulo)

    assert largos("fibrocemento liso 6mm, la estructura 2x2”, clavos 1 ½") == {6.0}
    assert largos("puerta de pino radiata de 80x210x45 mm") == set()
    assert largos("Hoja = 2x80cm") == set()
    assert largos("MAQUINA 14/29/7,1 cm") == set()
    assert largos("Alto 15-20cms y espesor") == set()
    assert largos("e:4.2mm y bajo este polietileno virgen e=0,2 mm") == set()
    assert largos("CCu TIPO L 1/2   L:2,24m", es_rotulo=True) == set()
    assert largos("Rampa 8%\n+20cm", es_rotulo=True) == set()
    assert largos("ESTABILIZADO COMPACTADO\nESPESOR 25 cm", es_rotulo=True) == {250.0}


def test_al_modelo_no_va_lo_que_el_codigo_ya_resolvio_y_sin_modelo_quedan_las_reglas():
    enviados, sistemas = [], []

    def responder(pedido: httpx.Request) -> httpx.Response:
        cuerpo = json.loads(pedido.content)
        sistemas.append(cuerpo["messages"][0]["content"])
        enviados.append(cuerpo["messages"][1]["content"])
        return httpx.Response(
            200, json={"choices": [{"message": {"content": '{"parejas": []}'}}]}
        )

    with httpx.Client(transport=httpx.MockTransport(responder)) as cliente:
        candidatos, avisos = planos.cruzar_planos(E, TITULOS, [P], cliente)
    assert len(candidatos) == 1  # el de la placa OSB, por código
    assert len(enviados) == 2  # una consulta por grados y otra por largos
    assert "grado de hormigón" in sistemas[0] and "longitud" in sistemas[1]
    assert "CIMIENTO H20" in enviados[0] and "CIMIENTO H20" not in enviados[1]
    assert not any("PLACA OSB\\n" in e or "12.345.678" in e for e in enviados)
    assert "sin responder" in avisos[0]

    candidatos, avisos = planos.cruzar_planos(E, TITULOS, [P], None)
    assert len(candidatos) == 1 and "sin modelo" in avisos[0]


def test_si_el_modelo_falla_quedan_las_reglas():
    def caido(pedido: httpx.Request) -> httpx.Response:
        return httpx.Response(401)

    with httpx.Client(transport=httpx.MockTransport(caido)) as cliente:
        candidatos, avisos = planos.cruzar_planos(E, TITULOS, [P], cliente)
    assert len(candidatos) == 1
    assert "no respondieron" in avisos[0]
