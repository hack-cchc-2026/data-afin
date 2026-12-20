"""Reglas de código, sin modelo de lenguaje, entre las EETT y el itemizado."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field, replace
from difflib import SequenceMatcher

from .itemizado import Partida

TITULO = r"^\s*(\d{1,2}(?:\.\d{1,2})+)\.?\s+([A-ZÁÉÍÓÚÑ].*?)\s*$"
# Títulos en minúscula: «03.01   Hormigón de fundaciones», «1.3.1 Botiquín: Se mantendrá…».
TITULO_MIXTO = r"^\s*(\d{1,2}(?:\.\d{1,2})+)\.?[-\s]+([^\W\d_]{3,}.*?)\s*$"
MAX_TITULO = 90
# «2.4.1.- Emplantillado», «2.3. -  Excavaciones», «10.10-. Monomando», «2.-OBRA GRUESA».
TITULO_GUION = re.compile(
    r"^\s*(\d{1,2}(?:\.\d{1,2})*)\s*\.?\s*-[\s.]*([A-Za-zÁÉÍÓÚÑáéíóúñ].{1,70}?)\s*$"
)
COLUMNA = re.compile(r"\s{3,}")
NUMERACION = re.compile(r"[\d.\-\s]*")
SOLO_NUMERO = r"^\s*(\d{1,2}(?:\.\d{1,2})*)\.\s*$"
GRADO = re.compile(r"\b([GH])\s?-?\s?(\d{2}|0?5)\b(?!\s*(?:[cm]?m|x)\b)", re.IGNORECASE)
MEDIDA = re.compile(r"(\d+(?:[.,]\d+)?)\s*(mm|cms?|mts?|m|lbs?)\b\.?", re.IGNORECASE)
RANGO = r"\d\s*-\s*\d"
UNIDADES = {"mt": "m", "mts": "m", "lbs": "lb", "cms": "cm"}

CONTRADICCION = "Especificación contradictoria"
DIMENSION = "Dimensión distinta"
SIN_ESPECIFICACION = "Partida sin especificación"
SIN_PARTIDA = "Especificación sin partida"


@dataclass
class Titulo:
    numero: str
    nombre: str
    pagina: int
    linea: str
    cuerpo: list[tuple[int, str]] = field(default_factory=list)


# «Bisagras (incluido en puertas)»: la aclaración no es parte del nombre. Viene con erratas.
INCLUIDO = re.compile(r"\s*\(\s*inc\w*ido\b.*", re.IGNORECASE)


def _plano(texto: str) -> str:
    sin_tildes = "".join(
        c for c in unicodedata.normalize("NFKD", texto.lower()) if not unicodedata.combining(c)
    )
    return " ".join(re.sub(r"[^a-z0-9,.]", " ", sin_tildes).split())


def parecido(a: str, b: str) -> float:
    return SequenceMatcher(None, _plano(a), _plano(b)).ratio()


def _palabras(texto: str) -> set[str]:
    return set(re.findall(r"[a-z]{6,}", _plano(texto)))


def grados(texto: str) -> set[str]:
    return {f"{letra.upper()}-{numero}" for letra, numero in GRADO.findall(texto)}


def resistencias(texto: str) -> set[int]:
    """Solo el número del grado: G-25 (norma nueva) y H25 (antigua) son la misma resistencia."""
    return {int(numero) for _, numero in GRADO.findall(texto)}


def medidas(texto: str) -> set[tuple[float, str]]:
    salida = set()
    for valor, unidad in MEDIDA.findall(texto):
        unidad = unidad.lower()
        salida.add((float(valor.replace(",", ".")), UNIDADES.get(unidad, unidad)))
    return salida


A_MILIMETROS = {"mm": 1, "cm": 10, "m": 1000}


def magnitudes(texto: str) -> set[tuple[float, str]]:
    """Las medidas con los largos en milímetros: 10 cm y 100 mm son la misma."""
    return {
        (round(valor * A_MILIMETROS[unidad], 3), "mm")
        if unidad in A_MILIMETROS
        else (valor, unidad)
        for valor, unidad in medidas(texto)
    }


def _columnas(linea: str) -> tuple[str, list[str]]:
    """El título y lo que venga en otra columna, como la unidad al final de la línea."""
    linea = linea.strip()
    numeracion = NUMERACION.match(linea)[0]
    nombre, *columnas = COLUMNA.split(linea[len(numeracion) :])
    return numeracion + nombre, columnas


def _titulo_en_linea(cabeza: str, columnas: list[str]) -> re.Match | None:
    calce = re.match(TITULO, cabeza)
    if calce and (calce[2][:2].isupper() or columnas):
        return calce
    calce = TITULO_GUION.match(cabeza)
    # «1.- se deberá…» es una enumeración: con un solo nivel se exigen mayúsculas.
    if calce and ("." in calce[1] or calce[2].isupper()):
        return calce
    return None


def titulos_eett(documento: dict) -> list[Titulo]:
    """Los títulos en mayúsculas; si casi no hay, el documento usa otro estilo."""
    estrictos = _titulos(documento, False)
    if len(estrictos) >= len(documento["paginas"]):
        return estrictos
    return max(estrictos, _titulos(documento, True), key=len)


# En una página escaneada la unidad del margen queda pegada al título: «OFICINA UNI...».
UNIDAD_AL_FINAL = re.compile(
    r"[\s.…]+(?:M[23LZ]|KG|UNI|UNIDAD|GL)?[\s.…]*$|^(?:M[23LZ]|UNI|KG|GL)$"
)


# «S0 MM» es «50 MM»: letras que el lector confunde con cifras, solo dentro de una medida.
CIFRA_DUDOSA = re.compile(r"(?<![^\W_])(?=\w*\d)[\dSOBIl]+(?=\s*(?:MM|CMS?|M)\b)", re.IGNORECASE)
COMO_CIFRA = str.maketrans("SsOoBIil", "55008111")


def _lecturas(documento: dict) -> dict[str, list[str]]:
    """Cada renglón que parte con un número de partida: en el índice y en el cuerpo."""
    salida: dict[str, list[str]] = {}
    for pagina in documento["paginas"]:
        for linea in pagina["texto"].split("\n"):
            if calce := re.match(r"\s*(\d{1,2}(?:\.\d{1,2})+)\.?\s+(\S.*)", linea):
                nombre = CIFRA_DUDOSA.sub(lambda m: m[0].translate(COMO_CIFRA), calce[2])
                # Tras cinco espacios viene otra columna: la página del índice o la unidad.
                nombre = re.split(r"\s{5}", nombre)[0]
                salida.setdefault(calce[1], []).append(UNIDAD_AL_FINAL.sub("", nombre))
    return salida


def ajustar_escaneo(
    documento: dict, titulos: list[Titulo], partidas: list[Partida]
) -> list[Titulo]:
    """Títulos leídos de una imagen: sin la unidad al final y con su número repuesto.

    El número se repone solo si el punto perdido es la única diferencia («1.1.21» por «1.1.2.1»)
    y el nombre coincide con el de esa partida. Si una medida no calza con el itemizado pero otra
    lectura del mismo título sí, vale esa. La cita sigue siendo la línea leída.
    """
    nombres = {p.item: p.nombre for p in partidas}
    por_cifras: dict[str, list[str]] = {}
    for item in nombres:
        por_cifras.setdefault(item.replace(".", ""), []).append(item)
    lecturas = _lecturas(documento)
    salida = []
    for t in titulos:
        nombre = UNIDAD_AL_FINAL.sub("", t.nombre)
        if not nombre:
            continue
        numero = t.numero
        if numero not in nombres:
            posibles = [
                i
                for i in por_cifras.get(numero.replace(".", ""), [])
                if parecido(nombres[i], nombre) >= 0.6
            ]
            numero = posibles[0] if len(posibles) == 1 else numero
        presupuestadas = medidas(nombres.get(numero, ""))
        if presupuestadas and medidas(nombre) != presupuestadas:
            nombre = next(
                (x for x in lecturas.get(numero, []) if medidas(x) == presupuestadas), nombre
            )
        salida.append(replace(t, numero=numero, nombre=nombre))
    return salida


def _titulos(documento: dict, mixto: bool) -> list[Titulo]:
    titulos: list[Titulo] = []

    def agregar(numero: str, nombre: str, pagina: int, linea: str) -> None:
        titulos.append(Titulo(numero, nombre.strip().rstrip(":. "), pagina, linea))

    for pagina in documento["paginas"]:
        numero_pagina = pagina["ubicacion"]["pagina"]
        lineas = pagina["texto"].split("\n")
        i = 0
        while i < len(lineas):
            linea = lineas[i]
            i += 1
            siguiente = lineas[i].strip() if i < len(lineas) else ""
            cabeza, columnas = _columnas(linea)
            if calce := _titulo_en_linea(cabeza, columnas):
                agregar(calce[1], calce[2], numero_pagina, cabeza)
            elif (calce := re.match(SOLO_NUMERO, linea)) and (
                siguiente[:3].isupper() or (mixto and _es_titulo_bajo_numero(calce[1], siguiente))
            ):
                agregar(calce[1], siguiente, numero_pagina, f"{calce[1]}. {siguiente}")
                i += 1
            elif mixto and (calce := re.match(TITULO_MIXTO, linea)) and _es_titulo_mixto(calce):
                nombre, _, resto = calce[2].partition(":")
                agregar(calce[1], nombre, numero_pagina, linea.strip())
                if resto.strip():
                    titulos[-1].cuerpo.append((numero_pagina, resto.strip()))
            elif linea.strip() and titulos:
                titulos[-1].cuerpo.append((numero_pagina, linea.strip()))
    return titulos


def _es_titulo_bajo_numero(numero: str, siguiente: str) -> bool:
    """«3.4.1.» solo en su línea y «Emplantillado muro» en la siguiente."""
    return (
        numero.count(".") >= 2
        and len(siguiente) <= MAX_TITULO
        and siguiente[:1].isupper()
        and siguiente[1:3].isalpha()
    )


def _es_titulo_mixto(calce: re.Match) -> bool:
    nombre = calce[2].partition(":")[0]
    # «1.80 metros» es una medida: en minúscula se exige un número de tres niveles.
    return len(nombre) <= MAX_TITULO and (nombre[0].isupper() or calce[1].count(".") >= 2)


def cita(documento: dict, pagina: int, texto: str, etiqueta: str) -> dict:
    return {
        "documento": documento["id_documento"][:16],
        "pagina": pagina,
        "texto": texto,
        "etiqueta": etiqueta,
    }


def especialidad(nombre: str) -> str:
    texto = _plano(nombre)
    if re.search(
        r"sanitari|electric|alcantarill|agua|caneri|tuberi|gas\b|excavacion en zanja", texto
    ):
        return "Instalaciones"
    if re.search(r"hormigon|radier|fundacion|cimiento|enfierr|acero|estructur|emplantill", texto):
        return "Cálculo"
    return "Arquitectura"


def _candidato(regla, numero, tipo, severidad, responde, titulo, explicacion, consulta, citas):
    return {
        "id": f"{regla}-{numero}",
        "origen": f"regla automática ({regla})",
        "tipo": tipo,
        "severidad": severidad,
        "especialidad": responde,
        "titulo": titulo,
        "explicacion": explicacion,
        "consulta": consulta,
        "citas": citas,
    }


def _lista(valores) -> str:
    return " / ".join(sorted(valores))


def _medidas_texto(valores: set[tuple[float, str]]) -> str:
    return " / ".join(f"{v:g} {u}".replace(".", ",") for v, u in sorted(valores))


def titulo_contra_cuerpo(eett: dict, titulos: list[Titulo]) -> list[dict]:
    salida = []
    for t in titulos:
        propias = resistencias(t.nombre)
        if not propias:
            continue
        for pagina, linea in t.cuerpo:
            if resistencias(linea) - propias:
                en_titulo, en_cuerpo = _lista(grados(t.nombre)), _lista(grados(linea))
                salida.append(
                    _candidato(
                        "R1a",
                        t.numero,
                        CONTRADICCION,
                        "alta",
                        "Cálculo",
                        f"Partida {t.numero}: {en_titulo} en el título y {en_cuerpo} en el texto",
                        f"El título de la partida pide hormigón {en_titulo} y su propia "
                        f"descripción nombra {en_cuerpo}.",
                        f"En la partida {t.numero} «{t.nombre}», el título indica {en_titulo} y la "
                        f"descripción indica {en_cuerpo}. Se solicita confirmar el grado de "
                        "hormigón que corresponde.",
                        [
                            cita(eett, t.pagina, t.linea, "EETT, título de la partida"),
                            cita(eett, pagina, linea, "EETT, descripción de la partida"),
                        ],
                    )
                )
                break
    return salida


def medida_contra_cuerpo(eett: dict, titulos: list[Titulo]) -> list[dict]:
    salida = []
    for t in titulos:
        if re.search(RANGO, t.nombre):
            continue
        palabras = _palabras(t.nombre)
        lineas = [(p, li) for p, li in t.cuerpo if palabras & _palabras(li)]
        for valor, unidad in sorted(medidas(t.nombre)):
            halladas = [
                (p, li, {m for m in medidas(li) if m[1] == unidad})
                for p, li in lineas
                if any(u == unidad for _, u in medidas(li))
            ]
            if not halladas or any((valor, unidad) in m for _, _, m in halladas):
                continue
            pagina, linea, otras = halladas[0]
            titulo_dice, cuerpo_dice = _medidas_texto({(valor, unidad)}), _medidas_texto(otras)
            salida.append(
                _candidato(
                    "R2a",
                    t.numero,
                    DIMENSION,
                    "media",
                    especialidad(t.nombre),
                    f"Partida {t.numero}: {titulo_dice} en el título y {cuerpo_dice} en el texto",
                    f"El título de la partida indica {titulo_dice} y su descripción, "
                    f"{cuerpo_dice}.",
                    f"En la partida {t.numero} «{t.nombre}», el título indica {titulo_dice} y la "
                    f"descripción indica {cuerpo_dice}. Se solicita confirmar la medida.",
                    [
                        cita(eett, t.pagina, t.linea, "EETT, título de la partida"),
                        cita(eett, pagina, linea, "EETT, descripción de la partida"),
                    ],
                )
            )
            break
    return salida


def _pariente(numero: str, otros: set[str]) -> bool:
    partes = numero.split(".")
    ancestros = {".".join(partes[:n]) for n in range(2, len(partes))}
    return bool(ancestros & otros) or any(o.startswith(f"{numero}.") for o in otros)


def por_numero(titulos: list[Titulo]) -> dict[str, Titulo]:
    """Un título por número. Con índice al inicio el número se repite: vale el que tiene cuerpo."""
    salida: dict[str, Titulo] = {}
    for t in titulos:
        if t.numero not in salida or len(t.cuerpo) > len(salida[t.numero].cuerpo):
            salida[t.numero] = t
    return salida


def eett_contra_itemizado(
    eett: dict, titulos: list[Titulo], itemizado: dict, partidas: list[Partida]
) -> list[dict]:
    de_eett = por_numero(titulos)
    de_item: dict[str, Partida] = {}
    for p in partidas:
        de_item.setdefault(p.item, p)

    def cita_eett(t: Titulo) -> dict:
        return cita(eett, t.pagina, t.linea, "EETT, título de la partida")

    def cita_item(p: Partida) -> dict:
        return cita(itemizado, p.pagina, p.linea, "Itemizado, fila de la partida")

    salida = []
    for numero in de_eett.keys() & de_item.keys():
        t, p = de_eett[numero], de_item[numero]
        citas = [cita_eett(t), cita_item(p)]
        responde = especialidad(t.nombre)
        if parecido(t.nombre, INCLUIDO.sub("", p.nombre)) < 0.5:
            # Son partidas distintas: comparar sus grados o medidas no tendría sentido.
            salida.append(
                _candidato(
                    "R3n",
                    numero,
                    SIN_ESPECIFICACION,
                    "media",
                    responde,
                    f"Partida {numero}: nombres distintos en EETT e itemizado",
                    f"Con el número {numero}, las EETT describen «{t.nombre}» y el itemizado "
                    f"cobra «{p.nombre}».",
                    f"La partida {numero} se llama «{t.nombre}» en las EETT y «{p.nombre}» en el "
                    "itemizado. Se solicita aclarar a qué especificación corresponde.",
                    citas,
                )
            )
            continue
        ga, gb = resistencias(t.nombre), resistencias(p.nombre)
        if ga and gb and ga != gb:
            a, b = _lista(grados(t.nombre)), _lista(grados(p.nombre))
            salida.append(
                _candidato(
                    "R1b",
                    numero,
                    CONTRADICCION,
                    "alta",
                    "Cálculo",
                    f"Partida {numero}: {a} en EETT y {b} en itemizado",
                    f"Las EETT piden hormigón {a} y el itemizado cotiza {b}.",
                    f"En la partida {numero} «{t.nombre}», las EETT indican {a} y el itemizado "
                    f"indica {b}. Se solicita confirmar el grado de hormigón que corresponde.",
                    citas,
                )
            )
        ma, mb = medidas(t.nombre), medidas(p.nombre)
        if ma and mb and magnitudes(t.nombre) != magnitudes(p.nombre):
            a, b = _medidas_texto(ma), _medidas_texto(mb)
            salida.append(
                _candidato(
                    "R2",
                    numero,
                    DIMENSION,
                    "media",
                    responde,
                    f"Partida {numero}: {a} en EETT y {b} en itemizado",
                    f"Las EETT indican {a} y el itemizado, {b}.",
                    f"En la partida {numero} «{t.nombre}», las EETT indican {a} y el itemizado "
                    f"indica {b}. Se solicita confirmar la medida.",
                    citas,
                )
            )

    for numero, p in de_item.items():
        if p.es_titulo or numero in de_eett or _pariente(numero, set(de_eett)):
            continue
        similar = max(de_eett.values(), key=lambda t: parecido(t.nombre, p.nombre), default=None)
        if similar and parecido(similar.nombre, p.nombre) < 0.8:
            similar = None
        detalle = (
            f" Las EETT tienen una partida parecida con otro número: {similar.numero} "
            f"«{similar.nombre}»."
            if similar
            else ""
        )
        salida.append(
            _candidato(
                "R3",
                numero,
                SIN_ESPECIFICACION,
                "baja" if similar else "alta",
                especialidad(p.nombre),
                f"Partida {numero} del itemizado sin especificación",
                f"El itemizado cobra «{p.nombre}» y las EETT no tienen la partida {numero}."
                + detalle,
                f"La partida {numero} «{p.nombre}» del itemizado no aparece en las EETT con ese "
                f"número.{detalle} Se solicita indicar la especificación que le corresponde.",
                [cita_item(p)] + ([cita_eett(similar)] if similar else []),
            )
        )

    for numero, t in de_eett.items():
        es_capitulo = any(o.startswith(f"{numero}.") for o in de_eett)
        # El capítulo 0 son las generalidades: condiciones de la obra, no partidas que cotizar.
        es_general = numero.split(".")[0] in ("0", "00")
        if es_capitulo or es_general or numero in de_item or _pariente(numero, set(de_item)):
            continue
        similar = max(de_item.values(), key=lambda p: parecido(t.nombre, p.nombre), default=None)
        if similar and parecido(t.nombre, similar.nombre) < 0.8:
            similar = None
        detalle = (
            f" El itemizado tiene una partida parecida con otro número: {similar.item} "
            f"«{similar.nombre}»."
            if similar
            else ""
        )
        salida.append(
            _candidato(
                "R4",
                numero,
                SIN_PARTIDA,
                "baja" if similar else "alta",
                especialidad(t.nombre),
                f"Partida {numero} de las EETT sin ítem en el itemizado",
                f"Las EETT describen «{t.nombre}» y el itemizado no tiene la partida {numero}."
                + detalle,
                f"La partida {numero} «{t.nombre}» de las EETT no aparece en el itemizado con ese "
                f"número.{detalle} Se solicita indicar dónde se debe cotizar.",
                [cita_eett(t)] + ([cita_item(similar)] if similar else []),
            )
        )
    return salida


def ordenar(candidatos: list[dict]) -> list[dict]:
    """Un candidato por identificador, ordenados por él."""
    unicos: dict[str, dict] = {}
    for c in candidatos:
        unicos.setdefault(c["id"], c)
    return [unicos[i] for i in sorted(unicos)]


def solo_eett(eett: dict, titulos: list[Titulo]) -> list[dict]:
    return ordenar(titulo_contra_cuerpo(eett, titulos) + medida_contra_cuerpo(eett, titulos))


def aplicar(
    eett: dict, itemizado: dict, partidas: list[Partida], titulos: list[Titulo] | None = None
) -> list[dict]:
    titulos = titulos_eett(eett) if titulos is None else titulos
    return ordenar(
        solo_eett(eett, titulos) + eett_contra_itemizado(eett, titulos, itemizado, partidas)
    )
