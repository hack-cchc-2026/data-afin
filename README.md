# Data Afín

Repositorio del equipo **Data Afín** en el Hack 2026 CChC (18 al 20 de diciembre de 2026).

**Track:** Agentes para el desarrollo del proyecto

---

## Licitaciones MPUB

Análisis de licitaciones públicas del sector construcción en Mercado Público.

Una constructora que participa en una licitación enfrenta dos riesgos: perderla por incumplir un
requisito administrativo o técnico, o ganarla y perder dinero por inconsistencias entre documentos
que generan sobrecostos en la obra. Este proyecto busca automatizar esa revisión, que hoy es manual.

## Qué hará

| Funcionalidad | Resultado esperado |
|---|---|
| Monitorear Mercado Público | Detectar licitaciones nuevas |
| Leer bases administrativas | Requisitos obligatorios y causales de inadmisibilidad |
| Analizar especificaciones técnicas | Materiales, cantidades y exigencias constructivas |
| Cruzar documentos PDF y Excel | Contradicciones entre especificaciones y presupuesto |
| Cuantificar riesgos económicos | Monto financiero expuesto |
| Analizar la prelación contractual | Quién asumiría el sobrecosto según las bases |
| Generar consultas | Preguntas para el foro de Mercado Público |
| Monitorear plazos | Alerta antes del cierre de consultas |

Cada hallazgo va respaldado por una cita verificable del documento original.

## Estado

La aplicación que se usa está en [compatibilizador/](compatibilizador/README.md): compara especificaciones,
itemizado y planos, y prepara el borrador de la oferta. En `src/licitaciones_mpub/` están los módulos por
tracks, que avanzan aparte: la aplicación no depende de ellos. El plan, con sus tracks, ramas y
dependencias, está en [docs/plan.md](docs/plan.md).

## Instalación

Requiere [uv](https://docs.astral.sh/uv/).

```
uv sync
uv run playwright install chromium
uv run pytest
```

Las credenciales van en un archivo `.env` en la raíz, que no se sube al repositorio.

## Estructura

```
compatibilizador/        la aplicación: sitio, servidor, pruebas y documentos
src/licitaciones_mpub/   módulos por tracks
tests/                   pruebas
docs/plan.md             plan y cola de trabajo
docs/tracks.toml         rama y rutas exclusivas de cada track
scripts/                 chequeo de rutas para trabajo en paralelo
data/                    descargas y resultados (fuera de git)
AGENTS.md                reglas de trabajo para agentes
```
