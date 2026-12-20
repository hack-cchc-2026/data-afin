"""Fixtures comunes a todos los tracks."""

from __future__ import annotations

from pathlib import Path

import pytest

from licitaciones_mpub.config import VAR_DATOS


@pytest.fixture
def raiz_datos_tmp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Apunta la raíz de datos a una carpeta temporal: ninguna prueba escribe en `data/`."""
    monkeypatch.setenv(VAR_DATOS, str(tmp_path))
    return tmp_path
