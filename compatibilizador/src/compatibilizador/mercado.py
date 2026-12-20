"""Busca licitaciones de construcción en Mercado Público y recoge los documentos que se descargan.

Automático: el listado diario y la ficha de cada licitación, que el sitio publica sin sesión.
No automático: los adjuntos piden un captcha. No se evade: la persona los descarga en su navegador
y el agente los recoge, los registra y parte la revisión.
"""

from __future__ import annotations

import csv
import html
import io
import json
import os
import re
import shutil
import tempfile
import threading
import time
import unicodedata
import zipfile
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from zoneinfo import ZoneInfo

import httpx
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential_jitter

from .config import escribir_atomico, raiz_datos, renombrar

CHILE = ZoneInfo("America/Santiago")
SITIO = "www.mercadopublico.cl"
URL_LISTADO = f"https://{SITIO}/Portal/att.ashx?id=5"
URL_FICHA = f"https://{SITIO}/Procurement/Modules/RFB/DetailsAcquisition.aspx"
AGENTE = "Mozilla/5.0 (compatible; compatibilizador-licitaciones)"
VAR_DESCARGAS = "LICITACIONES_DESCARGAS"
PAUSA_TRAS_FALLA = 60  # segundos: tras un rechazo, nadie vuelve a pedir el listado
VIGENCIA = 6 * 3600  # el sitio renueva el listado una vez al día
TOPE_LISTADO = 80 * 2**20
CODIGO = re.compile(r"\d{1,9}-\d{1,6}-[A-Z][A-Z0-9]{1,5}")

# El agente trabaja solo con construcción: se exige el rubro y que lo licitado sea una obra.
RUBROS = ("Servicios de construcción y mantenimiento", "Obras", "Obras MINVU")
FUERA_DE_RUBRO = ("Control de plagas",)
NO_ES_OBRA = re.compile(
    r"consultor|asesor|pladeco|\bestudios?\b|suministro|adquisicion|\bcompra\b|arriendo"
    r"|inspeccion tecnica|\bato\b|\bservicios? de (aseo|mantencion|mantenimiento|vigilancia)"
    r"|\bdisenos?\b(?!.*(ejecuci|construcci))"
)
# Un edificio trae arquitectura, cálculo e instalaciones: es donde más rinde el cruce.
EDIFICIO = re.compile(
    r"\bsedes?\b|escuela|liceo|colegio|jardin infantil|sala cuna|posta|cesfam|cecosf|consultorio"
    r"|hospital|edificio|centro|cuartel|biblioteca|gimnasio|vivienda|casa|camarin|banos?\b|oficina"
    r"|terminal|mercado|museo|teatro|facultad|laboratorio|bodega|internado|residencia"
)
OBRA_NUEVA = re.compile(r"construccion|\bconstruc|\bconst\b|reposicion|ampliacion|normalizacion")
SIN_EDIFICIO = re.compile(
    r"vereda|paviment|camino|ruta\b|calzada|area verde|plaza|multicancha|cancha|senaletica"
    r"|luminaria|alcantarillado|agua potable|\bssr\b|\bapr\b|cauce|demolicion|pintura|bacheo"
)


class SinRespuesta(RuntimeError):
    """Mercado Público no entregó lo pedido; el mensaje se le muestra a la persona."""


class NoEsConstruccion(LookupError):
    """La licitación no está entre las de construcción publicadas."""


def _plano(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFD", texto.lower())
    return " ".join("".join(c for c in sin_tildes if not unicodedata.combining(c)).split())


def ahora_chile(momento: datetime | None = None) -> datetime:
    """La hora de Chile continental, con su horario de invierno y de verano. Sin zona, como las
    fechas del sitio."""
    return (momento or datetime.now(UTC)).astimezone(CHILE).replace(tzinfo=None)


def es_construccion(rubros: set[tuple[str, str]], nombre: str) -> bool:
    de_rubro = any(uno in RUBROS and tres not in FUERA_DE_RUBRO for uno, tres in rubros)
    return de_rubro and not NO_ES_OBRA.search(_plano(nombre))


def _afinidad(nombre: str) -> tuple[int, str]:
    """Qué tanto sirve el cruce entre especialidades, y por qué."""
    plano = _plano(nombre)
    edificio, vial = EDIFICIO.search(plano), SIN_EDIFICIO.search(plano)
    nueva = OBRA_NUEVA.search(plano)
    if edificio and not vial:
        return (3, "Edificación nueva") if nueva else (2, "Edificación")
    if vial and not edificio:
        return 0, "Obra vial, de redes o de espacio público"
    return 1, "Obra de construcción"


def _es_reintentable(error: BaseException) -> bool:
    if isinstance(error, httpx.HTTPStatusError):
        return error.response.status_code >= 500
    return isinstance(error, httpx.TransportError)


@retry(
    retry=retry_if_exception(_es_reintentable),
    stop=stop_after_attempt(3),
    wait=wait_exponential_jitter(initial=1, max=8),
    reraise=True,
)
def _pedir(cliente: httpx.Client, url: str, parametros: dict | None = None) -> bytes:
    with cliente.stream("GET", url, params=parametros) as respuesta:
        respuesta.raise_for_status()
        partes, largo = [], 0
        for parte in respuesta.iter_bytes():
            largo += len(parte)
            if largo > TOPE_LISTADO:
                raise ValueError("respuesta demasiado grande")
            partes.append(parte)
    return b"".join(partes)


def _fecha(texto: str, formato: str) -> str | None:
    try:
        return datetime.strptime(texto.strip(), formato).isoformat(timespec="minutes")
    except ValueError:
        return None


def leer_listado(datos: bytes) -> dict:
    """El ZIP del sitio trae un CSV con una fila por ítem. Deja una por licitación de obra."""
    with zipfile.ZipFile(io.BytesIO(datos)) as archivo:
        miembro = next(m for m in archivo.infolist() if m.filename.lower().endswith(".csv"))
        if miembro.file_size > TOPE_LISTADO:
            raise ValueError("listado demasiado grande")
        texto = archivo.read(miembro).decode("utf-8-sig", "replace")
    inicio = texto.index("Textbox36,")
    al = re.search(r"al (\d{2}/\d{2}/\d{4} \d{2}:\d{2})", texto[:inicio])
    licitaciones: dict[str, dict] = {}
    rubros: dict[str, set[tuple[str, str]]] = {}
    for fila in csv.DictReader(io.StringIO(texto[inicio:])):
        codigo = (fila["Textbox36"] or "").strip()
        if not CODIGO.fullmatch(codigo):
            continue
        rubros.setdefault(codigo, set()).add((fila["Level1"].strip(), fila["Level3"].strip()))
        if codigo not in licitaciones:
            nombre = " ".join(fila["Textbox37"].split()).strip("“”\"' ")
            afinidad, razon = _afinidad(nombre)
            licitaciones[codigo] = {
                "codigo": codigo,
                "nombre": nombre,
                "organismo": " ".join(fila["Textbox39"].split()),
                "region": " ".join(fila["citName"].split()),
                "cierre": _fecha(fila["FechaCierre1"], "%d/%m/%Y %H:%M:%S"),
                "afinidad": afinidad,
                "razon": razon,
            }
    return {
        "fecha": _fecha(al[1], "%d/%m/%Y %H:%M") if al else None,
        "publicadas": len(licitaciones),
        "licitaciones": [
            x for c, x in licitaciones.items() if es_construccion(rubros[c], x["nombre"])
        ],
    }


def leer_ficha(pagina: str, codigo: str) -> dict:
    """Lo que sirve de la ficha pública. Los nombres y correos de funcionarios no se leen."""

    def campo(ident: str) -> str | None:
        calce = re.search(rf'id="{ident}"[^>]*>(.*?)</(?:span|a)>', pagina, re.DOTALL)
        valor = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", calce[1])).split()) if calce else ""
        return valor if valor and valor != "No hay información" else None

    if campo("lblNumLicitacion") != codigo:
        raise ValueError("la página no es la ficha pedida")
    boton = re.search(r'<input[^>]*id="imgAdjuntos"[^>]*>', pagina)
    destino = re.search(r"open\('([^']+)'", html.unescape(boton[0])) if boton else None
    adjuntos = urljoin(URL_FICHA, destino[1]) if destino else None
    if adjuntos and (urlsplit(adjuntos).scheme, urlsplit(adjuntos).hostname) != ("https", SITIO):
        adjuntos = None
    hora = "%d-%m-%Y %H:%M:%S"
    return {
        "codigo": codigo,
        "nombre": campo("lblFicha1Nombre") or codigo,
        "descripcion": campo("lblFicha1Descripcion"),
        "estado": campo("lblFicha1Estado"),
        "organismo": campo("lnkFicha2Razon"),
        "comuna": campo("lblFicha2Comuna"),
        "region": campo("lblFicha2Region"),
        "fin_preguntas": _fecha(campo("lblFicha3Fin") or "", hora),
        "respuestas": _fecha(campo("lblFicha3PublicacionRespuestas") or "", hora),
        "cierre": _fecha(campo("lblFicha3Cierre") or "", hora),
        "monto": campo("lblFicha7MontoEstimado"),
        "url": f"{URL_FICHA}?idlicitacion={codigo}",
        "url_adjuntos": adjuntos,
    }


# ---- obras ya descargadas ----


def _dir_guardadas() -> Path:
    return raiz_datos() / "publicadas" / "documentos"


def guardar(ficha: dict, zips: list[bytes]) -> None:
    """Deja la ficha y los ZIP que una persona descargó, para revisar la obra sin bajarlos de nuevo.

    Reemplaza lo anterior de una vez: nunca quedan mezcladas dos descargas.
    """
    if not CODIGO.fullmatch(ficha["codigo"]):
        raise ValueError("código no válido")
    destino = _dir_guardadas() / ficha["codigo"]
    destino.parent.mkdir(parents=True, exist_ok=True)
    nueva = Path(tempfile.mkdtemp(dir=destino.parent, prefix="."))
    try:
        for n, datos in enumerate(zips, 1):
            (nueva / f"documentos_{n}.zip").write_bytes(datos)
        hoy = ahora_chile().isoformat(timespec="minutes")
        escribir_atomico(
            nueva / "ficha.json", json.dumps(ficha | {"guardada": hoy}, ensure_ascii=False)
        )
        if destino.exists():
            shutil.rmtree(destino)
        renombrar(nueva, destino)
    finally:
        shutil.rmtree(nueva, ignore_errors=True)


def guardada(codigo: str) -> tuple[dict, list[Path]] | None:
    if not CODIGO.fullmatch(codigo):
        return None
    carpeta = _dir_guardadas() / codigo
    zips = sorted(carpeta.glob("documentos_*.zip"))
    if not zips or not (carpeta / "ficha.json").is_file():
        return None
    return json.loads((carpeta / "ficha.json").read_text(encoding="utf-8")), zips


def guardadas() -> list[dict]:
    """Las obras con documentos, aunque ya hayan cerrado. La más reciente primero."""
    carpeta = _dir_guardadas()
    nombres = [c.name for c in carpeta.iterdir()] if carpeta.is_dir() else []
    halladas = [g[0] for nombre in nombres if (g := guardada(nombre))]
    campos = ("codigo", "nombre", "organismo", "region", "cierre", "guardada")
    return sorted(
        ({campo: f[campo] for campo in campos} for f in halladas),
        key=lambda f: f["guardada"],
        reverse=True,
    )


class Mercado:
    """Consulta el sitio con moderación: un pedido a la vez y lo ya bajado no se vuelve a pedir."""

    def __init__(self, cliente: httpx.Client | None = None) -> None:
        self._cliente = cliente
        self._turno = threading.Lock()
        self._fallo = float("-inf")

    def _bajar(self, url: str, parametros: dict | None = None) -> bytes:
        try:
            if self._cliente:
                return _pedir(self._cliente, url, parametros)
            with httpx.Client(
                timeout=httpx.Timeout(20, read=90),
                follow_redirects=True,
                headers={"User-Agent": AGENTE},
            ) as cliente:
                return _pedir(cliente, url, parametros)
        except (httpx.HTTPError, ValueError) as error:
            rechazo = isinstance(error, httpx.HTTPStatusError) and error.response.status_code in (
                403,
                429,
            )
            raise SinRespuesta(
                "Mercado Público rechazó la consulta por exceso de pedidos. Intenta más tarde."
                if rechazo
                else "Mercado Público no respondió. Intenta de nuevo en unos minutos."
            ) from error

    def listado(self) -> dict:
        """El listado del día. Si el sitio falla y hay uno anterior, usa ese y lo dice."""
        ruta = raiz_datos() / "publicadas" / "construccion.json"
        with self._turno:
            guardado = json.loads(ruta.read_text(encoding="utf-8")) if ruta.is_file() else None
            if guardado and time.time() - ruta.stat().st_mtime < VIGENCIA:
                return guardado
            en_pausa = time.monotonic() - self._fallo < PAUSA_TRAS_FALLA
            try:
                if en_pausa:
                    raise SinRespuesta("Mercado Público no respondió. Intenta en un minuto.")
                nuevo = leer_listado(self._bajar(URL_LISTADO))
            except SinRespuesta:
                if not en_pausa:
                    self._fallo = time.monotonic()
                if guardado:
                    return guardado | {"atrasado": True}
                raise
            except (ValueError, KeyError, StopIteration, zipfile.BadZipFile) as error:
                self._fallo = time.monotonic()
                if guardado:
                    return guardado | {"atrasado": True}
                raise SinRespuesta("El listado de Mercado Público cambió de formato.") from error
            escribir_atomico(ruta, json.dumps(nuevo, ensure_ascii=False))
            return nuevo

    def buscar(self, texto: str = "", region: str = "", limite: int = 30) -> dict:
        """Obras abiertas, primero las que más se prestan para el cruce y con tiempo de ofertar."""
        listado, ahora = self.listado(), ahora_chile()
        abiertas = [x for x in listado["licitaciones"] if (x["cierre"] or "") > ahora.isoformat()]
        regiones = sorted({x["region"] for x in abiertas if x["region"]})
        palabras = _plano(texto).split()
        halladas = [
            x
            for x in abiertas
            if (not region or x["region"] == region)
            and all(p in _plano(f"{x['codigo']} {x['nombre']} {x['organismo']}") for p in palabras)
        ]
        pronto = (ahora + timedelta(days=5)).isoformat()
        halladas.sort(key=lambda x: (x["cierre"] < pronto, -x["afinidad"], x["cierre"]))
        return {
            "fecha": listado["fecha"],
            "atrasado": listado.get("atrasado", False),
            "publicadas": listado["publicadas"],
            "construccion": len(abiertas),
            "halladas": len(halladas),
            "regiones": regiones,
            "licitaciones": halladas[:limite],
        }

    def ficha(self, codigo: str) -> dict:
        if not CODIGO.fullmatch(codigo) or not any(
            x["codigo"] == codigo for x in self.listado()["licitaciones"]
        ):
            raise NoEsConstruccion(codigo)
        ruta = raiz_datos() / "publicadas" / "fichas" / f"{codigo}.json"
        with self._turno:
            if ruta.is_file() and time.time() - ruta.stat().st_mtime < VIGENCIA:
                return json.loads(ruta.read_text(encoding="utf-8"))
            pagina = self._bajar(URL_FICHA, {"idlicitacion": codigo}).decode("utf-8", "replace")
            try:
                ficha = leer_ficha(pagina, codigo)
            except ValueError as error:
                raise SinRespuesta("Mercado Público no mostró la ficha. Intenta de nuevo.") from (
                    error
                )
            escribir_atomico(ruta, json.dumps(ficha, ensure_ascii=False))
            return ficha


# ---- documentos que la persona descarga ----

ZIP_ADJUNTOS = re.compile(r"Licitaciones_\d+( ?\(\d+\))?\.zip", re.IGNORECASE)
QUIETUD_GUARDADOS = 3
QUIETUD = 45  # ya está lo necesario: se espera un poco por si viene otra tanda
QUIETUD_LARGA = 180  # falta algo, o la tanda venía llena: lo normal es que venga otra
TANDA_LLENA = 12 * 2**20  # el sitio entrega hasta 20 MB por descarga
NECESARIOS = {
    "especificaciones": re.compile(r"eett|ee\.? ?tt|especificaci"),
    "planos": re.compile(r"plano|planim|lamina|arquitectura"),
    "presupuesto": re.compile(r"itemizado|presupuesto(?!ari)|ppto|partidas"),
}
DURACION = 45 * 60


def carpeta_descargas() -> Path | None:
    """Solo se vigila si se indicó la carpeta: en un servidor ajeno no existe."""
    valor = os.environ.get(VAR_DESCARGAS)
    carpeta = Path(valor).expanduser() if valor else None
    return carpeta if carpeta and carpeta.is_dir() else None


class Espera:
    """Una licitación cuyos documentos se están descargando en el navegador de la persona."""

    def __init__(self, ficha: dict, carpeta: Path | None, desde: float | None = None) -> None:
        self.ficha, self.carpeta = ficha, carpeta
        self.desde = time.time() if desde is None else desde
        self.zips: dict[str, Path] = {}
        self.guardados = False
        self.nombres: set[str] = set()
        self.llena = False
        self.ultimo = self.desde
        self.error = ""
        self.ya = False
        self.cerrada = threading.Event()

    def usar_guardados(self, zips: list[Path]) -> None:
        self.zips, self.guardados, self.carpeta = {z.name: z for z in zips}, True, None

    def falta(self) -> list[str]:
        """Lo necesario que no se reconoce por el nombre de los archivos recibidos."""
        return [n for n, patron in NECESARIOS.items() if not any(map(patron.search, self.nombres))]

    def quietud(self) -> float:
        if self.guardados:
            return QUIETUD_GUARDADOS
        return QUIETUD_LARGA if self.llena or self.falta() else QUIETUD

    def mirar(self, ahora: float | None = None) -> list[Path]:
        """Anota los ZIP ya completos y da los nuevos. No los mueve ni toca otros archivos."""
        nuevos: list[Path] = []
        ahora = time.time() if ahora is None else ahora
        for ruta in self.carpeta.iterdir() if self.carpeta else ():
            if ruta.name in self.zips or not ZIP_ADJUNTOS.fullmatch(ruta.name):
                continue
            estado = ruta.stat()
            completo = ahora - estado.st_mtime >= 1 and zipfile.is_zipfile(ruta)
            if estado.st_mtime >= self.desde and completo:
                with zipfile.ZipFile(ruta) as archivo:
                    self.nombres |= {_plano(nombre) for nombre in archivo.namelist()}
                self.llena = estado.st_size >= TANDA_LLENA
                self.zips[ruta.name] = ruta
                self.ultimo = ahora
                nuevos.append(ruta)
        return nuevos

    def lista(self, ahora: float | None = None) -> bool:
        ahora = time.time() if ahora is None else ahora
        return bool(self.zips) and (self.ya or ahora - self.ultimo >= self.quietud())

    def vencida(self, ahora: float | None = None) -> bool:
        ahora = time.time() if ahora is None else ahora
        return not self.zips and ahora - self.desde > DURACION

    def estado(self) -> dict:
        return {
            "ficha": self.ficha,
            "vigila": self.carpeta is not None,
            "zips": sorted(self.zips),
            "guardados": self.guardados,
            "falta": self.falta() if self.zips and not self.guardados else [],
            "parte_en": max(0, round(self.quietud() - (time.time() - self.ultimo)))
            if self.zips
            else None,
            "error": self.error,
        }

    def vigilar(
        self,
        al_completar: Callable[[Espera], bool],
        al_llegar: Callable[[Path], None] = lambda ruta: None,
        cada: float = 2,
    ) -> None:
        """Hasta que se complete, se cancele o venza. `al_completar` dice si pudo partir."""
        while not self.cerrada.wait(cada):
            try:
                for ruta in self.mirar():
                    al_llegar(ruta)
            except (OSError, zipfile.BadZipFile):
                continue  # el navegador todavía tiene tomado el archivo
            if self.vencida() or (self.lista() and al_completar(self)):
                self.cerrada.set()
