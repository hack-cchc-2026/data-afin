# Bitácora

Lo hecho, lo pendiente, las decisiones y el resultado de las pruebas de cada sesión.

## 2026-12-19 · Entorno, reglas y plan

- Hecho: proyecto con `uv` y Python 3.12, ruff y pytest; reglas en `AGENTS.md`; plan en `docs/plan.md`.
- Decisión: la aplicación vive en la carpeta `compatibilizador/` de este repositorio, como proyecto
  `uv` independiente. Por eso no se ejecutó `git init`.

## 2026-12-19 · Aplicación completa y primera prueba de punta a punta

Hecho: los once módulos del plan. `uv run ruff check` sin observaciones y 75 pruebas aprobadas. La
construcción se hizo con asistencia de Claude (Anthropic); la aplicación usa DeepSeek en el cruce
con planos.

### Pruebas con el servidor, subiendo el ZIP por HTTP

| Proyecto | Documentos | Hallazgos | Tiempo |
|---|---|---|---|
| Demostración: sede social **ficticia**, con errores sembrados | 3 leídos, 0 fallidos | 9 verificados: 6 de reglas EETT-itemizado, 1 de rótulo de plano, 2 de DeepSeek | 2,1 s |
| Renca, EETT de arquitectura (documento real, 53 páginas) | 1 leído, 0 fallidos | 0 | 0,7 s |

- En Renca solo se reconocieron 13 títulos de partida en 53 páginas: las expresiones esperan el
  formato «2.6.4. NOMBRE EN MAYÚSCULAS». La aplicación avisa que la revisión quedó incompleta.
- Cita inventada: un candidato agregado a mano con «HORMIGÓN GRADO G-99» quedó en `sin_verificar` y
  no aparece entre los hallazgos.
- B1, sin `DEEPSEEK_API_KEY`: el flujo termina con 7 hallazgos de reglas y el aviso «Cruce con
  planos solo por reglas, sin modelo de lenguaje.».
- En el navegador: bandeja, detalle con dos recortes, aprobar, descartar con motivo, contador,
  consultas y contenido del CSV. Sin errores de consola. No se probó el selector de archivos.

### Decisiones

- G-25 y H25 se comparan por su número también en las reglas R1a y R1b: son la misma resistencia.
- Con nombres distintos para un mismo número (R3n) no se comparan grados ni medidas.
- Dos rótulos seguidos que traen cada uno su valor no se juntan en un fragmento.
- `reemplaza` solo actúa si el candidato que reemplaza quedó verificado.
- Los recortes tapan las líneas con RUT y, en láminas, los rótulos de profesionales.
- PyMuPDF se usa de a un hilo: no admite uso simultáneo.
- Los avisos quedan en `paquete.json` y se muestran en el sitio.

### Pendiente

- Prueba con un ZIP real completo (EETT, planos e itemizado `.xls`): lo entrega la persona.
- Reconocer otros formatos de título en las EETT.
- B2 (sin red), B3 (servidor caído) y el video de la demostración.

### Limitaciones

Los documentos escaneados quedan fuera hasta tener OCR; el modelo no responde igual en cada corrida;
los resultados están medidos en un solo proyecto, que además es ficticio; ningún hallazgo está
validado por un profesional.

## 2026-12-19 · Iniciador y falla intermitente en Windows

- `INICIAR.bat` levanta el servidor y el túnel. Subida de la demostración por el enlace público:
  9 hallazgos verificados en 2,9 s.
- Corregido: a veces Windows tenía tomada la carpeta recién extraída y un ZIP sano quedaba como
  dañado. Ahora se reintenta el renombrado; hay una prueba del caso.

## 2026-12-19 · Nombre y lineamientos

- Esta aplicación pasa a llamarse «Plataforma 1» en pantalla.
- `docs/cumplimiento.md` compara lo hecho con los lineamientos del hackathon. Lo pendiente más
  importante: confirmar la declaración y probar con una licitación real.
- Límite encontrado: con EETT de títulos en minúscula e itemizado `.xlsx`, la revisión da 0
  hallazgos y avisa que quedó incompleta.

## 2026-12-19 · Clave solo en el servidor

- En el propio computador no se pide clave; por el enlace público, sí. La clave de DeepSeek nunca
  sale del servidor. Probado por las dos vías: 202 en local y 401 por el enlace sin clave.
- El iniciador vuelve a levantar el servidor si se cae y conserva el enlace.
- `uv run pytest`: 79 pruebas aprobadas.

## 2026-12-19 · Ajustes de lectura y DeepSeek solo empareja

Hecho, cada cambio con sus pruebas:

- ZIP dentro de ZIP, hasta tres niveles, con las mismas protecciones en cada uno.
- Itemizado en `.xls` y `.xlsx`, con encabezados «Nº | PARTIDAS» y números como «2.4.1.-».
- Títulos de EETT con guion, con la unidad al final de la línea y en minúscula.
- DeepSeek solo dice qué elementos se corresponden. Comparar, citar y redactar lo hace el código.
- Recorte derecho en láminas giradas y un resaltado por cada línea citada.

| Proyecto | Títulos antes | Títulos ahora | Candidatos antes | Candidatos ahora |
|---|---|---|---|---|
| Renca, EETT real de 53 páginas | 13 | 138 | 0 | 0 (no trae itemizado ni planos) |
| Sede social ficticia | 6 | 6 | 9 | 9 |

Falla destapada: al leer `.xlsx`, un proyecto con títulos en minúscula daba 7 partidas «sin
especificación» que sí estaban. Se corrigió el lector de títulos. Además, si se leen menos títulos
que páginas, esa regla no se informa y queda un aviso.

### Estabilidad de DeepSeek, 5 corridas seguidas (`scripts/medir_estabilidad.py`)

| Proyecto | Hallazgos por corrida | Salen en las 5 | Segundos por corrida |
|---|---|---|---|
| Sede social **ficticia** | 2, 2, 2, 2, 2 | 2 de 2 | 1,6 a 2,2 |

Lectura propia, no validación profesional:

- «Cimiento: G-15 en EETT y H20 en plano»: parece real (error sembrado).
- «Plancha de zincalum: 0,50 mm en EETT y 0,40 mm en plano»: dudoso. Las EETT hablan de hojalatería
  y el plano de una plancha; puede no ser el mismo elemento.

### Pendiente

- La prueba con un segundo proyecto real de otro mandante, con EETT, planos e itemizado: el ZIP lo
  entrega la persona. La medición de arriba no la reemplaza.
- B2 (sin red), B3 (servidor caído) y el video de la demostración.

### Guion del video

1. Subir el ZIP en «Proyectos». 2. Ver los hallazgos. 3. Abrir uno y mostrar la cita resaltada en
cada documento. 4. Aprobar uno y descartar otro con motivo. 5. Descargar el CSV de consultas.

### Limitaciones

Es un solo proyecto, ficticio, con 5 corridas el mismo día; el modelo puede responder distinto otro
día o con otra versión; ningún hallazgo está validado por un profesional; los documentos
escaneados, los `.rar` y los `.kmz` no se leen.

## 2026-12-19 · Primera versión de la oferta y cruce entre especialidades

- **Oferta** (`oferta.py`, `condiciones.py`): de la licitación sale un Excel con presupuesto,
  requisitos, consultas y plazos. Los precios que no están en los documentos, los gastos generales y
  la utilidad quedan en blanco: no se inventan. Las partidas con un hallazgo quedan marcadas.
- **Planos entre sí** (`planos.py`): arquitectura, cálculo y especialidades. Primero por código,
  con el mismo rótulo; lo demás lo empareja DeepSeek y lo compara el código. Si un elemento tiene
  varios valores en su propia especialidad, la regla por código no lo compara.
- `scripts/crear_ejemplo.py` crea una licitación **ficticia** completa. En ella se sembraron siete
  diferencias y salieron esas siete, sin otras. No mide precisión: las reglas y el ejemplo los
  hicimos nosotros.

Limitaciones: la especialidad se reconoce por el nombre del archivo; solo se comparan grados de
hormigón y medidas escritas como texto, no el dibujo ni las posiciones; los requisitos se buscan con
reglas y pueden faltar, así que hay que leer las bases completas. Falta probar con una licitación
real que traiga bases, EETT, itemizado y planos de varias especialidades.

### Diseño nuevo

- Portada, pestaña «Agente» con el recorrido interactivo y estilo suave: superficies claras, vidrio,
  sombras difusas e íconos de línea, con código propio y sin recursos externos. Respeta la opción
  del sistema de reducir movimiento.
- Clave ya puesta: `iniciar.ps1` crea `MI_ENLACE.url`, un acceso directo personal. La clave va tras el
  `#` de la dirección, que no se envía al servidor; queda en ese navegador y se borra de la barra.
  Quien reciba ese enlace puede subir proyectos: no se comparte ni va a git.
- Se quitó el campo de la clave: el sitio la envía solo si se entró por el enlace personal, que el
  iniciador abre al partir. Con el enlace común se ven los resultados, pero no se pueden hacer cambios.

## 2026-12-19 · Búsqueda en Mercado Público y lectura de escaneos

### Búsqueda (`mercado.py`, pestaña «Buscar»)

- El agente baja el listado diario de Mercado Público y deja solo obras de construcción abiertas. Es
  una regla del servidor: una licitación de otro rubro no aparece ni se puede abrir por su código.
- De la obra elegida lee la ficha pública: fechas, organismo, lugar y enlace a los documentos. No
  guarda nombres ni correos de funcionarios.
- **Los documentos no se bajan solos.** El sitio pide un captcha y no se evade: la persona descarga
  y el agente recoge el ZIP de la carpeta `LICITACIONES_DESCARGAS`, espera 45 segundos por si viene
  otra tanda y parte la revisión. Sin esa variable, el ZIP se sube a mano.
- Listado y fichas se guardan seis horas para no repetir pedidos. Ante un rechazo no se insiste.
- Medido el 19-12-2026: 4.104 licitaciones publicadas, 782 obras de construcción abiertas.

### Escaneos (`imagen.py`)

- Una licitación real daba 0 hallazgos: 56 páginas de EETT y 13 láminas venían escaneadas, y el
  itemizado se llamaba «PPTO» con columnas «N° | ITEM». Ahora se leen los tres casos.
- La lectura usa RapidOCR en el mismo servidor; las imágenes no se envían a ningún servicio.
- Los errores de lectura creaban hallazgos falsos (173 al primer intento). Se corrigen solo cuando
  el itemizado u otra lectura del mismo título lo confirma. La cita queda como se leyó y la ficha
  avisa que viene de una imagen.

### Prueba con una licitación real: `3768-26-LP26`, sede social en Quinchao

Del listado al resultado en unos 3 minutos. La descarga se simuló con una copia del ZIP que una
persona bajó antes. 192 partidas y 3 hallazgos, los mismos en seis corridas seguidas y comparados
a ojo con los documentos:

| Hallazgo | EETT | Plano |
|---|---|---|
| Grado del emplantillado | H-5 (pág. 14) | G10 (lám. ARQ.07) |
| Espesor del emplantillado | 5 cm (pág. 3) | 10 cm (lám. ARQ.07) |
| Terciado mueblista | 9 mm (pág. 16) | 12 mm (lám. ARQ.01) |

Limitaciones: es una sola licitación y ningún profesional validó los hallazgos; pueden faltar otros,
porque lo que se lee mal en un plano se deja fuera. No se leen `.rar`, `.kmz` ni `.dwg`. El filtro de
construcción usa el rubro y el nombre: puede dejar fuera una obra con un nombre poco claro.

### Documentos guardados, solo licitaciones reales y segunda prueba

- **Una obra se descarga una sola vez.** Lo que una persona baja queda guardado en
  `data/publicadas/documentos/` y aparece en «Listas para revisar»: con un clic parte la revisión. El
  captcha se mantiene. El tope de 20 MB por descarga es del sitio. Ensayo con Quinchao: unos 2
  minutos y medio desde el clic hasta los 3 hallazgos.
- **Las plataformas muestran solo licitaciones reales.** Los casos ficticios salieron del sitio y la
  portada ya no trae ejemplos inventados. Las pruebas automáticas siguen usando textos inventados,
  que no se ven en el sitio.
- **Segunda licitación real:** `4483-33-LP26`, accesibilidad de una oficina municipal en Tierra
  Amarilla, descargada por una persona. La espera se cortó por un reinicio y el ZIP se asignó a mano.
  24 documentos en 76 segundos, 130 partidas y 0 hallazgos en cinco corridas seguidas.
- Esa obra mostró antes 3 hallazgos **falsos**, revisados en las láminas y corregidos: un texto y una
  cota lejanos leídos como uno solo, y el radier de 7 cm de un pavimento comparado con el de 10 cm de
  las rampas (dos veces). Ahora dos líneas del plano se unen solo si están juntas, y una medida que
  los planos confirman en otro rótulo no se reporta. Eso puede esconder una diferencia entre láminas.
- También se perdían 37 títulos de EETT escritos en la línea siguiente a su número. Ya se leen.
- **Límite:** DeepSeek no es del todo estable. En un caso de ensayo omitió una pareja verdadera en 1
  de 4 corridas.

> Las entradas que siguen, hasta «Segunda pasada sobre la auditoría de Astra», son de otra versión del
> equipo que partió de este mismo código. Se conservan como se escribieron: las rutas
> `src/compatibilizador/` y `tests/compatibilizador/` son las de esa versión, y sus mediciones se
> hicieron en otro computador. Qué quedó de ellas está en «Integración de las dos versiones», al final.

## 2026-12-19 · Revisión del código y ajustes

Revisión completa del código contra lo que afirma la pestaña «Agente». Hecho, cada cambio con sus
pruebas:

- **Textos del diagrama** corregidos donde no calzaban con el código: las reglas no comparan
  cantidades ni unidades; un `.xls` solo se lee si es el itemizado; la cita se busca sin distinguir
  mayúsculas, tildes ni espacios repetidos. Se agregó la vía de «El código compara» a «Descartado».
- **Varias EETT y varios itemizados** (`cruce.py`): antes se usaba el primero por orden alfabético
  y el resto quedaba sin revisar, sin aviso. Ahora las reglas contra el itemizado usan la EETT con
  más títulos y el itemizado con más partidas, todas las EETT se cruzan con los planos, y un aviso
  dice cuáles quedaron fuera.
- **Descartes con registro** (`planos.py`, `paquete.py`): lo que el cruce no informa (lo que otro
  documento explica, lo repetido, las partidas «sin especificación» cuando se leyeron pocos
  títulos) queda en `descartados` de `paquete.json`, con su motivo.
- **Decisiones en el servidor** (`decisiones.py`): aprobar y descartar se guardan en
  `data/decisiones/` y las ve todo el equipo. Leerlas no pide permiso; cambiarlas, sí. Sin
  servidor o sin permiso quedan en el navegador, como antes.
- **Buscar sin clave**: con el enlace común la pestaña «Buscar» no hacía nada. Ahora muestra el
  listado; abrir una obra para revisarla sigue pidiendo el enlace personal.
- **Avisos juntos**: las páginas escaneadas de varios documentos van en un aviso y los archivos de
  formato no admitido en otro, que dice qué hacer con un `.rar`.

### Tiempos

Medido con una licitación real sin escaneos (Rauco, 17 documentos), sin modelo: 2,4 s en total
(recibir 0,4; leer 1,5; cruzar 0,3; armar 0,2), dos corridas. El tiempo de una revisión larga no
está ahí: está en leer páginas escaneadas y en las consultas a DeepSeek. Cambios:

- **Lo ya leído no se lee de nuevo** (`extraccion.py`): el texto de cada documento se guarda por
  su contenido en `data/interim/_leidos/`. Si la misma obra se revisa otra vez, no se repite la
  lectura de imágenes. Un documento con páginas que no se pudieron leer no se guarda.
- **Consultas a DeepSeek a la vez** (`planos.py`): hasta cuatro, y se leen en el orden en que se
  armaron, así el resultado no depende del orden de llegada.
- **Una falla del lector de imágenes ya no bota el documento**: la página queda sin texto, con
  aviso, y el resto se conserva. Antes se perdía el PDF completo.

Subida de Rauco por HTTP con el servidor local y DeepSeek: 10 s, 10 hallazgos verificados y 1
descarte registrado. Lectura propia, no validación profesional: los tres «Malla acma: 10 o 15 cm
en EETT y 4 mm en plano» parecen falsos (separación de la malla contra diámetro del alambre).

### No medido

- El efecto de las dos mejoras de tiempo con escaneos reales: el entorno de esta revisión no tenía
  instalado el lector de imágenes (RapidOCR), así que la lectura de escaneos no se ejecutó.
- `uv run pytest` en el entorno propio del proyecto. Con las dependencias ya instaladas de otro
  entorno: 138 pruebas aprobadas y 1 que no corre sin el lector de imágenes.

### Pendiente

- `iniciar.ps1` busca `cloudflared` en una carpeta de otro proyecto; `cumplimiento.md` cita una
  carpeta que no está en este repositorio.
- Tope acumulado de descompresión por proyecto (hoy es por cada ZIP).
- La hora de Chile está fija en UTC−3.
- Que un descarte de una persona afecte las revisiones siguientes.

## 2026-12-19 · La descarga y la subida son solo manuales

- Decisión del usuario: «la descarga debe ser solo manual». Se eliminó la vigilancia de la carpeta
  de descargas (`LICITACIONES_DESCARGAS`, la espera de 45 segundos y la lectura de archivos
  `Licitaciones_*.zip`). El sitio ya no mira ninguna carpeta del computador.
- Recorrido ahora: buscar la obra, abrir sus documentos en Mercado Público, responder el captcha,
  descargar el ZIP y subirlo en la misma pantalla. Lo subido queda guardado y la próxima vez la
  revisión parte con un clic.
- Lo que más arriba en esta bitácora describe la recogida automática ya no aplica.
- Límite: la pantalla recibe un ZIP por obra. Si Mercado Público entrega los documentos en más de
  una tanda de 20 MB, hay que juntarlos en un solo ZIP antes de subirlos.

## 2026-12-19 · Escaneos con tarjeta gráfica, y `.rar`, `.7z` y `.kmz`

Prueba con una licitación real casi toda escaneada: sede social San Luis de Lin Lin (Quinchao),
`3768-26-LP26`. 56 páginas de EETT y 13 láminas, todas imagen.

- **Lectura de escaneos con tarjeta gráfica** (`imagen.py`). En Windows se usa
  `onnxruntime-directml` en vez de `onnxruntime`; en otros sistemas sigue el de procesador. Si no
  hay tarjeta o falla al partir, lee en el procesador. `LICITACIONES_SIN_GPU=1` la apaga.

  | Lectura | Segundos por página | n | Texto |
  |---|---|---|---|
  | Procesador (16 núcleos) | 2,13 | 6 páginas de las EETT | referencia |
  | Tarjeta gráfica (RTX 3060, DirectML) | 0,70 | las mismas 6 | parecido 0,9995 con la referencia |

  La revisión completa (72 páginas escaneadas) pasó de más de 7 minutos, cuando se detuvo con 30
  de 56 páginas de las EETT leídas, a unos 80 segundos. La segunda vez, con lo leído ya guardado,
  10 segundos. Son una corrida de cada una, no un promedio.
- **Qué se revisó de otros proyectos**: se usaron Windows OCR a 200 dpi y PP-StructureV3 en
  tarjeta gráfica (7,5 a 16,5 s por página). Aquí se mantiene RapidOCR: usa los modelos de
  PaddleOCR, entrega la caja de cada renglón (necesaria para el recorte) y su entorno es liviano.
  No se comparó la calidad entre motores con estos documentos.
- **Comprimidos** (`recepcion.py`): un `.kmz` se abre como ZIP y su ubicación (`.kml`) se lee como
  texto. Un `.rar` o `.7z` se abre con `bsdtar`, que viene con Windows 10 y 11, macOS y casi todo
  Linux; antes de extraer se listan nombres y tamaños, con los mismos topes que un ZIP. Si el
  servidor no lo tiene, un aviso pide subirlo como ZIP.
- **Rutas largas**: las carpetas de lo extraído ahora tienen nombre corto. Con un `.rar` dentro
  de un ZIP dentro de otro, Windows no encontraba los archivos y la revisión fallaba.
- **Resultado en Lin Lin**: 10 documentos, 3 hallazgos verificados (hormigón de emplantillado H-5
  contra G10, emplantillado de 5 contra 10 cm, terciado mueblista de 9 mm), 7 descartes con motivo.
  Son los mismos tres que entregaba la versión anterior. No tienen validación profesional.

### Límites

- El `.rar` grande de esa obra trae un plano de AutoCAD (`.dwg`), que no se lee: hay que
  exportarlo a PDF. El aviso lo dice.
- El `.kmz` de esa obra no es un `.kmz` real (212 bytes de metadatos de macOS): queda con aviso.
  La lectura de `.kmz` y `.kml` está cubierta solo por pruebas con archivos armados.
- La versión de ONNX Runtime con tarjeta gráfica es más antigua (1.24.4) que la de procesador
  (1.32.0). No se midió en un equipo sin tarjeta gráfica dedicada.

## 2026-12-19 · Fusión en el repositorio y prueba del flujo completo

- **Fusión**: la aplicación dejó de ser una carpeta aparte. Ahora es `src/compatibilizador/`, con el
  sitio en `web/`, las pruebas en `tests/compatibilizador/` y un solo `pyproject.toml`. Se retiró
  la app de demostración anterior (`licitaciones_mpub/demo`), que hacía lo mismo. Los módulos por
  tracks siguen en `src/licitaciones_mpub/`.
- **Flujo completo por HTTP** con el servidor local: búsqueda, subida, revisión, cada cita buscada
  de nuevo en el texto leído de su página, recortes, decisiones e índice.

  | Licitación | Documentos | Páginas | Hallazgos | Citas literales en su página | Tiempo |
  |---|---|---|---|---|---|
  | Los Bosques | 14 | 109 | 11 | 20 de 22 | 27 s |
  | Rauco | 32 | 146 | 7 | 13 de 13 | 17 s |
  | Rauco, segunda descarga | 32 | 146 | 7 | 13 de 13 | 5 s |
  | Lin Lin, sin planos | 9 | 95 | 0 | — | 2 s |
  | Lin Lin, solo planos | 1 | 13 | 0 | — | 4 s |
  | Lin Lin, con planos | 10 | 108 | 3 | 6 de 6 | 85 s, sin nada guardado |

  Una corrida de cada una; varias reutilizan lo ya leído, así que los tiempos no son comparables
  entre filas. Las 2 citas de Los Bosques que la prueba no encontró son del itemizado en `.xls`,
  que la prueba no sabe leer: no se comprobaron por esta vía.
- **Disco lleno**: la sexta subida cortó la conexión porque el disco quedó sin espacio. Ahora el
  servidor responde «no queda espacio en el disco del servidor».

### Observado y pendiente

- **Resultado no estable en Rauco**: antes de instalar el lector de imágenes dio 10 hallazgos, y
  con él, 7 (desaparecieron los tres de «malla acma», que parecían falsos). Entre las dos descargas
  del mismo día, los hallazgos fueron los mismos y los descartes pasaron de 0 a 1. No se midió la
  estabilidad con varias corridas.
- **Lin Lin sin planos da 0 hallazgos** y ningún aviso de revisión incompleta: no se comprobó a
  mano que las EETT y el itemizado calcen.
- Un `.dwg` sigue sin leerse; hace falta un conversor externo.
- La lista «Revisiones de esta sesión» sigue mostrando proyectos que ya se borraron del disco.

## Perfil de tiempos de la revisión completa (19-12-2026)

Se midió en frío (sin nada leído antes), una corrida por licitación, con tarjeta gráfica.

| Etapa | Lin Lin con planos (72 pág. escaneadas) | Los Bosques (6) | Rauco (15) |
|---|---|---|---|
| Recibir y descomprimir | 0,5 s | 0,5 s | 0,5 s |
| Leer documentos | 77,4 s (92 %) | 15,7 s (60 %) | 14,5 s (77 %) |
| Cruzar (consultas a DeepSeek) | 5,3 s | 7,5 s | 2,9 s |
| Verificar citas y recortes | 0,5 s | 2,3 s | 0,9 s |
| Total | 83,6 s | 26,0 s | 18,9 s |

- Casi todo es leer páginas escaneadas. Dentro del lector (Lin Lin, 69,5 s): reconocer el texto
  43,7 s (6.360 cajas), detectarlo 16,5 s, orientarlo 6,8 s; dibujar las páginas, 5,3 s.
- Aplicado: el cruce entre láminas corre a la vez que el de las EETT (mismas consultas, mismo
  orden al unir). Cruzar bajó de 7,5 a 4,5 s en Los Bosques y de 5,3 a 3,4 s en Lin Lin (n = 1).
- Descartado, lotes de 16 en el reconocimiento: 28 % menos en el lector aislado, pero cambia 1 de
  1.071 textos y, de punta a punta, solo bajó Lin Lin de 80,4 a 72,7 s y cambió un hallazgo.
- Descartado, quitar el paso de orientación: cambia 37 de 1.071 textos.
- Descartado, dos lectores a la vez en la tarjeta gráfica: el proceso se quedó colgado.
- No probado: saltar trozos en blanco de las láminas (ahorro medido posible: 1 s de 77) y abrir
  cada PDF una sola vez al recortar (2 s en Los Bosques).
- Rauco no es estable entre corridas idénticas: dio 6, 7 y 10 hallazgos. Cambian los que vienen
  del emparejamiento del modelo. Sigue pendiente medirlo y fijarlo.

## Estabilidad de los hallazgos del modelo (19-12-2026)

- La lectura es estable: Rauco leído tres veces desde cero dio el mismo texto en sus 146 páginas
  (15 de imagen). Lo que variaba era el emparejamiento del modelo.
- Rauco, 5 cruces seguidos con el mismo texto: 4, 7, 4, 4, 4 hallazgos del modelo. Los tres que
  entraban y salían eran falsos: «radier de 15 cm, con armadura de malla Acma» contra «MALLA ACMA
  e:4mm»; la medida es del radier.
- Filtro nuevo por código (`_medida_de_otro`): se descarta, con su motivo, cuando en las EETT el
  elemento del rótulo aparece solo después de la medida y tras un «con». Después: Rauco 4, 4, 4,
  4, 4; Lin Lin 3, 3, 3, 3, 3; Los Bosques 6, 6, 6, 5, 5 (n = 5 cruces cada una).
- Pendiente: en Los Bosques «Puerta: 1 MT en EETT y 210cm en plano» sale 3 de 5 veces.

## Integración de extraccion/documentos (19-12-2026)

- Se integró en `master` la rama `extraccion/documentos` (3 commits del equipo): rescata tablas con
  bordes que la búsqueda normal omite, separa filas fundidas de los presupuestos y lee desde
  `adjuntos/`. Solo toca los módulos por tracks; la aplicación no usa ese código.
- Sin conflictos. Tras integrar: 274 pruebas pasan, estilo y chequeo de rutas en verde.
- Las 2 pruebas de extracción que fallaban el mismo día pasan en `master` con y sin la rama:
  fallaron con 1,5 GB de RAM libre y el disco lleno. La causa es una inferencia, no se reprodujo.

## Lector de tablas de PDF: no se conecta a la aplicación (19-12-2026)

- Se midió si el lector de tablas de los tracks (`licitaciones_mpub.extraccion.tablas_pdf`)
  aportaría algo. Serviría solo si un itemizado llega únicamente como PDF con texto.
- En las 3 licitaciones de ejemplo (Los Bosques, Rauco, Lin Lin) el itemizado viene en Excel y la
  aplicación ya lo lee. El único presupuesto en PDF (Rauco, 3 páginas) es un escaneo sin texto: el
  lector de tablas saca 0 tablas de él.
- Decisión: no conectarlo. Sumaría una dependencia entre la aplicación y los tracks sin cambiar
  ningún resultado. Se reabre si aparece una licitación con itemizado solo en PDF con texto.

## Auditoría externa de Astra (19-12-2026)

Se pidió a Astra (gpt-6.3-astra, esfuerzo alto, 167 s) una auditoría crítica de
`src/compatibilizador`. Recibió el código, `docs/cumplimiento.md`, `docs/modulos.md` y las últimas
entradas de esta bitácora; no recibió documentos de licitaciones, el sitio ni las pruebas. No
ejecutó nada: sus casos son deducidos del código. Cada punto se revisó contra el código; la
respuesta es una hipótesis, no una medición.

| Id | Qué dice | Revisión contra el código | Estado |
|---|---|---|---|
| A01 | El campo `elemento` del modelo entra al título del hallazgo | Confirmado en `planos.leer_parejas` y `_candidato` | Por corregir |
| A02 | Se comparan atributos distintos (ancho con alto): `NO_DISTINGUEN` los ignora | Confirmado; calza con «Puerta: 1 MT y 210 cm» | Por corregir |
| A03 | La regla R2 no convierte unidades: 10 cm contra 100 mm da hallazgo | Confirmado: `reglas.medidas` solo unifica nombres de unidad | Por corregir |
| A04 | `ajustar_escaneo` deja que el itemizado elija la lectura de las EETT | Confirmado; es una decisión documentada para escaneos | Riesgo aceptado, por decidir |
| A05 | `paquete.ubicar` toma la primera coincidencia, incluso dentro de otra cifra | Confirmado: usa `find` sin límites | Por corregir |
| A06 | Una mala lectura del escaneo queda como verificada | Cierto por diseño; la cita lleva `de_imagen` y su recorte | Se declara |
| A07 | La regla R4 puede afirmar ausencias con un itemizado mal leído | Plausible; solo R3 se inhibe con lectura incompleta | Pendiente |
| A08 | Si el grado coincide, no se mira la dimensión (ruta sin modelo) | Confirmado en `_comparar` y `cruzar_por_nombre` | Pendiente |
| A09 | En instalaciones se descarta por una medida de otro elemento de la lámina | Confirmado; es una regla deliberada contra falsos | Riesgo aceptado |
| A10 | La subida se asocia a la ficha en espera sin comprobar el código | Confirmado en `servidor.do_POST` | Por corregir |
| A11 | Los resultados se leen sin clave | Cierto y deliberado: solo se protege escribir | Se declara |
| A12 | Los topes de descompresión no son acumulados | Confirmado; ya estaba pendiente | Pendiente |
| A13 | Una línea citada con RUT no se tapa | Confirmado en `_tapar_personas` | Por corregir |

De los 19 puntos de gravedad media y 5 de baja no se revisó ninguno todavía. Tampoco se corrigieron
las frases de los documentos que Astra considera excesivas («sin cita literal verificada…»,
«DeepSeek solo empareja», «nada se quita en silencio»).

## Arreglos tras la auditoría de Astra (19-12-2026)

| Id | Arreglo | Dónde | Prueba |
|---|---|---|---|
| A01 | El nombre de elemento que da el modelo solo se usa si todas sus palabras están en los textos emparejados; si no, el título lleva el número de partida | `planos._viene_de`, `leer_parejas` | `test_el_titulo_no_lleva_texto_que_el_modelo_invente` |
| A02 | No se comparan largos cuando cada texto nombra un atributo distinto (ancho con alto) | `planos._otro_atributo`, `_difiere`, `_comparar` | `test_no_se_comparan_atributos_distintos` |
| A03 | EETT contra itemizado compara los largos en milímetros | `reglas.magnitudes` | `test_la_misma_medida_en_otra_unidad_no_se_marca` |
| A05 | La cita se ubica donde aparece entera, no dentro de otra cifra | `paquete.ubicar`, `_entera` | `test_la_cita_se_ubica_donde_aparece_entera` |
| A10 | La subida nombra su obra y el servidor la compara con la que está en espera (409 si no calza) | `servidor.do_POST`, `web/buscar.js` | `test_del_listado_a_la_revision_subiendo_el_zip_a_mano` |
| A13 | En la línea citada se tapa solo el RUT | `paquete._zonas_del_rut` | `test_el_recorte_tapa_el_rut_de_la_linea_citada` |

- Después: 284 pruebas pasan (161 de la aplicación), estilo en verde.
- Hallazgos del modelo en 5 cruces por licitación: Rauco 4, 3, 4, 4, 4 (uno de los dos
  «estabilizado compactado», que son el mismo hallazgo en dos líneas, faltó una vez); Lin Lin 3, 3,
  3, 3, 3; Los Bosques 5, 5, 5, 5, 5. «Puerta: 1 MT y 210 cm» ya no aparece.
- Flujo por HTTP, una corrida: Los Bosques 11 hallazgos, 22 de 22 citas literales en su página;
  Rauco 7 hallazgos, 13 de 13. Lin Lin no se repitió por HTTP en esta pasada.
- Siguen abiertos de la auditoría: A04, A07, A08, A09, A12, los 19 puntos medios y los 5 bajos.

## Segunda pasada sobre la auditoría de Astra (19-12-2026)

Corregido, cada punto con su prueba:

| Id | Arreglo |
|---|---|
| A08 | Grado y dimensión se comparan por separado: que el grado coincida ya no tapa otro espesor |
| A12 | Tope de descompresión del proyecto entero (cuatro veces el de un comprimido) |
| M01 | Una página con apenas un pie de página sobre una imagen que la cubre se lee como escaneo |
| M02 | Las páginas escaneadas donde no se encontró texto se avisan aparte |
| M06 | «Inicio de recepción de ofertas» ya no se toma como cierre |
| M07 | La causal se asocia al requisito solo si va en la misma oración o en la siguiente |
| M09 | Una pareja del modelo sin lista de fragmentos no cuenta como respondida |
| M13 | Se avisan los comprimidos que quedaron sin abrir, y los avisos de recepción van al paquete |
| M15 | Si falla dibujar una página, el documento se conserva |
| M16 | Lo leído se guarda con la versión del lector; lo anterior no se reutiliza |
| M05 | El Excel de oferta dice cuántas partidas no están sumadas por faltar cantidad o precio |
| Baja | `.PDF` en mayúsculas también lleva recorte; sin EETT se conservan los avisos del itemizado |

No corregido, con su motivo:

- M17 (leer candidatos solo del módulo de cruce): tres pruebas muestran que leer de varios módulos
  es un comportamiento buscado. Se revirtió.
- M08 (planos de especialidades por nombre de archivo): un certificado de factibilidad sanitaria
  pasaría por lámina; el riesgo de falsos supera lo que aporta.
- M10 (identidad del hallazgo): cambiar los identificadores deja huérfanas las decisiones guardadas.
- Hora de Chile con zona horaria: hace falta el paquete `tzdata` en Windows, que no es dependencia.
- A04, A07, A09 y M03, M04, M11, M12, M14, M18, M19: sin tocar; A04 y A09 son reglas deliberadas.
- A06 y A11 se declaran en `docs/cumplimiento.md` y no cambian.

Verificación: 293 pruebas pasan (170 de la aplicación). Flujo por HTTP con la lectura hecha de
nuevo, una corrida: Los Bosques 11 hallazgos (22 de 22 citas literales), Rauco 7 (13 de 13),
Lin Lin con planos 3 (6 de 6). Son los mismos hallazgos que antes de estos cambios.

## 2026-12-19 · Descarga más rápida y ocho mejoras

### Descarga de más de 20 MB

- El tope es del sitio. El marcador (`web/marcador.js`) marca solo lo que sirve para el cruce, en tandas
  bajo el tope; la persona resuelve el captcha y descarga. **Probado solo en una página simulada.**
- El agente lee cada tanda mientras llega la siguiente, avisa qué falta y guarda la lectura de los
  documentos públicos: otra revisión no los lee de nuevo. Un archivo de más de 20 MB no tiene solución.

### Mejoras

1. **Se cruzan todas las EETT y todos los itemizados.** Antes solo el primero de cada uno. Una partida
   falta solo si no está en ningún documento comparado. Se avisa lo repetido y lo que no se comparó.
   También se leen todas las bases, no solo la primera.
2. **Los descartes quedan con su motivo** en `paquete.json` y en «Documentos leídos». Son las parejas del
   modelo con valores distintos que el código desechó; las de valores iguales no se listan.
3. **Las decisiones viven en el servidor** (`data/decisiones.json`), atadas a la evidencia: valen para
   todo el equipo y para otra revisión de los mismos documentos. Lo guardado antes en un navegador se
   sube solo al abrir ese proyecto. No se guarda quién decidió.
4. **Acceso público.** Los resultados siguen abiertos a propósito y el README lo dice. Las subidas en
   curso y la espera de documentos ya no se ven con el enlace común.
5. **El tope de 500 MB y 2.000 archivos es por proyecto**, sumando tandas y ZIP anidados.
6. `iniciar.ps1` ya no busca en la carpeta de un computador: usa el PATH o `CLOUDFLARED` en `.env`.
   En esta bitácora, `compatibilizador/` es esta carpeta vista desde la raíz del repositorio.
7. **La hora de Chile** sigue el horario de invierno y de verano (`zoneinfo`, con `tzdata`).
8. **Pruebas:** 152 de Python, con más casos de condiciones, y 7 de JavaScript (`node --test`).

### Comprobado con `3768-26-LP26`

Los mismos 3 hallazgos en cuatro revisiones, y entre 6 y 11 descartes en cada una, porque DeepSeek no
empareja siempre igual. Esa licitación trae una sola EETT y un solo itemizado: el cruce de varios se
probó solo con textos inventados. Falta una licitación real con especialidades separadas.

Corrección: las «192 partidas» de esta licitación, anotadas más arriba, son 192 filas del itemizado:
149 partidas por cotizar y 43 títulos.

## 2026-12-19 · Integración de las dos versiones

Dos partes del equipo siguieron por separado desde el mismo punto. Se unieron comparando cada archivo
con el origen común.

| Tema | Qué quedó |
|---|---|
| Menos hallazgos falsos | De la otra versión: no compara ancho con alto, convierte unidades (10 cm y 100 mm), descarta la medida que es de otro elemento y no usa nombres que el modelo invente |
| Cita y RUT | De la otra versión: la cita se ubica entera, y en la línea citada se tapa el RUT |
| `.rar`, `.7z`, `.kmz` | De la otra versión. El marcador ahora también elige `.rar` y `.7z` |
| Tiempos | De la otra versión: consultas a DeepSeek a la vez y lectura guardada de todo documento. Se mantiene leer cada tanda mientras llega la siguiente |
| Varias EETT e itemizados | De esta: se cruzan todos, no solo el más completo |
| Decisiones | De esta: atadas a la evidencia, valen para otra revisión de los mismos documentos |
| Tope al descomprimir | De esta: 500 MB y 2.000 archivos por proyecto, ahora también con `.rar` y `.7z` |
| Buscar sin permiso | De la otra versión. Las obras que ya descargó el equipo no se muestran, y tras una falla del sitio nadie vuelve a pedir el listado por un minuto |
| Recoger descargas | De esta: si se indica la carpeta, el agente las recoge. La otra versión lo había quitado; su subida a mano, que nombra la obra, también queda |

No se trajo mover la aplicación a la raíz del repositorio: cambiaría las rutas del sitio en marcha.
De los módulos por tracks se actualizaron el cruce con planos (T07) y el lector de tablas (T03).

### Corregido al integrar

- **La tarjeta gráfica podía quedar sin usarse, sin aviso.** PyMuPDF instala `onnxruntime` en la misma
  carpeta que `onnxruntime-directml` y gana uno al azar. `pyproject.toml` deja solo uno en Windows.
- Si el `tar` de Git está primero en el PATH, los `.rar` no se abrían: se busca el de Windows.

### Medido con las dos licitaciones reales, sin nada leído antes (una corrida de cada una)

| Lectura | `3768-26-LP26`, 72 páginas escaneadas | `4483-33-LP26`, 10 |
|---|---|---|
| Solo procesador (Ryzen 5 7600) | 188 s | 52 s |
| RTX 3050 por DirectML | 416 s | 139 s |
| Segunda revisión, ya leído | 3 a 4 s | 3 s |

En este computador la tarjeta no ayuda: otro programa ocupaba unos 7 de sus 8 GB. Por eso aquí se usa
`LICITACIONES_SIN_GPU=1`. No se midió con la tarjeta libre. El texto leído es el mismo, salvo 3
caracteres de 123.711 en las EETT.

Los hallazgos no cambiaron: los mismos 3 en la primera y 0 en la segunda, en seis revisiones de cada una.
Los descartes variaron de 6 a 9 y de 0 a 2, porque DeepSeek no empareja siempre igual.

### Sin comprobar

- Los `.rar` con un archivo grande real: solo el de actas de `3768-26-LP26`.
- Los Bosques y Rauco, que midió la otra versión: sus documentos no están en este computador.
- Siguen abiertos los puntos de la auditoría que la otra versión dejó sin corregir.

## 2026-12-19 · Permiso en otro navegador y varios proyectos en fila

- Una persona no podía subir: había entrado con el enlace común, que solo deja mirar, y el aviso no
  decía de dónde sacar el otro. «Proyectos» trae ahora «Copiar enlace con permiso». Lo ve solo quien ya
  tiene permiso, y el servidor lo entrega solo a su propio computador. La protección no cambió.
- Se aceptan varios ZIP a la vez. Cada uno es un proyecto aparte y se revisan de a uno, en orden, con
  hasta 10 en espera. Antes el segundo se rechazaba. Las partes de un mismo proyecto van en un solo ZIP.
- Comprobado con dos licitaciones reales subidas juntas desde el formulario, en la dirección local. Por
  el enlace público se comprobó el permiso, no una subida. La fila vive en memoria: si el servidor se
  reinicia, lo que esperaba hay que subirlo de nuevo.

## 2026-12-19 · Subida abierta con el enlace común

- Decisión del equipo, sabiendo el riesgo: cualquiera con el enlace común puede subir proyectos. Se activa
  con `LICITACIONES_SUBIDA_ABIERTA=1`; en el código viene cerrada. Para cerrarla se borra esa línea de
  `.env` y se reinicia el servidor.
- Topes para quien sube sin permiso: 20 por hora entre todos y 10 GB libres en disco. Al equipo no le aplican.
- Decidir y abrir obras de Mercado Público siguen protegidos. El avance de lo subido sin permiso lo ven
  todos; el de lo que sube el equipo, no.
- Comprobado por el enlace público y sin clave: un ZIP real de 16 MB entró en 2,4 s y se revisó; decidir
  respondió 401.

## 2026-12-19 · Itemizados con varias hojas

- El Centro Cultural de Contulmo, subido por una persona, dio 269 hallazgos y casi todos eran falsos. El
  Excel trae dos hojas: la de obras civiles no se leía, porque «DESCRIPCIÓN» cubre el número y el nombre, y
  la de electricidad se comparaba con las EETT de arquitectura.
- Ahora se reconoce la numeración sin rótulo, cada hoja se compara por separado y, con diez partidas o
  más, las que no calzan con las EETT dan un aviso y no un hallazgo por partida. «(incluido en…)» no
  cuenta como parte del nombre.
- Rauco, Quinchao y Tierra Amarilla dan los mismos hallazgos que antes: 7, 3 y 0.
- Los hallazgos de Contulmo no los ha revisado un profesional.

## 2026-12-19 · Presentación según la rúbrica

- La rúbrica de presentación pide 5 minutos y 3 de preguntas, y no evalúa el modelo de negocios. Las láminas y
  las respuestas quedaron en `laminas.pdf` y `presentacion.md`.
- El recorrido de la demostración se probó dos veces seguidas en una copia local: subir, aprobar, descartar y
  descargar el Excel. Las decisiones se recuerdan al subir otra vez los mismos documentos: entre un ensayo y
  otro hay que usar «Volver a «por revisar»».
- Pendiente: conciliar lo construido en el evento con la declaración del equipo y validar los hallazgos con un
  profesional.

## 2026-12-19 · Decidir con el enlace común y resultado repetible

- Quien entra con el enlace común ya puede aprobar, descartar y deshacer. Lo suyo queda en su navegador: no
  cambia lo del equipo ni lo ve otra persona, y no se sube si después entra con permiso. El servidor sigue
  pidiendo permiso para guardar decisiones. Probado en una copia, con dos subidas y una segunda persona.
- Una revisión nueva de Rauco dio 6 hallazgos y no 7. En seis corridas seguidas, Rauco dio 7 en cinco y 6 en una;
  Lin Lin dio 3 en todas. La causa es la IA, que aun con temperatura 0 no siempre empareja igual.
- Ahora cada respuesta completa se guarda en `data/interim/_respuestas`, según la pregunta exacta. Las
  incompletas se vuelven a pedir. Esto hace repetible el resultado, no más correcto.
