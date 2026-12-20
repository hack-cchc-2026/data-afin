"""Busca las tablas de un PDF repartiendo sus páginas entre procesos.

PyMuPDF las busca con una red neuronal: es casi todo el costo de leer un PDF y, en algún
archivo real, hace caer el proceso sin excepción que capturar. Por eso corre aparte: se
usan todos los núcleos, y si una página lo hace caer solo se pierden sus tablas.

No usa `multiprocessing` porque vuelve a ejecutar el script que llama (obliga a
`if __name__ == "__main__"`) y porque, si un proceso cae, pierde todo lo pendiente.
"""

from __future__ import annotations

import os
import pickle
import re
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

# Medido con 12 hilos lógicos: 8 procesos rinden lo mismo que 12, con menos memoria
# (unos 400 MB cada uno).
PROCESOS = max(1, min(8, (os.cpu_count() or 1) * 2 // 3))
LIMITE_SEGUNDOS = 120  # por página; la más lenta vista tardó 1

TablaCruda = list[list[str | None]]

_grupo = ThreadPoolExecutor(PROCESOS)
_hilo = threading.local()  # cada hilo del grupo maneja un proceso


def buscar(contenido: bytes, paginas: list[int]) -> dict[int, list[TablaCruda] | None]:
    """Las tablas de cada página (desde 0); None donde no se pudieron buscar."""
    tareas = {n: _grupo.submit(_buscar_en, contenido, n) for n in paginas}
    return {n: tarea.result() for n, tarea in tareas.items()}


def _buscar_en(contenido: bytes, pagina: int) -> list[TablaCruda] | None:
    trabajador = getattr(_hilo, "trabajador", None) or _Trabajador()
    _hilo.trabajador = None
    try:
        tablas = trabajador.pedir(contenido, pagina)
    except (OSError, EOFError, pickle.UnpicklingError):  # el proceso cayó
        trabajador.proceso.kill()
        return None
    _hilo.trabajador = trabajador
    return tablas


class _Trabajador:
    def __init__(self):
        self.proceso = subprocess.Popen(
            # -P: que los módulos de esta carpeta no tapen a otros del mismo nombre.
            [sys.executable, "-P", "-X", "utf8", __file__],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        self.abierto: bytes | None = None
        try:
            pickle.load(self.proceso.stdout)
        except EOFError:
            raise RuntimeError("no arrancó el proceso que busca tablas") from None

    def pedir(self, contenido: bytes, pagina: int) -> list[TablaCruda] | None:
        reloj = threading.Timer(LIMITE_SEGUNDOS, self.proceso.kill)
        reloj.start()
        try:
            nuevo = None if self.abierto is contenido else contenido
            pickle.dump((nuevo, pagina), self.proceso.stdin)
            self.proceso.stdin.flush()
            self.abierto = contenido
            return pickle.load(self.proceso.stdout)
        finally:
            reloj.cancel()


# --- Lo que sigue corre en el proceso aparte


def _servir() -> None:
    # MuPDF escribe sus mensajes en la salida estándar: se reserva para las respuestas.
    salida = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)
    _un_hilo_por_red()
    import pymupdf
    import pymupdf.layout  # carga la red ahora y no en la primera página

    def responder(respuesta) -> None:
        pickle.dump(respuesta, salida)
        salida.flush()

    responder("listo")
    pdf = None
    while True:
        try:
            contenido, pagina = pickle.load(sys.stdin.buffer)
        except EOFError:  # terminó el programa principal
            return
        if contenido is not None:
            pdf = pymupdf.open(stream=contenido, filetype="pdf")
        responder(_tablas(pdf[pagina]))


def _un_hilo_por_red() -> None:
    """Un hilo por proceso: si cada red usa todos los núcleos, los procesos se estorban."""
    import onnxruntime

    original = onnxruntime.InferenceSession

    def sesion(modelo, sess_options=None, **resto):
        opciones = sess_options or onnxruntime.SessionOptions()
        opciones.intra_op_num_threads = 1
        return original(modelo, sess_options=opciones, **resto)

    onnxruntime.InferenceSession = sesion


def _tablas(pagina) -> list[TablaCruda] | None:
    # "lines_strict" ignora los fondos de color: si no, cada fondo que no calza justo con
    # el borde crea columnas vacías y separa el encabezado de sus datos.
    con_red = pagina.find_tables(strategy="lines_strict")
    if con_red is None:  # así avisa PyMuPDF de un error interno
        return None
    # Con una sola columna es un recuadro con texto, que ya está en el de la página.
    tablas = [t for t in con_red.tables if t.col_count > 1]
    rescatadas = _con_bordes_que_la_red_no_vio(pagina, tablas)
    if rescatadas:
        tablas = sorted(tablas + rescatadas, key=lambda t: (t.bbox[1], t.bbox[0]))
    return [_separar_filas_fundidas(pagina, t) for t in tablas]


def _con_bordes_que_la_red_no_vio(pagina, vistas: list) -> list:
    """En licitaciones reales la red omite formularios y finales de presupuesto."""
    import pymupdf

    por_lineas = pagina.find_tables(strategy="lines_strict", use_layout=False)
    if por_lineas is None:
        return []
    ocupadas = [pymupdf.Rect(t.bbox) for t in vistas]
    return [
        t
        for t in por_lineas.tables
        if t.col_count > 1
        and not any(_se_pisan(pymupdf.Rect(t.bbox), otra) for otra in ocupadas)
        and _parece_tabla(t.extract())
    ]


def _se_pisan(a, b) -> bool:
    comun = a & b
    return not comun.is_empty and abs(comun) > 0.2 * min(abs(a), abs(b))


def _parece_tabla(filas: TablaCruda) -> bool:
    """Distingue una tabla de la cuadrícula de un gráfico, casi toda sin texto.

    Cortes elegidos con 1.785 páginas reales, 477 de ellas de licitaciones. None es una
    celda que no existe (tapada por otra) y "" una que existe vacía, como en un formulario.
    """
    celdas = [c for fila in filas for c in fila]
    existentes = [c for c in celdas if c is not None]
    con_texto = sum(bool(c.strip()) for c in existentes)
    if con_texto < 2 or con_texto < 0.1 * len(existentes):
        return False
    return len(existentes) >= 0.7 * len(celdas) or con_texto >= 0.4 * len(existentes)


MONTO = re.compile(r"\$?\s*-?\d{1,3}(\.\d{3})+(,\d+)?")


def _separar_filas_fundidas(pagina, tabla) -> TablaCruda:
    """Dos montos en una celda son dos filas a las que les falta la línea que las separa.

    Pasa en presupuestos reales, entre el último subtotal y el costo neto.
    """
    filas = tabla.extract()
    if pagina.rotation:  # las celdas vienen en otras coordenadas que el texto
        return filas
    separadas = []
    for celdas, fila in zip(filas, tabla.rows, strict=True):
        montos = [
            i
            for i, c in enumerate(celdas)
            if c and "\n" in c and all(MONTO.fullmatch(x) for x in c.split("\n"))
        ]
        if not montos:
            separadas.append(celdas)
            continue
        guia = max(montos, key=lambda i: celdas[i].count("\n"))
        alturas = _alturas(pagina.get_text("words", clip=fila.cells[guia]))
        if len(alturas) != celdas[guia].count("\n") + 1:
            separadas.append(celdas)
            continue
        nuevas = [[None if c is None else "" for c in celdas] for _ in alturas]
        for i, caja in enumerate(fila.cells):
            if caja is None:
                continue
            for x in pagina.get_text("words", clip=caja, sort=True):
                medio = (x[1] + x[3]) / 2
                n = min(range(len(alturas)), key=lambda k: abs(alturas[k] - medio))
                nuevas[n][i] = f"{nuevas[n][i]} {x[4]}".strip()
        separadas += nuevas
    return separadas


def _alturas(palabras: list) -> list[float]:
    """Altura de cada renglón."""
    alturas: list[float] = []
    for x in sorted(palabras, key=lambda x: x[1] + x[3]):
        medio = (x[1] + x[3]) / 2
        if not alturas or medio - alturas[-1] > (x[3] - x[1]) / 2:
            alturas.append(medio)
    return alturas


if __name__ == "__main__":
    _servir()
