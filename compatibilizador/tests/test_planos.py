import json
import time

import httpx
import pytest

from compatibilizador import planos, reglas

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
ARQUITECTO: NOMBRE APELLIDO 12.345.678-9 OFICINA 25 mm"""

EETT = """2.3.2. HORMIGÓN DE FUNDACIONES, GRADO G-15:
2.6.4. HORMIGÓN DE RADIER, GRADO G-25:
2.7.3. PLACA OSB ESTRUCTURAL DE PINO 11,1 MM
3.5.3. REVESTIMIENTO YESO CARTON RH 15MM
3.5.4. REVESTIMIENTO YESO CARTON STD 10MM"""


def documento(nombre, texto, sha):
    return {
        "id_documento": sha * 64,
        "nombre_archivo": nombre,
        "paginas": [{"ubicacion": {"pagina": 1, "hoja": None, "celdas": None}, "texto": texto}],
    }


@pytest.fixture
def caso():
    eett = documento("EETT.pdf", EETT, "a")
    return eett, reglas.titulos_eett(eett), [documento("Plano arquitectura.pdf", PLANO, "b")]


def test_ningun_fragmento_lleva_rut_ni_nombre(caso):
    eett, titulos, laminas = caso
    laminas.append(documento("Plano 2.pdf", "ARQUITECTO: JUANA SOTO\n25 mm", "c"))
    todos = planos.fragmentos_eett(eett, titulos) + planos.fragmentos_planos(laminas)
    assert todos
    assert not any("12.345.678" in f.texto or "SOTO" in f.texto for f in todos)


@pytest.mark.parametrize(
    ("a", "b", "esperado"),
    [
        ("G-15", "H20", "grado de hormigón"),
        ("G-25", "H25", None),
        ("7 cm", "0,07 m", None),
        ("11,1 MM", "11,5mm", "dimensión"),
        ("15 lb", "10 lbs", "medida"),
        ("hormigón de 5cm de espesor", "H5", None),
    ],
)
def test_diferencia(a, b, esperado):
    assert planos.diferencia(a, b) == esperado


def test_por_nombre_solo_sale_la_placa_osb(caso):
    eett, titulos, laminas = caso
    candidatos = planos.cruzar_por_nombre(
        planos.fragmentos_eett(eett, titulos), planos.fragmentos_planos(laminas)
    )
    assert len(candidatos) == 1
    assert candidatos[0]["id"].startswith("RP-")
    assert [c["texto"] for c in candidatos[0]["citas"]] == [
        "2.7.3. PLACA OSB ESTRUCTURAL DE PINO 11,1 MM",
        "PLACA OSB\nEstructural  e = 11,5mm",
    ]


def buscar(fragmentos, texto):
    return next(f.id for f in fragmentos if texto in f.texto)


def cliente_que(responder):
    return httpx.Client(transport=httpx.MockTransport(responder))


def test_parejas_el_codigo_compara_y_redacta(caso):
    eett, titulos, laminas = caso
    eett["paginas"][0]["texto"] = EETT.replace("G-25:", "G-25:\nEl hormigón será del grado G-15.")
    titulos = reglas.titulos_eett(eett)
    e = {f.id: f for f in planos.fragmentos_eett(eett, titulos)}
    p = {
        f.id: f
        for f in planos.fragmentos_planos(laminas)
        if "H2" in f.texto and "cm" not in f.texto
    }
    fundacion = buscar(e.values(), "FUNDACIONES")
    radier, cuerpo = buscar(e.values(), "RADIER"), buscar(e.values(), "será del grado")
    contenido = json.dumps(
        {
            "parejas": [
                {"p": buscar(p.values(), "CIMIENTO"), "elemento": "cimiento", "e": [fundacion]},
                {"p": buscar(p.values(), "AFINADO"), "e": [radier, cuerpo, "E99"]},
                {"p": "P99", "elemento": "nada", "e": [fundacion]},
                "texto suelto",
            ]
        }
    )
    (candidato,), sin_respuesta = planos.leer_parejas(contenido, p, e, "grado")
    assert sin_respuesta == 0
    assert candidato["id"].startswith("IA-") and candidato["severidad"] == "alta"
    assert candidato["titulo"] == "Cimiento: G-15 en EETT y H20 en plano"
    assert [c["texto"] for c in candidato["citas"]] == [
        "2.3.2. HORMIGÓN DE FUNDACIONES, GRADO G-15:",
        "CIMIENTO H20",
    ]
    for vacio in ("no es json", "[]", '{"parejas": []}', '{"parejas": 3}'):
        assert planos.leer_parejas(vacio, p, e, "grado") == ([], len(p))


@pytest.mark.parametrize(
    ("texto", "es_rotulo", "esperado"),
    [
        ("fibrocemento liso 6mm, la estructura 2x2”, clavos 1 ½", False, {6.0}),
        ("puerta de pino radiata de 80x210x45 mm", False, set()),
        ("Hoja = 2x80cm", False, set()),
        ("MAQUINA 14/29/7,1 cm", False, set()),
        ("Alto 15-20cms y espesor", False, set()),
        ("e:4.2mm y bajo este polietileno virgen e=0,2 mm", False, set()),
        ("CCu TIPO L 1/2   L:2,24m", True, set()),
        ("Rampa 8%\n+20cm", True, set()),
        ("ESTABILIZADO COMPACTADO\nESPESOR 25 cm", True, {250.0}),
    ],
)
def test_solo_se_compara_un_largo_claro(texto, es_rotulo, esperado):
    assert planos._de_clase(texto, "largo", es_rotulo) == esperado


def test_una_consulta_por_clase_sin_lo_resuelto_ni_datos_personales(caso):
    enviados = []

    def responder(solicitud):
        sistema, usuario = json.loads(solicitud.content)["messages"]
        enviados.append((sistema["content"], usuario["content"]))
        mensaje = {"content": json.dumps({"parejas": []})}
        return httpx.Response(200, json={"choices": [{"message": mensaje}]})

    candidatos, avisos = planos.cruzar_planos([caso[:2]], caso[2], cliente_que(responder))
    assert len(candidatos) == 1
    assert any("sin responder" in a for a in avisos)
    # Las consultas van a la vez: el orden de llegada no está fijo.
    (grado, de_grado), (largo, de_largo) = sorted(enviados, key=lambda par: "longitud" in par[0])
    assert "grado de hormigón" in grado and "longitud" in largo
    assert "CIMIENTO H20" in de_grado and "CIMIENTO H20" not in de_largo
    for mensaje in (de_grado, de_largo):
        assert "e = 11,5mm" not in mensaje  # ya resuelta por código
        assert "12.345.678" not in mensaje and "APELLIDO" not in mensaje


def test_sin_modelo_o_con_clave_mala_queda_lo_del_codigo(caso):
    candidatos, avisos = planos.cruzar_planos([caso[:2]], caso[2], None)
    assert len(candidatos) == 1 and "sin modelo" in avisos[0]
    inicio = time.monotonic()
    cliente = cliente_que(lambda solicitud: httpx.Response(401))
    candidatos, avisos = planos.cruzar_planos([caso[:2]], caso[2], cliente)
    assert len(candidatos) == 1
    assert any("no respondieron" in a for a in avisos)
    assert time.monotonic() - inicio < 2


def test_dos_rotulos_seguidos_con_valor_no_se_mezclan():
    lamina = documento("Plano.pdf", "PLACA OSB\ne = 11,5mm\nRADIER AFINADO H25\n7 cm", "b")
    assert [f.texto for f in planos.fragmentos_planos([lamina])] == [
        "PLACA OSB\ne = 11,5mm",
        "RADIER AFINADO H25",
        "RADIER AFINADO H25\n7 cm",
    ]


@pytest.mark.parametrize(
    ("eett", "rotulo", "esperado"),
    [
        # La medida es del radier; la malla del rótulo viene después, tras «con».
        (
            "Se considera un radier armado de 15 cm, con armadura de Malla Acma C-92",
            "MALLA ACMA",
            True,
        ),
        ("Pavimento hormigón G20 e:10cm, con armadura de Malla Acma C-92", "MALLA ACMA", True),
        # El elemento del rótulo va antes de la medida: es suya.
        (
            "Los aleros serán de fibrocemento liso 6mm, con estructura 2x2",
            "INTERNIT (ALERO)",
            False,
        ),
        ("b. capa de estabilizado compactado 15cm", "ESTABILIZADO COMPACTADO", False),
        ("Radier de 15 cm con malla", "RADIER CON MALLA", False),
        # Sin «con» entre la medida y el elemento no se puede afirmar.
        ("espesor 15 cm malla acma", "MALLA ACMA", False),
    ],
)
def test_medida_de_otro_elemento(eett, rotulo, esperado):
    assert planos._medida_de_otro(eett, planos._raices(rotulo)) is esperado


def _fragmentos():
    rotulo = planos.Fragmento("P1", "b" * 16, "Plano.pdf", 1, "RADIER AFINADO H25")
    titulo = planos.Fragmento(
        "E1",
        "a" * 16,
        "EETT.pdf",
        1,
        "2.6.4. HORMIGÓN DE RADIER, GRADO G-15",
        "2.6.4. RADIER",
        True,
    )
    return {"P1": rotulo}, {"E1": titulo}


@pytest.mark.parametrize(
    ("elemento", "en_titulo"),
    [
        ("radier afinado", "Radier afinado"),  # está en los textos emparejados
        ("Fundación estructural crítica", "Partida 2.6.4"),  # lo inventó el modelo: no entra
        ("", "Partida 2.6.4"),
    ],
)
def test_el_titulo_no_lleva_texto_que_el_modelo_invente(elemento, en_titulo):
    rotulos, eett = _fragmentos()
    contenido = json.dumps({"parejas": [{"p": "P1", "elemento": elemento, "e": ["E1"]}]})
    (candidato,), _ = planos.leer_parejas(contenido, rotulos, eett, "grado")
    assert candidato["titulo"].startswith(en_titulo)
    assert "crítica" not in json.dumps(candidato, ensure_ascii=False)


@pytest.mark.parametrize(
    ("a", "b", "esperado"),
    [
        ("PUERTA ANCHO 90 cm", "PUERTA ALTO 210 cm", None),  # miden cosas distintas
        ("PUERTA ALTURA 200 cm", "PUERTA ALTO 210 cm", True),
        ("RADIER ESPESOR 10 cm", "RADIER 15 cm", True),  # uno solo dice qué mide: se compara
        ("TUBO DIAMETRO 110 mm", "TUBO LARGO 110 mm", None),
    ],
)
def test_no_se_comparan_atributos_distintos(a, b, esperado):
    assert planos._difiere(a, b, "largo") is esperado
    assert planos.diferencia(a, b) == ("dimensión" if esperado else None)


def test_que_el_grado_coincida_no_tapa_otra_dimension():
    a, b = "RADIER INTERIOR G25 ESPESOR 10 cm", "RADIER INTERIOR H25 ESPESOR 15 cm"
    assert planos.diferencia(a, b) == "dimensión"
    assert planos.diferencia(a, "RADIER INTERIOR H25 ESPESOR 100 mm") is None


def test_una_pareja_sin_lista_de_fragmentos_no_cuenta_como_respuesta():
    rotulos, eett = _fragmentos()
    contenido = json.dumps({"parejas": [{"p": "P1", "elemento": "radier", "e": "E1"}]})
    assert planos.leer_parejas(contenido, rotulos, eett, "grado") == ([], 1)


def test_la_misma_pregunta_no_se_repite_y_da_lo_mismo(caso):
    preguntas = []

    def responder(solicitud):
        usuario = json.loads(json.loads(solicitud.content)["messages"][1]["content"])
        preguntas.append(usuario)
        rotulos = next(v for v in usuario.values() if v and v[0]["id"].startswith("P"))
        parejas = [{"p": r["id"], "e": []} for r in rotulos]
        mensaje = {"content": json.dumps({"parejas": parejas})}
        return httpx.Response(200, json={"choices": [{"message": mensaje}]})

    primera = planos.cruzar_planos([caso[:2]], caso[2], cliente_que(responder))
    enviadas = len(preguntas)
    assert enviadas and not any("sin responder" in a for a in primera[1])
    assert planos.cruzar_planos([caso[:2]], caso[2], cliente_que(responder)) == primera
    assert len(preguntas) == enviadas
