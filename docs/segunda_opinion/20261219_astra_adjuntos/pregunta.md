Eres un revisor experto que da una segunda opinión independiente y crítica. Responde en español, conciso y concreto: qué harías, por qué, qué riesgos ves y qué medirías para decidir. Si algo no se puede saber con lo que te doy, dilo. No tienes acceso a archivos: todo el contexto va abajo.

PREGUNTA:
Sin evadir el captcha (decisión cerrada, no proponer solvers ni servicios de resolución), ¿cómo conseguirías los documentos adjuntos de más de 700 licitaciones diarias con el menor trabajo humano posible y de forma sostenible? Critica las cuatro opciones del contexto, di qué falta, en qué orden probarías cada cosa y qué medirías primero. Si propones algo sobre ChileCompra o la normativa chilena (transparencia, convenios de datos, condiciones de uso), separa lo que sabes con certeza de lo que habría que verificar. Respuesta acotada, en español.

--- CONTEXTO: astra_contexto.md ---
# Contexto: descarga de documentos de licitaciones públicas (Chile, Mercado Público)

Proyecto: análisis automático de licitaciones de construcción publicadas en Mercado Público
(portal de compras públicas de Chile, operado por ChileCompra). Para cada licitación hay que bajar
sus documentos adjuntos (bases administrativas, especificaciones técnicas, presupuesto; PDF, Word,
Excel) y analizarlos.

## Lo que ya está resuelto o revisado (2026-12-19)

- El listado diario de licitaciones publicadas se baja sin sesión ni captcha (un ZIP con CSV desde el
  portal; ~4.100 publicaciones vigentes).
- La ficha HTML de cada licitación se ve sin captcha.
- La página de adjuntos de cada licitación pide un captcha de texto en imagen (y el plan anota también
  reCAPTCHA). Decisión tomada: **no se va a evadir el captcha** (ni solver de ML, ni servicios de
  resolución, ni nada que lo anule). Esa decisión no está en discusión.
- API v1 de licitaciones (con ticket): no entrega adjuntos según la guía oficial.
- API v2: lista adjuntos solo para Compra Ágil, con identificador y nombre, sin endpoint documentado
  de descarga.
- Datos abiertos de ChileCompra: no traen los adjuntos.

## El problema

El volumen de interés es de más de 700 páginas de adjuntos por día. Una persona resolviendo un captcha
por cada una es caro. No se ha medido todavía si un captcha resuelto habilita varias descargas en la
misma sesión ni cuánto dura esa sesión.

Opciones que se han considerado hasta ahora (sin evaluar a fondo):
1. Descarga asistida: el script precarga todo y una persona resuelve cada captcha en una cola rápida.
2. Medir si un captcha resuelto vale por sesión (varias fichas) y cuánto dura.
3. Filtrar antes con los metadatos (rubro, monto, región, tipo) para bajar menos licitaciones.
4. Pedir a ChileCompra acceso masivo o una API con adjuntos (convenio de datos, solicitud por
   transparencia).
