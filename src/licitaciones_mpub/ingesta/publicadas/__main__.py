"""Baja el listado de licitaciones publicadas y lo deja como tabla.

Uso: uv run python -X utf8 -m licitaciones_mpub.ingesta.publicadas
"""

from licitaciones_mpub.ingesta.publicadas.tabla import actualizar

if __name__ == "__main__":
    for clave, valor in actualizar().items():
        print(f"{clave}: {valor}")
