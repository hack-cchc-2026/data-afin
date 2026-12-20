"""Reglas para páginas leídas de una imagen: un error de lectura no puede volverse un hallazgo."""

import openpyxl
import pymupdf

from compatibilizador import cruce, extraccion, imagen, planos, reglas
from compatibilizador.itemizado import Partida, leer


def documento(nombre, *paginas, de_imagen=True):
    return {
        "id_documento": nombre.ljust(64, "0"),
        "nombre_archivo": nombre,
        "formato": "pdf",
        "avisos": [],
        "paginas": [
            {"ubicacion": {"pagina": n}, "texto": t, "lineas": [], "de_imagen": de_imagen}
            for n, t in enumerate(paginas, 1)
        ],
    }


def partida(item, nombre):
    return Partida(item=item, nombre=nombre, unidad="M2", cantidad=1.0, linea=nombre, pagina=1)


def test_corrige_numero_y_cifras_mal_leidas_solo_si_el_itemizado_lo_confirma():
    eett = documento(
        "EETT.pdf",
        "1.1.21. SERVICIOS HIGIENICOS\n9.1. AISLACION TERMICA S0 MM\n5.5. COSTANERAS 2 CM",
    )
    titulos = [
        reglas.Titulo("1.1.21", "SERVICIOS HIGIENICOS UNI...", 1, "1.1.21. SERVICIOS HIGIENICOS"),
        reglas.Titulo("9.1", "AISLACION TERMICA S0 MM", 1, "9.1. AISLACION TERMICA S0 MM"),
        reglas.Titulo("5.5", "COSTANERAS 2 CM", 1, "5.5. COSTANERAS 2 CM"),
    ]
    partidas = [
        partida("1.1.2.1", "Servicios higiénicos"),
        partida("9.1", "Aislación térmica 50 mm"),
        partida("5.5", "Costaneras 3 cm"),
    ]
    a, b, c = reglas.ajustar_escaneo(eett, titulos, partidas)
    assert (a.numero, a.nombre) == ("1.1.2.1", "SERVICIOS HIGIENICOS")
    assert b.nombre == "AISLACION TERMICA 50 MM"
    assert b.linea == "9.1. AISLACION TERMICA S0 MM"  # la cita no se toca
    assert c.nombre == "COSTANERAS 2 CM"  # esa diferencia es real


def test_el_itemizado_con_n_e_item_por_nombre(tmp_path):
    libro = openpyxl.Workbook()
    for fila in (
        ["N°", "ITEM", "UNIDAD", "CANTIDAD", "PRECIO UNITARIO", "TOTAL"],
        ["2.1", "FUNDACIONES"],
        ["2.1.3", "Emplantillado 5cm", "M3", 1.2, None, 0],
    ):
        libro.active.append(fila)
    ruta = tmp_path / "PPTO.xlsx"
    libro.save(ruta)
    halladas = [p for p in leer(ruta)[1] if not p.es_titulo]
    assert [(p.item, p.nombre, p.cantidad) for p in halladas] == [
        ("2.1.3", "Emplantillado 5cm", 1.2)
    ]
    assert cruce.ES_ITEMIZADO.search("8-PPTO-SEDE.xlsx")


def test_hormigon_de_un_digito():
    assert reglas.resistencias("emplantillado grado H-5 de dosificación") == {5}
    assert reglas.resistencias("HORMIGON EMPLANTILLADO: GRADO G10") == {10}
    assert reglas.resistencias("pieza H 5 mm") == set()


def _pareja(texto_eett, texto_plano, tipo=reglas.DIMENSION):
    return {
        "tipo": tipo,
        "citas": [
            {"documento": "e", "pagina": 1, "texto": texto_eett},
            {"documento": "PLANO.pdf0000000", "pagina": 1, "texto": texto_plano},
        ],
    }


def test_descarta_parejas_que_los_documentos_explican():
    titulos = [
        reglas.Titulo("5.6", "PLETINAS", 1, "5.6 PLETINAS", [(1, "pletinas de acero (4 mm)")]),
        reglas.Titulo(
            "7.1", "PILARES", 2, "7.1 PILARES", [(2, "una pletina pintada negra de"), (2, "3 mm")]
        ),
    ]
    plano = documento(
        "PLANO.pdf", "PLETINA PINTADO NEGRO 3mm\nPVC 110 m\nEMPLANTILLADO ESPESOR 10 CM"
    )
    parejas = [
        _pareja("pletinas de acero (4 mm)", "PLETINA PINTADO NEGRO 3mm"),  # lo pide 7.1
        _pareja("PVC 100 mm", "PVC 110 m"),  # unidad mal leída
        _pareja("EMPLANTILLADO 5 CM", "EMPLANTILLADO ESPESOR 10 CM"),  # real
    ]
    quedan = planos._descartar(parejas, titulos, [plano])
    assert [p["citas"][1]["texto"] for p in quedan] == ["EMPLANTILLADO ESPESOR 10 CM"]


def test_las_laminas_de_deslindes_no_se_envian():
    plano = documento("PLANO.pdf", "DESLINDES\nNORTE: PEDRO SOTO 25 m", "RADIER 10 cm")
    assert [f.texto for f in planos.fragmentos_planos([plano])] == ["RADIER 10 cm"]


def test_una_pagina_escaneada_se_lee_y_se_marca(tmp_path):
    original = pymupdf.open()
    pagina = original.new_page(width=600, height=300)
    pagina.insert_text((40, 120), "2.1.3 EMPLANTILLADO 10 CM", fontsize=24)
    foto = pagina.get_pixmap(dpi=150)
    escaneo = pymupdf.open()
    escaneo.new_page(width=600, height=300).insert_image((0, 0, 600, 300), pixmap=foto)
    ruta = tmp_path / "EETT.pdf"
    escaneo.save(ruta)
    leido = extraccion.extraer(ruta)
    assert leido["paginas"][0]["de_imagen"] is True
    assert "EMPLANTILLADO" in leido["paginas"][0]["texto"]
    assert any("escaneadas" in a for a in leido["avisos"])
    assert imagen.CONFIANZA >= 0.5


def test_la_misma_diferencia_en_dos_laminas_es_un_hallazgo():
    def de_lamina(n, elemento):
        base = _pareja("emplantillado grado H-5", "EMPLANTILLADO: GRADO G10")
        return base | {"id": f"IA-{n}", "titulo": f"{elemento}: H-5 en EETT y G10 en plano"}

    quedan = planos._sin_repetir([de_lamina(1, "Emplantillado"), de_lamina(2, "Hormigón")])
    assert [c["id"] for c in quedan] == ["IA-1"]


def test_un_rango_o_una_alternativa_no_es_una_medida():
    for texto in ("WC ALTURA 46 A 48 CM", "CAÑERIA PVC (D = 32 ó 25mm)", "PVC de 75 y 100 mm"):
        assert planos._de_clase(texto, "largo") == set()
    assert planos._de_clase("EMPLANTILLADO 10 CM", "largo") == {100.0}


def test_dos_textos_lejanos_en_la_lamina_no_se_unen():
    def lamina(caja_cota):
        d = documento("PLANO.pdf", "BASURERO\n0.80m", de_imagen=False)
        d["paginas"][0]["lineas"] = [
            {"inicio": 0, "fin": 8, "caja": [100, 100, 140, 106]},
            {"inicio": 9, "fin": 14, "caja": caja_cota},
        ]
        return [f.texto for f in planos.fragmentos_planos([d])]

    assert lamina([100, 107, 125, 113]) == ["BASURERO\n0.80m"]
    assert lamina([100, 160, 125, 166]) == ["0.80m"]
    assert lamina([300, 100, 325, 106]) == ["0.80m"]


def test_titulo_en_minusculas_bajo_su_numero():
    texto = (
        "3.4.1. \nEmplantillado muro de contención N°1. \nCapa de hormigón de 5 cm.\n"
        "3.4.2. \nArmadura muro\n1.80\nMetros de alto"
    )
    titulos = reglas.titulos_eett(documento("EETT.pdf", texto, de_imagen=False))
    assert [(t.numero, t.nombre) for t in titulos] == [
        ("3.4.1", "Emplantillado muro de contención N°1"),
        ("3.4.2", "Armadura muro"),
    ]


def test_si_otra_lamina_confirma_la_medida_no_hay_contradiccion():
    pareja = _pareja("3.6.5. Radier de hormigón e=10cm", "Radier de Hormigón e=7 cm")
    solo = documento("PLANO.pdf", "Radier de Hormigón e=7 cm")
    ambas = documento("PLANO.pdf", "Radier de Hormigón e=7 cm", "Radier de Hormigón e= 10cm")
    assert planos._descartar([pareja], [], [solo]) == [pareja]
    descartados = []
    assert planos._descartar([pareja], [], [ambas], descartados) == []
    assert "Otro rótulo de los planos" in descartados[0]["motivo"]
