import json
from itertools import pairwise

import pymupdf
import pytest

from compatibilizador import extraccion, paquete

LINEAS = ["2.6.4. HORMIGÓN DE RADIER, GRADO G-25:", "El hormigón será del grado G-15."]
PAGINA = "\n".join(LINEAS)


def candidato(identificador, citas, **otros):
    base = {"id": identificador, "titulo": "t", "severidad": "alta"}
    return base | {"citas": citas} | otros


def cita(texto, pagina=1, documento="EETT"):
    return {"documento": documento, "pagina": pagina, "texto": texto, "etiqueta": "e"}


@pytest.fixture
def proyecto(datos):
    ruta = datos / "raw" / "P1" / "adjuntos" / "EETT.pdf"
    ruta.parent.mkdir(parents=True)
    with pymupdf.open() as documento:
        hoja = documento.new_page()
        for n, linea in enumerate(LINEAS):
            hoja.insert_text((72, 100 + 40 * n), linea)
        documento.save(ruta)
    assert extraccion.extraer_proyecto("P1") == []

    def con(candidatos, modulo="manual"):
        salida = datos / "processed" / modulo / "P1" / "candidatos.json"
        salida.parent.mkdir(parents=True, exist_ok=True)
        salida.write_text(json.dumps(candidatos), encoding="utf-8")

    return con


def leer(destino):
    return json.loads((destino / "P1" / "paquete.json").read_text(encoding="utf-8"))


def test_ubicar_devuelve_el_tramo_original():
    inicio, fin = paquete.ubicar("hormigon de radier,   grado g-25", PAGINA)
    assert PAGINA[inicio:fin] == "HORMIGÓN DE RADIER, GRADO G-25"


@pytest.mark.parametrize("falsa", ["radier de hormigón G-25", "grado G-40", "", "  \n "])
def test_ubicar_no_acepta_aproximaciones(falsa):
    assert paquete.ubicar(falsa, PAGINA) is None


def test_solo_entra_lo_verificado_y_el_resto_dice_por_que(proyecto, tmp_path):
    proyecto(
        [
            candidato("A", [cita("grado g-25"), cita("grado G-15")]),
            candidato("B", [cita("grado G-25"), cita("grado G-99")]),
            candidato("C", [cita("grado G-25", pagina=2)]),
            candidato("D", [cita("grado G-25", documento="Otro.pdf")]),
            candidato("E", []),
        ]
    )
    sitio = tmp_path / "sitio"
    resumen = paquete.armar("P1", sitio)
    datos = leer(sitio)
    assert (resumen["candidatos"], resumen["hallazgos"]) == (5, 1)
    assert [s["id"] for s in datos["sin_verificar"]] == ["B", "C", "D", "E"]
    assert all(s["motivo"] for s in datos["sin_verificar"])

    citas = datos["hallazgos"][0]["citas"]
    assert citas[0]["texto"] == "GRADO G-25"  # el del documento, no el del candidato
    for una in citas:
        assert (sitio / "P1" / una["imagen"]).read_bytes().startswith(b"\x89PNG")
    crudo = (sitio / "P1" / "paquete.json").read_text(encoding="utf-8")
    assert str(tmp_path) not in crudo and tmp_path.name not in crudo and "_cajas" not in crudo


def test_reemplaza_excluye_al_cubierto(proyecto, tmp_path):
    proyecto(
        [candidato("A", [cita("G-25")]), candidato("B", [cita("G-15")], reemplaza=["A"])],
    )
    paquete.armar("P1", tmp_path / "sitio")
    assert [h["id"] for h in leer(tmp_path / "sitio")["hallazgos"]] == ["B"]


def test_indice_agrega_y_reemplaza_sin_duplicar(tmp_path):
    for codigo, total in (("P1", 1), ("P2", 2), ("P1", 5)):
        entrada = {"codigo": codigo, "nombre": codigo, "hallazgos": total}
        paquete.actualizar_indice(tmp_path, entrada)
    indice = json.loads((tmp_path / "indice.json").read_text(encoding="utf-8"))
    assert {e["codigo"]: e["hallazgos"] for e in indice} == {"P1": 5, "P2": 2}


@pytest.mark.parametrize("giro", [0, 90, 270])
def test_el_recorte_muestra_la_cita_aunque_la_lamina_este_girada(tmp_path, giro):
    pdf = tmp_path / "Plano.pdf"
    with pymupdf.open() as documento:
        hoja = documento.new_page(width=1500, height=1000)
        hoja.insert_text((300, 200), "CIMIENTO H20")
        hoja.set_rotation(giro)
        documento.save(pdf)
    caja = extraccion.extraer(pdf)["paginas"][0]["lineas"][0]["caja"]
    imagen = pymupdf.Pixmap(str(paquete.recortar(pdf, 1, [caja], tmp_path / "r.png")))
    amarillos = sum(
        imagen.pixel(x, y)[2] < 220 and imagen.pixel(x, y)[0] > 240
        for x in range(0, imagen.width, 4)
        for y in range(0, imagen.height, 4)
    )
    assert amarillos > 50


def test_el_recorte_tapa_el_rut(tmp_path):
    pdf = tmp_path / "Plano.pdf"
    with pymupdf.open() as documento:
        hoja = documento.new_page(width=1500, height=1000)
        hoja.insert_text((300, 200), "CIMIENTO H20")
        hoja.insert_text((300, 240), "12.345.678-9")
        documento.save(pdf)
    caja = extraccion.extraer(pdf)["paginas"][0]["lineas"][0]["caja"]
    ruta = paquete.recortar(pdf, 1, [caja], tmp_path / "r.png")
    imagen = pymupdf.Pixmap(str(ruta))
    # Con el RUT tapado no queda tinta en la mitad inferior del recorte.
    inferior = range(imagen.height * 5 // 8, imagen.height)
    assert all(min(imagen.pixel(x, y)) > 250 for y in inferior for x in range(0, imagen.width, 2))


def test_el_documento_citable_manda_sobre_el_texto_extraido(datos):
    for ruta, texto in (
        ("interim/P1/adjuntos/i.json", "1\tA"),
        ("processed/cruce/P1/documentos/i.json", "1 | A"),
    ):
        destino = datos / ruta
        destino.parent.mkdir(parents=True)
        contenido = {"id_documento": "a" * 64, "paginas": [{"texto": texto}]}
        destino.write_text(json.dumps(contenido), encoding="utf-8")
    (documento,) = paquete._documentos("P1")
    assert documento["paginas"][0]["texto"] == "1 | A"


def naranjos(ruta):
    imagen = pymupdf.Pixmap(str(ruta))
    puntos = []
    for x in range(0, imagen.width, 2):
        for y in range(0, imagen.height, 2):
            r, g, b = imagen.pixel(x, y)[:3]
            if r > 200 and 110 < g < 175 and b < 70:
                puntos.append((x / imagen.width, y / imagen.height))
    return puntos


def lamina(ruta, giro=0):
    with pymupdf.open() as documento:
        hoja = documento.new_page(width=1191, height=1684)
        hoja.insert_text((500, 1200), "Dado de hormigon G20", fontsize=6)
        hoja.insert_text((500, 1300), "Dado de hormigon H30", fontsize=6)
        hoja.insert_text((900, 300), "otra nota lejana", fontsize=6)
        hoja.set_rotation(giro)
        documento.save(ruta)
    with pymupdf.open(ruta) as documento:
        return [
            tuple(documento[0].search_for(f"Dado de hormigon {grado}")[0])
            for grado in ("G20", "H30")
        ]


@pytest.mark.parametrize("giro", [0, 90, 270])
def test_el_resaltado_queda_al_centro_del_recorte(tmp_path, giro):
    primera, _ = lamina(tmp_path / "p.pdf", giro)
    puntos = naranjos(paquete.recortar(tmp_path / "p.pdf", 1, [primera], tmp_path / "r.png"))
    assert puntos
    assert all(0.2 < v < 0.8 for punto in puntos for v in punto)


def test_cada_linea_citada_lleva_su_resaltado(tmp_path):
    cajas = lamina(tmp_path / "p.pdf")
    puntos = naranjos(paquete.recortar(tmp_path / "p.pdf", 1, cajas, tmp_path / "r.png"))
    alturas = sorted({y for _, y in puntos})
    saltos = [b - a for a, b in pairwise(alturas) if b - a > 0.1]
    assert len(saltos) == 1


def test_una_cita_sin_cajas_no_lleva_imagen(datos, tmp_path):
    ruta = datos / "processed" / "manual" / "P1" / "documentos" / "i.json"
    ruta.parent.mkdir(parents=True)
    ubicacion = {"pagina": 1, "hoja": "H", "celdas": None}
    linea = {"inicio": 0, "fin": 5, "caja": None, "ubicacion": ubicacion}
    pagina = {"ubicacion": ubicacion, "texto": "1 | A", "lineas": [linea], "tablas": []}
    documento = {"id_documento": "b" * 64, "nombre_archivo": "i.xlsx", "formato": "xlsx"}
    ruta.write_text(json.dumps(documento | {"paginas": [pagina]}), encoding="utf-8")
    candidatos = [candidato("A", [cita("1 | A", documento="i.xlsx")])]
    (ruta.parents[1] / "candidatos.json").write_text(json.dumps(candidatos), encoding="utf-8")
    paquete.armar("P1", tmp_path / "sitio")
    (hallazgo,) = leer(tmp_path / "sitio")["hallazgos"]
    assert hallazgo["citas"][0]["imagen"] is None
    assert not list((tmp_path / "sitio").rglob("*.png"))


def test_la_cita_se_ubica_donde_aparece_entera():
    pagina = "RADIER 15 cm\nSOBRECIMIENTO 1,5 cm\nEMPLANTILLADO 5 cm\nRADIER 5 cms"
    inicio, fin = paquete.ubicar("5 cm", pagina)
    assert (inicio, pagina[inicio:fin]) == (pagina.index("EMPLANTILLADO") + 14, "5 cm")
    # Si nunca aparece entera, vale la primera: la cita sigue siendo literal.
    assert paquete.ubicar("5 cm", "RADIER 15 cm") == (8, 12)
    assert paquete.ubicar("no está", pagina) is None


def test_el_recorte_tapa_el_rut_de_la_linea_citada(tmp_path):
    def tinta(texto):
        pdf = tmp_path / f"{len(texto)}.pdf"
        with pymupdf.open() as documento:
            documento.new_page(width=1500, height=1000).insert_text((300, 200), texto)
            documento.save(pdf)
        caja = extraccion.extraer(pdf)["paginas"][0]["lineas"][0]["caja"]
        imagen = pymupdf.Pixmap(str(paquete.recortar(pdf, 1, [caja], tmp_path / "r.png")))
        return sum(
            max(imagen.pixel(x, y)) < 100
            for x in range(0, imagen.width, 2)
            for y in range(0, imagen.height, 2)
        )

    sola, con_rut = tinta("CIMIENTO H20"), tinta("CIMIENTO H20 RUT 12.345.678-9")
    # Queda la tinta de «RUT», no la del número: bastante menos que el doble.
    assert sola > 20 and con_rut < 1.5 * sola
