from compatibilizador import reglas
from compatibilizador.itemizado import Partida

EETT = """2. OBRA GRUESA
2.3.2. HORMIGÓN DE FUNDACIONES, GRADO G-15:
Se ejecutará según cálculo.
2.6.4.  HORMIGÓN DE RADIER, GRADO G-25:
El hormigón de radier será del grado G-15 con 10 cm de espesor.
2.7.8. CUBIERTA ZINC ALUM 0.4 MM
0.4 mm conformada en taller.
2.7.9. HOJALATERIA DE ZINC 0.50 MM
Según plano.
4.3.1.2.2. EXCAVACION EN ZANJA 0-3.5 M.
La excavación tendrá ancho basal igual a D+0,6 m
6.2.
PUERTA PEATONAL 1 MT, H=2.00
Se instalará portón peatonal metálico de 1,2 mt de ancho
8.1. LETRERO DE OBRA
Según formato."""

FILAS = [
    ("2", "OBRA GRUESA", "", None),
    ("2.3.2", "HORMIGON DE FUNDACIONES, GRADO G-20", "M3", 5.0),
    ("2.6.4", "HORMIGON DE RADIER, GRADO G-25", "M3", 10.1),
    ("2.7.8", "CUBIERTA ZINC ALUM 0,40 MM", "M2", 90.0),
    ("2.7.9", "HOJALATERIA DE ZINC 0,4 MM", "ML", 30.0),
    ("4.3.1.2.2", "EXCAVACION EN ZANJA 0-3.5 M", "M3", 12.0),
    ("6.2", "PUERTA PEATONAL 1 MT, H=2.00", "UN", 1.0),
    ("9.1", "ASEO Y ENTREGA", "GL", 1.0),
]


def documento(texto, sha):
    return {
        "id_documento": sha * 64,
        "paginas": [{"ubicacion": {"pagina": 1, "hoja": None, "celdas": None}, "texto": texto}],
    }


def caso():
    partidas = [Partida(i, n, u, c, 1, f"{i} | {n} | {u} | {c}") for i, n, u, c in FILAS]
    return (
        documento(EETT, "a"),
        documento("\n".join(p.linea for p in partidas), "b"),
        partidas,
    )


def test_salen_los_seis_casos_y_ninguno_mas():
    candidatos = reglas.aplicar(*caso())
    assert [c["id"] for c in candidatos] == [
        "R1a-2.6.4",  # título G-25, cuerpo G-15
        "R1b-2.3.2",  # EETT G-15, itemizado G-20
        "R2-2.7.9",  # EETT 0.50 mm, itemizado 0,4 mm
        "R2a-6.2",  # título en dos líneas: 1 mt contra 1,2 mt
        "R3-9.1",  # ítem sin partida
        "R4-8.1",  # partida sin ítem
    ]


def test_cada_cita_aparece_literal_en_su_documento():
    eett, itemizado, partidas = caso()
    textos = {
        d["id_documento"][:16]: " ".join(d["paginas"][0]["texto"].split())
        for d in (eett, itemizado)
    }
    for candidato in reglas.aplicar(eett, itemizado, partidas):
        assert candidato["citas"]
        for cita in candidato["citas"]:
            assert " ".join(cita["texto"].split()) in textos[cita["documento"]]


def test_grados_y_medidas():
    assert reglas.grados("G 25 y h20") == {"G-25", "H-20"}
    assert reglas.medidas("0,40 MM") == reglas.medidas("0.4 mm") == {(0.4, "mm")}
    assert reglas.medidas("2 mts y 15 lbs") == {(2.0, "m"), (15.0, "lb")}


def test_la_misma_resistencia_en_dos_normas_no_se_marca():
    eett = documento("2.1. RADIER GRADO G-25\nHormigón H25 según cálculo.", "a")
    assert (
        reglas.aplicar(eett, documento("", "b"), [Partida("2.1", "RADIER G-25", "M3", 1, 1, "")])
        == []
    )


def test_un_indice_no_duplica_ni_tapa_la_partida():
    eett = documento("2.1. RADIER G-25\n2.2. MURO\n2.1. RADIER G-25\nGrado G-15.", "a")
    assert [c["id"] for c in reglas.solo_eett(eett, reglas.titulos_eett(eett))] == ["R1a-2.1"]


OTROS_FORMATOS = """2.-OBRA GRUESA
2.3. -  Excavaciones y movimientos de tierra.
Se ejecutarán según planos.
1.- se deberá considerar el retiro de escombros.
3.2.-Pilar
10.10-. Monomando Gerontológica
15 cm al 95% del Proctor mod.
2.1. Nivelación y trazado                                   ML
2.2.- Escarpe                                               M2
2.5 Se instalará según indicación del fabricante."""


def test_titulos_con_guion_y_con_columna_de_unidad():
    titulos = reglas.titulos_eett(documento(OTROS_FORMATOS, "a"))
    assert [(t.numero, t.nombre) for t in titulos] == [
        ("2", "OBRA GRUESA"),
        ("2.3", "Excavaciones y movimientos de tierra"),
        ("3.2", "Pilar"),
        ("10.10", "Monomando Gerontológica"),
        ("2.1", "Nivelación y trazado"),
        ("2.2", "Escarpe"),
    ]
    assert titulos[-1].linea == "2.2.- Escarpe"
    assert titulos[1].linea == "2.3. -  Excavaciones y movimientos de tierra."


def test_varios_espacios_tras_el_numero_no_esconden_el_titulo():
    (titulo,) = reglas.titulos_eett(documento("2.6.4.     HORMIGÓN DE RADIER      M3", "a"))
    assert (titulo.numero, titulo.nombre) == ("2.6.4", "HORMIGÓN DE RADIER")


def test_titulos_en_minuscula_si_el_documento_usa_ese_estilo():
    texto = "03.01   Hormigón de fundaciones\nSe exige H30.\n1.80 metros de alto"
    (titulo,) = reglas.titulos_eett(documento(texto, "a"))
    assert (titulo.numero, titulo.nombre) == ("03.01", "Hormigón de fundaciones")


def test_la_misma_medida_en_otra_unidad_no_se_marca():
    assert reglas.magnitudes("RADIER ESPESOR 10 cm") == reglas.magnitudes("RADIER E=100 MM")
    assert reglas.magnitudes("0,1 m") == reglas.magnitudes("10 cms")
    assert reglas.magnitudes("10 cm") != reglas.magnitudes("15 cm")
    assert reglas.magnitudes("15 lb") != reglas.magnitudes("15 mm")
