"""Modelos de datos comunes: el contrato entre tracks.

Todo hallazgo lleva al menos una cita, y toda cita apunta a un documento, a una ubicación dentro
de él y al texto literal citado. Cambiar estos modelos afecta a todos los tracks.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

PATRON_CODIGO = r"^[A-Za-z0-9][A-Za-z0-9._-]*$"
PATRON_SHA256 = r"^[0-9a-f]{64}$"


class Modelo(BaseModel):
    """Base común: inmutable y sin campos desconocidos."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class TipoDocumento(StrEnum):
    BASES_ADMINISTRATIVAS = "bases_administrativas"
    ESPECIFICACIONES_TECNICAS = "especificaciones_tecnicas"
    PRESUPUESTO = "presupuesto"
    PLANO = "plano"
    ANEXO = "anexo"
    ACLARACION = "aclaracion"
    OTRO = "otro"
    DESCONOCIDO = "desconocido"


class TipoHallazgo(StrEnum):
    REQUISITO_OBLIGATORIO = "requisito_obligatorio"
    CAUSAL_INADMISIBILIDAD = "causal_inadmisibilidad"
    MATERIAL = "material"
    CANTIDAD = "cantidad"
    EXIGENCIA_CONSTRUCTIVA = "exigencia_constructiva"
    CONTRADICCION = "contradiccion"
    RIESGO_ECONOMICO = "riesgo_economico"
    PRELACION = "prelacion"


class Licitacion(Modelo):
    """Ficha de una licitación. Solo el código es obligatorio; el resto lo llena la ingesta."""

    codigo: str = Field(pattern=PATRON_CODIGO)
    nombre: str | None = None
    organismo: str | None = None
    estado: str | None = None
    url: str | None = None
    fecha_publicacion: datetime | None = None
    fecha_cierre_consultas: datetime | None = None
    fecha_cierre_ofertas: datetime | None = None
    monto_estimado: Decimal | None = None
    moneda: str | None = None


class Documento(Modelo):
    """Un archivo adjunto de una licitación. Su identificador es el hash de su contenido."""

    sha256: str = Field(pattern=PATRON_SHA256)
    codigo_licitacion: str = Field(pattern=PATRON_CODIGO)
    nombre_archivo: str = Field(min_length=1)
    tipo: TipoDocumento = TipoDocumento.DESCONOCIDO
    n_paginas: int | None = Field(default=None, ge=0)

    @property
    def id(self) -> str:
        return self.sha256


class Ubicacion(Modelo):
    """Dónde está algo dentro de un documento.

    En PDF y Word: `pagina` (desde 1). En planillas: `hoja` y, si se conoce, `celdas` (p. ej.
    "B12:D12"). Debe venir al menos una de las dos.
    """

    pagina: int | None = Field(default=None, ge=1)
    hoja: str | None = Field(default=None, min_length=1)
    celdas: str | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def _exige_pagina_u_hoja(self) -> Self:
        if self.pagina is None and self.hoja is None:
            raise ValueError("la ubicación exige página u hoja")
        if self.celdas is not None and self.hoja is None:
            raise ValueError("las celdas exigen indicar la hoja")
        return self


class Pagina(Modelo):
    """Texto extraído de una página (o de una hoja de planilla)."""

    id_documento: str = Field(pattern=PATRON_SHA256)
    ubicacion: Ubicacion
    texto: str


class Tabla(Modelo):
    """Tabla extraída: filas de celdas en texto, con su ubicación."""

    id_documento: str = Field(pattern=PATRON_SHA256)
    ubicacion: Ubicacion
    filas: tuple[tuple[str, ...], ...]


class Cita(Modelo):
    """Cita verificable: documento, ubicación y texto literal del original."""

    id_documento: str = Field(pattern=PATRON_SHA256)
    ubicacion: Ubicacion
    texto: str

    @field_validator("texto")
    @classmethod
    def _texto_no_vacio(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("la cita exige texto literal")
        return v


class Hallazgo(Modelo):
    """Un hallazgo del análisis. Sin al menos una cita no es válido."""

    codigo_licitacion: str = Field(pattern=PATRON_CODIGO)
    tipo: TipoHallazgo
    descripcion: str = Field(min_length=1)
    citas: tuple[Cita, ...] = Field(min_length=1)
    origen: str = Field(min_length=1, description="track o módulo que lo produjo")
    monto_expuesto: Decimal | None = None
    moneda: str | None = None
    datos: dict[str, Any] = Field(
        default_factory=dict, description="detalle propio del track"
    )
