"""Plazos, requisitos, prelación y cláusulas de costo de las bases.

Todo sale con su cita: el paquete la verifica y bota lo que no aparezca literal.
"""

from __future__ import annotations

import re
from datetime import datetime

from .reglas import _plano

ES_BASES = re.compile(r"bases", re.IGNORECASE)
FECHA = re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})(?:\D{0,12}(\d{1,2}):(\d{2}))?")
SECCION = re.compile(r"^\s*(\d{1,2}(?:\.\d{1,2})*)\.?[-\s]+[A-ZÁÉÍÓÚÑ]")
PARTIDA = re.compile(r"partida\s+(\d{1,2}(?:\.\d{1,2})+)", re.IGNORECASE)
PLAZOS = (
    (
        "respuestas",
        "Publicación de respuestas",
        r"(publicacion|entrega|fecha).*(respuesta|aclarac)",
    ),
    ("apertura_foro", "Apertura del foro", r"(apertura|inicio).*(foro|consulta|pregunta)"),
    ("cierre_foro", "Cierre del foro", r"(cierre|fin|final|termino).*(foro|consulta|pregunta)"),
    (
        "cierre_ofertas",
        "Cierre de ofertas",
        r"(cierre|recepcion|presentacion).*(oferta|propuesta)",
    ),
)
REQUISITO = re.compile(
    r"\b(oferente|proponente|participante)s?\b.*\bdeber[aá]n?\b.*"
    r"\b(adjuntar|acompa[ñn]ar|presentar|entregar|incluir|acreditar|asistir)",
    re.IGNORECASE,
)
CAUSAL = re.compile(r"inadmisib|fuera de bases|ser[aá] rechazad|quedar[aá] exclui", re.IGNORECASE)
PRELACION = re.compile(r"prevalec|orden de prelaci|primar[aá]n? ", re.IGNORECASE)
COSTO = re.compile(
    r"(constructora|contratista|mandante)\s+(?:asumir|deber[aá] asumir|pagar|soportar)"
    r"|de\s+cargo\s+(?:de\s+la|del|de)\s+(constructora|contratista|mandante)",
    re.IGNORECASE,
)
INICIO = re.compile(r"\b(inicio|apertura|comienzo)\b")
MAX_REQUISITOS = 40


def _cita(documento: dict, pagina: int, texto: str, etiqueta: str) -> dict:
    return {
        "documento": documento["id_documento"][:16],
        "pagina": pagina,
        "texto": texto,
        "etiqueta": etiqueta,
    }


def _secciones(documento: dict) -> list[tuple[int, str, list[str]]]:
    """Página, encabezado y líneas de cada sección numerada."""
    salida: list[tuple[int, str, list[str]]] = []
    for pagina in documento["paginas"]:
        salida.append((pagina["ubicacion"]["pagina"], "", []))
        for linea in pagina["texto"].split("\n"):
            if SECCION.match(linea):
                salida.append((pagina["ubicacion"]["pagina"], linea.strip(), []))
            else:
                salida[-1][2].append(linea.strip())
    return salida


def _oraciones(lineas: list[str]) -> list[str]:
    return [o for o in re.split(r"(?<=[.;])\s+(?=[A-ZÁÉÍÓÚÑ])", " ".join(lineas)) if o.strip()]


def _plazos(documento: dict) -> list[dict]:
    salida: dict[str, dict] = {}
    for pagina in documento["paginas"]:
        lineas = pagina["texto"].split("\n")
        for i, linea in enumerate(lineas):
            plana = _plano(linea)
            clave = next((p for p in PLAZOS if re.search(p[2], plana)), None)
            if clave is None or clave[0] in salida:
                continue
            # «Inicio de recepción de ofertas» no es el cierre.
            if clave[0].startswith("cierre") and INICIO.search(plana) and "cierre" not in plana:
                continue
            tramo = linea
            if not FECHA.search(linea):
                if i + 1 == len(lineas):
                    continue
                tramo = f"{linea}\n{lineas[i + 1]}"
            calce = FECHA.search(tramo)
            if not calce:
                continue
            dia, mes, anio, hora, minuto = calce.groups()
            try:
                momento = datetime(int(anio), int(mes), int(dia), int(hora or 0), int(minuto or 0))
            except ValueError:
                continue
            salida[clave[0]] = {
                "clave": clave[0],
                "nombre": clave[1],
                "fecha": momento.isoformat(timespec="minutes"),
                "con_hora": hora is not None,
                "cita": _cita(documento, pagina["ubicacion"]["pagina"], tramo.strip(), "Bases"),
            }
    return sorted(salida.values(), key=lambda p: p["fecha"])


def de_bases(documento: dict) -> dict:
    requisitos, prelacion, costos = [], [], []
    for pagina, encabezado, lineas in _secciones(documento):
        oraciones = _oraciones(lineas)
        for n, oracion in enumerate(oraciones):
            propia = _cita(documento, pagina, oracion, encabezado or "Bases")
            if REQUISITO.search(oracion) and len(requisitos) < MAX_REQUISITOS:
                # La causal es del requisito solo si va en la misma oración o en la que sigue.
                causal = next((o for o in oraciones[n : n + 2] if CAUSAL.search(o)), None)
                requisitos.append(
                    {
                        "titulo": encabezado or "Requisito",
                        "cita": propia,
                        "causal": _cita(documento, pagina, causal, "Causal") if causal else None,
                    }
                )
            if PRELACION.search(oracion):
                prelacion.append({"cita": propia})
            if calce := COSTO.search(oracion):
                quien = (calce[1] or calce[2]).lower()
                costos.append(
                    {
                        "asume": "Mandante" if quien == "mandante" else "Constructora",
                        "partidas": PARTIDA.findall(oracion),
                        "cita": propia,
                    }
                )
    return {
        "plazos": _plazos(documento),
        "requisitos": requisitos,
        "prelacion": prelacion,
        "costos": costos,
    }


def de_todas(documentos: list[dict]) -> dict:
    """Las bases administrativas, las técnicas y sus anexos. Un plazo vale la primera vez."""
    salida: dict[str, list] = {"plazos": [], "requisitos": [], "prelacion": [], "costos": []}
    for documento in documentos:
        for campo, entradas in de_bases(documento).items():
            vistos = {e["clave"] for e in salida["plazos"]} if campo == "plazos" else set()
            salida[campo] += [e for e in entradas if e.get("clave") not in vistos]
    salida["plazos"].sort(key=lambda p: p["fecha"])
    return salida
