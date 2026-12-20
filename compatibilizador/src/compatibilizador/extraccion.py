"""Convierte cada documento en texto por página, con la posición de cada línea."""

from __future__ import annotations

import json
import re
import shutil
import tempfile
import threading
import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import docx
import openpyxl
import pymupdf
from docx.table import Table
from openpyxl.utils import get_column_letter

from . import imagen
from .config import dir_interim, dir_raw, escribir_atomico, raiz_datos
from .recepcion import COMPRIMIDOS, extraer_todos, sha256_archivo

SIN_EXTRAER = {".json", ".gz", ".xls"} | COMPRIMIDOS  # los comprimidos ya se abrieron
Linea = tuple[str, dict, list[float] | None]
Avisar = Callable[[str, str], None]
ANCHO_LAMINA = 700  # puntos: más ancho que una hoja de texto
# PyMuPDF no admite uso simultáneo desde varios hilos.
_CANDADO_PDF = threading.Lock()
_LEYENDO: dict[str, threading.Lock] = {}
LEIDOS = "_leidos"  # junto a los proyectos; un código de proyecto no empieza con «_»
VERSION_LECTOR = 2  # sube cuando cambia cómo se lee: lo guardado con otra versión no se usa
POCO_TEXTO = 40  # caracteres; menos que eso sobre una imagen es un pie de página, no el texto
SIN_LEER = "no se pudieron leer de la imagen"
ESCANEADAS = re.compile(r"^(\d+) páginas de (.+) vienen escaneadas")
TOPE_KML = 5 * 2**20


class ErrorExtraccion(Exception):
    """El documento no se pudo leer."""


def ubicacion(pagina: int, hoja: str | None = None, celdas: str | None = None) -> dict:
    return {"pagina": pagina, "hoja": hoja, "celdas": celdas}


def armar_pagina(lugar: dict, lineas: Iterable[Linea], requiere_ocr: bool = False) -> dict:
    """Une las líneas con saltos y anota dónde empieza y termina cada una."""
    textos, posiciones, inicio = [], [], 0
    for texto, sitio, caja in lineas:
        texto = " ".join(texto.splitlines())
        fin = inicio + len(texto)
        textos.append(texto)
        posiciones.append({"inicio": inicio, "fin": fin, "ubicacion": sitio, "caja": caja})
        inicio = fin + 1
    return {
        "ubicacion": lugar,
        "texto": "\n".join(textos),
        "lineas": posiciones,
        "tablas": [],
        "requiere_ocr": requiere_ocr,
    }


def rango_fila(fila: int, columnas: int) -> str:
    return f"A{fila}:{get_column_letter(max(columnas, 1))}{fila}"


def unir_celdas(celdas: list[str]) -> tuple[str, int]:
    """Celdas unidas hasta la última no vacía, y cuántas son."""
    while celdas and not celdas[-1]:
        celdas = celdas[:-1]
    return " | ".join(celdas), len(celdas)


def _es_escaneo(pagina: pymupdf.Page, lineas: list) -> bool:
    """Sin texto y con imagen, o con apenas un pie de página sobre una imagen que la cubre."""
    if not lineas:
        return bool(pagina.get_images())
    if sum(len(texto.strip()) for texto, _, _ in lineas) >= POCO_TEXTO:
        return False
    hoja = abs(pagina.rect)
    return any(
        abs(pymupdf.Rect(i["bbox"]) & pagina.rect) > 0.5 * hoja for i in pagina.get_image_info()
    )


def _pdf(ruta: Path, avisar: Avisar | None = None) -> tuple[list[dict], list[str]]:
    paginas, avisos = [], []
    with _CANDADO_PDF, pymupdf.open(ruta) as documento:
        if documento.needs_pass:
            raise ErrorExtraccion("pdf ilegible: tiene contraseña")
        for numero, pagina in enumerate(documento, 1):
            lugar = ubicacion(numero)
            lineas = []
            for bloque in pagina.get_text("dict")["blocks"]:
                for linea in bloque.get("lines", []):
                    texto = "".join(tramo["text"] for tramo in linea["spans"])
                    if texto.strip():
                        lineas.append((texto, lugar, [round(v, 2) for v in linea["bbox"]]))
            paginas.append(armar_pagina(lugar, lineas, _es_escaneo(pagina, lineas)))
    escaneadas = [n for n, pagina in enumerate(paginas) if pagina["requiere_ocr"]]
    fallidas = vacias = 0
    for hechas, n in enumerate(escaneadas, 1):
        if avisar:
            avisar("Leyendo páginas escaneadas", f"{ruta.name}: {hechas} de {len(escaneadas)}")
        lugar = ubicacion(n + 1)
        try:
            with _CANDADO_PDF, pymupdf.open(ruta) as documento:
                es_lamina = documento[n].rect.width > ANCHO_LAMINA
                dibujo, vuelta = imagen.dibujar(documento[n])
            leidas = imagen.leer(dibujo, vuelta, es_lamina)
        except Exception:  # noqa: BLE001 - el lector de imágenes puede faltar o fallar
            # La página queda sin texto, pero el resto del documento se conserva.
            fallidas += 1
            continue
        if leidas:
            paginas[n] = armar_pagina(lugar, [(texto, lugar, caja) for texto, caja in leidas])
            paginas[n]["de_imagen"] = True
        else:
            vacias += 1
    leidas_bien = len(escaneadas) - fallidas - vacias
    if leidas_bien:
        avisos.append(
            f"{leidas_bien} páginas de {ruta.name} vienen escaneadas: su texto se "
            "leyó de la imagen y puede tener errores. Compara siempre con el recorte."
        )
    if vacias:
        avisos.append(
            f"En {vacias} páginas escaneadas de {ruta.name} no se encontró texto: si no están en "
            "blanco, no se revisaron."
        )
    if fallidas:
        avisos.append(
            f"{fallidas} páginas escaneadas de {ruta.name} {SIN_LEER}: quedan sin texto y no se "
            "revisan."
        )
    return paginas, avisos


def _docx(ruta: Path) -> tuple[list[dict], list[str]]:
    lugar = ubicacion(1)
    lineas = []
    for elemento in docx.Document(str(ruta)).iter_inner_content():
        if isinstance(elemento, Table):
            for fila in elemento.rows:
                # Una celda combinada aparece repetida: se deja una vez.
                celdas = list(dict.fromkeys(c._tc for c in fila.cells))
                textos = {c._tc: " ".join(c.text.split()) for c in fila.cells}
                texto = " | ".join(textos[c] for c in celdas)
                if any(textos.values()):
                    lineas.append((texto, lugar, None))
        elif elemento.text.strip():
            lineas.append((elemento.text, lugar, None))
    return [armar_pagina(lugar, lineas)], ["Word no tiene páginas fijas: todo queda en la página 1"]


def _xlsx(ruta: Path) -> tuple[list[dict], list[str]]:
    paginas = []
    libro = openpyxl.load_workbook(ruta, data_only=True)
    for numero, hoja in enumerate(libro.worksheets, 1):
        lineas = []
        for fila, valores in enumerate(hoja.iter_rows(values_only=True), 1):
            celdas = ["" if v is None else " ".join(str(v).split()) for v in valores]
            texto, columnas = unir_celdas(celdas)
            if texto:
                sitio = ubicacion(numero, hoja.title, rango_fila(fila, columnas))
                lineas.append((texto, sitio, None))
        paginas.append(armar_pagina(ubicacion(numero, hoja.title), lineas))
    return paginas, []


def _kml(ruta: Path) -> tuple[list[dict], list[str]]:
    """Ubicación del terreno (Google Earth): nombre, descripción y coordenadas de cada punto."""
    if ruta.stat().st_size > TOPE_KML:
        raise ErrorExtraccion("kml demasiado grande")
    lugar, lineas = ubicacion(1), []
    for elemento in ET.parse(ruta).iter():
        etiqueta = elemento.tag.rsplit("}", 1)[-1]
        texto = " ".join(re.sub(r"<[^>]+>", " ", elemento.text or "").split())
        if texto and etiqueta in ROTULOS_KML:
            lineas.append((f"{ROTULOS_KML[etiqueta]}: {texto}", lugar, None))
    return [armar_pagina(lugar, lineas)], []


ROTULOS_KML = {"name": "Nombre", "description": "Descripción", "coordinates": "Coordenadas"}
LECTORES = {"pdf": _pdf, "docx": _docx, "xlsx": _xlsx, "kml": _kml}


def extraer(ruta: Path, avisar: Avisar | None = None) -> dict:
    ruta = Path(ruta)
    formato = ruta.suffix.lower().lstrip(".")
    lector = LECTORES.get(formato)
    if lector is None:
        raise ErrorExtraccion(f"formato no admitido: {ruta.suffix or 'sin extensión'}")
    try:
        paginas, avisos = lector(ruta, avisar) if lector is _pdf else lector(ruta)
        sha = sha256_archivo(ruta)
    except ErrorExtraccion:
        raise
    except Exception as error:  # cada biblioteca lanza errores propios
        raise ErrorExtraccion(f"{formato} ilegible: {error}") from error
    return {
        "id_documento": sha,
        "nombre_archivo": ruta.name,
        "formato": formato,
        "avisos": avisos,
        "paginas": paginas,
    }


def leer_documento(ruta: Path, avisar: Avisar | None = None, sha: str | None = None) -> dict:
    """Como `extraer`, pero lo ya leído se guarda por contenido y no se lee dos veces.

    Importa sobre todo con los escaneos, que son lo más lento. Si otro hilo ya está leyendo el
    mismo documento, espera su lectura en vez de repetirla.
    """
    sha = sha or sha256_archivo(ruta)
    guardada = raiz_datos() / "interim" / LEIDOS / f"{sha}.v{VERSION_LECTOR}.json"
    with _LEYENDO.setdefault(sha, threading.Lock()):
        if guardada.is_file():
            try:
                documento = json.loads(guardada.read_text(encoding="utf-8"))
            except ValueError:
                documento = None
            if documento:
                anterior = documento["nombre_archivo"]
                if anterior != ruta.name:  # los avisos citan el nombre
                    documento["avisos"] = [
                        a.replace(anterior, ruta.name) for a in documento["avisos"]
                    ]
                    documento["nombre_archivo"] = ruta.name
                return documento
        documento = extraer(ruta, avisar)
        # Con páginas que no se pudieron leer no se guarda: la próxima vez se intenta de nuevo.
        if not any(SIN_LEER in a for a in documento["avisos"]):
            escribir_atomico(guardada, json.dumps(documento, ensure_ascii=False))
        return documento


def adelantar(archivo: Path, seguir: Callable[[], bool] = lambda: True) -> None:
    """Lee los documentos de un ZIP de Mercado Público mientras se descargan los demás."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporal:
        carpeta = Path(temporal)
        shutil.copyfile(archivo, carpeta / "documentos.zip")
        extraer_todos(carpeta)
        for ruta in sorted(r for r in carpeta.rglob("*") if r.is_file()):
            if not seguir():
                return
            if ruta.suffix.lower().lstrip(".") in LECTORES:
                try:
                    leer_documento(ruta)
                except (ErrorExtraccion, OSError):
                    continue  # la revisión lo intenta de nuevo y lo avisa


def _resumir(avisos: list[str], sin_formato: list[str]) -> list[str]:
    """Junta en un aviso las páginas escaneadas y en otro los archivos de formato no admitido."""
    escaneadas = [(a, ESCANEADAS.match(a)) for a in avisos]
    partes = [f"{c[1]} de {c[2]}" for _, c in escaneadas if c]
    if len(partes) > 1:
        total = sum(int(c[1]) for _, c in escaneadas if c)
        avisos = [a for a, c in escaneadas if not c]
        avisos.append(
            f"{total} páginas vienen escaneadas ({', '.join(sorted(partes))}): su texto se leyó "
            "de la imagen y puede tener errores. Compara siempre con el recorte."
        )
    autocad = any(Path(n).suffix.lower() in {".dwg", ".dxf"} for n in sin_formato)
    ayuda = (
        " Un plano de AutoCAD (.dwg) hay que exportarlo a PDF para revisarlo." if autocad else ""
    )
    if len(sin_formato) == 1:
        nombre = sin_formato[0]
        formato = Path(nombre).suffix or "sin extensión"
        avisos.append(f"No se pudo leer {nombre}: formato no admitido: {formato}.{ayuda}")
    elif sin_formato:
        avisos.append(
            f"No se leyeron {len(sin_formato)} archivos de formato no admitido: "
            f"{', '.join(sorted(sin_formato))}.{ayuda}"
        )
    return sorted(avisos)


def extraer_proyecto(codigo: str, avisar: Avisar | None = None) -> list[str]:
    """Extrae lo que falte del proyecto. Una falla no detiene al resto."""
    origen, destino = dir_raw(codigo), dir_interim(codigo)
    vistos: set[str] = set()
    pendientes: list[tuple[Path, Path, str]] = []
    for ruta in sorted(origen.rglob("*")):
        if (
            not ruta.is_file()
            or ruta.name.startswith(".")
            or ruta.suffix.lower() in SIN_EXTRAER | {".tmp"}
        ):
            continue
        sha = sha256_archivo(ruta)
        if sha in vistos:
            continue
        vistos.add(sha)
        relativa = ruta.relative_to(origen)
        salida = destino / relativa.parent / f"{ruta.name}.json"
        if not salida.exists():
            pendientes.append((ruta, salida, sha))

    def trabajo(ruta: Path, salida: Path, sha: str) -> list[str]:
        documento = leer_documento(ruta, avisar, sha)
        escribir_atomico(salida, json.dumps(documento, ensure_ascii=False))
        return [a for a in documento["avisos"] if "escaneadas" in a]

    avisos: list[str] = []
    sin_formato: list[str] = []
    with ThreadPoolExecutor(max_workers=2) as grupo:
        tareas = {grupo.submit(trabajo, *p): p[0] for p in pendientes}
        for hechos, tarea in enumerate(as_completed(tareas), 1):
            try:
                avisos += tarea.result()
            except (ErrorExtraccion, OSError) as error:
                if str(error).startswith("formato no admitido"):
                    sin_formato.append(tareas[tarea].name)
                else:
                    motivo = str(error).replace(str(origen), "") or type(error).__name__
                    avisos.append(f"No se pudo leer {tareas[tarea].name}: {motivo}")
            if avisar:
                avisar("Leyendo documentos", f"{hechos} de {len(pendientes)}")
    return _resumir(avisos, sin_formato)


def leer_interim(codigo: str) -> list[dict]:
    """Documentos ya extraídos del proyecto, uno por `id_documento`."""
    documentos: dict[str, dict] = {}
    for ruta in sorted(dir_interim(codigo).rglob("*.json")):
        documento = json.loads(ruta.read_text(encoding="utf-8"))
        documentos.setdefault(documento["id_documento"], documento)
    return list(documentos.values())
