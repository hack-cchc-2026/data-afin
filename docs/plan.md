# Plan del proyecto

Plan único y cola de trabajo. Los identificadores (`T00`…) son estables: no se renumeran.
Estados: `pendiente`, `en curso`, `hecho`, `descartado` (con motivo).

**Avance: 1 de 14 tracks hechos (7 %).** Actualizado: 2026-12-19.

## Objetivo

Apoyar a una constructora que participa en licitaciones públicas de construcción en Mercado Público,
frente a dos riesgos: perder la licitación por incumplir un requisito administrativo o técnico, y
ganarla pero perder dinero por inconsistencias entre documentos que generan sobrecostos en la obra.

**Restricción dura:** cada hallazgo va respaldado por una cita verificable del documento original
(documento, página y texto literal). Un hallazgo sin cita localizable se descarta.

Origen: requisitos entregados por el usuario el 2026-12-19.

## Contexto: Hack CChC 2026

El proyecto se presenta al Hack CChC 2026 (18 al 20 de diciembre de 2026, Track 01), como
«Agente Compatibilizador de Proyectos». Entrega: domingo 20 a las 14:00, según la propuesta del
equipo. Documentos del equipo en `docs/hack-cchc-2026/` (entregados por el usuario el 2026-12-19).

El alcance es la suma de los dos orígenes: las ocho funcionalidades de los requisitos y el agente
compatibilizador de la guía. No se quita nada; se ordena por lo que la demo necesita primero.

### Cómo calzan las etapas de la guía con los tracks

| Etapa de la guía | Track que la cubre | Diferencia a resolver |
|---|---|---|
| 1. Ingesta e inventario | T01 (registro de adjuntos) y T03 | Falta el tipo de documento, la especialidad y el índice de láminas |
| 2. Extracción de EETT, cuadros de planos e itemizado | T03 y T06 | Los cuadros de planos (puertas, ventanas, terminaciones) no estaban en el alcance de T06 |
| 3 a 5. Normalización, emparejamiento y reglas | T07 | T07 cruzaba solo especificaciones con presupuesto; la guía cruza EETT, planos, itemizado y presupuesto, con un catálogo de 10 tipos (los 6 primeros para el evento) |
| 6. Razonamiento con IA | T13, T07 y T10 | — |
| Verificación de evidencia | T04 | — |
| 7. Revisión humana, exportación | T12 | Ver H1 y H2 |

### Cola que agrega la guía (sin track asignado todavía)

| ID | Qué | Origen | Estado |
|---|---|---|---|
| H1 | Interfaz de revisión: cargar proyecto, bandeja de hallazgos y detalle con la evidencia resaltada lado a lado (la guía propone Streamlit, que no está en el entorno) | Guía, paso 9 | pendiente |
| H2 | Aprendizaje por correcciones: descartar un hallazgo con motivo crea una regla del proyecto y no se vuelve a levantar | Guía, paso 10 | pendiente |
| H3 | Set sembrado (15 a 20 errores introducidos a propósito, declarados) y script de métricas: exhaustividad, precisión, evidencia verificada, tiempo y costo | Guía, 3.3 y paso 12 | pendiente |
| H4 | Foro de preguntas de la licitación como respuesta correcta: inconsistencias que ya detectaron los oferentes | Guía, 3.1 | pendiente |
| H5 | Elegir 2 o 3 licitaciones de edificación mediana, cerradas o adjudicadas, con planos en PDF vectorial, y bajar sus adjuntos a mano | Guía, 3.1 y paso 0 | pendiente (es D4) |

### Orden para la demo

Lo primero es una revisión de punta a punta sobre una licitación real, aunque sea tosca:
H5 → T03 → T04 → T13 → T06 → T07 → T10 → H1 → H3. Después, lo que no es de la guía pero sí de
los requisitos: T05, T08, T09, T02, T11, T12, H2 y H4. La guía indica qué no recortar nunca: la
verificación de evidencia (T04) y la pantalla de detalle (H1).

Para el evento, la decisión D7 deja de bloquear: la guía pide 2 o 3 licitaciones bajadas a mano,
no la descarga diaria de todas. El captcha no se evade.

### Replan del sábado 19-12-2026: primero la demo web

Pedido del usuario (2026-12-19, 10:30): «tenemos que replanificar. lo inicial es el deseable
final. pero la idea es partir ganando esta competencia. Debemos subir esto a una app web. Puede
ser un mockup con datos reales y en paralelo trabajamos la version de verdad?». Antes: «debemos
ganar la competencia», «optimiza todo el pipeline. va a correr en un servidor web» y «nunca uses
rutas locales».

**Qué se evalúa** (relectura completa de la ficha, la propuesta y la guía; las Bases Generales
v3 y sus anexos no están en el repositorio, solo citadas):

| Etapa | Criterio | Peso |
|---|---|---|
| Preselección | Avance construido durante el evento (commits con horario, demo en vivo con licitación real) | 30% |
| Preselección | Pertinencia frente al desafío | 25% |
| Preselección | Calidad de las decisiones técnicas (reglas + IA, verificación de citas, métricas honestas) | 25% |
| Preselección | Valor de uso (las 5 preguntas, pantalla de detalle, descartar y que aprenda) | 20% |
| Final | Demostración funcional | 30% |

Lo que se juzga es el **compatibilizador** (cruce entre EETT, planos, itemizado y presupuesto),
no el monitoreo ni la descarga de licitaciones. La guía dice qué no recortar nunca: la
verificación de evidencia y la pantalla de detalle. Admite resultados precalculados y video de
respaldo como plan B.

**Decisión de diseño: una sola app, dos carriles.**

- **Carril A, demo web (prioridad 1).** App web con tres pantallas: proyecto e inventario,
  bandeja de hallazgos, detalle con la evidencia lado a lado y resaltada, más aprobar, descartar
  con motivo y exportar. Lee un **paquete de resultados** ya calculado (documentos, páginas,
  hallazgos con sus citas) de la licitación real `2732-46-LP26`.
- **Carril B, pipeline real (en paralelo).** Partidas de las EETT, itemizado, normalización,
  emparejamiento, reglas 1 a 6, razonamiento con IA y verificación literal de citas. Escribe el
  mismo paquete de resultados, así que reemplaza al precalculado sin tocar la app.

**Límite del «mockup»** (interpretación mía, a confirmar): lo simulado puede ser la ejecución en
vivo, nunca los hallazgos. Todo hallazgo que se muestre sale de los documentos reales y pasa la
verificación literal de su cita; los errores sembrados se rotulan como sembrados. Mostrar
hallazgos inventados como reales no se hace: arriesga la descalificación y contradice la regla
central del proyecto.

**Orden de trabajo hasta la entrega** (según la propuesta, domingo 20-12 a las 14:00):

| # | Qué | Carril | Estado |
|---|---|---|---|
| R1 | Contrato del paquete de resultados (JSON) | A y B | en curso (T14) |
| R2 | App web con las tres pantallas sobre el paquete | A | en curso (T14) |
| R3 | Primeros hallazgos reales verificados de `2732-46-LP26` (EETT, planos, bases) | B | hecho: 8 verificados (6 de revisión asistida, 2 de reglas), ver `docs/tracks/T14.md` |
| R4 | Publicar la app en un servidor | A | Cloudflare Pages (usuario, 19-12: «puede ser cloud de cloudflare o heroku»); Heroku queda para cuando el pipeline corra en servidor |
| R5 | Itemizado: leer `Anexo_Economico.xls` (hoy T03 no lee Office antiguo) | B | hecho en T07 (`cruce/itemizado.py`, con `xlrd`) |
| R6 | Reglas 1 a 6 y verificador de citas (T04, T06, T07) | B | en curso: tipos 1 a 4 entre EETT e itemizado en T07; faltan 5, 6 y el cruce con planos |
| R7 | Set sembrado y métricas (H3) | B | pendiente |
| R8 | Descartar con motivo y que no reaparezca (H2) | A y B | pendiente |
| R9 | Video de respaldo y láminas | — | del equipo |

Queda después del evento, como «deseable final»: monitoreo, plazos, prelación, riesgo y el resto
de los requisitos iniciales (T02, T05, T08, T09, T11, T12).

**Dónde se va el tiempo de la extracción** (medido el 19-12-2026 sobre `2732-46-LP26`, 15
archivos uno a la vez, 222 s en total):

| Archivo | Páginas | Tablas halladas | Segundos |
|---|---|---|---|
| Planos de arquitectura | 5 | 0 | 84,9 |
| Planos de arquitectura (archivo repetido) | 5 | 0 | 86,9 |
| Planos de cálculo | 4 | 0 | 34,4 |
| Plano ruta accesible | 1 | 0 | 7,0 |
| EETT | 49 | 2 | 3,5 |
| Bases administrativas | 34 | 15 | 2,2 |
| Los otros 9 | 15 | 35 | 3,1 |

El 96% del tiempo (213 de 222 s) se va en buscar tablas en 15 páginas de planos, donde no
encontró ninguna. Mejoras propuestas para T03, sin cambiar resultados: no extraer dos veces un
archivo con el mismo sha256 (ahorra 87 s aquí) y no repetir lo ya extraído si el archivo no
cambió (una segunda corrida sería casi instantánea). A evaluar con su dueño: saltar la búsqueda
de tablas en páginas con miles de trazos, donde los cuadros habrá que leerlos de otra forma. La
búsqueda usa hasta 8 procesos de unos 400 MB cada uno: con otra extracción corriendo a la vez,
dos pruebas de T03 fallaron por falta de memoria, y pasaron al repetirlas solas. En un servidor
hay que fijar el número de procesos según su memoria.

Riesgos abiertos: no se sabe qué declaró el equipo como estado inicial (la guía advierte que
trabajar sobre algo no declarado deja fuera de competencia); la app publicada necesita control de
acceso; los cajetines de los planos traen nombres y RUT que no deben mostrarse.

## Tracks, ramas y dependencias

Una rama por track. El tamaño (S, M, L) es una estimación gruesa, no una medición.

| ID | Rama | Qué entrega | Depende de | Tamaño | Estado |
|---|---|---|---|---|---|
| T00 | `base/contratos` | Modelos de datos comunes (licitación, documento, página, cita, hallazgo), configuración, raíz de datos y esqueleto de paquetes | — | S | hecho |
| T01 | `ingesta/ficha-y-adjuntos` | Scraper en dos pasos: primero baja el listado de licitaciones publicadas; luego, por cada licitación, su ficha y todos sus documentos a `data/raw/` | T00 | M | en curso, integrado parcial |
| T02 | `monitoreo/licitaciones-nuevas` | Detecta licitaciones nuevas de construcción de forma incremental | T01 | M | pendiente |
| T03 | `extraccion/documentos` | PDF, Word y Excel a texto por página y tablas, con posición para poder citar | T00 | L | en curso, integrado parcial |
| T04 | `citas/verificador` | Comprueba que el texto citado existe en el documento y la página indicados | T03 | S | pendiente |
| T05 | `analisis/bases-administrativas` | Requisitos obligatorios y causales de inadmisibilidad | T03, T04, T13 | L | pendiente |
| T06 | `analisis/especificaciones-tecnicas` | Materiales, cantidades y exigencias constructivas | T03, T04, T13 | L | pendiente |
| T07 | `cruce/especificaciones-presupuesto` | Contradicciones entre especificaciones técnicas y presupuesto | T06 | L | en curso |
| T08 | `riesgo/economico` | Monto financiero expuesto por cada contradicción | T07 | M | pendiente |
| T09 | `analisis/prelacion-contractual` | Orden de precedencia de los documentos y quién asumiría el sobrecosto | T03, T04, T08, T13 | M | pendiente |
| T10 | `consultas/foro` | Redacta preguntas para el foro a partir de los hallazgos | T05, T07, T09, T13 | M | pendiente |
| T11 | `plazos/alertas` | Alerta antes del cierre de consultas | T01 | S | pendiente |
| T12 | `orquestacion/informe` | Flujo completo por licitación e informe final con citas | T02, T05, T08, T09, T10, T11 | M | pendiente |
| T13 | `base/cliente-llm` | Cliente único del LLM que usan todos los análisis, con salida estructurada y citas | T00 | S | pendiente |
| T14 | `demo/app-web` | App web estática del compatibilizador (inventario, bandeja de hallazgos, detalle con evidencia) y el paquete de resultados que lee | T00 | M | en curso |

T13 se agregó el 2026-12-19 al revisar colisiones: sin él, T05 y T06 escribirían en paralelo cada uno
su propio cliente del LLM.

```mermaid
graph LR
  T00 --> T01
  T00 --> T03
  T00 --> T13
  T00 --> T14
  T01 --> T02
  T01 --> T11
  T03 --> T04
  T03 --> T05
  T04 --> T05
  T13 --> T05
  T03 --> T06
  T04 --> T06
  T13 --> T06
  T06 --> T07
  T07 --> T08
  T03 --> T09
  T04 --> T09
  T08 --> T09
  T13 --> T09
  T05 --> T10
  T07 --> T10
  T09 --> T10
  T13 --> T10
  T02 --> T12
  T05 --> T12
  T08 --> T12
  T09 --> T12
  T10 --> T12
  T11 --> T12
```

## Orden de ejecución

Los tracks de una misma ola no dependen entre sí y pueden avanzar en paralelo, uno por agente.

| Ola | Tracks en paralelo | Se habilita cuando |
|---|---|---|
| 0 | T00 | — |
| 1 | T01, T03, T13, T14 | T00 está en `master` |
| 2 | T02, T11, T04 | T01 (para T02 y T11) y T03 (para T04) están en `master` |
| 3 | T05, T06 | T04 y T13 están en `master` |
| 4 | T07 | T06 está en `master` |
| 5 | T08 | T07 está en `master` |
| 6 | T09 | T08 está en `master` |
| 7 | T10 | T05, T07 y T09 están en `master` |
| 8 | T12 | Todo lo anterior está en `master` |

Ruta crítica: T00 → T03 → T04 → T06 → T07 → T08 → T09 → T10 → T12.
T03 puede avanzar sin esperar a T01 usando adjuntos descargados a mano en `data/raw/`.

## Trabajo en paralelo sin colisiones

Varios agentes trabajan a la vez. Estas reglas existen para que ninguno pise a otro.

### Dónde puede haber colisión y cómo se evita

| Punto de colisión | Regla que lo evita |
|---|---|
| Dos agentes toman el mismo track | La rama es el candado: crear la rama falla si ya existe. Quien la crea es dueño del track |
| Dos agentes en la misma carpeta cambiando de rama | Cada agente trabaja en su propio worktree; nadie trabaja en la carpeta principal salvo el integrador |
| Dos ramas editan el mismo archivo | Cada track es dueño de rutas exclusivas en `docs/tracks.toml`, y `scripts/chequeo_rutas.py` falla si una rama toca algo ajeno |
| Archivos compartidos por naturaleza (`pyproject.toml`, `uv.lock`, este plan, `AGENTS.md`, `README.md`) | Son del integrador: solo se modifican en `master`, de a un cambio a la vez |
| Archivos `__init__.py` de paquetes compartidos | T00 crea el esqueleto de todos los paquetes; el `__init__.py` raíz queda vacío y nadie más lo edita |
| Estado y notas de cada track | Cada track escribe solo en `docs/tracks/Txx.md`; el estado en la tabla de este plan lo cambia el integrador |
| Dependencias nuevas | El agente la pide en su `docs/tracks/Txx.md`; el integrador hace `uv add` en `master` y la rama trae `master` |
| Cambios al contrato de datos de T00 después de cerrado | Solo por el integrador, en una rama `correccion/T00-<tema>`, avisando a los tracks abiertos |
| Arreglos en el código de un track ya cerrado | Rama `correccion/Txx-<tema>` con las rutas de ese track, integrada en serie como cualquier otra |
| Integraciones simultáneas a `master` | Una a la vez, en serie, por el integrador |
| Datos compartidos en `data/` | Cada etapa escribe solo en su carpeta; archivos con el código de la licitación en el nombre; escritura atómica (archivo temporal y renombrar) |
| Límite de solicitudes a Mercado Público | Solo T01 y T02 hacen solicitudes a la red, y no corren en paralelo entre sí |

### Roles

- **Integrador**: una sola sesión a la vez (o el usuario). Único que escribe en `master`, en este
  plan, en `docs/tracks.toml` y en el entorno. Trabaja en la carpeta principal del repositorio.
- **Agente de track**: toma un track libre de la ola habilitada, trabaja solo en su worktree y en
  sus rutas, y avisa cuando está listo para integrar.

### Tomar un track

Desde la carpeta principal, con las dependencias del track ya en `master`:

```
git worktree add ../LicitacionesMPUB-wt/T03 -b extraccion/documentos master
```

Si el comando falla porque la rama existe, el track ya está tomado: elegir otro. La rama se sube a
GitHub apenas se crea (`git push -u origin <rama>`), antes de escribir código: así el track tomado
es visible para todos (usuario, 2026-12-19: «tienes que crearla para trabajar!!»). Luego, dentro del
worktree, `uv sync` crea su propio `.venv`. Si la herramienta del agente crea el worktree por su
cuenta, vale igual, siempre que la rama lleve el nombre del plan.

Supuesto: todos los agentes comparten este repositorio en la misma máquina, por lo que la rama local
basta como candado. Con agentes en otras máquinas, el candado sería la rama subida al remoto.

### Integrar un track (solo el integrador, uno a la vez)

1. En el worktree del track: traer `master` a la rama (`git merge master`) y resolver ahí cualquier
   conflicto.
2. `uv run python -X utf8 scripts/chequeo_rutas.py` debe salir sin archivos fuera de ruta.
3. `uv run pytest` y `uv run ruff check` deben pasar.
4. En la carpeta principal: `git merge --no-ff <rama>` sobre `master`.
5. Actualizar estado y avance en este plan, y retirar el worktree (`git worktree remove`).

### Conciliar antes de cada push

Nunca se hace push sin conciliar antes con el remoto:

1. `git fetch origin`.
2. Comparar la rama local con su remota (`git status -sb`, `git log origin/<rama>..HEAD` y
   `git log HEAD..origin/<rama>`).
3. Si el remoto tiene commits que no están en local, integrarlos y volver a correr pruebas antes de
   subir.
4. Nunca `--force` sobre `master`. El push se hace solo a pedido del usuario.

### Datos

- La raíz de datos se lee de la variable de entorno `LICITACIONES_DATA` (la define T00 en
  `config.py`); por defecto, `data/` del worktree. Para compartir descargas entre worktrees, se
  apunta a la carpeta `data/` de la carpeta principal.
- `data/raw/` lo escriben solo T01 y T02; `data/interim/` solo T03; en `data/processed/` cada track
  escribe en una subcarpeta con su identificador.

## Criterio de cierre por track

| ID | Prueba que lo decide |
|---|---|
| T00 | Los modelos se instancian y serializan en una prueba; una cita exige documento, página y texto; existe el esqueleto de paquetes |
| T01 | Una licitación real de construcción queda en `data/raw/` con su ficha y todos los adjuntos listados en ella |
| T02 | Dos ejecuciones seguidas: la segunda no repite las licitaciones ya vistas |
| T03 | Cada tipo de archivo de la licitación de prueba produce texto por página; las tablas del presupuesto salen como filas |
| T04 | Acepta citas literales reales y rechaza citas alteradas o con la página equivocada |
| T05 | Sobre la licitación de prueba, cada requisito y causal pasa el verificador de citas; revisión manual de cobertura |
| T06 | Igual que T05, para materiales, cantidades y exigencias |
| T07 | Detecta contradicciones sembradas a mano en un caso de prueba y no marca partidas consistentes |
| T08 | El monto de cada contradicción se recalcula a mano desde precio unitario y diferencia de cantidad |
| T09 | La cláusula de prelación queda citada y cada sobrecosto tiene asignado quién lo asumiría, con su cita |
| T10 | Cada consulta referencia el hallazgo y la cita que la origina |
| T11 | Una fecha de cierre simulada dispara la alerta con la anticipación configurada |
| T12 | Una licitación recorre el flujo completo y produce un informe donde todo hallazgo tiene cita verificada |
| T13 | Una llamada de prueba devuelve salida estructurada validada contra los modelos de T00; sin API key, las pruebas usan un doble |
| T14 | La app publicada muestra los hallazgos de una licitación real, cada uno con su cita verificada literalmente contra el texto extraído y resaltada en la página |

Todo track cierra además con el chequeo de rutas en verde.

## Decisiones pendientes del usuario

| ID | Decisión | Bloquea |
|---|---|---|
| D1 | Ticket de la API de Mercado Público, o scraping si no hay ticket. El listado de publicadas no lo necesita | El segundo paso de T01 (ficha y documentos) |
| D7 | Cómo obtener los documentos de cada licitación: la página de adjuntos del sitio está protegida por reCAPTCHA y no se va a evadir. Revisado el 2026-12-19: la API v1 de licitaciones no entrega adjuntos (guía oficial), la API v2 sí los lista pero solo existe para Compra Ágil y entrega identificador y nombre, sin forma documentada de bajar el archivo, y datos abiertos no los trae. Las cinco guías oficiales de la API no documentan ningún endpoint de descarga de adjuntos. Opciones: descarga asistida (el scraper lista las licitaciones nuevas, una persona baja los adjuntos y el flujo los procesa); aprovechar la ficha HTML, que no tiene captcha; consultar a ChileCompra por la API con adjuntos de licitaciones. Volumen informado por el usuario: más de 700 páginas de adjuntos por día. Segunda opinión de Astra (2026-12-19, hipótesis, no medición; `docs/segunda_opinion/20261219_astra_adjuntos/`): primero medir cuántas licitaciones habilita un captcha resuelto por una persona y cuánto dura la sesión (piloto de 100–200 licitaciones), en paralelo pedir a ChileCompra una entrega diaria de adjuntos, y filtrar por metadatos solo si el trabajo humano pasa de ~20 min al día. Verificado el 2026-12-19: ChileCompra anunció el 3-2-2026 que la nueva versión de su sitio de APIs incluiría oportunidades de licitación «incluyendo sus documentos adjuntos», con lanzamiento previsto para el primer semestre de 2026 (https://www.chilecompra.gob.cl/2026/02/hasta-el-20-de-febrero-se-amplio-el-plazo-para-participar-en-la-consulta-publica-sobre-la-evolucion-de-apis-y-acceso-a-datos-abiertos/, oficial); revisado el 2026-12-19: la documentación oficial de la API de licitaciones (PDF de marzo de 2026, 9 páginas) no trae adjuntos y la única API nueva publicada es la de Compra Ágil (Beta, mayo de 2026). Restricción del usuario (2026-12-19): no puede dedicar más de 1 minuto al día a resolver captchas; la descarga asistida solo sirve si un captcha habilita ~100 fichas o más. Prueba de sesión del 2026-12-19 (n=1 página, navegador Playwright visible, sin ocultar la automatización): la página de adjuntos usa reCAPTCHA Enterprise invisible (puntaje, umbral 0,5) y mandó el navegador a `/Procurement/403.html` en la primera página, antes de mostrar ningún captcha de texto. Un navegador automatizado no pasa la verificación, y hacerlo pasar por humano sería evadirla, así que la descarga asistida con navegador automatizado queda descartada. Con el tope de 1 minuto diario, la descarga completa de cada día no es viable; quedan la solicitud a ChileCompra y reducir el alcance a pocas licitaciones elegidas, cuyos adjuntos baja una persona. Detalle en `docs/tracks/T01.md` (rama de T01) | El segundo paso de T01 y, con él, las pruebas con documentos reales de T03 en adelante |
| D2 | Proveedor de LLM y su API key (propuesta: Claude) | T13, y con él T05, T06, T09, T10 |
| D3 | Canal de alerta (correo, notificación push u otro) y anticipación | T11 |
| D4 | Licitación de construcción de ejemplo para usar como caso de prueba | T01, y las pruebas de T03 en adelante |
| D5 | OCR para bases escaneadas: solo si aparecen en los casos reales | T03 |
| D6 | Activar el chequeo de rutas como hook de git en cada commit, o dejarlo solo como paso de la integración | — |

## Fuentes de datos conocidas

| Fuente | Qué da | Sirve a | Estado |
|---|---|---|---|
| Botón «Licitaciones publicadas → Descargar» de Mercado Público | Un Excel con todas las licitaciones publicadas en ese momento (informado por el usuario el 2026-12-19, con captura) | T01: es su primer paso, el listado del que salen los códigos de las licitaciones cuyos documentos se bajan después | Página: `https://www.mercadopublico.cl/Home`. Enlace del botón: `https://www.mercadopublico.cl/Portal/att.ashx?id=5`. Verificado por cabeceras el 2026-12-19 a las 09:03 (hora de Chile): responde sin sesión, entrega `Licitacion_Publicada.zip` de 4,4 MB. El ZIP trae el mismo listado en `.xlsx` (3,0 MB) y en `.csv` (12,0 MB); el del 19-12-2026 07:00 declara 4.104 publicaciones. Medido el 2026-12-19 sobre ese archivo (14.536 filas): leer el `.csv` desde el ZIP en memoria con polars toma 31 ms de mediana (n=7); leer el `.xlsx` con openpyxl, 6,8 s (n=2). El scraper debe leer el `.csv`, sin extraer a disco. Sin verificar: la frecuencia de actualización |
| API de Mercado Público | Ficha por licitación | T01 | Requiere ticket (D1) |

## Decisiones tomadas

- 2026-12-19, usuario: «Arma un plan y divide el trabajo en multirama. Ve que tarea depende de cual.»
- 2026-12-19, usuario: «Cada hallazgo debe estar respaldado por una cita verificable del documento
  original» (de los requisitos).
- 2026-12-19, usuario: «osea master» — la rama principal es `master` y no se renombra.
- 2026-12-19, usuario: «multiples agentes vana trabajar en este proyecto. por lo que no deben haber
  colisiones».
- 2026-12-19, usuario: «antes de hacer un push se deben conciliar las cosas».
- 2026-12-19, usuario: «Sí, integra ambas» — se integraron en `master` las ramas de T01
  (`6e27b46`) y T03 (`cf8680c`) sin estar cerradas, para poder armar el cruce encima. Tras cada
  integración: `ruff` limpio y pruebas en verde (79 y luego 101). Ambos tracks siguen en curso en
  sus ramas.
- 2026-12-19: primera licitación real de punta a punta, `2732-46-LP26`: 15 documentos registrados
  por T01 y 15 extraídos por T03 en 129 s. Quedan fuera el itemizado `Anexo_Economico.xls` (T03 no
  lee Office antiguo: pendiente para T03) y los planos eléctricos, factibilidad y declaración de
  catálogo (escaneados, requieren OCR: decisión D5). La descarga de adjuntos es asistida: la hace
  una persona desde la app `ingesta asistida`, con tope de 20 MB por tanda (detalle en
  `docs/tracks/T01.md`).

- 2026-12-19, usuario: «esto debe ser un scraper. no lo hagas tu, haz codigo que lo haga y de forma
  eficiente» (sobre la descarga del listado de publicadas).
- 2026-12-19, usuario: «esto no es t02...», «t02 depende de t01» y «luego de tener las
  licitaciones, se deben ver los documentos de esta. esto es t01». El scraper del listado y el de
  los documentos son T01; T02 sigue dependiendo de T01.

- 2026-12-19, usuario, al entregar los documentos del Hack CChC 2026: «considera esos documentos y
  dejalos guardados en main» y «nota que es una hackaton. asi que debe ser posible hacer de todo».
  Interpretación del agente: el alcance es todo (requisitos más agente compatibilizador), con ritmo
  de hackathon.

## Supuestos

- La fecha y hora de entrega del Hack (domingo 20 a las 14:00) sale de la propuesta del equipo; la
  guía dice que la organización confirma el horario exacto.
- No se sabe qué declaró el equipo como estado inicial ante la organización; la guía advierte que
  trabajar sobre algo no declarado deja al equipo fuera de competencia.

- La fuente es Mercado Público (Chile), por los requisitos entregados.
- La lectura de bases y especificaciones usa un LLM; el proveedor está sin decidir (D2).
- Todos los agentes trabajan sobre este repositorio en la misma máquina.

## Mapa del proyecto

| Archivo | Qué es |
|---|---|
| `README.md` | Presentación, instalación y estructura |
| `AGENTS.md` | Reglas de trabajo para agentes |
| `CLAUDE.md` | Solo remite a `AGENTS.md` |
| `docs/plan.md` | Este plan y la cola de trabajo |
| `docs/tracks.toml` | Rama y rutas exclusivas de cada track |
| `docs/tracks/Txx.md` | Notas, estado y pedidos de cada track (lo crea su agente) |
| `docs/hack-cchc-2026/` | Documentos del equipo para el Hack CChC 2026 (ficha técnica, propuesta y guía del Agente Compatibilizador), en `.docx` y su réplica `.md`. Entregados por el usuario el 2026-12-19 |
| `scripts/chequeo_rutas.py` | Falla si una rama toca rutas que no son de su track |
| `pyproject.toml`, `uv.lock` | Entorno y dependencias |
