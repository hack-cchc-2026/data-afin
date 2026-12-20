"""Punto de entrada: un archivo de una licitación a texto por página y tablas."""

import hashlib
import io
import zipfile
from pathlib import Path

from . import excel, pdf, word
from .documento import DocumentoExtraido

EXTRACTORES = {"pdf": pdf.extraer, "docx": word.extraer, "xlsx": excel.extraer}


class ErrorExtraccion(Exception):
    """El archivo no se pudo leer. El mensaje dice por qué."""


def extraer(ruta: Path) -> DocumentoExtraido:
    contenido = ruta.read_bytes()
    formato = detectar_formato(contenido)
    try:
        borradores, avisos = EXTRACTORES[formato](contenido)
    except Exception as error:  # archivos ajenos: cada librería falla a su manera
        raise ErrorExtraccion(f"{formato} ilegible: {error}") from error
    if not any(b.texto or b.requiere_ocr for b in borradores):
        avisos.append("no se encontró texto")
    id_documento = hashlib.sha256(contenido).hexdigest()
    return DocumentoExtraido(
        id_documento=id_documento,
        nombre_archivo=ruta.name,
        formato=formato,
        paginas_exactas=formato != "docx",
        avisos=tuple(avisos),
        paginas=tuple(b.terminar(id_documento) for b in borradores),
    )


def detectar_formato(contenido: bytes) -> str:
    """Por el contenido y no por la extensión, que en los adjuntos no es confiable."""
    if b"%PDF-" in contenido[:1024]:
        return "pdf"
    if contenido.startswith(b"\xd0\xcf\x11\xe0"):
        raise ErrorExtraccion(
            "Office antiguo (.doc, .xls) o protegido con contraseña: "
            "guardarlo como .docx o .xlsx sin contraseña"
        )
    if contenido.startswith(b"PK"):
        try:
            with zipfile.ZipFile(io.BytesIO(contenido)) as paquete:
                nombres = set(paquete.namelist())
        except zipfile.BadZipFile:
            raise ErrorExtraccion("archivo dañado") from None
        if "word/document.xml" in nombres:
            return "docx"
        if "xl/workbook.xml" in nombres:
            return "xlsx"
        raise ErrorExtraccion("comprimido u otro formato: descomprimirlo antes")
    raise ErrorExtraccion("formato no reconocido")
