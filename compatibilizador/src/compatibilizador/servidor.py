"""Sirve el sitio y recibe proyectos en ZIP. Solo biblioteca estándar."""

from __future__ import annotations

import argparse
import errno
import hmac
import json
import os
import queue
import re
import shutil
import threading
import time
import traceback
from collections.abc import Callable
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from . import decisiones, extraccion, flujo, mercado, recepcion
from .config import RAIZ_PROYECTO, cargar_entorno, raiz_datos

VAR_ACCESO = "LICITACIONES_CLAVE"
VAR_ABIERTA = "LICITACIONES_SUBIDA_ABIERTA"  # con «1», subir no pide permiso
TOPE_ABIERTAS = 20  # subidas sin permiso por hora, entre todas las personas
DISCO_LIBRE = 10 * 2**30  # bajo esto no se acepta una subida sin permiso
TOPE_ORDEN = 64 * 2**10
TOPE_FILA = 10  # proyectos esperando su turno
LOCALES = ("127.0.0.1", "localhost", "::1")
TIPOS = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


class Ocupado(Exception):
    """La fila de proyectos está llena."""


def limpiar_nombre(nombre: str) -> str:
    visible = "".join(c if c.isprintable() else " " for c in nombre)
    return " ".join(visible.split())[:120].strip() or "Proyecto sin nombre"


def enlace_personal() -> str | None:
    """El que escribe `iniciar.ps1`, o nada si no hay enlace público."""
    ruta = RAIZ_PROYECTO / "MI_ENLACE.url"
    calce = re.search(r"URL=(https://\S+)", ruta.read_text("ascii")) if ruta.is_file() else None
    return calce[1] if calce else None


class Trabajos:
    """Corre un proyecto a la vez, en el orden en que llegan, y recuerda cómo va cada uno."""

    def __init__(self, sitio: Path, procesar: Callable[..., dict] = flujo.procesar) -> None:
        self.destino = Path(sitio) / "datos"
        self.procesar = procesar
        self._recibiendo = threading.Lock()
        self._fila: queue.Queue = queue.Queue(TOPE_FILA)
        self._atiende: threading.Thread | None = None
        self._datos = threading.Lock()
        self._trabajos: list[dict] = []
        self._abiertas: list[float] = []
        self.mercado = mercado.Mercado()
        self.espera: mercado.Espera | None = None

    def lista(self) -> list[dict]:
        with self._datos:
            return [dict(t) for t in self._trabajos]

    def freno(self) -> str | None:
        """Por qué no se acepta ahora una subida sin permiso. Si se acepta, queda contada."""
        with self._datos:
            ahora = time.monotonic()
            self._abiertas = [t for t in self._abiertas if ahora - t < 3600]
            if len(self._abiertas) >= TOPE_ABIERTAS:
                return "Se llegó al máximo de subidas por hora. Intenta más tarde."
            if shutil.disk_usage(raiz_datos().anchor or ".").free < DISCO_LIBRE:
                return "El servidor tiene poco espacio en disco y no recibe más proyectos."
            self._abiertas.append(ahora)
        return None

    def _anotar(self, trabajo: dict, **cambios: object) -> None:
        with self._datos:
            trabajo.update(cambios)

    def preparar(self, codigo: str, de_nuevo: bool = False) -> dict:
        """Lee la ficha de una licitación de construcción y queda esperando sus documentos.

        Si una persona ya los descargó, los usa y la revisión parte sola.
        """
        previa = None if de_nuevo else mercado.guardada(codigo)
        if previa:
            espera = mercado.Espera(previa[0], None)
            espera.usar_guardados(previa[1])
        else:
            espera = mercado.Espera(self.mercado.ficha(codigo), mercado.carpeta_descargas())
        self.cancelar_espera()
        self.espera = espera
        if espera.carpeta or espera.guardados:
            threading.Thread(
                target=espera.vigilar, args=(self._partir, self._adelantar), daemon=True
            ).start()
        return espera.estado()

    def cancelar_espera(self) -> None:
        if self.espera:
            self.espera.cerrada.set()
        self.espera = None

    @staticmethod
    def _adelantar(ruta: Path) -> None:
        """Empieza a leer una tanda mientras la persona descarga la siguiente."""

        def leer() -> None:
            try:
                extraccion.adelantar(ruta)
            except OSError:
                traceback.print_exc()  # la revisión lee igual lo que falte

        threading.Thread(target=leer, daemon=True).start()

    def _partir(self, espera: mercado.Espera) -> bool:
        """Revisa lo descargado. Falso si hay que seguir esperando."""
        if self.espera is not espera:
            return True
        try:
            datos = [ruta.read_bytes() for _, ruta in sorted(espera.zips.items())]
            self.lanzar("", datos, licitacion=espera.ficha)
            if not espera.guardados:
                self._guardar(espera.ficha, datos)
        except (Ocupado, PermissionError):
            return False
        except (recepcion.ArchivoInvalido, OSError) as error:
            # Se puede volver a descargar sin empezar de nuevo.
            motivo = str(error) if isinstance(error, recepcion.ArchivoInvalido) else "ilegible"
            espera.error = f"No se pudo usar lo descargado: {motivo}."
            espera.zips, espera.desde, espera.ya = {}, time.time(), False
            espera.nombres = set()
            return False
        self.espera = None
        return True

    def _guardar(self, ficha: dict, zips: list[bytes]) -> None:
        try:
            mercado.guardar(ficha, zips)
        except OSError:
            traceback.print_exc()  # la revisión sigue igual: solo no quedará para otra vez

    def lanzar(
        self,
        nombre: str,
        datos: bytes | list[bytes],
        licitacion: dict | None = None,
        abierto: bool = False,
    ) -> dict:
        with self._recibiendo:
            if self._fila.full():
                raise Ocupado
            codigo = base = datetime.now(UTC).strftime("P%Y%m%d-%H%M%S")
            usados = {t["codigo"] for t in self.lista()}
            n = 1
            while codigo in usados:
                n += 1
                codigo = f"{base}-{n}"
            if licitacion:
                nombre = f"{licitacion['nombre']} ({licitacion['codigo']})"
            for parte in [datos] if isinstance(datos, bytes) else datos:
                recibido = recepcion.guardar_subido(codigo, parte)
            trabajo = {
                "codigo": codigo,
                "nombre": limpiar_nombre(nombre),
                "estado": "en espera",
                "paso": "En la fila",
                "detalle": "",
                "avisos": recibido["advertencias"],
                "abierto": abierto,  # llegó sin permiso: su avance lo ve cualquiera
            }
            with self._datos:
                self._trabajos.append(trabajo)
            inicial = dict(trabajo)
            origen = (
                {campo: licitacion[campo] for campo in ("codigo", "url", "organismo", "cierre")}
                if licitacion
                else None
            )
            self._fila.put((trabajo, {"origen": origen}))
            if self._atiende is None:
                self._atiende = threading.Thread(target=self._atender, daemon=True)
                self._atiende.start()
        return inicial

    def _atender(self) -> None:
        while True:
            self._correr(*self._fila.get())

    def _correr(self, trabajo: dict, datos_de: dict) -> None:
        codigo, nombre = trabajo["codigo"], trabajo["nombre"]
        self._anotar(trabajo, estado="en curso", paso="Documentos recibidos")
        try:
            resumen = self.procesar(
                codigo,
                self.destino,
                {"codigo": codigo, "nombre": nombre, "avisos_recepcion": trabajo["avisos"]}
                | datos_de,
                lambda paso, detalle: self._anotar(trabajo, paso=paso, detalle=detalle),
            )
            final = {
                "estado": "listo",
                "paso": "Listo",
                "detalle": f"{resumen['hallazgos']} hallazgos verificados",
                "avisos": list(dict.fromkeys(trabajo["avisos"] + resumen["avisos"])),
            }
        except Exception as error:  # noqa: BLE001 - el servidor debe seguir
            traceback.print_exc()  # el detalle queda solo en la consola del servidor
            final = {
                "estado": "error",
                "paso": "No se pudo procesar",
                "detalle": type(error).__name__,
            }
        self._anotar(trabajo, **final)


class Manejador(BaseHTTPRequestHandler):
    sitio: Path
    trabajos: Trabajos
    clave: str
    abierta: bool
    timeout = 120
    server_version = "Compatibilizador"
    sys_version = ""

    def log_message(self, formato: str, *args: object) -> None:
        """Sin registro por solicitud."""

    def _es_local(self) -> bool:
        """Si la solicitud viene de este computador y no de un túnel, que también entra por aquí."""
        anfitrion = urlsplit(f"//{self.headers.get('Host') or ''}").hostname
        reenviada = any(
            nombre.lower().startswith(("cf-", "x-forwarded-", "forwarded"))
            for nombre in self.headers
        )
        return self.client_address[0] in LOCALES and anfitrion in LOCALES and not reenviada

    def _responder(self, estado: int, cuerpo: bytes, tipo: str) -> None:
        self.send_response(estado)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(cuerpo)

    def _json(self, estado: int, datos: dict) -> None:
        cuerpo = json.dumps(datos, ensure_ascii=False).encode()
        self._responder(estado, cuerpo, TIPOS[".json"])

    def _error(self, estado: int, mensaje: str) -> None:
        self._json(estado, {"error": mensaje})

    def do_GET(self) -> None:
        ruta = unquote(urlsplit(self.path).path)
        if ruta == "/api/trabajos":
            con_clave = bool(self.clave)
            self._json(
                200,
                {
                    # Con el enlace común se ven los resultados, no lo que el equipo está subiendo.
                    "trabajos": [
                        t for t in self.trabajos.lista() if t["abierto"] or self._tiene_permiso()
                    ],
                    "subida_abierta": self.abierta,
                    "pide_clave": con_clave and not self._es_local(),
                    "permiso": self._tiene_permiso(),
                    "protegido": con_clave,
                },
            )
            return
        if ruta == "/api/enlace":
            # Solo desde este computador: el enlace personal lleva la clave.
            if not self._es_local():
                return self._error(404, "No existe.")
            return self._json(200, {"enlace": enlace_personal()})
        if ruta == "/api/licitaciones":
            # Buscar es mirar el listado público, que se guarda seis horas: no pide permiso.
            # Abrir una obra, y saber cuáles ya descargó el equipo, sí.
            propias = mercado.guardadas() if self._tiene_permiso() else []
            campos = parse_qs(urlsplit(self.path).query)
            texto, region = (campos.get(c, [""])[0][:120] for c in ("q", "region"))
            return self._de_mercado(
                lambda: self.trabajos.mercado.buscar(texto, region) | {"guardadas": propias}
            )
        if ruta == "/api/espera":
            espera = self.trabajos.espera if self._tiene_permiso() else None
            return self._json(200, {"espera": espera.estado() if espera else None})
        if ruta.startswith("/api/decisiones/"):
            codigo = ruta.removeprefix("/api/decisiones/")
            try:
                return self._json(200, decisiones.de_proyecto(self.trabajos.destino, codigo))
            except decisiones.NoExiste:
                return self._error(404, "Ese proyecto no está en este sitio.")
        try:
            archivo = (self.sitio / (ruta.lstrip("/") or "index.html")).resolve()
            tipo = TIPOS.get(archivo.suffix.lower())
            if not tipo or not archivo.is_relative_to(self.sitio) or not archivo.is_file():
                raise FileNotFoundError
            cuerpo = archivo.read_bytes()
        except (OSError, ValueError):
            self._error(404, "No existe.")
            return
        self._responder(200, cuerpo, tipo)

    do_HEAD = do_GET

    def _de_mercado(self, pedir: Callable[[], dict]) -> None:
        try:
            self._json(200, pedir())
        except mercado.NoEsConstruccion:
            self._error(404, "No está entre las licitaciones de construcción abiertas.")
        except mercado.SinRespuesta as error:
            self._error(502, str(error))

    def _decidir(self, codigo: str, cuerpo: bytes) -> None:
        try:
            orden = json.loads(cuerpo)
            if not isinstance(orden, dict) or "cambio" not in orden:
                raise ValueError("faltan datos")
            self._json(
                200,
                decisiones.decidir(self.trabajos.destino, codigo, orden.get("id"), orden["cambio"]),
            )
        except decisiones.NoExiste:
            self._error(404, "Ese hallazgo no está en este proyecto.")
        except json.JSONDecodeError:
            self._error(400, "La orden no es JSON válido.")
        except ValueError as error:
            self._error(400, f"No se pudo guardar: {error}.")

    def _orden(self, ruta: str, cuerpo: bytes) -> None:
        """Órdenes en JSON. El tipo exigido impide que las envíe otra página."""
        if not self._clave_correcta():
            return self._error(401, "Clave incorrecta.")
        if (self.headers.get("Content-Type") or "").split(";")[0].strip() != "application/json":
            return self._error(415, "Se espera JSON.")
        if ruta.startswith("/api/decisiones/"):
            return self._decidir(unquote(ruta.removeprefix("/api/decisiones/")), cuerpo)
        if ruta.startswith("/api/licitaciones/"):
            codigo = unquote(ruta.removeprefix("/api/licitaciones/"))
            de_nuevo = "nuevo=1" in urlsplit(self.path).query
            return self._de_mercado(lambda: self.trabajos.preparar(codigo, de_nuevo))
        espera = self.trabajos.espera
        if ruta == "/api/espera/cancelar":
            self.trabajos.cancelar_espera()
        elif espera and espera.zips:
            espera.ya = True
        else:
            return self._error(409, "Todavía no llega ningún documento.")
        self._json(200, {"listo": True})

    def _descartar(self, largo: int) -> None:
        """Lee y bota el cuerpo: cerrar sin leerlo cortaría la respuesta al navegador."""
        while largo > 0 and (parte := self.rfile.read(min(largo, 2**16))):
            largo -= len(parte)

    def _tiene_permiso(self) -> bool:
        dada = unquote(self.headers.get("X-Clave") or "")
        return (
            not self.clave
            or self._es_local()
            or hmac.compare_digest(dada.encode(), self.clave.encode())
        )

    def _clave_correcta(self) -> bool:
        if self._tiene_permiso():
            return True
        time.sleep(0.5)  # frena a quien prueba claves
        return False

    def do_POST(self) -> None:
        partes = urlsplit(self.path)
        crudo = self.headers.get("Content-Length") or ""
        largo = int(crudo) if crudo.isascii() and crudo.isdigit() else None
        cabe = largo is not None and largo <= recepcion.TOPE_SUBIDA

        def rechazar(estado: int, mensaje: str) -> None:
            if cabe:
                self._descartar(largo)
            self._error(estado, mensaje)

        if partes.path in ("/api/espera/revisar", "/api/espera/cancelar") or (
            partes.path.startswith(("/api/licitaciones/", "/api/decisiones/"))
        ):
            if largo is not None and largo > TOPE_ORDEN:
                return rechazar(413, "La orden es demasiado larga.")
            return self._orden(partes.path, self.rfile.read(largo or 0))
        if partes.path != "/api/proyectos":
            return rechazar(404, "No existe.")
        campos = parse_qs(partes.query)
        abierto = self.abierta and not campos.get("licitacion") and not self._tiene_permiso()
        if not abierto and not self._clave_correcta():
            return rechazar(401, "Clave incorrecta.")
        if (self.headers.get("Content-Type") or "").split(";")[0].strip() != "application/zip":
            return rechazar(415, "Se espera un archivo ZIP.")
        if largo is None:
            return self._error(411, "Falta el tamaño del archivo.")
        if not cabe:
            return self._error(413, "El archivo supera los 64 MB.")
        if abierto and (motivo := self.trabajos.freno()):
            return rechazar(429, motivo)
        datos = self.rfile.read(largo)
        if len(datos) < largo:
            return self._error(400, "El archivo llegó incompleto.")
        nombre = campos.get("nombre", [""])[0]
        try:
            espera = self.trabajos.espera
            ficha = None
            if pedida := campos.get("licitacion", [""])[0]:
                # El ZIP es de la obra que el navegador dice, no de la que esté en espera.
                if not espera or espera.ficha["codigo"] != pedida:
                    return self._error(409, "Esa obra ya no está en espera. Vuelve a abrirla.")
                ficha = espera.ficha
            trabajo = self.trabajos.lanzar(nombre, datos, licitacion=ficha, abierto=abierto)
            if ficha:
                # Se guarda antes de responder: al volver, la obra ya figura como lista.
                self.trabajos.cancelar_espera()
                self.trabajos._guardar(ficha, [datos])
            self._json(202, trabajo)
        except Ocupado:
            self._error(409, f"Ya hay {TOPE_FILA} proyectos en la fila. Espera a que avance.")
        except recepcion.ArchivoInvalido as error:
            self._error(400, f"No se pudo recibir: {error}.")
        except OSError as error:
            # Sin esto la conexión se corta y la persona no sabe qué pasó.
            lleno = error.errno == errno.ENOSPC
            motivo = "no queda espacio en el disco del servidor" if lleno else "falló al guardarlo"
            self._error(507 if lleno else 500, f"No se pudo recibir: {motivo}.")


def crear_servidor(
    puerto: int,
    escuchar: str = "127.0.0.1",
    sitio: Path | None = None,
    clave: str | None = None,
    procesar: Callable[..., dict] = flujo.procesar,
) -> ThreadingHTTPServer:
    clave = os.environ.get(VAR_ACCESO, "") if clave is None else clave
    if escuchar not in LOCALES and not clave:
        raise ValueError(f"para escuchar en {escuchar} hay que definir {VAR_ACCESO}")
    sitio = Path(sitio or RAIZ_PROYECTO / "web").resolve()
    atributos = {
        "sitio": sitio,
        "trabajos": Trabajos(sitio, procesar),
        "clave": clave,
        "abierta": os.environ.get(VAR_ABIERTA, "").strip() == "1",
    }
    return ThreadingHTTPServer((escuchar, puerto), type("Manejador", (Manejador,), atributos))


def main() -> None:
    cargar_entorno()
    ap = argparse.ArgumentParser(description="Sitio del compatibilizador con subida de proyectos")
    ap.add_argument("--puerto", type=int, default=int(os.environ.get("PORT") or 8770))
    ap.add_argument("--escuchar", default="127.0.0.1")
    args = ap.parse_args()
    try:
        servidor = crear_servidor(args.puerto, args.escuchar)
    except ValueError as error:
        raise SystemExit(f"No se puede iniciar: {error}") from None
    con_clave = "con" if servidor.RequestHandlerClass.clave else "sin"
    print(f"Sitio en http://{args.escuchar}:{args.puerto}/ ({con_clave} clave)", flush=True)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        servidor.server_close()


if __name__ == "__main__":
    main()
