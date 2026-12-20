import io
import json

import httpx
import openpyxl

from compatibilizador import cruce, flujo, oferta, planos
from compatibilizador.itemizado import Partida


def lamina(nombre, texto, sha):
    pagina = {"ubicacion": {"pagina": 1, "hoja": None, "celdas": None}, "texto": texto}
    return {"id_documento": sha * 64, "nombre_archivo": nombre, "paginas": [pagina]}


ARQUITECTURA = lamina(
    "Plano arquitectura.pdf", "RADIER AFINADO H25\nMURO CONTENCION H30\nCIMIENTO H20", "a"
)
CALCULO = lamina(
    "Plano cálculo.pdf", "RADIER AFINADO H20\nMURO CONTENCION H30\nFUNDACION CORRIDA H30", "b"
)


def cliente_que(responder):
    return httpx.Client(transport=httpx.MockTransport(responder))


def test_arquitectura_contra_calculo_por_codigo():
    (candidato,), avisos = planos.cruzar_laminas([ARQUITECTURA, CALCULO], None)
    assert avisos == []
    assert candidato["id"].startswith("RL-") and candidato["severidad"] == "alta"
    assert [c["texto"] for c in candidato["citas"]] == ["RADIER AFINADO H25", "RADIER AFINADO H20"]
    assert "Arquitectura" in candidato["citas"][0]["etiqueta"]
    assert "Cálculo" in candidato["citas"][1]["etiqueta"]


def test_el_titulo_de_la_lamina_no_esconde_el_rotulo():
    a = lamina("Plano arquitectura.pdf", "PLANTA DE ARQUITECTURA\nRADIER H20", "a")
    b = lamina("Plano cálculo.pdf", "PLANTA DE CALCULO\nRADIER H25", "b")
    (candidato,), _ = planos.cruzar_laminas([a, b], None)
    assert candidato["id"].startswith("RL-")
    assert candidato["titulo"] == "Radier: H20 en arquitectura y H25 en cálculo"
    assert [c["texto"] for c in candidato["citas"]] == ["RADIER H20", "RADIER H25"]


def test_un_elemento_con_varios_valores_en_su_plano_no_se_compara():
    doble = lamina("Plano cálculo.pdf", "MURO INTERIOR 15 cm\nMURO INTERIOR 20 cm", "b")
    uno = lamina("Plano arquitectura.pdf", "MURO INTERIOR 10 cm", "a")
    assert planos.cruzar_laminas([uno, doble], None)[0] == []


def test_con_una_sola_especialidad_avisa():
    candidatos, (aviso,) = planos.cruzar_laminas([ARQUITECTURA], None)
    assert candidatos == [] and "al menos dos especialidades" in aviso


def test_entre_laminas_el_modelo_solo_empareja():
    enviados = []

    def responder(solicitud):
        sistema, usuario = json.loads(solicitud.content)["messages"]
        datos = json.loads(usuario["content"])
        enviados.append((sistema["content"], datos))
        parejas = [
            {
                "p": r["id"],
                "elemento": "fundación",
                "e": [o["id"] for o in datos["otros"] if "FUNDACION" in o["texto"]]
                if "CIMIENTO" in r["texto"]
                else [],
            }
            for r in datos["rotulos"]
        ]
        mensaje = {"content": json.dumps({"parejas": parejas})}
        return httpx.Response(200, json={"choices": [{"message": mensaje}]})

    candidatos, avisos = planos.cruzar_laminas([ARQUITECTURA, CALCULO], cliente_que(responder))
    assert avisos == []
    assert [c["id"][:3] for c in candidatos] == ["RL-", "IL-"]
    textos = {c["texto"] for c in candidatos[1]["citas"]}
    assert textos == {"CIMIENTO H20", "FUNDACION CORRIDA H30"}
    assert "especialidades distintas" in enviados[0][0]
    assert not any("RADIER" in r["texto"] for _, d in enviados for r in d["rotulos"])


HALLAZGO = {
    "id": "R1b-2.3.2",
    "titulo": "Partida 2.3.2: G-15 y G-20",
    "consulta": "=HYPERLINK(1)",
    "especialidad": "Cálculo",
    "severidad": "alta",
    "citas": [{"documento": "EETT.pdf", "pagina": 1, "texto": "G-15", "etiqueta": "EETT"}],
}


def test_la_oferta_no_inventa_precios_y_marca_lo_dudoso():
    partidas = [
        Partida("2", "OBRA GRUESA", "", None, 1, "x"),
        Partida("2.3.2", "HORMIGON", "M3", 5.0, 1, "x"),
        Partida("2.4", "ENFIERRADURA", "KG", 100.0, 1, "x", precio=1500.0),
    ]
    borrador = oferta.filas([({"id_documento": "a" * 64}, partidas)], [])
    libro = openpyxl.load_workbook(io.BytesIO(oferta.armar("Obra", borrador, {}, [HALLAZGO])))
    hoja = libro["Presupuesto"]
    assert [hoja.cell(f, 5).value for f in (2, 3, 4)] == [None, None, 1500]
    assert hoja["F2"].value is None and hoja["F3"].value.startswith("=IF(OR(D3")
    assert "R1b-2.3.2" in hoja["G3"].value
    totales = {hoja.cell(f, 2).value: hoja.cell(f, 6).value for f in range(5, 13)}
    assert totales["Costo directo"] == "=SUM(F2:F4)"
    assert totales["Total neto"] == "=SUM(F6:F8)"
    assert totales["Total con IVA"] == "=F9+F10"
    assert libro["Consultas"]["B2"].data_type == "s"  # un texto con «=» no es fórmula


def test_flujo_completo_deja_el_borrador_junto_al_paquete(datos, tmp_path):
    carpeta = datos / "raw" / "P1" / "adjuntos"
    carpeta.mkdir(parents=True)
    libro = openpyxl.Workbook()
    libro.active.append(["ITEM", "PARTIDA", "UNIDAD", "CANTIDAD"])
    libro.active.append(["2.6.4", "HORMIGON DE RADIER", "M3", 10])
    libro.save(carpeta / "Itemizado.xlsx")
    (carpeta / "relleno.txt").write_text("x", encoding="utf-8")
    from compatibilizador import recepcion

    recepcion.registrar("P1")
    flujo.procesar("P1", tmp_path / "sitio")
    paquete = json.loads((tmp_path / "sitio/P1/paquete.json").read_text("utf-8"))
    assert paquete["oferta"]["origen"] == "itemizado"
    assert [f["item"] for f in paquete["oferta"]["filas"]] == ["2.6.4"]
    assert (tmp_path / "sitio/P1" / paquete["oferta"]["archivo"]).exists()
    assert cruce.ES_ITEMIZADO.search("Itemizado.xlsx")
