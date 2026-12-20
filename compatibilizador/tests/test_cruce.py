import json

import openpyxl
import pytest

from compatibilizador import cruce

EETT = "2.6.4. HORMIGÓN DE RADIER, GRADO G-25:\nEl hormigón será del grado G-15."


def guardar(datos, nombre, texto):
    ruta = datos / "interim" / "P1" / "adjuntos" / f"{nombre}.json"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    pagina = {"ubicacion": {"pagina": 1, "hoja": None, "celdas": None}, "texto": texto}
    contenido = {"id_documento": nombre.ljust(64, "0"), "nombre_archivo": nombre}
    ruta.write_text(json.dumps(contenido | {"paginas": [pagina]}), encoding="utf-8")


def candidatos(datos):
    ruta = datos / "processed" / "cruce" / "P1" / "candidatos.json"
    return json.loads(ruta.read_text(encoding="utf-8"))


def test_sin_eett_no_hay_cruces_pero_el_archivo_queda(datos):
    guardar(datos, "bases.pdf", "nada")
    resumen = cruce.cruzar("P1")
    assert resumen["candidatos"] == 0
    assert "no se encontraron las EETT" in resumen["avisos"][0]
    assert candidatos(datos) == []


def test_solo_con_eett_corre_lo_interno_y_avisa_lo_que_falta(datos):
    guardar(datos, "EETT.pdf", EETT)
    resumen = cruce.cruzar("P1")
    assert [c["id"] for c in candidatos(datos)] == ["R1a-2.6.4"]
    assert len(resumen["avisos"]) == 2


def test_un_itemizado_danado_no_detiene_el_cruce(datos):
    guardar(datos, "EETT.pdf", EETT)
    ruta = datos / "raw" / "P1" / "Itemizado.xls"
    ruta.parent.mkdir(parents=True)
    ruta.write_bytes(b"no soy excel")
    resumen = cruce.cruzar("P1")
    assert resumen["candidatos"] == 1
    assert "no se pudo leer" in resumen["avisos"][0]


@pytest.mark.parametrize("con_ia", [True, False])
def test_sin_clave_los_planos_se_cruzan_solo_por_reglas(datos, con_ia):
    guardar(datos, "EETT.pdf", EETT)
    guardar(datos, "Plano.pdf", "RADIER AFINADO H25")
    assert any("sin modelo" in a for a in cruce.cruzar("P1", con_ia=con_ia)["avisos"])


def test_avisa_si_casi_no_reconoce_partidas(datos):
    guardar(datos, "EETT.pdf", "Texto corrido sin partidas numeradas.")
    assert "Revisión incompleta" in cruce.cruzar("P1")["avisos"][0]


def test_cruza_con_un_itemizado_en_xlsx(datos):
    guardar(datos, "EETT.pdf", EETT)
    ruta = datos / "raw" / "P1" / "Itemizado.xlsx"
    ruta.parent.mkdir(parents=True)
    libro = openpyxl.Workbook()
    libro.active.append(["Nº", "PARTIDAS", "UNIDAD", "CANTIDAD"])
    libro.active.append(["2.6.4.-", "HORMIGON DE RADIER, GRADO G-20", "M3", 10])
    libro.save(ruta)
    resumen = cruce.cruzar("P1")
    assert resumen["partidas"] == 1
    assert not any("no se encontró un itemizado" in a for a in resumen["avisos"])


def test_con_pocos_titulos_no_afirma_que_falten_partidas(datos):
    guardar(datos, "EETT.pdf", "Texto corrido sin partidas numeradas.")
    ruta = datos / "raw" / "P1" / "Itemizado.xlsx"
    ruta.parent.mkdir(parents=True)
    libro = openpyxl.Workbook()
    libro.active.append(["ITEM", "PARTIDA", "UNIDAD", "CANTIDAD"])
    libro.active.append(["2.6.4", "HORMIGON DE RADIER", "M3", 10])
    libro.save(ruta)
    resumen = cruce.cruzar("P1")
    assert resumen["candidatos"] == 0
    assert any("No se informan 1 partidas" in a for a in resumen["avisos"])
    fuera = datos / "processed" / "cruce" / "P1" / "descartados.json"
    assert [d["id"] for d in json.loads(fuera.read_text(encoding="utf-8"))] == ["R3-2.6.4"]


def itemizado(datos, nombre, *filas):
    ruta = datos / "raw" / "P1" / nombre
    ruta.parent.mkdir(parents=True, exist_ok=True)
    libro = openpyxl.Workbook()
    libro.active.append(["ITEM", "PARTIDA", "UNIDAD", "CANTIDAD"])
    for fila in filas:
        libro.active.append(fila)
    libro.save(ruta)


ARQUITECTURA = "1.1. HORMIGÓN DE RADIER G-25\n1.2. CIELO YESO CARTÓN 15 MM\n1.3. PINTURA INTERIOR"
ELECTRICA = "1.1. TABLERO GENERAL\n1.2. CANALIZACIÓN PVC 25 MM\n1.3. LUMINARIAS LED"
DE_ARQUITECTURA = (
    ["1.1", "HORMIGON DE RADIER G-20", "M3", 10],
    ["1.2", "CIELO YESO CARTON 15 MM", "M2", 5],
    ["1.3", "PINTURA INTERIOR", "M2", 5],
)
DE_ELECTRICIDAD = (
    ["1.1", "TABLERO GENERAL", "UN", 1],
    ["1.2", "CANALIZACION PVC 32 MM", "ML", 50],
    ["1.4", "MALLA A TIERRA", "GL", 1],
)


def test_cada_eett_se_cruza_con_su_itemizado(datos):
    guardar(datos, "EETT arquitectura.pdf", ARQUITECTURA)
    guardar(datos, "EETT electricidad.pdf", ELECTRICA)
    itemizado(datos, "Itemizado arquitectura.xlsx", *DE_ARQUITECTURA)
    itemizado(datos, "Itemizado electricidad.xlsx", *DE_ELECTRICIDAD)
    resumen = cruce.cruzar("P1")
    # Las dos usan los mismos números: no se mezclan ni se pisan.
    assert {c["id"]: c["titulo"] for c in candidatos(datos)} == {
        "R1b-1.1": "Partida 1.1: G-25 en EETT y G-20 en itemizado",
        "R2-1.2-d2.2": "Partida 1.2: 25 mm en EETT y 32 mm en itemizado",
        "R3-1.4-d2": "Partida 1.4 del itemizado sin especificación",
        "R4-1.3-d2": "Partida 1.3 de las EETT sin ítem en el itemizado",
    }
    assert (resumen["partidas"], resumen["titulos_eett"]) == (6, 6)


def test_un_solo_itemizado_para_dos_eett(datos):
    guardar(datos, "EETT arquitectura.pdf", ARQUITECTURA)
    electrica = "\n".join("2" + linea[1:] for linea in ELECTRICA.split("\n"))
    guardar(datos, "EETT electricidad.pdf", electrica)
    de_electrica = [["2" + f[0][1:], *f[1:]] for f in DE_ELECTRICIDAD]
    itemizado(datos, "Itemizado.xlsx", *DE_ARQUITECTURA, *de_electrica)
    cruce.cruzar("P1")
    # Lo que está en una EETT no falta porque no esté en la otra.
    assert {c["id"] for c in candidatos(datos) if c["id"].startswith("R3")} == {"R3-2.4"}
    assert {c["id"] for c in candidatos(datos) if c["id"].startswith("R4")} == {"R4-2.3-d2"}


def test_avisa_lo_repetido_y_lo_que_no_se_comparo(datos):
    guardar(datos, "EETT.docx", ARQUITECTURA)
    guardar(datos, "EETT.pdf", ARQUITECTURA)
    guardar(datos, "EETT electricidad.pdf", ELECTRICA)
    itemizado(datos, "Itemizado.xlsx", *DE_ARQUITECTURA)
    itemizado(datos, "Presupuesto.xlsx", *DE_ARQUITECTURA, ["", "Sin IVA", "", ""])
    avisos = "\n".join(cruce.cruzar("P1")["avisos"])
    assert "EETT.docx repite las partidas de EETT.pdf" in avisos
    assert "Presupuesto.xlsx repite las partidas de Itemizado.xlsx" in avisos
    assert "EETT electricidad.pdf no se comparó" in avisos


def test_las_otras_eett_tambien_se_cruzan_con_los_planos(datos):
    guardar(datos, "EETT obra.pdf", EETT + "\n2.7. OTRA PARTIDA:\nSin valores.")
    guardar(
        datos,
        "EETT fundaciones.pdf",
        "3.1. HORMIGÓN DE CIMIENTOS CORRIDOS, GRADO G-15:\nSegún planos.",
    )
    guardar(datos, "Plano.pdf", "CIMIENTOS CORRIDOS H20")
    cruce.cruzar("P1")
    assert any(c["id"].startswith("RP-") for c in candidatos(datos))


def test_muchas_partidas_que_no_calzan_son_un_aviso_y_no_cien_hallazgos(datos):
    letras = "ABCDEFGHIJKL"
    guardar(
        datos, "EETT.pdf", "\n".join(f"3.{n}. PUERTA TIPO {c}" for n, c in enumerate(letras, 1))
    )
    itemizado(
        datos,
        "Itemizado.xlsx",
        *[[f"1.{n}", f"TABLERO {c}", "UN", 1] for n, c in enumerate(letras, 1)],
    )
    resumen = cruce.cruzar("P1")
    assert resumen["candidatos"] == 0
    assert any("sus partidas no calzan" in a for a in resumen["avisos"])


def test_cada_hoja_del_itemizado_se_compara_aparte(datos):
    guardar(datos, "EETT.pdf", ARQUITECTURA)
    itemizado(datos, "Itemizado.xlsx", *DE_ARQUITECTURA)
    ruta = datos / "raw" / "P1" / "Itemizado.xlsx"
    libro = openpyxl.load_workbook(ruta)
    hoja = libro.create_sheet("Electricidad")
    for fila in (["ITEM", "PARTIDA", "UNIDAD", "CANTIDAD"], *DE_ELECTRICIDAD):
        hoja.append(fila)
    libro.save(ruta)
    resumen = cruce.cruzar("P1")
    assert [c["id"] for c in candidatos(datos)] == ["R1b-1.1"]
    assert any("(hoja «Electricidad») no se comparó" in a for a in resumen["avisos"])
    assert resumen["partidas"] == 6


def test_la_aclaracion_de_incluido_no_cambia_el_nombre(datos):
    guardar(datos, "EETT.pdf", "3.13.03. Bisagras\n3.13.04. Manillas")
    itemizado(
        datos,
        "Itemizado.xlsx",
        ["3.13.03", "Bisagras (incuido en puertas de madera pintadas)", "UN", None],
        ["3.13.04", "Topes de goma", "UN", 2],
    )
    cruce.cruzar("P1")
    assert [c["id"] for c in candidatos(datos)] == ["R3n-3.13.04"]
