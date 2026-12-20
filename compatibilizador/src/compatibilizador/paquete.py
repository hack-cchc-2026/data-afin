"""Guardián de la regla central: verifica cada cita y arma lo que lee el sitio web."""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import UTC, datetime
from pathlib import Path

import pymupdf

from . import oferta
from .config import PATRON_CODIGO, dir_raw, escribir_atomico, raiz_datos
from .extraccion import _CANDADO_PDF, leer_interim
from .planos import PERSONA, RUT
from .recepcion import sha256_archivo

TIPOS = (
    ("eett", r"eett|especificaci"),
    ("bases", r"bases"),
    ("plano_calculo", r"c[aá]lculo|estructura"),
    ("plano_arquitectura", r"arquitectura"),
    ("plano_especialidad", r"sanitari|el[eé]ctric|agua|alcantarillado|gas|clima"),
    ("plano", r"plano|l[aá]mina"),
    ("itemizado", r"itemizado|presupuesto|ppto|econ[oó]mico"),
    ("anexo", r"anexo"),
)
ANCHO_LAMINA = 700
MARGEN_ALTO, MARGEN_LADO = 110, 260
ANCHO_IMAGEN, ESCALA_MAXIMA = 1400, 3


def tipo_documento(nombre: str) -> str:
    return next((t for t, patron in TIPOS if re.search(patron, nombre, re.IGNORECASE)), "otro")


def normalizar(texto: str) -> tuple[str, list[int]]:
    """Texto sin mayúsculas, tildes ni espacios repetidos, y de dónde viene cada carácter."""
    salida: list[str] = []
    origen: list[int] = []
    for posicion, original in enumerate(texto):
        for c in unicodedata.normalize("NFKD", original.casefold()):
            if unicodedata.combining(c):
                continue
            if c.isspace():
                if salida and salida[-1] == " ":
                    continue
                c = " "
            salida.append(c)
            origen.append(posicion)
    return "".join(salida), origen


def ubicar(cita: str, texto_pagina: str) -> tuple[int, int] | None:
    """Tramo del texto original donde está la cita. O está literal, o no está."""
    buscada = normalizar(cita)[0].strip()
    if not buscada:
        return None
    pagina, origen = normalizar(texto_pagina)
    primero = inicio = pagina.find(buscada)
    if inicio < 0:
        return None
    # «5 cm» también está dentro de «15 cm» y de «1,5 cm»: vale la primera vez que aparece
    # entera. Si nunca aparece entera, la primera.
    while inicio >= 0 and not _entera(pagina, inicio, len(buscada)):
        inicio = pagina.find(buscada, inicio + 1)
    if inicio < 0:
        inicio = primero
    return origen[inicio], origen[inicio + len(buscada) - 1] + 1


def _entera(pagina: str, inicio: int, largo: int) -> bool:
    """Si el tramo no es parte de una palabra o de una cifra más larga."""
    tramo, antes, despues = (
        pagina[inicio : inicio + largo],
        pagina[:inicio],
        pagina[inicio + largo :],
    )
    if tramo[0].isalnum() and antes[-1:].isalnum():
        return False
    if tramo[0].isdigit() and re.search(r"\d[.,]$", antes):
        return False
    return not (tramo[-1].isalnum() and despues[:1].isalnum())


def _cajas(lineas: list[dict], inicio: int, fin: int) -> list[tuple]:
    """La caja de cada línea que toca el tramo citado."""
    return [
        tuple(li["caja"])
        for li in lineas
        if li["caja"] and li["inicio"] < fin and li["fin"] > inicio
    ]


def _verificar_cita(cita: dict, documentos: list[dict]) -> dict | None:
    clave = str(cita.get("documento") or "").strip()
    if not clave:
        return None
    for documento in documentos:
        if not (
            documento["id_documento"].startswith(clave) or clave in documento["nombre_archivo"]
        ):
            continue
        for pagina in documento["paginas"]:
            if pagina["ubicacion"]["pagina"] != cita.get("pagina"):
                continue
            tramo = ubicar(str(cita.get("texto") or ""), pagina["texto"])
            if tramo:
                inicio, fin = tramo
                return {
                    "id_documento": documento["id_documento"],
                    "documento": documento["nombre_archivo"],
                    "tipo_documento": tipo_documento(documento["nombre_archivo"]),
                    "pagina": cita["pagina"],
                    "texto": pagina["texto"][inicio:fin],
                    "etiqueta": str(cita.get("etiqueta") or ""),
                    "imagen": None,
                    "de_imagen": bool(pagina.get("de_imagen")),
                    "_cajas": _cajas(pagina["lineas"], inicio, fin),
                }
    return None


def verificar(candidato: dict, documentos: list[dict]) -> tuple[dict | None, str | None]:
    """El hallazgo con sus citas verificadas, o el motivo por el que no entra."""
    citas = []
    for cita in candidato.get("citas") or []:
        verificada = _verificar_cita(cita, documentos)
        if verificada is None:
            return None, (
                f"la cita «{cita.get('texto')}» no aparece literal en {cita.get('documento')}, "
                f"página {cita.get('pagina')}"
            )
        citas.append(verificada)
    if not citas:
        return None, "el candidato no trae citas"
    campos = ("tipo", "severidad", "especialidad", "titulo", "explicacion", "consulta", "origen")
    return {
        "id": candidato["id"],
        **{campo: candidato.get(campo, "") for campo in campos},
        "evidencia_verificada": True,
        "citas": citas,
    }, None


def _lineas_de(hoja: pymupdf.Page) -> list[tuple[str, pymupdf.Rect]]:
    return [
        (texto, pymupdf.Rect(linea["bbox"]))
        for bloque in hoja.get_text("dict")["blocks"]
        for linea in bloque.get("lines", [])
        if (texto := "".join(tramo["text"] for tramo in linea["spans"])).strip()
    ]


def _tapar_personas(
    hoja: pymupdf.Page,
    citas: list[pymupdf.Rect],
    es_lamina: bool,
    de_imagen: list[tuple[str, pymupdf.Rect]],
) -> None:
    """Cubre las líneas con RUT y, en láminas, los rótulos de profesionales del cajetín."""
    lineas = de_imagen or _lineas_de(hoja)
    rotulos = [es_lamina and bool(PERSONA.search(texto)) for texto, _ in lineas]
    for n, (texto, caja) in enumerate(lineas):
        # El nombre suele venir en la línea que sigue; en el timbre de un escaneo, en la anterior.
        vecina = rotulos[max(n - 1, 0)] or (bool(de_imagen) and any(rotulos[n + 1 : n + 2]))
        citada = any(caja.intersects(c) for c in citas)
        if (RUT.search(texto) or rotulos[n] or vecina) and not citada:
            hoja.draw_rect(caja, color=(1, 1, 1), fill=(1, 1, 1))
        elif citada:
            # La línea citada se muestra, pero no el RUT que traiga.
            for rut in RUT.finditer(texto):
                for zona in _zonas_del_rut(hoja, caja, texto, rut, bool(de_imagen)):
                    hoja.draw_rect(zona, color=(1, 1, 1), fill=(1, 1, 1))


def _zonas_del_rut(
    hoja: pymupdf.Page, caja: pymupdf.Rect, texto: str, rut: re.Match, de_imagen: bool
) -> list[pymupdf.Rect]:
    """Dónde está el RUT dentro de su línea. En un escaneo, según el lugar que ocupa en el texto."""
    halladas = [] if de_imagen else hoja.search_for(rut[0], clip=caja + pymupdf.Rect(-1, -1, 1, 1))
    if halladas:
        return halladas
    desde, hasta = rut.start() / len(texto), rut.end() / len(texto)
    zona = pymupdf.Rect(caja)
    if caja.width >= caja.height:
        zona.x0, zona.x1 = caja.x0 + desde * caja.width, caja.x0 + hasta * caja.width
    else:
        zona.y0, zona.y1 = caja.y0 + desde * caja.height, caja.y0 + hasta * caja.height
    return [zona]


def recortar(
    pdf: Path,
    pagina: int,
    cajas: list[tuple],
    destino: Path,
    de_imagen: list[tuple[str, pymupdf.Rect]] | None = None,
) -> Path:
    """Guarda un PNG con la zona de la cita, derecha y resaltada línea por línea."""
    with _CANDADO_PDF, pymupdf.open(pdf) as documento:
        hoja = documento[pagina - 1]
        giro, marco = hoja.rotation, pymupdf.Rect(hoja.rect)
        # Las cajas vienen en la página sin girar; la zona se calcula en la página como se ve.
        marcas = []
        for caja in cajas:
            marca = pymupdf.Rect(caja) * hoja.rotation_matrix
            marca.normalize()
            marcas.append(marca + pymupdf.Rect(-3, -2, 3, 2))
        vista = pymupdf.Rect(marcas[0])
        for marca in marcas[1:]:
            vista |= marca
        zona = pymupdf.Rect(marco)
        zona.y0, zona.y1 = vista.y0 - MARGEN_ALTO, vista.y1 + MARGEN_ALTO
        es_lamina = marco.width > ANCHO_LAMINA
        if es_lamina:
            zona.x0, zona.x1 = vista.x0 - MARGEN_LADO, vista.x1 + MARGEN_LADO
        zona &= marco
        escala = min(ESCALA_MAXIMA, ANCHO_IMAGEN / max(zona.width, 1))

        vuelta = hoja.derotation_matrix  # después de quitar el giro ya no sirve
        recorte = zona * vuelta
        recorte.normalize()
        hoja.set_rotation(0)
        _tapar_personas(hoja, [pymupdf.Rect(c) for c in cajas], es_lamina, de_imagen or [])
        for marca in marcas:
            cita = marca * vuelta
            cita.normalize()
            hoja.draw_rect(cita, color=(0.9, 0.55, 0), fill=(1, 0.85, 0.2), fill_opacity=0.35)
        matriz = pymupdf.Matrix(escala, escala).prerotate(giro)
        imagen = hoja.get_pixmap(matrix=matriz, clip=recorte, alpha=False)
        return escribir_atomico(destino, imagen.tobytes("png"))


def _leer(patron: str) -> list:
    return [
        json.loads(ruta.read_text(encoding="utf-8"))
        for ruta in sorted((raiz_datos() / "processed").glob(patron))
    ]


def _documentos(codigo: str) -> list[dict]:
    # Primero los citables: las citas al itemizado se escriben contra esa versión del texto.
    unicos: dict[str, dict] = {}
    for documento in _leer(f"*/{codigo}/documentos/*.json") + leer_interim(codigo):
        unicos.setdefault(documento["id_documento"], documento)
    return list(unicos.values())


def _condiciones(codigo: str, documentos: list[dict]) -> dict:
    """Lo que dicen las bases. Lo que no tenga su cita literal no entra."""
    crudas = next(iter(_leer(f"cruce/{codigo}/condiciones.json")), {})
    salida = {}
    for campo in ("plazos", "requisitos", "prelacion", "costos"):
        salida[campo] = []
        for entrada in crudas.get(campo) or []:
            limpia = dict(entrada)
            for parte in ("cita", "causal"):
                if limpia.get(parte):
                    limpia[parte] = _verificar_cita(limpia[parte], documentos)
                    if limpia[parte]:
                        limpia[parte].pop("_cajas")
            if limpia["cita"]:
                salida[campo].append(limpia)
    return salida


def _lineas_leidas(documentos: list[dict], cita: dict) -> list[tuple[str, pymupdf.Rect]]:
    """Las líneas de una página escaneada: el PDF no las trae."""
    return [
        (pagina["texto"][li["inicio"] : li["fin"]], pymupdf.Rect(li["caja"]))
        for documento in documentos
        if cita["de_imagen"] and documento["id_documento"] == cita["id_documento"]
        for pagina in documento["paginas"]
        if pagina["ubicacion"]["pagina"] == cita["pagina"]
        for li in pagina["lineas"]
    ]


def _resumen_documento(documento: dict) -> dict:
    paginas = documento["paginas"]
    return {
        "id_documento": documento["id_documento"],
        "nombre": documento["nombre_archivo"],
        "tipo": tipo_documento(documento["nombre_archivo"]),
        "formato": documento["formato"],
        "paginas": len(paginas),
        "paginas_sin_texto": sum(not p["texto"].strip() for p in paginas),
        "tablas": sum(len(p["tablas"]) for p in paginas),
    }


def _descartes(codigo: str, documentos: list[dict]) -> list[dict]:
    """Las parejas del modelo que el código desechó, con su motivo, para poder auditarlas."""
    salida = []
    for candidato in next(iter(_leer(f"cruce/{codigo}/descartados.json")), []):
        verificado, _ = verificar(candidato, documentos)
        campos = ("documento", "pagina", "texto")
        citas = verificado["citas"] if verificado else []
        salida.append(
            {campo: candidato[campo] for campo in ("id", "titulo", "motivo")}
            | {"citas": [{campo: c[campo] for campo in campos} for c in citas]}
        )
    return salida


def armar(
    codigo: str, destino: Path, licitacion: dict | None = None, avisos: list[str] | None = None
) -> dict:
    base_raw = dir_raw(codigo)  # valida el código
    carpeta = Path(destino) / codigo
    documentos = _documentos(codigo)
    candidatos = [c for lista in _leer(f"*/{codigo}/candidatos.json") for c in lista]

    hallazgos: dict[str, dict] = {}
    sin_verificar, reemplazados = [], set()
    for candidato in candidatos:
        hallazgo, motivo = verificar(candidato, documentos)
        if hallazgo is None:
            sin_verificar.append({"id": candidato["id"], "motivo": motivo})
        else:
            hallazgos.setdefault(hallazgo["id"], hallazgo)
            # Solo reemplaza a otros el que quedó verificado.
            reemplazados |= set(candidato.get("reemplaza") or []) - {candidato["id"]}
    finales = [hallazgos[i] for i in sorted(hallazgos) if i not in reemplazados]

    originales = {
        sha256_archivo(r): r
        for r in sorted(base_raw.rglob("*"))
        if r.is_file() and r.suffix.lower() == ".pdf"
    }
    for anterior in (carpeta / "evidencia").glob("*.png"):
        anterior.unlink()
    for hallazgo in finales:
        for n, cita in enumerate(hallazgo["citas"], 1):
            cajas, original = cita.pop("_cajas"), originales.get(cita["id_documento"])
            if cajas and original:
                nombre = f"{re.sub(r'[^A-Za-z0-9._-]', '_', hallazgo['id'])}_{n}.png"
                recortar(
                    original,
                    cita["pagina"],
                    cajas,
                    carpeta / "evidencia" / nombre,
                    _lineas_leidas(documentos, cita),
                )
                cita["imagen"] = f"evidencia/{nombre}"

    condiciones = _condiciones(codigo, documentos)
    borrador = next(iter(_leer(f"cruce/{codigo}/oferta.json")), None)
    nombre = (licitacion or {}).get("nombre") or codigo
    paquete = {
        "licitacion": {"codigo": codigo, "nombre": codigo} | (licitacion or {}),
        "avisos": avisos or [],
        "generado": datetime.now(UTC).isoformat(timespec="seconds"),
        "documentos": sorted(map(_resumen_documento, documentos), key=lambda d: d["nombre"]),
        "hallazgos": finales,
        "condiciones": condiciones,
        "oferta": oferta.escribir(carpeta, nombre, borrador, condiciones, finales),
        "sin_verificar": sin_verificar,
        "descartados": _descartes(codigo, documentos),
    }
    escribir_atomico(
        carpeta / "paquete.json", json.dumps(paquete, ensure_ascii=False, indent=1) + "\n"
    )
    return {
        "codigo": codigo,
        "documentos": len(documentos),
        "candidatos": len(candidatos),
        "hallazgos": len(finales),
        "sin_verificar": sin_verificar,
    }


def actualizar_indice(destino: Path, entrada: dict) -> None:
    """Agrega o reemplaza un proyecto en `indice.json`, el más reciente primero."""
    if not re.fullmatch(PATRON_CODIGO, entrada["codigo"]):
        raise ValueError("código no válido")
    ruta = Path(destino) / "indice.json"
    actual = json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else []
    entrada = {campo: entrada[campo] for campo in ("codigo", "nombre", "hallazgos")}
    nuevo = [entrada] + [e for e in actual if e["codigo"] != entrada["codigo"]]
    escribir_atomico(ruta, json.dumps(nuevo, ensure_ascii=False, indent=1) + "\n")
