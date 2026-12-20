"""Lo que una persona aprobó o descartó. Vive en el servidor: lo ve todo el equipo.

Cada decisión se guarda por la evidencia del hallazgo, no por el proyecto: si los mismos documentos
se revisan otra vez, el hallazgo llega ya decidido. Si cambia un documento, se decide de nuevo.
"""

from __future__ import annotations

import json
import re
import threading
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

from .config import PATRON_CODIGO, escribir_atomico, raiz_datos

ESTADOS = ("aprobado", "descartado")
MAX_MOTIVO, MAX_CONSULTA = 200, 5000
_CANDADO = threading.Lock()


class NoExiste(LookupError):
    """El proyecto o el hallazgo no está en el sitio."""


def huella(hallazgo: dict) -> str:
    citas = sorted(
        [c["id_documento"], c["pagina"], " ".join(c["texto"].split())] for c in hallazgo["citas"]
    )
    return sha256(json.dumps([hallazgo["tipo"], citas]).encode()).hexdigest()[:24]


def _ruta() -> Path:
    return raiz_datos() / "decisiones.json"


def _leer() -> dict[str, dict]:
    return json.loads(_ruta().read_text(encoding="utf-8")) if _ruta().is_file() else {}


def _huellas(destino: Path, codigo: str) -> dict[str, str]:
    """La huella de cada hallazgo publicado del proyecto."""
    ruta = Path(destino) / codigo / "paquete.json"
    if not re.fullmatch(PATRON_CODIGO, codigo) or not ruta.is_file():
        raise NoExiste(codigo)
    return {h["id"]: huella(h) for h in json.loads(ruta.read_text(encoding="utf-8"))["hallazgos"]}


def de_proyecto(destino: Path, codigo: str) -> dict[str, dict]:
    """La decisión de cada hallazgo. `de_otra` avisa que se tomó en otra revisión."""
    guardadas = _leer()
    return {
        identificador: {c: d[c] for c in ("estado", "motivo", "consulta", "momento")}
        | {"de_otra": d["codigo"] != codigo}
        for identificador, clave in _huellas(destino, codigo).items()
        if (d := guardadas.get(clave))
    }


def _validar(cambio: object) -> dict:
    if not isinstance(cambio, dict) or cambio.get("estado") not in ESTADOS:
        raise ValueError("estado no válido")
    motivo, consulta = cambio.get("motivo") or "", cambio.get("consulta") or ""
    if not isinstance(motivo, str) or not isinstance(consulta, str):
        raise ValueError("el motivo y la consulta son textos")
    if len(motivo) > MAX_MOTIVO or len(consulta) > MAX_CONSULTA:
        raise ValueError("el texto es demasiado largo")
    if cambio["estado"] == "descartado" and not motivo.strip():
        raise ValueError("falta el motivo del descarte")
    return {"estado": cambio["estado"], "motivo": motivo.strip(), "consulta": consulta.strip()}


def decidir(destino: Path, codigo: str, identificador: object, cambio: object) -> dict[str, dict]:
    """Guarda o, con `cambio` nulo, quita la decisión. Devuelve las del proyecto."""
    clave = _huellas(destino, codigo).get(str(identificador))
    if clave is None:
        raise NoExiste(identificador)
    nueva = None if cambio is None else _validar(cambio)
    with _CANDADO:
        todas = _leer()
        if nueva is None:
            todas.pop(clave, None)
        else:
            momento = datetime.now(UTC).isoformat(timespec="seconds")
            todas[clave] = nueva | {"momento": momento, "codigo": codigo}
        escribir_atomico(_ruta(), json.dumps(todas, ensure_ascii=False, indent=1) + "\n")
    return de_proyecto(destino, codigo)
