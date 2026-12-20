"""Lee el texto de las páginas escaneadas. Todo ocurre en este computador: nada se envía afuera."""

from __future__ import annotations

import os
import threading
from functools import lru_cache

import pymupdf

CONFIANZA = 0.75  # bajo esto la lectura suele traer letras o cifras equivocadas
LADO_HOJA = 2000  # una hoja de texto entra completa
LADO_MAXIMO = 5200
TROZO, TRASLAPE = 1500, 300  # una lámina se lee por trozos: entera, la letra chica se pierde
VAR_SIN_GPU = "LICITACIONES_SIN_GPU"  # con cualquier valor, lee solo en el procesador
_CANDADO = threading.Lock()


@lru_cache(maxsize=1)
def _motor():
    # Carga modelos: solo cuando aparece la primera página escaneada.
    import onnxruntime
    from rapidocr import RapidOCR

    base = {"Rec.lang_type": "es", "Global.log_level": "error"}
    # Con tarjeta gráfica (DirectML, en Windows) lee unas tres veces más rápido. Si no hay, o
    # falla al partir, lee en el procesador: el texto es el mismo.
    con_gpu = "DmlExecutionProvider" in onnxruntime.get_available_providers()
    if con_gpu and not os.environ.get(VAR_SIN_GPU):
        try:
            return RapidOCR(params=base | {"EngineConfig.onnxruntime.use_dml": True})
        except Exception:  # noqa: BLE001 - el controlador de la tarjeta puede fallar de muchas formas
            pass
    return RapidOCR(params=base)


def escala(pagina: pymupdf.Page) -> float:
    """Aumento para dibujar la página: el de la imagen que trae, dentro de lo razonable."""
    largo = max(pagina.rect.width, pagina.rect.height)
    propio = max((max(i[2], i[3]) for i in pagina.get_images()), default=0)
    return min(max(propio, LADO_HOJA), LADO_MAXIMO) / largo


def _cortes(largo: int) -> list[tuple[int, int, float, float]]:
    """Trozos de un lado: inicio, fin y la franja de la que cada uno responde."""
    if largo <= LADO_HOJA:
        return [(0, largo, 0, largo)]
    paso = TROZO - TRASLAPE
    inicios = list(range(0, largo - TRASLAPE, paso))
    medio = TRASLAPE / 2
    return [
        (
            i,
            min(i + TROZO, largo),
            0 if i == 0 else i + medio,
            largo if i == inicios[-1] else i + TROZO - medio,
        )
        for i in inicios
    ]


def reconocer(imagen: pymupdf.Pixmap) -> list[tuple[str, list[float]]]:
    """Los textos de la imagen y su caja, en píxeles."""
    import numpy as np

    puntos = np.frombuffer(imagen.samples, dtype=np.uint8)
    puntos = puntos.reshape(imagen.height, imagen.width, imagen.n)[:, :, 2::-1]
    salida = []
    for y0, y1, desde_y, hasta_y in _cortes(imagen.height):
        for x0, x1, desde_x, hasta_x in _cortes(imagen.width):
            with _CANDADO:
                leido = _motor()(puntos[y0:y1, x0:x1].copy())
            if leido.txts is None:
                continue
            for texto, confianza, caja in zip(leido.txts, leido.scores, leido.boxes, strict=True):
                xs, ys = [float(p[0]) + x0 for p in caja], [float(p[1]) + y0 for p in caja]
                centro_x, centro_y = sum(xs) / 4, sum(ys) / 4
                # En el traslape el mismo texto sale dos veces: responde un solo trozo.
                suyo = desde_x <= centro_x < hasta_x and desde_y <= centro_y < hasta_y
                if suyo and confianza >= CONFIANZA and texto.strip():
                    salida.append((texto.strip(), [min(xs), min(ys), max(xs), max(ys)]))
    return salida


def _mismo_renglon(a: list[float], b: list[float]) -> bool:
    comun = min(a[3], b[3]) - max(a[1], b[1])
    return comun > 0.5 * min(a[3] - a[1], b[3] - b[1])


def renglones(textos: list[tuple[str, list[float]]], unir: bool) -> list[tuple[str, list[float]]]:
    """En orden de lectura. En una hoja de texto se unen los trozos de un mismo renglón."""
    filas: list[list[tuple[str, list[float]]]] = []
    for texto, caja in sorted(textos, key=lambda t: (t[1][1] + t[1][3]) / 2):
        if filas and _mismo_renglon(filas[-1][-1][1], caja):
            filas[-1].append((texto, caja))
        else:
            filas.append([(texto, caja)])
    salida = []
    for fila in filas:
        fila.sort(key=lambda t: t[1][0])
        if not unir:
            salida += fila
            continue
        unido, caja = fila[0][0], list(fila[0][1])
        for texto, otra in fila[1:]:
            # Un espacio ancho es otra columna, como la unidad al final de un título.
            lejos = otra[0] - caja[2] > 3 * (otra[3] - otra[1])
            unido += ("     " if lejos else " ") + texto
            caja = [*map(min, caja[:2], otra[:2]), *map(max, caja[2:], otra[2:])]
        salida.append((unido, caja))
    return salida


def dibujar(pagina: pymupdf.Page) -> tuple[pymupdf.Pixmap, pymupdf.Matrix]:
    """La página como se ve, y cómo volver de sus píxeles a las coordenadas sin girar."""
    aumento = escala(pagina)
    imagen = pagina.get_pixmap(matrix=pymupdf.Matrix(aumento, aumento), alpha=False)
    return imagen, pymupdf.Matrix(1 / aumento, 1 / aumento) * pagina.derotation_matrix


def leer(
    imagen: pymupdf.Pixmap, vuelta: pymupdf.Matrix, es_lamina: bool
) -> list[tuple[str, list[float]]]:
    salida = []
    for texto, caja in renglones(reconocer(imagen), unir=not es_lamina):
        zona = pymupdf.Rect(caja) * vuelta
        zona.normalize()
        salida.append((texto, [round(v, 2) for v in zona]))
    return salida
