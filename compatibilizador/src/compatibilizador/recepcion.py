"""Recibe el ZIP subido, lo guarda y registra qué documentos trae. El ZIP es dato no confiable."""

from __future__ import annotations

import functools
import hashlib
import io
import json
import os
import shutil
import subprocess
import tempfile
import zipfile
import zlib
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath, PureWindowsPath

from .config import dir_raw, escribir_atomico, renombrar

TOPE_SUBIDA = 64 * 2**20
# Por proyecto, sumando todas las tandas y los comprimidos que vengan dentro de otros.
TOPE_DESCOMPRIMIDO = 500 * 2**20
TOPE_MIEMBROS = 2000
NIVELES_ZIP = 3
COMO_ZIP = {".zip", ".kmz"}  # un .kmz es un ZIP con la ubicación adentro
COMPRIMIDOS = COMO_ZIP | {".rar", ".7z"}
ESPERA_PROGRAMA = 120  # segundos


class ArchivoInvalido(ValueError):
    """Lo subido no se puede aceptar; el mensaje se le muestra a la persona."""


def sha256_archivo(ruta: Path) -> str:
    with open(ruta, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _ya_extraido(carpeta: Path) -> tuple[int, int]:
    """Cuántos archivos salieron ya de un comprimido en este proyecto, y cuánto pesan."""
    pesos = [
        r.stat().st_size
        for r in carpeta.rglob("*")
        # Lo recibido queda suelto en la carpeta; lo extraído, en subcarpetas.
        if r.is_file() and len(r.relative_to(carpeta).parts) > 1
    ]
    return len(pesos), sum(pesos)


def _rechazo(nombres: list[str], total: int, destino: Path, previos: tuple[int, int]) -> str | None:
    if previos[0] + len(nombres) > TOPE_MIEMBROS:
        return f"el proyecto pasaría de {TOPE_MIEMBROS} archivos"
    if previos[1] + total > TOPE_DESCOMPRIMIDO:
        return f"el proyecto pasaría de {TOPE_DESCOMPRIMIDO // 2**20} MB descomprimido"
    raiz = destino.resolve()
    for nombre in nombres:
        nombre = nombre.replace("\\", "/")
        windows = PureWindowsPath(nombre)
        if (
            nombre.startswith("/")
            or windows.drive
            or ".." in PurePosixPath(nombre).parts
            or not (raiz / nombre).resolve().is_relative_to(raiz)
        ):
            return "contiene una ruta que sale de la carpeta"
    return None


def _abrir_zip(ruta: Path, temporal: Path, previos: tuple[int, int]) -> str | None:
    with zipfile.ZipFile(ruta) as archivo:
        miembros = archivo.infolist()
        motivo = _rechazo(
            [m.filename for m in miembros], sum(m.file_size for m in miembros), temporal, previos
        )
        if motivo:
            return motivo
        archivo.extractall(temporal)
    return None


@functools.cache
def descompresor() -> str | None:
    """bsdtar, que abre .rar y .7z. Viene con Windows 10 y 11, macOS y casi todo Linux."""
    # En Windows puede ir primero en el PATH el tar de Git, que no abre .rar: se busca el propio.
    de_windows = Path(os.environ.get("SystemRoot", "")) / "System32" / "tar.exe"
    for nombre in ("bsdtar", "tar", str(de_windows)):
        programa = shutil.which(nombre)
        if not programa:
            continue
        try:
            version = subprocess.run(
                [programa, "--version"], capture_output=True, text=True, timeout=10, check=False
            ).stdout
        except (OSError, subprocess.SubprocessError):
            continue
        if "bsdtar" in version:  # el tar de GNU no abre .rar
            return programa
    return None


def _abrir_con_programa(ruta: Path, temporal: Path, previos: tuple[int, int]) -> str | None:
    """Abre un .rar o .7z. Primero lo lista: nada se extrae sin revisar nombres y tamaño."""
    programa = descompresor()
    if programa is None:
        return "este servidor no tiene con qué abrir ese formato; súbelo como ZIP"

    def correr(*argumentos: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [programa, *argumentos],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=ESPERA_PROGRAMA,
            check=False,
        )

    nombres, detalle = correr("-tf", str(ruta)), correr("-tvf", str(ruta))
    if nombres.returncode or detalle.returncode:
        return "archivo dañado, con contraseña o no admitido"
    try:
        total = sum(int(linea.split()[4]) for linea in detalle.stdout.splitlines() if linea)
    except (IndexError, ValueError):
        return "no se pudo saber cuánto ocupa descomprimido"
    motivo = _rechazo([n for n in nombres.stdout.splitlines() if n], total, temporal, previos)
    if motivo:
        return motivo
    if correr("-xf", str(ruta), "-C", str(temporal)).returncode:
        return "archivo dañado, con contraseña o no admitido"
    for interno in temporal.rglob("*"):
        if interno.is_symlink():  # un enlace podría apuntar fuera de la carpeta
            interno.unlink()
    return None


def _extraer(ruta: Path, carpeta: Path) -> str | None:
    """Extrae en una carpeta hermana. Devuelve el motivo si el archivo se rechaza."""
    # Nombre corto: con comprimidos dentro de comprimidos, Windows no admite rutas largas.
    marca = hashlib.sha256(ruta.name.encode()).hexdigest()[:6]
    destino = ruta.with_name(f"{ruta.stem[:12]}~{marca}")
    if destino.exists():
        return None
    previos = _ya_extraido(carpeta)
    temporal = Path(tempfile.mkdtemp(dir=ruta.parent, prefix=".", suffix=".tmp"))
    abrir = _abrir_zip if ruta.suffix.lower() in COMO_ZIP else _abrir_con_programa
    try:
        motivo = abrir(ruta, temporal, previos)
        if motivo:
            return motivo
        renombrar(temporal, destino)
    except (
        zipfile.BadZipFile,
        zlib.error,
        EOFError,
        RuntimeError,  # ZIP con contraseña
        NotImplementedError,  # compresión desconocida
        OSError,
        subprocess.SubprocessError,
    ) as error:
        return f"archivo dañado o no admitido ({type(error).__name__})"
    finally:
        shutil.rmtree(temporal, ignore_errors=True)
    return None


def extraer_todos(carpeta: Path) -> list[str]:
    """Extrae los comprimidos y los que vengan adentro, hasta tres niveles. Devuelve los avisos."""
    advertencias: list[str] = []
    vistos: set[Path] = set()
    for _ in range(NIVELES_ZIP):
        nuevos = [
            r
            for r in sorted(carpeta.rglob("*"))
            if r.suffix.lower() in COMPRIMIDOS
            and r.is_file()
            and r not in vistos
            and not any(parte.endswith(".tmp") for parte in r.relative_to(carpeta).parts)
        ]
        if not nuevos:
            break
        for ruta in nuevos:
            vistos.add(ruta)
            motivo = _extraer(ruta, carpeta)
            if motivo:
                advertencias.append(f"{ruta.name}: no se extrajo: {motivo}")
    sin_abrir = sorted(
        r.name
        for r in carpeta.rglob("*")
        if r.suffix.lower() in COMPRIMIDOS and r.is_file() and r not in vistos
    )
    if sin_abrir:
        advertencias.append(
            f"Quedaron comprimidos sin abrir, a más de {NIVELES_ZIP} niveles: "
            f"{', '.join(sin_abrir)}. Lo que traen no se revisó."
        )
    return advertencias


def registrar(codigo: str) -> tuple[list[dict], list[str]]:
    base = dir_raw(codigo)
    carpeta = base / "adjuntos"
    advertencias = extraer_todos(carpeta)

    documentos: dict[str, dict] = {}
    for ruta in sorted(carpeta.rglob("*")):
        if not ruta.is_file() or ruta.name.startswith(".") or ruta.suffix == ".tmp":
            continue
        sha = sha256_archivo(ruta)
        documentos.setdefault(
            sha,
            {
                "sha256": sha,
                "nombre": ruta.name,
                "ruta_relativa": ruta.relative_to(base).as_posix(),
                "bytes": ruta.stat().st_size,
                "extension": ruta.suffix.lower(),
            },
        )
    lista = list(documentos.values())
    escribir_atomico(
        base / "documentos.json", json.dumps(lista, ensure_ascii=False, indent=2) + "\n"
    )
    return lista, advertencias


def guardar_subido(codigo: str, datos: bytes) -> dict:
    if len(datos) > TOPE_SUBIDA:
        raise ArchivoInvalido("el archivo supera el tamaño permitido")
    if not zipfile.is_zipfile(io.BytesIO(datos)):
        raise ArchivoInvalido("el archivo no es un ZIP")
    sello = datetime.now(UTC).strftime("%Y%m%d%H%M%S%f")
    ruta = escribir_atomico(dir_raw(codigo) / "adjuntos" / f"subido_{sello}.zip", datos)
    documentos, advertencias = registrar(codigo)
    return {
        "codigo": codigo,
        "archivo": ruta.name,
        "documentos": len(documentos),
        "advertencias": advertencias,
    }
