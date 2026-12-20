import importlib
import tomllib

import pytest

from licitaciones_mpub import config


def test_raiz_de_datos_sigue_la_variable_de_entorno(raiz_datos_tmp):
    assert config.raiz_datos() == raiz_datos_tmp.resolve()


def test_raiz_de_datos_por_defecto_es_data_del_proyecto(monkeypatch):
    monkeypatch.delenv(config.VAR_DATOS, raising=False)
    assert config.raiz_datos() == config.RAIZ_PROYECTO / "data"
    assert (config.RAIZ_PROYECTO / "pyproject.toml").is_file()


def test_carpetas_por_etapa(raiz_datos_tmp):
    raiz = raiz_datos_tmp.resolve()
    assert config.dir_raw("1234-56-LP24") == raiz / "raw" / "1234-56-LP24"
    assert config.dir_interim("1234-56-LP24") == raiz / "interim" / "1234-56-LP24"
    assert (
        config.dir_processed("T05", "1234-56-LP24")
        == raiz / "processed" / "T05" / "1234-56-LP24"
    )


@pytest.mark.parametrize("codigo", ["../fuera", "a/b", "a\\b", "", ".."])
def test_carpetas_rechazan_codigos_que_salen_de_la_raiz(raiz_datos_tmp, codigo):
    for funcion in (config.dir_raw, config.dir_interim):
        with pytest.raises(ValueError):
            funcion(codigo)
    with pytest.raises(ValueError):
        config.dir_processed("T05", codigo)


@pytest.mark.parametrize("track", ["t05", "T5", "../T05", ""])
def test_dir_processed_rechaza_tracks_no_validos(raiz_datos_tmp, track):
    with pytest.raises(ValueError):
        config.dir_processed(track, "1234-56-LP24")


def test_escribir_atomico_crea_reemplaza_y_no_deja_temporales(tmp_path):
    ruta = tmp_path / "sub" / "ficha.json"
    config.escribir_atomico(ruta, "uno")
    config.escribir_atomico(ruta, "dos ñ".encode())
    assert ruta.read_text(encoding="utf-8") == "dos ñ"
    assert [p.name for p in ruta.parent.iterdir()] == ["ficha.json"]


def test_escribir_atomico_falla_sin_dejar_restos_ni_tocar_el_original(tmp_path):
    ruta = tmp_path / "ficha.json"
    config.escribir_atomico(ruta, "original")
    # contenido inválido: falla al escribir el temporal, antes de reemplazar
    with pytest.raises(TypeError):
        config.escribir_atomico(ruta, 123)
    assert ruta.read_text(encoding="utf-8") == "original"
    assert [p.name for p in tmp_path.iterdir()] == ["ficha.json"]


def test_secreto_falta_nombra_la_variable(monkeypatch):
    monkeypatch.delenv("CLAVE_DE_PRUEBA", raising=False)
    with pytest.raises(RuntimeError, match="CLAVE_DE_PRUEBA"):
        config.secreto("CLAVE_DE_PRUEBA")
    monkeypatch.setenv("CLAVE_DE_PRUEBA", "valor")
    assert config.secreto("CLAVE_DE_PRUEBA") == "valor"


def test_esqueleto_de_paquetes_coincide_con_tracks_toml():
    """Cada ruta de paquete declarada en docs/tracks.toml existe y se importa."""
    with open(config.RAIZ_PROYECTO / "docs" / "tracks.toml", "rb") as f:
        tracks = tomllib.load(f)["tracks"]
    prefijo = "src/licitaciones_mpub/"
    paquetes = {
        ruta[len(prefijo) : -2].replace("/", ".")
        for t in tracks.values()
        for ruta in t["rutas"]
        if ruta.startswith(prefijo) and ruta.endswith("/*")
    }
    assert len(paquetes) == 15
    for nombre in sorted(paquetes):
        importlib.import_module(f"licitaciones_mpub.{nombre}")
