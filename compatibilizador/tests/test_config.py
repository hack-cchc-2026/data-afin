import pytest

from compatibilizador import config


def test_raiz_datos_respeta_la_variable(tmp_path, monkeypatch):
    monkeypatch.setenv("LICITACIONES_DATA", str(tmp_path))
    assert config.raiz_datos() == tmp_path


def test_codigo_invalido_no_sale_de_la_carpeta(tmp_path, monkeypatch):
    monkeypatch.setenv("LICITACIONES_DATA", str(tmp_path))
    for malo in ("../x", "", "a/b", "P1\n"):
        with pytest.raises(ValueError):
            config.dir_raw(malo)
    with pytest.raises(ValueError):
        config.dir_processed("../cruce", "P1")
    assert config.dir_raw("P2026-1") == tmp_path / "raw" / "P2026-1"


def test_escribir_atomico_crea_carpetas_y_no_deja_temporales(tmp_path):
    texto = config.escribir_atomico(tmp_path / "a" / "b" / "t.txt", "ñandú\n")
    datos = config.escribir_atomico(tmp_path / "a" / "b" / "d.bin", b"\x00\x01")
    assert texto.read_bytes() == "ñandú\n".encode()
    assert datos.read_bytes() == b"\x00\x01"
    assert not list(tmp_path.rglob("*.tmp"))


def test_secreto_ausente_nombra_la_variable(monkeypatch):
    monkeypatch.delenv("NO_EXISTE", raising=False)
    with pytest.raises(RuntimeError, match="NO_EXISTE"):
        config.secreto("NO_EXISTE")


def test_cargar_entorno_no_pisa_lo_definido(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RAIZ_PROYECTO", tmp_path)
    (tmp_path / ".env").write_text("# nota\n\nCOMPAT_A=uno\nCOMPAT_B=dos\n", encoding="utf-8")
    monkeypatch.setenv("COMPAT_A", "previo")
    monkeypatch.setenv("COMPAT_B", "")
    monkeypatch.delenv("COMPAT_B")
    config.cargar_entorno()
    import os

    assert os.environ["COMPAT_A"] == "previo"
    assert os.environ["COMPAT_B"] == "dos"


def test_renombrar_insiste_si_windows_tiene_tomado_el_archivo(tmp_path, monkeypatch):
    real, intentos = config.os.replace, []

    def ocupado(origen, destino):
        intentos.append(1)
        if len(intentos) < 3:
            raise PermissionError
        real(origen, destino)

    monkeypatch.setattr(config.os, "replace", ocupado)
    assert config.escribir_atomico(tmp_path / "a.txt", "x").read_text() == "x"
    assert len(intentos) == 3
