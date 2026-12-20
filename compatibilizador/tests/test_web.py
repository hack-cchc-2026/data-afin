"""Corre las pruebas de JavaScript junto con las demás."""

import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.mark.skipif(not shutil.which("node"), reason="sin Node")
def test_javascript():
    prueba = Path(__file__).with_name("web.test.js")
    salida = subprocess.run(
        ["node", "--test", str(prueba)], capture_output=True, text=True, encoding="utf-8"
    )
    assert salida.returncode == 0, salida.stdout + salida.stderr
