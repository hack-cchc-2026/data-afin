"""Lo que produce la extracción: las páginas y tablas comunes, más la posición de cada trozo."""

from __future__ import annotations

from dataclasses import dataclass, field

from licitaciones_mpub.modelos import Modelo, Pagina, Tabla, Ubicacion

Caja = tuple[float, float, float, float]


class Linea(Modelo):
    """Un trozo del texto de la página: `pagina.texto[inicio:fin]`."""

    inicio: int
    fin: int
    ubicacion: Ubicacion  # en planillas, con las celdas de la fila
    caja: Caja | None = None  # x0, y0, x1, y1 en puntos; solo en PDF


class TablaExtraida(Tabla):
    """Las celdas vacías, o tapadas por una celda combinada, son texto vacío."""

    ubicaciones: tuple[Ubicacion, ...]  # una por fila


class PaginaExtraida(Pagina):
    lineas: tuple[Linea, ...]
    tablas: tuple[TablaExtraida, ...]
    requiere_ocr: bool


class DocumentoExtraido(Modelo):
    id_documento: str  # SHA-256: la versión exacta del archivo que se cita
    nombre_archivo: str
    formato: str  # pdf, docx o xlsx
    # False en Word: el archivo no fija las páginas, dependen de cómo se imprima.
    paginas_exactas: bool
    avisos: tuple[str, ...]
    paginas: tuple[PaginaExtraida, ...]


@dataclass
class Borrador:
    """Una página mientras se lee; `terminar` la convierte en el modelo inmutable."""

    ubicacion: Ubicacion
    requiere_ocr: bool = False
    tablas: list[list[tuple[list[str], Ubicacion]]] = field(default_factory=list)
    _textos: list[str] = field(default_factory=list)
    _lineas: list[Linea] = field(default_factory=list)

    @property
    def texto(self) -> str:
        return "\n".join(self._textos)

    def agregar(
        self, texto: str, ubicacion: Ubicacion | None = None, caja: Caja | None = None
    ) -> None:
        if not texto.strip():
            return
        # Algunos PDF traen caracteres que UTF-8 no admite y no se podrían guardar.
        texto = texto.encode("utf-8", "replace").decode("utf-8")
        inicio = self._lineas[-1].fin + 1 if self._lineas else 0  # +1: salto de línea
        fin = inicio + len(texto)
        self._textos.append(texto)
        self._lineas.append(
            Linea(
                inicio=inicio,
                fin=fin,
                ubicacion=ubicacion or self.ubicacion,
                caja=caja,
            )
        )

    def terminar(self, id_documento: str) -> PaginaExtraida:
        return PaginaExtraida(
            id_documento=id_documento,
            ubicacion=self.ubicacion,
            texto=self.texto,
            lineas=tuple(self._lineas),
            requiere_ocr=self.requiere_ocr,
            tablas=tuple(
                TablaExtraida(
                    id_documento=id_documento,
                    ubicacion=self.ubicacion,
                    filas=tuple(tuple(celdas) for celdas, _ in filas),
                    ubicaciones=tuple(ubicacion for _, ubicacion in filas),
                )
                for filas in self.tablas
            ),
        )


def en_una_linea(texto: str | None) -> str:
    """Contenido de una celda sin saltos internos."""
    limpio = " ".join((texto or "").split())
    return limpio.encode("utf-8", "replace").decode("utf-8")


def unir_celdas(celdas: list[str]) -> str:
    """Una fila como texto de la página: solo las celdas con contenido."""
    return "\t".join(c for c in celdas if c)
