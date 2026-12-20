# Agente Compatibilizador de Proyectos

Aplicación web para constructoras. Se sube un ZIP con los documentos de un proyecto
(especificaciones técnicas, planos en PDF e itemizado en Excel), la aplicación los compara entre
sí y muestra cada inconsistencia con su cita literal: documento, página y texto exacto. Una persona
aprueba o descarta cada hallazgo, y lo aprobado se exporta como planilla de consultas.

Hace dos trabajos:

- **Detecta inconsistencias** entre especificaciones, itemizado y planos, y entre los planos de
  arquitectura, cálculo y especialidades.
- **Prepara la primera versión de la oferta**: un Excel con partidas, plazos, requisitos y
  consultas. No inventa precios; los completa una persona.

El sitio muestra solo licitaciones reales de Mercado Público.

## Buscar licitaciones

La pestaña «Buscar» muestra las obras de construcción abiertas en Mercado Público. Al elegir una, el
agente lee su ficha y entrega el enlace a los documentos. El sitio pide un captcha para descargarlos:
ese paso lo hace una persona. Si `LICITACIONES_DESCARGAS` indica la carpeta de descargas (por ejemplo
`~/Downloads`), el agente recoge el ZIP y parte la revisión solo. Lo descargado
queda guardado: la próxima vez basta un clic. Sin esa variable, la persona sube el ZIP en la misma
pantalla y el sitio no mira ninguna carpeta.

Mercado Público entrega como máximo 20 MB por descarga. Para no elegir archivos a mano, el sitio
ofrece un marcador que se agrega una vez al navegador: marca los documentos que sirven, en tandas bajo
ese tope. No descarga ni resuelve el captcha. El agente lee cada tanda apenas llega y avisa qué falta.

## Uso

```
uv sync
uv run pytest
uv run python -X utf8 -m compatibilizador.servidor
```

El sitio queda en <http://127.0.0.1:8770/>. Las variables de entorno están en `.env.example`.
Las reglas de trabajo están en `AGENTS.md`, el plan en `docs/plan.md` y el registro de lo hecho en
`docs/bitacora.md`. La presentación, con lo medido y los límites conocidos, está en `docs/presentacion.md`.

En «Proyectos» se pueden subir varios ZIP a la vez: cada uno es un proyecto aparte y se revisan en fila,
hasta 10 en espera.

## Levantar el sitio con enlace público

En Windows, doble clic en `INICIAR.bat`. Levanta el servidor, abre un túnel de Cloudflare y muestra
los enlaces, que también quedan en `ENLACE.txt`. El enlace público cambia cada vez que se inicia y
funciona mientras la ventana siga abierta. La primera vez crea en `.env` la clave para subir
proyectos. Sin `cloudflared` instalado, el sitio queda solo en el computador.

No hay que escribir claves. En el propio computador no hacen falta; por internet, el permiso para subir
va en `MI_ENLACE.url`, que el iniciador abre solo. Es personal y no se comparte. Para usar el sitio en
otro navegador o equipo: «Proyectos», «Copiar enlace con permiso», y abrirlo allá. Con el enlace común
se pueden buscar obras, pero no se decide nada, ni se sube si la subida no está abierta. La clave de DeepSeek vive
solo en el servidor: nunca se pide ni llega al navegador.

**Los resultados son públicos a propósito.** Quien tenga el enlace común ve todos los proyectos
publicados, con sus citas, recortes, decisiones y borrador de oferta. No ve las subidas en curso. No
subas documentos reservados mientras el enlace esté activo.

## Formatos y escaneos

Lee PDF, DOCX y XLSX, y el itemizado también en XLS. Abre los ZIP, RAR, 7z y KMZ que vengan dentro del
ZIP subido (RAR y 7z necesitan `bsdtar`, que viene con Windows 10 y 11, macOS y casi todo Linux). Un
plano de AutoCAD (`.dwg`) no se lee: hay que exportarlo a PDF.

Las páginas escaneadas se leen de la imagen en el mismo servidor, con la tarjeta gráfica si hay (en
Windows, DirectML). Si otro programa tiene ocupada su memoria, el procesador puede ser más rápido:
`LICITACIONES_SIN_GPU=1` en `.env` la deja fuera. Lo ya leído se guarda en `data/interim/_leidos/` y no
se lee de nuevo, aunque el documento llegue en otro proyecto.

**Subida abierta.** Con `LICITACIONES_SUBIDA_ABIERTA=1` en `.env`, cualquiera que tenga el enlace común
puede subir proyectos, y su avance lo ven todos. Cada revisión gasta saldo de DeepSeek y espacio en
disco: se aceptan hasta 20 por hora y ninguna si quedan menos de 10 GB libres. Aprobar, descartar y abrir
obras sigue pidiendo permiso. Sin esa línea, la subida queda protegida.

Si `cloudflared` no está en el PATH, escribe su ruta en `.env` como `CLOUDFLARED=`.
