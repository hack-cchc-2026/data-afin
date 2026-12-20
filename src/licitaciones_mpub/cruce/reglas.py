"""Reglas que cruzan las especificaciones técnicas (EETT) con el itemizado.

Son código, no un modelo de lenguaje: cada regla compara datos ya extraídos y devuelve candidatos
a hallazgo con sus citas literales. Tipos del catálogo de la guía que cubren:

1. Especificación contradictoria: mismo elemento y atributo, distinto valor.
2. Dimensión distinta.
3. Partida sin especificación.
4. Especificación sin partida.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from licitaciones_mpub.cruce.itemizado import Partida

TITULO = re.compile(r"^\s*(\d{1,2}(?:\.\d{1,2})+)\.?\s+([A-ZÁÉÍÓÚÑ].*?)\s*$")
GRADO = re.compile(r"\b([GH])\s?-?\s?(\d{2})\b", re.IGNORECASE)
# «2.4.1.- Emplantillado», «3.2.-Pilar», «2.-OBRA GRUESA»: el guion distingue al título
TITULO_GUION = re.compile(
    r"^\s*(\d{1,2}(?:\.\d{1,2})*)\s*\.?\s*-[\s.]*([A-Za-zÁÉÍÓÚÑáéíóúñ].{1,70}?)\s*$"
)
COLUMNA = re.compile(r"\s{3,}")
SOLO_NUMERO = re.compile(r"^\s*(\d{1,2}(?:\.\d{1,2})*)\.\s*$")
MEDIDA = re.compile(r"(\d+(?:[.,]\d+)?)\s*(mm|cms?|mts?|m|lbs?)\b\.?", re.IGNORECASE)
RANGO = re.compile(r"\d\s*-\s*\d")
UNIDADES = {"mt": "m", "mts": "m", "lbs": "lb", "cms": "cm"}
PARECIDO = 0.8  # sobre esto, dos nombres de partida son el mismo


@dataclass
class Titulo:
    """Un título numerado de las EETT y el texto que le sigue hasta el título siguiente."""

    numero: str
    nombre: str
    pagina: int
    linea: str
    cuerpo: list[tuple[int, str]] = field(default_factory=list)  # (página, línea)


def _plano(texto: str) -> str:
    sin_tildes = "".join(
        c
        for c in unicodedata.normalize("NFKD", texto.casefold())
        if not unicodedata.combining(c)
    )
    return " ".join(re.sub(r"[^a-z0-9,.]+", " ", sin_tildes).split())


def _palabras(texto: str) -> set[str]:
    """Palabras largas del texto, para saber si dos frases hablan de lo mismo."""
    return {p for p in re.findall(r"[a-z]{6,}", _plano(texto))}


def parecido(a: str, b: str) -> float:
    return SequenceMatcher(None, _plano(a), _plano(b)).ratio()


def grados(texto: str) -> set[str]:
    """Grados de hormigón nombrados en el texto: `G-25`, `H 20`, `H25`."""
    return {f"{letra.upper()}-{numero}" for letra, numero in GRADO.findall(texto)}


def medidas(texto: str) -> set[tuple[float, str]]:
    """Medidas con unidad: `0,40 MM` y `0.4 mm` son la misma."""
    salida = set()
    for valor, unidad in MEDIDA.findall(texto):
        unidad = unidad.lower()
        salida.add((float(valor.replace(",", ".")), UNIDADES.get(unidad, unidad)))
    return salida


def titulos_eett(documento: dict) -> list[Titulo]:
    """Los títulos numerados de las EETT, en orden, cada uno con su cuerpo."""
    titulos: list[Titulo] = []
    for pagina in documento["paginas"]:
        n = pagina["ubicacion"]["pagina"]
        lineas = pagina["texto"].split("\n")
        salto = False
        for i, linea in enumerate(lineas):
            if salto:  # ya usada como nombre del título anterior
                salto = False
                continue
            # «2.2.- Escarpe            M2»: el título va antes de la columna de la unidad
            cabeza, *columnas = COLUMNA.split(linea.strip())
            m = TITULO.match(cabeza)
            guion = TITULO_GUION.match(cabeza)
            solo = SOLO_NUMERO.match(linea)
            siguiente = lineas[i + 1].strip() if i + 1 < len(lineas) else ""
            if m and (m.group(2)[:2].upper() == m.group(2)[:2] or columnas):
                nombre = m.group(2).rstrip(" :.")
                titulos.append(Titulo(m.group(1), nombre, n, cabeza))
            elif guion and ("." in guion.group(1) or guion.group(2).isupper()):
                # un solo nivel («1.- se deberá…») solo cuenta si va en mayúsculas
                nombre = guion.group(2).rstrip(" :.")
                titulos.append(Titulo(guion.group(1), nombre, n, cabeza))
            elif solo and siguiente and siguiente[:3].upper() == siguiente[:3]:
                # el número en una línea y el nombre en la siguiente
                literal = f"{linea.strip()} {siguiente}"
                titulos.append(
                    Titulo(solo.group(1), siguiente.rstrip(" :."), n, literal)
                )
                salto = True
            elif titulos and linea.strip():
                titulos[-1].cuerpo.append((n, linea.strip()))
    return titulos


def _cita(documento: dict, pagina: int, texto: str, etiqueta: str) -> dict:
    return {
        "documento": documento["id_documento"][:16],
        "pagina": pagina,
        "texto": texto,
        "etiqueta": etiqueta,
    }


def _hallazgo(regla: str, numero: str, **campos) -> dict:
    return {"id": f"{regla}-{numero}", "origen": f"regla automática ({regla})"} | campos


def titulo_contra_cuerpo(eett: dict, titulos: list[Titulo]) -> list[dict]:
    """Tipo 1: el título de una partida nombra un grado de hormigón y su texto nombra otro."""
    salida = []
    for t in titulos:
        del_titulo = grados(t.nombre)
        if not del_titulo:
            continue
        for pagina, linea in t.cuerpo:
            otros = grados(linea) - del_titulo
            if not otros:
                continue
            uno, otro = min(del_titulo), min(otros)
            salida.append(
                _hallazgo(
                    "R1a",
                    t.numero,
                    tipo="Especificación contradictoria",
                    severidad="alta",
                    especialidad="Cálculo",
                    titulo=f"Partida {t.numero}: el título dice {uno} y el texto dice {otro}",
                    explicacion=(
                        f"En las EETT, el título de la partida {t.numero} ({t.nombre}) indica "
                        f"hormigón {uno}, pero el texto de la misma partida indica {otro}."
                    ),
                    consulta=(
                        f"En la partida {t.numero} de las Especificaciones Técnicas el título "
                        f"indica grado {uno} y el texto indica grado {otro}. Se solicita aclarar "
                        "el grado de hormigón que se debe considerar."
                    ),
                    citas=[
                        _cita(eett, t.pagina, t.linea, "EETT, título de la partida"),
                        _cita(eett, pagina, linea, "EETT, texto de la partida"),
                    ],
                )
            )
            break
    return salida


def medida_contra_cuerpo(eett: dict, titulos: list[Titulo]) -> list[dict]:
    """Tipo 2: el título da una medida y el texto de la partida da otra en la misma unidad."""
    salida = []
    for t in titulos:
        if RANGO.search(t.nombre):
            continue  # «0-3.5 M» es un tramo, no una medida que el texto deba repetir
        for valor, unidad in sorted(medidas(t.nombre)):
            del_cuerpo = [
                (pagina, linea, v)
                for pagina, linea in t.cuerpo
                for v, u in sorted(medidas(linea))
                if u == unidad and _palabras(linea) & _palabras(t.nombre)
            ]
            if not del_cuerpo or any(v == valor for _, _, v in del_cuerpo):
                continue
            pagina, linea, otro = del_cuerpo[0]
            a, b = _texto_medidas({(valor, unidad)}), _texto_medidas({(otro, unidad)})
            salida.append(
                _hallazgo(
                    "R2a",
                    t.numero,
                    tipo="Dimensión distinta",
                    severidad="media",
                    especialidad="Arquitectura",
                    titulo=f"Partida {t.numero}: el título dice {a} y el texto dice {b}",
                    explicacion=(
                        f"En las EETT, el título de la partida {t.numero} ({t.nombre}) indica "
                        f"{a} y el texto de la misma partida indica {b}, sin repetir {a}."
                    ),
                    consulta=(
                        f"En la partida {t.numero} de las Especificaciones Técnicas el título "
                        f"indica {a} y el texto indica {b}. Se solicita aclarar la medida."
                    ),
                    citas=[
                        _cita(eett, t.pagina, t.linea, "EETT, título de la partida"),
                        _cita(eett, pagina, linea, "EETT, texto de la partida"),
                    ],
                )
            )
            break
    return salida


def _texto_medidas(valores: set[tuple[float, str]]) -> str:
    return ", ".join(
        f"{valor:g} {unidad}".replace(".", ",") for valor, unidad in sorted(valores)
    )


def eett_contra_itemizado(
    eett: dict, titulos: list[Titulo], itemizado: dict, partidas: list[Partida]
) -> list[dict]:
    """Tipos 1 a 4, emparejando por número de partida y, si falta, por nombre."""
    salida = []
    por_numero = {t.numero: t for t in titulos}
    items = {p.item: p for p in partidas}

    def cita_partida(p: Partida) -> dict:
        return _cita(itemizado, p.pagina, p.linea, "Itemizado")

    def cita_titulo(t: Titulo) -> dict:
        return _cita(eett, t.pagina, t.linea, "EETT")

    for p in partidas:
        t = por_numero.get(p.item)
        if t is None:
            continue
        citas = [cita_titulo(t), cita_partida(p)]
        if parecido(t.nombre, p.nombre) < 0.5:
            salida.append(
                _hallazgo(
                    "R3n",
                    p.item,
                    tipo="Partida sin especificación",
                    severidad="media",
                    especialidad="Arquitectura",
                    titulo=f"Partida {p.item}: el itemizado y las EETT nombran cosas distintas",
                    explicacion=(
                        f"Con el número {p.item}, el itemizado cobra «{p.nombre}» y las EETT "
                        f"describen «{t.nombre}»."
                    ),
                    consulta=(
                        f"El ítem {p.item} del itemizado corresponde a «{p.nombre}» y la partida "
                        f"{p.item} de las Especificaciones Técnicas a «{t.nombre}». Se solicita "
                        "aclarar qué especificación rige para ese ítem."
                    ),
                    citas=citas,
                )
            )
            continue
        g_eett, g_item = grados(t.nombre), grados(p.nombre)
        if g_eett and g_item and g_eett != g_item:
            salida.append(
                _hallazgo(
                    "R1b",
                    p.item,
                    tipo="Especificación contradictoria",
                    severidad="alta",
                    especialidad="Cálculo",
                    titulo=f"Partida {p.item}: grado de hormigón distinto en EETT e itemizado",
                    explicacion=(
                        f"Las EETT indican {', '.join(sorted(g_eett))} y el itemizado "
                        f"{', '.join(sorted(g_item))} para la misma partida."
                    ),
                    consulta=(
                        f"Para la partida {p.item}, las Especificaciones Técnicas indican "
                        f"{', '.join(sorted(g_eett))} y el itemizado {', '.join(sorted(g_item))}. "
                        "Se solicita aclarar el grado de hormigón."
                    ),
                    citas=citas,
                )
            )
        m_eett, m_item = medidas(t.nombre), medidas(p.nombre)
        if m_eett and m_item and m_eett != m_item:
            salida.append(
                _hallazgo(
                    "R2",
                    p.item,
                    tipo="Dimensión distinta",
                    severidad="media",
                    especialidad="Arquitectura",
                    titulo=(
                        f"Partida {p.item}: {_texto_medidas(m_eett)} en EETT y "
                        f"{_texto_medidas(m_item)} en el itemizado"
                    ),
                    explicacion=(
                        f"El título de la partida {p.item} indica {_texto_medidas(m_eett)} en las "
                        f"EETT y {_texto_medidas(m_item)} en el itemizado."
                    ),
                    consulta=(
                        f"La partida {p.item} indica {_texto_medidas(m_eett)} en las "
                        f"Especificaciones Técnicas y {_texto_medidas(m_item)} en el itemizado. "
                        "Se solicita aclarar la medida."
                    ),
                    citas=citas,
                )
            )

    def tiene_pariente(numero: str, otros: set[str]) -> bool:
        """Hay un título o una partida más general o más detallada con esa numeración."""
        partes = numero.split(".")
        ancestros = {".".join(partes[:i]) for i in range(2, len(partes))}
        return bool(ancestros & otros) or any(o.startswith(numero + ".") for o in otros)

    numeros_eett, numeros_item = set(por_numero), set(items)
    for p in partidas:
        if (
            p.es_titulo
            or p.item in numeros_eett
            or tiene_pariente(p.item, numeros_eett)
        ):
            continue
        gemelo = max(titulos, key=lambda t: parecido(t.nombre, p.nombre), default=None)
        renumerada = (
            gemelo is not None and parecido(gemelo.nombre, p.nombre) >= PARECIDO
        )
        salida.append(
            _hallazgo(
                "R3",
                p.item,
                tipo="Partida sin especificación",
                severidad="baja" if renumerada else "alta",
                especialidad="Arquitectura",
                titulo=(
                    f"Ítem {p.item} del itemizado figura con otro número en las EETT"
                    if renumerada
                    else f"Ítem {p.item} del itemizado sin partida en las EETT"
                ),
                explicacion=(
                    f"El itemizado cobra el ítem {p.item} «{p.nombre}»"
                    + (
                        f" y las EETT describen algo equivalente en la partida {gemelo.numero}."
                        if renumerada
                        else " y las EETT no tienen una partida con ese número ni con ese nombre."
                    )
                ),
                consulta=(
                    f"El ítem {p.item} «{p.nombre}» del itemizado no tiene una partida con el "
                    "mismo número en las Especificaciones Técnicas. Se solicita indicar la "
                    "especificación que lo rige."
                ),
                citas=[cita_partida(p)] + ([cita_titulo(gemelo)] if renumerada else []),
            )
        )
    for t in titulos:
        if t.numero in numeros_item or tiene_pariente(t.numero, numeros_item):
            continue
        if any(o.startswith(t.numero + ".") for o in numeros_eett):
            continue  # es un título de capítulo dentro de las EETT
        gemela = max(partidas, key=lambda p: parecido(t.nombre, p.nombre), default=None)
        renumerada = (
            gemela is not None and parecido(t.nombre, gemela.nombre) >= PARECIDO
        )
        salida.append(
            _hallazgo(
                "R4",
                t.numero,
                tipo="Especificación sin partida",
                severidad="baja" if renumerada else "alta",
                especialidad="Arquitectura",
                titulo=(
                    f"Partida {t.numero} de las EETT figura con otro número en el itemizado"
                    if renumerada
                    else f"Partida {t.numero} de las EETT sin ítem en el itemizado"
                ),
                explicacion=(
                    f"Las EETT describen la partida {t.numero} «{t.nombre}»"
                    + (
                        f" y el itemizado cobra algo equivalente en el ítem {gemela.item}."
                        if renumerada
                        else " y el itemizado no tiene un ítem con ese número ni con ese nombre."
                    )
                ),
                consulta=(
                    f"La partida {t.numero} «{t.nombre}» de las Especificaciones Técnicas no "
                    "tiene un ítem con el mismo número en el itemizado. Se solicita indicar en "
                    "qué ítem se debe valorizar."
                ),
                citas=[cita_titulo(t)] + ([cita_partida(gemela)] if renumerada else []),
            )
        )
    return salida


def aplicar(eett: dict, itemizado: dict, partidas: list[Partida]) -> list[dict]:
    """Todos los candidatos de las reglas, en orden estable."""
    titulos = titulos_eett(eett)
    candidatos = titulo_contra_cuerpo(eett, titulos)
    candidatos += medida_contra_cuerpo(eett, titulos)
    candidatos += eett_contra_itemizado(eett, titulos, itemizado, partidas)
    return sorted(candidatos, key=lambda c: c["id"])
