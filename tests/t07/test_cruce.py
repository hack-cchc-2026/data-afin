"""Las reglas detectan contradicciones sembradas y no marcan partidas consistentes."""

from __future__ import annotations

from licitaciones_mpub.cruce import reglas
from licitaciones_mpub.cruce.itemizado import Partida, _item, _texto

EETT_TEXTO = """1.1 INSTALACIÓN DE FAENAS:
Se consulta la instalación de faenas.
2.3.2. HORMIGÓN DE FUNDACIONES GRADO G-15:
El hormigón será G15 con 20% de bolón desplazador.
2.6.4.  HORMIGÓN DE RADIER, GRADO G-25:
El hormigón a ejecutar será del grado G-15, de un espesor de 10 cm.
2.7.5 CUBIERTA ZINC ALUM ONDA ESTÁNDAR 0.4 MM:
Plancha de 0.4 mm de espesor.
2.7.9 FORRO GALVANIZADO DE 0.50 MM
Forro según plano.
4.3.1.2.2. EXCAVACION EN ZANJA 0-3.5 M.
El ancho basal de la excavación en zanja será igual a D+0,6 m.
6.2.
PUERTA PEATONAL 1 MT, H=2.00
Corresponde a la confección del portón peatonal metálico de 1,2 mt de ancho.
8.1 PARTIDA QUE NADIE COBRA
Se describe algo sin ítem.
0.4 mm conformada en taller, no es un título.
"""


def _doc(texto: str, sha: str = "a" * 64) -> dict:
    return {
        "id_documento": sha,
        "paginas": [{"ubicacion": {"pagina": 1}, "texto": texto}],
    }


def _partida(
    item: str, nombre: str, unidad: str = "M2", cantidad: float | None = 1.0
) -> Partida:
    return Partida(
        item, nombre, unidad, cantidad, 1, f"{item} | {nombre} | {unidad} | 1"
    )


PARTIDAS = [
    _partida("1.1", "INSTALACION DE FAENAS", "MES"),
    _partida("2.3.2", "HORMIGON DE  FUNDACIONES GRADO G-20", "M3"),
    _partida("2.6.4", "HORMIGON DE RADIER, GRADO G-25", "M3"),
    _partida("2.7.5", "CUBIERTA ZINC ALUM ONDA ESTANDAR 0,40 MM"),
    _partida("2.7.9", "FORRO GALVANIZADO DE 0,4 MM", "ML"),
    _partida("4.3.1.2.2", "EXCAVACION EN ZANJA 0-3,5 M", "M3"),
    _partida("6.2", "PUERTA PEATONAL 1 MT, H=2,00", "UNI"),
    _partida("9", "CAPITULO SIN UNIDAD", "", None),
    _partida("9.1", "ALGO QUE LAS EETT NO DESCRIBEN", "GL"),
]


def _ids() -> dict[str, dict]:
    return {
        c["id"]: c
        for c in reglas.aplicar(_doc(EETT_TEXTO), _doc("", "b" * 64), PARTIDAS)
    }


def test_titulos_con_numero_en_la_misma_linea_o_en_la_anterior():
    titulos = {t.numero: t for t in reglas.titulos_eett(_doc(EETT_TEXTO))}
    assert "0.4" not in titulos
    assert titulos["2.6.4"].nombre == "HORMIGÓN DE RADIER, GRADO G-25"
    assert titulos["6.2"].nombre == "PUERTA PEATONAL 1 MT, H=2.00"
    assert titulos["6.2"].linea == "6.2. PUERTA PEATONAL 1 MT, H=2.00"
    assert titulos["6.2"].cuerpo[0][1].startswith("Corresponde")


def test_grados_y_medidas_se_normalizan():
    assert reglas.grados("grado G-25, H 20 y h15") == {"G-25", "H-20", "H-15"}
    assert reglas.medidas("0,40 MM") == reglas.medidas("0.4 mm")
    assert reglas.medidas("1 MT y 8 cms.") == {(1.0, "m"), (8.0, "cm")}


def test_detecta_lo_sembrado_y_nada_mas():
    ids = _ids()
    assert set(ids) == {
        "R1a-2.6.4",  # título G-25, texto G-15
        "R1b-2.3.2",  # EETT G-15, itemizado G-20
        "R2-2.7.9",  # 0,50 mm contra 0,4 mm
        "R2a-6.2",  # título 1 m, texto 1,2 m
        "R3-9.1",  # ítem sin especificación
        "R4-8.1",  # especificación sin ítem
    }
    assert ids["R1a-2.6.4"]["tipo"] == "Especificación contradictoria"
    assert ids["R2-2.7.9"]["tipo"] == "Dimensión distinta"
    assert ids["R3-9.1"]["tipo"] == "Partida sin especificación"
    assert ids["R4-8.1"]["tipo"] == "Especificación sin partida"


def test_cada_candidato_cita_texto_literal_de_su_documento():
    for candidato in _ids().values():
        assert candidato["citas"]
        for cita in candidato["citas"]:
            fuente = EETT_TEXTO if cita["documento"] == "a" * 16 else None
            if fuente is not None:
                assert " ".join(cita["texto"].split()) in " ".join(fuente.split())
            else:
                assert any(cita["texto"] == p.linea for p in PARTIDAS)


def test_item_y_texto_de_celdas():
    assert _item(2.0) == "2"
    assert _item("1.10") == "1.10"
    assert _item("4.1.1.") == "4.1.1"
    assert _texto(311.6) == "311,6"
    assert _texto(3.8000000000000003) == "3,8"
    assert _texto(5.0) == "5"
    assert _texto("  HORMIGON DE   RADIER ") == "HORMIGON DE RADIER"


def test_titulos_escritos_con_guion():
    texto = """2.-OBRA GRUESA
2.3. -  Excavaciones y movimientos de tierra.
Se ejecutarán según planos.
1.- se deberá considerar el retiro de escombros.
3.2.-Pilar
10.10-. Monomando Gerontológica
15 cm al 95% del Proctor mod.
2.1. Nivelación y trazado                                   ML
2.2.- Escarpe                                               M2
2.5 Se instalará según indicación del fabricante.
"""
    titulos = reglas.titulos_eett(_doc(texto))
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


def test_itemizado_en_xlsx_con_numeros_terminados_en_guion(tmp_path):
    import openpyxl

    from licitaciones_mpub.cruce import itemizado

    libro = openpyxl.Workbook()
    hoja = libro.active
    for fila in [
        ["PRESUPUESTO"],
        ["Nº", "PARTIDAS", "UNIDAD", "CANTIDAD", "PRECIO", "TOTAL"],
        ["2.4.-", "FUNDACIONES"],
        ["2.4.1.-", "EMPLANTILLADO", "M3", None, 0, 0],
        ["3.1-", "TABIQUERÍA DE MADERA", "M2", 12.5, 0, 0],
    ]:
        hoja.append(fila)
    ruta = tmp_path / "Formato_Presupuesto.xlsx"
    libro.save(ruta)

    documento, partidas = itemizado.leer(ruta)
    assert [(p.item, p.nombre, p.unidad, p.cantidad) for p in partidas] == [
        ("2.4", "FUNDACIONES", "", None),
        ("2.4.1", "EMPLANTILLADO", "M3", None),
        ("3.1", "TABIQUERÍA DE MADERA", "M2", 12.5),
    ]
    assert partidas[0].es_titulo and not partidas[2].es_titulo
    assert documento["formato"] == "xlsx"
    pagina = documento["paginas"][0]
    for linea in pagina["lineas"]:
        assert pagina["texto"][linea["inicio"] : linea["fin"]] in pagina["texto"].split(
            "\n"
        )
    assert partidas[1].linea in pagina["texto"]
