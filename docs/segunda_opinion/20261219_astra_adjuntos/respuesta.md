**Mi recomendación es combinar descarga incremental, asistencia humana y gestión institucional en paralelo.** Antes de invertir en automatización, determinaría cuántas intervenciones humanas son realmente inevitables.

### 1. Evaluación de las cuatro opciones

| Opción | Opinión crítica | Prioridad |
|---|---|---|
| Descarga asistida | Viable como solución transitoria. Tiene costes recurrentes, fatiga y dependencia del diseño del portal. | 3 |
| Medir duración de sesión | Es el experimento con mayor valor inmediato. Puede cambiar radicalmente la economía del proyecto. | 1 |
| Filtrar por metadatos | Potencialmente muy rentable. El peligro son los falsos negativos por clasificación incorrecta de las licitaciones. | 2 |
| Acceso institucional | La mejor solución estructural. Tiene plazos inciertos y ninguna garantía de aprobación. | Iniciar hoy |

### 2. Qué falta en el planteamiento

- **Descarga incremental.** Distinguir licitaciones vigentes, nuevas y modificadas. Mantener un registro persistente por ID, documento y versión. Evitar revisitas innecesarias sin perder modificaciones y anexos posteriores.
- **Aprovechar la ficha HTML.** Medir cuánto del análisis puede completarse antes de necesitar los adjuntos.
- **Fuentes alternativas autorizadas.** Investigar si los principales organismos compradores publican también las bases en sus propios portales. Evaluar proveedores comerciales de documentación con procedencia y permisos acreditados.
- **Control de integridad.** Registrar archivos esperados, descargados, corruptos, duplicados y pendientes. Una descarga exitosa no garantiza un expediente completo.

### 3. Qué mediría primero

Haría un piloto de **100–200 licitaciones durante tres días**, mediante navegación normal y resolución humana.

- Licitaciones distintas accesibles por cada captcha resuelto.
- Duración efectiva de la sesión e incidencia de nuevas verificaciones.
- Segundos de trabajo humano por expediente completo.
- Porcentaje de licitaciones realmente nuevas o modificadas.
- Porcentaje de documentos necesarios obtenidos y tasa de errores.

La sensibilidad económica es enorme. Suponiendo 700 licitaciones y 10 segundos de intervención por captcha:

| Licitaciones por captcha | Trabajo humano diario |
|---:|---:|
| 1 | 117 min |
| 5 | 23 min |
| 10 | 12 min |
| 50 | 2,3 min |

Son escenarios hipotéticos, sin incluir navegación, esperas ni errores.

### 4. ChileCompra y normativa

**Verificado:**

- ChileCompra [anunció en febrero de 2026](https://www.chilecompra.cl/2026/02/hasta-el-20-de-febrero-se-amplio-el-plazo-para-participar-en-la-consulta-publica-sobre-la-evolucion-de-apis-y-acceso-a-datos-abiertos/) que su nueva API contemplaría adjuntos de licitaciones. En agosto todavía estaba [licitando el desarrollo del nuevo portal API](https://www.chilecompra.cl/category/noticias/noticias-chilecompra/page/11/). Es una oportunidad concreta que investigaría inmediatamente.
- La [Ley 20.285, artículo 15](https://www.bcn.cl/leychile/Navegar?idNorma=276363&idParte=8564064&idVersion=2025-07-11), permite responder indicando dónde acceder a información ya disponible públicamente. Una solicitud de transparencia podría terminar remitiéndote al mismo portal.
- ChileCompra [advierte sobre bloqueos por automatización no autorizada que afecte la estabilidad](https://www.chilecompra.cl/2025/12/chilecompra-fortalece-seguridad-para-sus-usuarios-identidad-digital-y-datos-en-su-sitio-apis/).

**Por verificar:** disponibilidad efectiva de la nueva API, descarga de archivos binarios, condiciones de automatización asistida, cuotas y posibilidad de convenios con privados.

Solicitaría específicamente **una entrega incremental diaria de adjuntos públicos, mediante ZIP, API o repositorio autorizado**, ofreciendo limitar el consumo y operar fuera de horas punta. Por transparencia pediría antecedentes existentes sobre esos mecanismos y su calendario de implementación.

### 5. Mi criterio de decisión

- **Menos de 20 minutos humanos diarios:** mantendría la solución asistida mientras avanza la vía institucional.
- **Entre 20 y 60 minutos:** optimizaría la selección previa, exigiendo una recuperación de licitaciones relevantes superior al 99%, validada sobre una muestra de descartes.
- **Más de 60 minutos:** priorizaría conseguir una fuente autorizada alternativa antes de seguir invirtiendo en el navegador.

Estos son umbrales propuestos. Si necesitas cobertura íntegra de las 700 licitaciones, el filtrado solo sirve para priorizar.

**La incógnita decisiva es si esas 700 páginas representan realmente 700 intervenciones humanas nuevas cada día.** Resolvería eso antes de construir cualquier infraestructura compleja.