import pytest


@pytest.fixture(autouse=True)
def datos(tmp_path, monkeypatch):
    """Cada prueba usa su propia raíz de datos y nunca la clave real del modelo."""
    raiz = tmp_path / "datos"
    monkeypatch.setenv("LICITACIONES_DATA", str(raiz))
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.delenv("LICITACIONES_CLAVE", raising=False)
    return raiz
