"""Cruza las EETT con los rótulos de los planos: primero por código y después con DeepSeek.

Los planos no traen su texto ordenado por partida: «RADIER AFINADO H25» es un rótulo suelto en
una lámina. Lo que comparte nombre con una partida se empareja por código (`cruzar_por_nombre`).
Para el resto se le pregunta al modelo una sola cosa: qué fragmentos de las EETT hablan del
mismo elemento y atributo que cada rótulo. Se pregunta por separado para cada clase de valor
(grados de hormigón, largos, otras medidas) y por lotes de rótulos.

El modelo **no compara valores ni escribe citas ni redacta**. El código decide si los valores
difieren, arma cada cita con el texto literal del fragmento y redacta por plantilla. Lo que sale
de aquí sigue siendo un candidato: después pasa por el verificador de citas.

Al modelo solo se le envían líneas con un grado de hormigón o una medida y la línea que las
acompaña: nunca la lámina completa, cuyo cajetín trae nombres y RUT de profesionales.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass

import httpx
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential_jitter,
)

from licitaciones_mpub.cruce.reglas import GRADO, MEDIDA, Titulo, _plano, medidas

URL = "https://api.deepseek.com/chat/completions"
MODELO = "deepseek-chat"
ES_PLANO = re.compile(
    r"plano|l[aá]mina|arquitectura|c[aá]lculo|estructura", re.IGNORECASE
)
RUT = re.compile(r"\d{1,2}\.?\d{3}\.?\d{3}\s*-\s*[\dkK]\b")
MAX_LARGO = 160


@dataclass(frozen=True)
class Fragmento:
    id: str
    documento: str  # inicio del sha256
    nombre: str
    pagina: int
    texto: str  # literal, tal como está en el documento
    partida: str = ""  # solo en EETT
    es_titulo: bool = False  # el título de la partida, no su texto


A_MILIMETROS = {"mm": 1.0, "cm": 10.0, "m": 1000.0}
SIN_SENTIDO = {
    "hormigon",
    "grado",
    "segun",
    "calculo",
    "para",
    "tipo",
    "espesor",
    "incluye",
    "instalacion",
    "suministro",
    "provision",
    "sobre",
    "entre",
    "desde",
    "hasta",
    "nivel",
    "detalle",
}  # palabras que no distinguen un elemento de otro


def _valores(texto: str) -> tuple[set[int], set[float], set[tuple[float, str]]]:
    """Grados de hormigón (solo el número), largos en milímetros y otras medidas del texto."""
    numeros = {int(numero) for _, numero in GRADO.findall(texto)}
    largos, otras = set(), set()
    for valor, unidad in medidas(GRADO.sub(" ", texto)):
        if unidad in A_MILIMETROS:
            largos.add(round(valor * A_MILIMETROS[unidad], 3))
        else:
            otras.add((valor, unidad))
    return numeros, largos, otras


def diferencia(a: str, b: str) -> str | None:
    """Qué atributo comparable tienen distinto dos textos, o None.

    Solo compara lo que es de la misma clase: grado con grado (G-25 y H25 son el mismo número),
    largo con largo (7 cm = 0,07 m) y cada otra unidad consigo misma.
    """
    grados_a, largos_a, otras_a = _valores(a)
    grados_b, largos_b, otras_b = _valores(b)
    if grados_a and grados_b:
        return "grado de hormigón" if grados_a.isdisjoint(grados_b) else None
    if largos_a and largos_b:
        return "dimensión" if largos_a.isdisjoint(largos_b) else None
    unidades = {u for _, u in otras_a} & {u for _, u in otras_b}
    if unidades and otras_a.isdisjoint(otras_b):
        return "medida"
    return None


def _comparable(a: str, b: str) -> bool:
    """Los dos textos traen un valor de la misma clase (y `diferencia` dijo que no difieren)."""
    va, vb = _valores(a), _valores(b)
    return bool(
        (va[0] and vb[0])
        or (va[1] and vb[1])
        or ({u for _, u in va[2]} & {u for _, u in vb[2]})
    )


def _nombres(texto: str) -> set[str]:
    return {p for p in re.findall(r"[a-z]{4,}", _plano(texto))} - SIN_SENTIDO


def _candidato(
    regla: str, origen: str, a: Fragmento, b: Fragmento, atributo: str, **campos
) -> dict:
    huella = hashlib.sha256("|".join(sorted([a.texto, b.texto])).encode()).hexdigest()[
        :8
    ]

    def rotulo(f: Fragmento) -> str:
        return f"EETT, partida {f.partida}"[:80] if f.partida else "Plano"

    return {
        "id": f"{regla}-{huella}",
        "origen": origen,
        "tipo": "Especificación contradictoria"
        if "grado" in atributo
        else "Dimensión distinta",
        "citas": [
            {
                "documento": f.documento,
                "pagina": f.pagina,
                "texto": f.texto,
                "etiqueta": rotulo(f),
            }
            for f in (a, b)
        ],
    } | campos


def cruzar_por_nombre(
    de_eett: list[Fragmento], de_planos: list[Fragmento]
) -> list[dict]:
    """Sin modelo: un rótulo de plano y el título de una partida que comparten dos palabras del
    nombre («PLACA OSB ESTRUCTURAL», «FIELTRO ASFALTICO») y difieren en un valor comparable."""
    salida: dict[str, dict] = {}
    titulos = [(f, _nombres(f.texto)) for f in de_eett if f.es_titulo]
    for p in de_planos:
        del_plano = _nombres(p.texto)
        parejas = [e for e, nombres in titulos if len(nombres & del_plano) >= 2]
        distintas = [(e, diferencia(e.texto, p.texto)) for e in parejas]
        # Si el rótulo coincide con alguna partida del mismo nombre, no contradice a las otras:
        # «CIELO YESO-CARTON 10 mm» calza con la partida de 10 mm aunque exista otra de 15 mm.
        if any(
            atributo is None and _comparable(e.texto, p.texto)
            for e, atributo in distintas
        ):
            continue
        for e, atributo in distintas:
            if atributo is None:
                continue
            c = _candidato(
                "RP",
                "regla automática (rótulo de plano contra título de partida)",
                e,
                p,
                atributo,
                severidad="media",
                especialidad="Arquitectura",
                titulo=f"Partida {e.partida.split()[0]}: {atributo} distinta en EETT y plano"[
                    :110
                ],
                explicacion=(
                    f"La partida {e.partida} de las EETT y el rótulo del plano nombran el mismo "
                    f"elemento con distinta {atributo}."
                ),
                consulta=(
                    f"La partida {e.partida.split()[0]} de las Especificaciones Técnicas indica "
                    f"«{' '.join(e.texto.split())}» y el plano indica «{' '.join(p.texto.split())}». "
                    "Se solicita aclarar cuál rige."
                ),
            )
            salida.setdefault(c["id"], c)
    return list(salida.values())


def _interesa(linea: str) -> bool:
    return bool(GRADO.search(linea) or MEDIDA.search(linea)) and not RUT.search(linea)


def fragmentos_eett(eett: dict, titulos: list[Titulo]) -> list[Fragmento]:
    """Títulos y líneas del texto de las EETT que nombran un grado o una medida."""
    salida: list[Fragmento] = []
    sha, nombre = eett["id_documento"][:16], eett.get("nombre_archivo", "EETT")
    for t in titulos:
        partida = f"{t.numero} {t.nombre}"
        candidatas = [(t.pagina, t.linea)] + t.cuerpo
        for n, (pagina, linea) in enumerate(candidatas):
            if _interesa(linea) and len(linea) <= MAX_LARGO:
                salida.append(
                    Fragmento(
                        f"E{len(salida) + 1}",
                        sha,
                        nombre,
                        pagina,
                        linea,
                        partida,
                        n == 0,
                    )
                )
    return salida


def fragmentos_planos(documentos: list[dict]) -> list[Fragmento]:
    """Rótulos de los planos con un grado o una medida, unidos a la línea que los acompaña."""
    salida: list[Fragmento] = []
    vistos: set[str] = set()
    for doc in documentos:
        sha = doc["id_documento"][:16]
        for pagina in doc["paginas"]:
            lineas = [linea.strip() for linea in pagina["texto"].split("\n")]
            for i, linea in enumerate(lineas):
                if not _interesa(linea):
                    continue
                anterior = lineas[i - 1] if i else ""
                # «RADIER AFINADO H25» se entiende solo; «e=5cm. H5» necesita su «EMPLANTILLADO»
                con_rotulo = (
                    f"{anterior}\n{linea}"
                    if anterior
                    and re.search(r"[A-Za-zÁÉÍÓÚÑ]{4,}", anterior)
                    and len(linea) < 40
                    else linea
                )
                if RUT.search(con_rotulo) or len(con_rotulo) > MAX_LARGO:
                    continue
                clave = f"{sha}|{pagina['ubicacion']['pagina']}|{_plano(con_rotulo)}"
                if clave in vistos:
                    continue
                vistos.add(clave)
                salida.append(
                    Fragmento(
                        f"P{len(salida) + 1}",
                        sha,
                        doc.get("nombre_archivo", "plano"),
                        pagina["ubicacion"]["pagina"],
                        con_rotulo,
                    )
                )
    return salida


def _reintentable(error: BaseException) -> bool:
    """Fallas de red, exceso de solicitudes o del servidor; una clave mala no se reintenta."""
    if isinstance(error, httpx.HTTPStatusError):
        return error.response.status_code == 429 or error.response.status_code >= 500
    return isinstance(error, httpx.TransportError)


@retry(
    retry=retry_if_exception(_reintentable),
    stop=stop_after_attempt(3),
    wait=wait_exponential_jitter(multiplier=2, max=20),
    reraise=True,
)
def consultar(cliente: httpx.Client, mensaje: dict, instrucciones: str) -> str:
    respuesta = cliente.post(
        URL,
        json={
            "model": MODELO,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "max_tokens": 4000,
            "messages": [
                {"role": "system", "content": instrucciones},
                {"role": "user", "content": json.dumps(mensaje, ensure_ascii=False)},
            ],
        },
    )
    respuesta.raise_for_status()
    return respuesta.json()["choices"][0]["message"]["content"]


def nuevo_cliente(clave: str) -> httpx.Client:
    return httpx.Client(headers={"Authorization": f"Bearer {clave}"}, timeout=180)


def _texto(valor: object, largo: int) -> str:
    return " ".join(str(valor or "").split())[:largo]


CLASES = {
    "grado": "un grado de hormigón (G-25, H20)",
    "largo": "una medida de longitud (espesor, ancho, alto, diámetro, en mm, cm o m)",
    "otra": "una medida que no es de longitud (peso, etc.)",
}
LOTE = 30  # rótulos por llamada

EMPAREJAR = """Eres revisor de proyectos de construcción en Chile. Recibes "rotulos" de los \
planos y "eett", fragmentos de las especificaciones técnicas del mismo proyecto, cada uno con la \
partida a la que pertenece. Todos mencionan {clase}.

Tu única tarea es EMPAREJAR. Para CADA rótulo indica qué fragmentos de las EETT describen el \
MISMO elemento constructivo y el MISMO atributo que el rótulo.

Reglas:
- No compares los valores. No importa si coinciden o no: eso se revisa después.
- El elemento debe ser el mismo de verdad: radier con radier, cimiento con hormigón de \
fundaciones, alero con alero. Un dado de fundación no es un dado de apoyo de tubería; la base \
de un pavimento exterior no es la base del radier.
- El atributo debe ser el mismo: espesor con espesor, diámetro con diámetro. Un ancho no se \
empareja con un largo ni con una altura.
- Si ningún fragmento corresponde, devuelve la lista vacía. Es lo más frecuente.
- Usa solo identificadores que recibiste.

Responde solo JSON, con una entrada por cada rótulo y en el mismo orden:
{{"parejas": [{{"p": "P7", "elemento": "radier", "e": ["E12"]}}, {{"p": "P8", "elemento": "", "e": []}}]}}"""


# «80x210x45 mm», «2x80cm», «14/29/7,1 cm» y tramos «15-20 cms»: varias cifras para una unidad
VARIAS_DIMENSIONES = re.compile(
    r"\d\s*[xX×/\-]\s*[\d.,]+\s*(?:[xX×/]\s*[\d.,]+\s*)*(?:mm|cms?|mts?|m)\b",
    re.IGNORECASE,
)
TRAMO_O_NIVEL = re.compile(r"\bL\s*[:=]?\s*\d|\blargo\b|[+±]\s*\d", re.IGNORECASE)


def _de_clase(texto: str, clase: str, es_rotulo: bool = False) -> set:
    """Los valores de esa clase que sirven para comparar.

    Un largo solo se compara cuando el texto trae uno solo: con varios («80x210x45 mm») no se
    sabe cuál es el espesor y cuál el ancho. En un plano, «L: 2,24 m» es el largo de un tramo y
    «+20 cm» un nivel: no son especificaciones.
    """
    grados, largos, otras = _valores(texto)
    if clase == "largo" and (
        len(largos) != 1
        or VARIAS_DIMENSIONES.search(texto)
        or (es_rotulo and TRAMO_O_NIVEL.search(texto))
    ):
        return set()
    return {"grado": grados, "largo": largos, "otra": otras}[clase]


def _difiere(a: str, b: str, clase: str) -> bool | None:
    """True si difieren en esa clase de valor, False si coinciden, None si no son comparables."""
    va, vb = _de_clase(a, clase), _de_clase(b, clase)
    if clase == "otra" and not ({u for _, u in va} & {u for _, u in vb}):
        return None
    if not va or not vb:
        return None
    return va.isdisjoint(vb)


def _valor_literal(texto: str, clase: str) -> str:
    """El primer valor de esa clase tal como está escrito en el texto."""
    if clase == "grado":
        m = GRADO.search(texto)
        return m.group(0) if m else ""
    for m in MEDIDA.finditer(GRADO.sub(lambda g: " " * len(g.group(0)), texto)):
        unidad = next(iter(medidas(m.group(0))))[1]
        if (unidad in A_MILIMETROS) == (clase == "largo"):
            return " ".join(texto[m.start() : m.end()].split()).rstrip(".")
    return ""


def leer_parejas(
    contenido: str,
    rotulos: dict[str, Fragmento],
    eett: dict[str, Fragmento],
    clase: str,
) -> tuple[list[dict], int]:
    """Candidatos de una respuesta de emparejamiento, y cuántos rótulos quedaron sin respuesta.

    El modelo solo dice qué va con qué. Aquí se decide: si el rótulo coincide con alguno de sus
    fragmentos no hay hallazgo; si difiere de todos, uno por partida, redactado por plantilla.
    """
    try:
        parejas = json.loads(contenido).get("parejas", [])
    except (json.JSONDecodeError, AttributeError):
        return [], len(rotulos)
    candidatos: dict[str, dict] = {}
    respondidos: set[str] = set()
    for pareja in parejas if isinstance(parejas, list) else []:
        if not isinstance(pareja, dict) or str(pareja.get("p")) not in rotulos:
            continue
        p = rotulos[str(pareja["p"])]
        respondidos.add(p.id)
        ids = pareja.get("e") if isinstance(pareja.get("e"), list) else []
        elegidos = [eett[str(i)] for i in ids if str(i) in eett]
        estados = [(e, _difiere(e.texto, p.texto, clase)) for e in elegidos]
        if any(estado is False for _, estado in estados):
            continue  # el plano coincide con lo que dicen las EETT
        partidas: set[str] = set()
        for e, estado in sorted(estados, key=lambda x: not x[0].es_titulo):
            if not estado or e.partida in partidas:
                continue
            partidas.add(e.partida)
            valor_e, valor_p = (
                _valor_literal(e.texto, clase),
                _valor_literal(p.texto, clase),
            )
            numero = e.partida.split()[0]
            elemento = _texto(pareja.get("elemento"), 60) or f"partida {numero}"
            atributo = "grado de hormigón" if clase == "grado" else "dimensión"
            instalacion = re.search(
                r"sanitari|el[eé]c?tric|agua|alcantarillado|gas",
                p.nombre,
                re.IGNORECASE,
            )
            c = _candidato(
                "IA",
                "IA (DeepSeek) empareja; el código compara los valores",
                e,
                p,
                atributo,
                severidad="alta" if clase == "grado" else "media",
                especialidad="Instalaciones"
                if instalacion
                else ("Cálculo" if clase == "grado" else "Arquitectura"),
                titulo=f"{elemento.capitalize()}: {valor_e} en EETT y {valor_p} en plano"[
                    :110
                ],
                explicacion=(
                    f"La partida {e.partida} de las EETT y el plano {p.nombre} indican distinto "
                    f"valor para el mismo elemento: {valor_e} y {valor_p}."
                )[:500],
                consulta=(
                    f"La partida {numero} de las Especificaciones Técnicas indica "
                    f"«{' '.join(e.texto.split())}» y el plano {p.nombre} indica "
                    f"«{' '.join(p.texto.split())}». Se solicita aclarar cuál rige."
                )[:700],
            )
            candidatos.setdefault(c["id"], c)
    return list(candidatos.values()), len(rotulos) - len(respondidos)


def _por_tipo(
    cliente: httpx.Client, de_eett: list[Fragmento], de_planos: list[Fragmento]
) -> tuple[list[dict], int, int]:
    """Una consulta por clase de valor y por lote de rótulos: candidatos, sin respuesta, fallas."""
    candidatos: dict[str, dict] = {}
    sin_respuesta = fallas = 0
    for clase, descripcion in CLASES.items():
        eett = {f.id: f for f in de_eett if _de_clase(f.texto, clase)}
        rotulos = [f for f in de_planos if _de_clase(f.texto, clase, es_rotulo=True)]
        if not eett or not rotulos:
            continue
        for i in range(0, len(rotulos), LOTE):
            lote = {f.id: f for f in rotulos[i : i + LOTE]}
            mensaje = {
                "rotulos": [
                    {"id": f.id, "lamina": f.nombre, "texto": f.texto}
                    for f in lote.values()
                ],
                "eett": [
                    {"id": f.id, "partida": f.partida, "texto": f.texto}
                    for f in eett.values()
                ],
            }
            try:
                contenido = consultar(
                    cliente, mensaje, EMPAREJAR.format(clase=descripcion)
                )
            except (httpx.HTTPError, KeyError, ValueError):
                fallas += 1
                continue
            nuevos, faltan = leer_parejas(contenido, lote, eett, clase)
            sin_respuesta += faltan
            for c in nuevos:
                candidatos.setdefault(c["id"], c)
    return list(candidatos.values()), sin_respuesta, fallas


def cruzar_planos(
    eett: dict, titulos: list[Titulo], planos: list[dict], cliente: httpx.Client | None
) -> tuple[list[dict], list[str]]:
    """Candidatos del cruce con planos y los avisos de lo que no se pudo hacer.

    Primero el código (`cruzar_por_nombre`). Al modelo solo van los rótulos de plano que el código
    no pudo emparejar con una diferencia; sin cliente, se entrega lo que encontró el código.
    """
    de_eett, de_planos = fragmentos_eett(eett, titulos), fragmentos_planos(planos)
    if not de_planos:
        return [], [
            "Sin cruce con planos: los planos no tienen texto legible (¿escaneados?)."
        ]
    candidatos = cruzar_por_nombre(de_eett, de_planos)
    if cliente is None:
        return candidatos, ["Cruce con planos solo por reglas, sin modelo de lenguaje."]
    # una misma línea del plano puede estar en dos rótulos («Escarpe de 20 cm» sola y con la
    # línea que la precede): si el código ya la usó, no se vuelve a preguntar por ella
    resueltas = {
        linea for c in candidatos for linea in c["citas"][1]["texto"].split("\n")
    }
    de_planos = [f for f in de_planos if resueltas.isdisjoint(f.texto.split("\n"))]
    nuevos, sin_respuesta, fallas = _por_tipo(cliente, de_eett, de_planos)
    avisos: list[str] = []
    if fallas:
        avisos.append(
            f"Cruce con planos incompleto: {fallas} consultas al modelo no respondieron."
        )
    if sin_respuesta:
        avisos.append(
            f"Cruce con planos: el modelo dejó {sin_respuesta} rótulos sin responder."
        )
    return candidatos + nuevos, avisos
