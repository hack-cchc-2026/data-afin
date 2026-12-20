import io
import json
import zipfile

import pytest

from compatibilizador import recepcion


def armar_zip(archivos):
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w") as z:
        for nombre, contenido in archivos.items():
            z.writestr(nombre, contenido)
    return salida.getvalue()


def test_un_duplicado_cuenta_una_vez_y_el_zip_tambien_se_registra(datos):
    zip_ = armar_zip({"a.txt": "uno", "b.txt": "dos", "sub/copia.txt": "uno"})
    resumen = recepcion.guardar_subido("P1", zip_)
    assert resumen["documentos"] == 3  # a, b y el propio ZIP
    assert resumen["advertencias"] == []
    registro = json.loads((datos / "raw/P1/documentos.json").read_text("utf-8"))
    assert {d["extension"] for d in registro} == {".txt", ".zip"}
    assert len({d["sha256"] for d in registro}) == 3


def test_lo_que_no_es_zip_se_rechaza():
    with pytest.raises(recepcion.ArchivoInvalido, match="no es un ZIP"):
        recepcion.guardar_subido("P1", b"hola")


@pytest.mark.parametrize("nombre", ["../fuera.txt", "a/../../fuera.txt", "/fuera.txt", "C:/f.txt"])
def test_miembro_que_se_sale_no_escribe_nada_fuera(tmp_path, nombre):
    resumen = recepcion.guardar_subido("P1", armar_zip({"bien.txt": "x", nombre: "malo"}))
    assert "no se extrajo" in resumen["advertencias"][0]
    assert not list(tmp_path.rglob("fuera.txt")) and not list(tmp_path.rglob("bien.txt"))


def test_tope_de_tamano(monkeypatch):
    monkeypatch.setattr(recepcion, "TOPE_SUBIDA", 10)
    with pytest.raises(recepcion.ArchivoInvalido, match="tamaño"):
        recepcion.guardar_subido("P1", armar_zip({"a.txt": "x"}))


def test_zip_que_se_infla_se_rechaza(monkeypatch):
    monkeypatch.setattr(recepcion, "TOPE_DESCOMPRIMIDO", 10)
    resumen = recepcion.guardar_subido("P1", armar_zip({"a.txt": "x" * 100}))
    assert "no se extrajo" in resumen["advertencias"][0]


def test_extrae_los_zip_que_vienen_dentro_de_otro():
    adentro = armar_zip({"LAMINA 1.pdf": "plano"})
    subido = armar_zip(
        {"eett.pdf": "eett", "planimetria.zip": adentro, "roto.zip": "esto no es un zip"}
    )
    resumen = recepcion.guardar_subido("P1", subido)
    assert len(resumen["advertencias"]) == 1 and "no se extrajo" in resumen["advertencias"][0]
    primera, _ = recepcion.registrar("P1")
    rutas = [d["ruta_relativa"] for d in primera]
    assert any("/planimetria~" in r and r.endswith("/LAMINA 1.pdf") for r in rutas)
    assert recepcion.registrar("P1")[0] == primera


def test_un_zip_interno_no_puede_escribir_fuera(tmp_path):
    malo = armar_zip({"../fuera.txt": "malo"})
    resumen = recepcion.guardar_subido("P1", armar_zip({"interno.zip": malo}))
    assert len(resumen["advertencias"]) == 1
    assert not list(tmp_path.rglob("fuera.txt"))


def test_el_tope_suma_las_tandas_y_los_zip_de_adentro(monkeypatch):
    monkeypatch.setattr(recepcion, "TOPE_DESCOMPRIMIDO", 1000)
    primera = armar_zip({"a.txt": "x" * 600})
    assert recepcion.guardar_subido("P1", primera)["advertencias"] == []
    segunda = recepcion.guardar_subido("P1", armar_zip({"b.txt": "y" * 600}))
    assert "el proyecto pasaría de" in segunda["advertencias"][0]
    monkeypatch.setattr(recepcion, "TOPE_DESCOMPRIMIDO", 1500)
    anidado = armar_zip({"uno.zip": armar_zip({"c.txt": "z" * 600}), "d.txt": "w" * 300})
    assert "uno.zip" in recepcion.guardar_subido("P2", anidado)["advertencias"][0]


def test_un_kmz_se_abre_como_zip(tmp_path, monkeypatch):
    monkeypatch.setenv("LICITACIONES_DATA", str(tmp_path))
    kmz = armar_zip({"doc.kml": "<kml/>"})
    recepcion.guardar_subido("P1", armar_zip({"terreno.kmz": kmz, "a.txt": "x"}))
    nombres = {d["nombre"] for d in recepcion.registrar("P1")[0]}
    assert {"doc.kml", "a.txt"} <= nombres


@pytest.mark.skipif(recepcion.descompresor() is None, reason="sin bsdtar en este equipo")
def test_un_comprimido_que_no_es_zip_se_abre_con_el_programa_del_sistema(tmp_path, monkeypatch):
    import subprocess

    monkeypatch.setenv("LICITACIONES_DATA", str(tmp_path))
    fuente = tmp_path / "fuente"
    fuente.mkdir()
    (fuente / "plano.txt").write_text("LOSA G25", encoding="utf-8")
    siete = tmp_path / "planos.7z"
    creado = subprocess.run(
        [recepcion.descompresor(), "-a", "-cf", str(siete), "-C", str(fuente), "plano.txt"],
        capture_output=True,
        check=False,
    )
    if creado.returncode:
        pytest.skip("este bsdtar no escribe .7z")
    resumen = recepcion.guardar_subido("P2", armar_zip({"planos.7z": siete.read_bytes()}))
    assert resumen["advertencias"] == []
    assert "plano.txt" in {d["nombre"] for d in recepcion.registrar("P2")[0]}


def test_un_rar_falso_avisa_y_no_detiene_al_resto(tmp_path, monkeypatch):
    monkeypatch.setenv("LICITACIONES_DATA", str(tmp_path))
    resumen = recepcion.guardar_subido("P3", armar_zip({"malo.rar": "no soy un rar", "a.txt": "x"}))
    assert len(resumen["advertencias"]) == 1 and "malo.rar" in resumen["advertencias"][0]
    assert resumen["documentos"] >= 2


def test_las_carpetas_de_lo_extraido_tienen_nombre_corto(tmp_path, monkeypatch):
    monkeypatch.setenv("LICITACIONES_DATA", str(tmp_path))
    largo = "Licitaciones_20261219144421_con_un_nombre_muy_largo_que_alarga_la_ruta"
    interior = armar_zip({f"{largo}_plano.txt": "x"})
    recepcion.guardar_subido(
        "P4", armar_zip({f"{largo}.zip": armar_zip({f"{largo}.zip": interior})})
    )
    rutas = [d["ruta_relativa"] for d in recepcion.registrar("P4")[0]]
    carpetas = {parte for r in rutas for parte in r.split("/")[:-1] if "~" in parte}
    assert carpetas and all(len(c) <= 19 for c in carpetas)


def test_un_comprimido_demasiado_adentro_se_avisa(tmp_path, monkeypatch):
    monkeypatch.setattr(recepcion, "NIVELES_ZIP", 1)
    carpeta = tmp_path / "adjuntos"
    carpeta.mkdir()
    (carpeta / "a.zip").write_bytes(armar_zip({"b.zip": armar_zip({"plano.txt": "x"})}))
    (aviso,) = recepcion.extraer_todos(carpeta)
    assert "sin abrir" in aviso and "b.zip" in aviso
