"""Servidor local de la descarga asistida. Solo escucha en esta máquina (127.0.0.1)."""

from __future__ import annotations

import json
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from licitaciones_mpub.ingesta.asistida.pagina import PAGINA
from licitaciones_mpub.ingesta.asistida.recogida import (
    TOPE_SUBIDA,
    ArchivoInvalido,
    Sesion,
)

INTERVALO = 2.0  # segundos entre revisiones de la carpeta de descargas


LOCALES = ("127.0.0.1", "localhost")


def _manejador(sesion: Sesion, hosts: tuple[str, ...]) -> type[BaseHTTPRequestHandler]:
    class Manejador(BaseHTTPRequestHandler):
        def log_message(self, *args) -> None:  # silencio en la consola
            return

        def _local(self) -> bool:
            # Rechaza pedidos que lleguen con otro nombre de host (reenlace de DNS).
            host = (self.headers.get("Host") or "").split(":")[0]
            return host in hosts

        def _responder(self, estado: int, cuerpo: bytes, tipo: str) -> None:
            self.send_response(estado)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(cuerpo)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(cuerpo)

        def _json(self, datos: dict, estado: int = HTTPStatus.OK) -> None:
            cuerpo = json.dumps(datos, ensure_ascii=False).encode()
            self._responder(estado, cuerpo, "application/json; charset=utf-8")

        def do_GET(self) -> None:
            if not self._local():
                return self._json({"error": "host no permitido"}, HTTPStatus.FORBIDDEN)
            if self.path == "/":
                return self._responder(
                    HTTPStatus.OK, PAGINA.encode(), "text/html; charset=utf-8"
                )
            if self.path == "/api/estado":
                return self._json(sesion.estado())
            self._json({"error": "no existe"}, HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:
            if not self._local():
                return self._json({"error": "host no permitido"}, HTTPStatus.FORBIDDEN)
            ruta = urlsplit(self.path)
            if ruta.path == "/api/subir":
                return self._subir(parse_qs(ruta.query).get("codigo", [""])[0])
            # Solo JSON: una página ajena no puede enviar este tipo sin permiso del navegador.
            if "application/json" not in (self.headers.get("Content-Type") or ""):
                return self._json({"error": "se espera JSON"}, HTTPStatus.BAD_REQUEST)
            try:
                largo = int(self.headers.get("Content-Length") or 0)
                datos = json.loads(self.rfile.read(largo) or b"{}")
            except (ValueError, json.JSONDecodeError):
                return self._json({"error": "JSON inválido"}, HTTPStatus.BAD_REQUEST)
            if self.path == "/api/abrir":
                try:
                    url = sesion.abrir(str(datos.get("codigo")))
                except KeyError:
                    return self._json(
                        {"error": "licitación fuera de la lista"}, HTTPStatus.NOT_FOUND
                    )
                return self._json({"url": url})
            self._json({"error": "no existe"}, HTTPStatus.NOT_FOUND)

        def _subir(self, codigo: str) -> None:
            # Solo application/zip: una página ajena no puede enviarlo sin permiso del navegador.
            if (self.headers.get("Content-Type") or "") != "application/zip":
                return self._json({"error": "se espera un ZIP"}, HTTPStatus.BAD_REQUEST)
            try:
                largo = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                largo = 0
            if not 0 < largo <= TOPE_SUBIDA:
                return self._json(
                    {"error": "tamaño no permitido"},
                    HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                )
            try:
                evento = sesion.subir(codigo, self.rfile.read(largo))
            except KeyError:
                return self._json(
                    {"error": "licitación fuera de la lista"}, HTTPStatus.NOT_FOUND
                )
            except ArchivoInvalido as e:
                return self._json({"error": str(e)}, HTTPStatus.BAD_REQUEST)
            self._json(evento)

    return Manejador


def crear_servidor(
    sesion: Sesion,
    puerto: int = 8765,
    escuchar: str = "127.0.0.1",
    hosts: tuple[str, ...] = (),
) -> ThreadingHTTPServer:
    """`hosts`: nombres con los que se publica la app, además de los locales."""
    return ThreadingHTTPServer(
        (escuchar, puerto), _manejador(sesion, LOCALES + tuple(hosts))
    )


def vigilar(sesion: Sesion, detener: threading.Event) -> None:
    """Revisa la carpeta de descargas hasta que se pida detener."""
    while not detener.wait(INTERVALO):
        try:
            for evento in sesion.revisar_descargas():
                print(
                    f"recogido {evento['archivo']} -> {evento['codigo']}: "
                    f"{evento['documentos']} documentos"
                )
        except OSError as e:
            print(f"no se pudo recoger: {e}")


def servir(
    sesion: Sesion,
    puerto: int = 8765,
    escuchar: str = "127.0.0.1",
    hosts: tuple[str, ...] = (),
) -> None:
    servidor = crear_servidor(sesion, puerto, escuchar, hosts)
    detener = threading.Event()
    if sesion.descargas is not None:
        threading.Thread(target=vigilar, args=(sesion, detener), daemon=True).start()
    print(f"Descarga asistida en http://127.0.0.1:{servidor.server_port}/")
    modo = (
        "vigilando la carpeta de descargas"
        if sesion.descargas
        else "subida desde el navegador"
    )
    print(f"Entrada de archivos: {modo}  ·  Ctrl+C para salir")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        detener.set()
        servidor.server_close()
