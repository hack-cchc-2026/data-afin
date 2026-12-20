<!-- Réplica en Markdown de «Guia Agente Compatibilizador Hack CChC 2026.docx». El original manda. -->

**HACK CChC 2026 · TRACK 01**

**Agente Compatibilizador de Proyectos**

Guía paso a paso para diseñarlo, construirlo en 46 horas e implementarlo después

**Qué es:** un agente de inteligencia artificial que revisa los documentos de un proyecto de construcción (especificaciones técnicas, planos, itemizado y presupuesto), detecta dónde se contradicen entre sí y redacta las consultas para que cada especialista las corrija, antes de licitar o construir.

**Para quién es esta guía:** para todo el equipo, tenga o no perfil técnico. Cada término técnico se explica la primera vez que aparece y hay un glosario al final.

**Versión:** 14 de diciembre de 2026 · Evento: 18 al 20 de diciembre, sede CChC, Apoquindo 6750, Las Condes.

**Contenido**

(Si el índice aparece vacío, en Word haz clic derecho sobre él y elige «Actualizar campos».)

## 1. La idea en simple

### 1.1 El problema

Un proyecto de construcción no es un solo documento: son decenas o cientos. Arquitectura, cálculo estructural, instalaciones sanitarias, eléctricas, climatización y otros especialistas producen cada uno sus planos y especificaciones, muchas veces en oficinas distintas y con plazos apretados. Después, alguien arma el itemizado (la lista de partidas que se van a cobrar) y el presupuesto oficial.

El resultado típico: los documentos **no dicen lo mismo**. Algunos ejemplos reales del tipo de error que buscamos:

- Las especificaciones técnicas (EETT) piden **hormigón G30** para losas, pero el plano de cálculo dice **G25**.
- El cuadro de puertas dice que la puerta **P-3 mide 90 cm**, pero en la planta de arquitectura aparece dibujada y acotada en **80 cm**.
- El itemizado cobra «**cerámica muros baños**», pero las EETT nunca describen qué cerámica es.
- Las EETT describen un **pavimento vinílico** para la sala de profesores, pero en el itemizado no existe esa partida: nadie la va a cobrar, y aparecerá como adicional en obra.
- Una partida aparece en **m²** en las EETT y en **ml** (metro lineal) en el itemizado.

Estos errores se descubren tarde: en el foro de preguntas de la licitación, cuando el constructor ya está en obra, o en una disputa por adicionales. Cada uno cuesta plazo y plata. La CChC ha señalado públicamente que en Chile se invierte varias veces menos en diseño que en países de referencia, y estudios de la UC atribuyen una parte importante de las modificaciones de obra a causas originadas en el diseño.

### 1.2 La solución

Un **agente** que, cada vez que se emite una versión del proyecto, hace lo que hoy hace a mano un revisor cuidadoso:

- **Lee** todos los documentos y extrae lo importante: recintos, partidas, materiales, medidas, cantidades y unidades.
- **Cruza** la información entre documentos y encuentra contradicciones, vacíos y referencias rotas.
- **Muestra la evidencia**: para cada hallazgo, el texto exacto, el documento y la página de cada lado.
- **Clasifica** la gravedad y la especialidad responsable.
- **Redacta** la consulta al proyectista, lista para enviar, pero **no la envía** sin aprobación humana.
- **Aprende** de las correcciones: si el usuario descarta un falso hallazgo, no lo vuelve a levantar.

| Agente no es lo mismo que chatbot <br> Un chatbot espera que le pregunten algo y responde. Un agente recibe un objetivo («revisa este set de documentos»), ejecuta varios pasos por sí mismo, usa herramientas (leer PDF, comparar tablas, consultar una base de datos) y entrega un resultado accionable. Las bases del Hack lo piden así: «un agente que hace parte de un trabajo real de la industria, no un chatbot que responde preguntas». |
|---|

### 1.3 Por qué esta idea encaja con el concurso

| Lo que pide el Hack | Cómo lo cumple el agente |
|---|---|
| Track 1: «un agente que detecta inconsistencias entre arquitectura, cálculo y especialidades» | Es literalmente el ejemplo oficial, acotado a algo demostrable. |
| Insumos: documentos públicos reales | Usamos licitaciones públicas reales de Mercado Público. |
| Avance construido durante el evento (30%) | Pipeline claro con piezas que se pueden mostrar funcionando el sábado. |
| Decisiones técnicas defendibles (25%) | Arquitectura híbrida: reglas exactas + IA solo donde aporta, con verificación de evidencia. |
| No duplicar lo que ya existe | La CChC ya tiene «Revi» para permisos de edificación (normativa urbanística). Nosotros revisamos la coherencia interna del proyecto, otra cosa. |

## 2. Las cinco preguntas que exige el jurado

El Anexo 1 de las bases dice que toda solución debe responder cinco preguntas, y la rúbrica las considera en «Valor de uso y experiencia» (20%) y en la final. Estas son nuestras respuestas; conviene memorizarlas y ponerlas en una lámina del pitch.

| Pregunta | Respuesta |
|---|---|
| ¿Quién es su dueño? | El coordinador de proyecto de la inmobiliaria o del mandante (quien recibe los documentos de los especialistas). Segundo usuario: el jefe de estudio de propuestas de una constructora, que lo usa para encontrar riesgos antes de ofertar. |
| ¿Cuándo actúa? | Cada vez que se sube o emite una revisión del set de documentos (por ejemplo, «emisión para licitación» o «para construcción»). También a pedido. |
| ¿Hasta dónde llega sola? | Lee, extrae, cruza, clasifica y redacta consultas. No modifica documentos ni envía nada: un humano aprueba cada hallazgo. |
| ¿Cómo se corrige? | Cada hallazgo trae su evidencia. El usuario lo marca como válido o falso positivo y puede agregar una regla (ej.: «en este proyecto G25 y H30 son equivalentes»). Esas marcas se guardan y afectan las revisiones siguientes. |
| ¿Qué necesita para funcionar en una empresa real? | Documentos en PDF con texto (no escaneos), planillas del itemizado, una nomenclatura mínima de recintos y partidas, un responsable que valide, y acuerdos de confidencialidad y seguridad de datos con quien entrega los documentos. |

## 3. Fuentes de información

El agente es tan bueno como los documentos que lee. Las fuentes se dividen en cuatro grupos.

### 3.1 Fuente principal: licitaciones públicas en Mercado Público

**Mercado Público** (mercadopublico.cl) es la plataforma de compras del Estado, administrada por ChileCompra. Cada licitación de obras trae sus documentos adjuntos, descargables gratis. Es la mejor fuente porque son proyectos **reales**, **públicos** (sin problemas de confidencialidad) y completos.

#### Qué licitaciones buscar

- **Organismos:** Dirección de Arquitectura del MOP, SERVIU regionales, municipalidades (escuelas, CESFAM, sedes sociales), Servicios de Salud.
- **Tipo:** obras de edificación de tamaño mediano (por ejemplo, entre 500 y 3.000 m²). Ni una caseta ni un hospital: algo que se pueda revisar en un fin de semana.
- **Estado:** preferir licitaciones **cerradas o adjudicadas**, porque tienen el foro de preguntas y respuestas completo (ver recuadro).
- **Formato:** que los planos vengan en **PDF vectorial** (se puede seleccionar el texto con el mouse). Descartar las que tengan planos escaneados.
#### Qué archivos descargar de cada licitación

| Documento | Qué contiene | Uso en el agente |
|---|---|---|
| Especificaciones técnicas (EETT) | Descripción de cada partida: materiales, calidades, normas, procedimientos. | Fuente «de texto» principal. |
| Planos de arquitectura | Plantas, cortes, elevaciones; cuadros de recintos, terminaciones, puertas y ventanas. | Medidas, recintos y elementos. |
| Planos de cálculo / especialidades | Calidad de hormigón y acero, notas generales, artefactos, etc. | Contraste con las EETT. |
| Itemizado / formulario de oferta | Lista de partidas con unidad y, a veces, cantidad. | Lo que efectivamente se cobra. |
| Presupuesto oficial (si existe) | Partidas con cantidades y precios. | Contraste de cantidades. |
| Bases técnicas y administrativas | Reglas del contrato, orden de prelación de documentos. | Saber qué documento manda si hay conflicto. |
| Foro de preguntas y respuestas / aclaraciones | Dudas de los oferentes y respuestas del mandante. | Validación: inconsistencias reales ya detectadas. |

| El truco más valioso: el foro de preguntas <br> En casi todas las licitaciones, los oferentes preguntan cosas como «las EETT indican X pero el plano indica Y, ¿cuál prevalece?». Esas preguntas son inconsistencias reales encontradas por humanos. Las usamos como «respuestas correctas» para medir si nuestro agente encuentra lo mismo. <br> En la demo, mostrar que el agente detectó en segundos un error que un oferente tuvo que preguntar en el foro es la evidencia más convincente que podemos dar. |
|---|

#### API de Mercado Público

ChileCompra ofrece una **API** (una «puerta» para que un programa consulte datos automáticamente) que entrega información de las licitaciones: código, organismo, estado, fechas y montos. Se pide un **ticket** gratuito en el sitio de datos abiertos de ChileCompra. Úsenla para **buscar y filtrar** licitaciones. Los archivos adjuntos, en cambio, conviene descargarlos a mano desde la ficha de cada licitación, porque la API no siempre los entrega directamente. Para el hackathon basta con descargar 2 o 3 licitaciones a mano.

### 3.2 Fuentes de referencia (normativa y estándares)

No las usamos para revisar el cumplimiento normativo (eso lo hace Revi), sino para **entender y normalizar** el vocabulario:

- **OGUC** (Ordenanza General de Urbanismo y Construcciones) y **LGUC**: definiciones de términos (superficie, recinto, etc.).
- **Normas chilenas NCh** del INN: por ejemplo, la designación de grados de hormigón (G20, G25, G30…) y de acero (A630-420H). Sirven para crear el diccionario de equivalencias.
- **Estándar BIM para Proyectos Públicos** (Planbim, Corfo): vocabulario y codificación común para proyectos públicos. Útil para nombrar especialidades y documentos de forma ordenada.
- **Clasificación de partidas**: si la licitación usa un itemizado tipo (por ejemplo, de MINVU o de la Dirección de Arquitectura), úsenlo como base para códigos de partida.
### 3.3 Datos propios del equipo

Además de los proyectos reales, creen un **set de prueba sembrado**: tomen un proyecto y modifiquen a propósito 15 a 20 datos (cambiar una medida, borrar una partida, alterar una unidad). Como ustedes saben exactamente dónde están los errores, pueden medir con precisión qué porcentaje encuentra el agente. Las bases exigen **declarar el origen** de estos datos: anótenlo.

### 3.4 Lo que NO se debe usar

- **Datos personales reales** (nombres, RUT, teléfonos de profesionales que firman los planos) en la demo: las bases lo prohíben sin autorización. Si aparecen en los PDF, no los muestren ni los guarden en la base de datos.
- **Documentos privados de empresas** sin permiso escrito.
- Software o modelos con licencias que no permitan su uso: revisar licencias y declararlas.
## 4. Variables: qué información sigue el agente

Una **variable** es un dato que el agente guarda y compara. Para que la máquina pueda cruzar documentos distintos, primero hay que llevarlos todos a un **modelo común**: la misma «ficha» para cualquier dato, venga del plano, de las EETT o del itemizado.

### 4.1 Variables de cada documento

| Variable | Qué es | Ejemplo |
|---|---|---|
| id_documento | Identificador único | DOC-007 |
| tipo_documento | Categoría | EETT, plano, itemizado, presupuesto, bases, foro |
| especialidad | Quién lo produce | Arquitectura, cálculo, sanitario, eléctrico |
| revision | Versión del documento | Rev. B, 2026-10-03 |
| n_paginas | Cantidad de páginas o láminas | 42 |
| prelacion | Qué documento manda en caso de conflicto (según las bases) | 1 = EETT, 2 = planos… |

### 4.2 Variables de cada dato extraído (la «ficha» común)

Cada vez que el agente encuentra una afirmación en un documento, crea una ficha así:

| Variable | Qué es | Ejemplo |
|---|---|---|
| id_dato | Identificador | D-1532 |
| id_documento / pagina | De dónde viene | DOC-003 / lámina A-201 |
| tipo_entidad | Qué cosa describe | recinto, partida, elemento (puerta, ventana), material |
| codigo | Código que usa el proyecto | P-3, V-12, 4.2.1 |
| nombre_original | Cómo aparece escrito | «SALA CLASES N°1» |
| nombre_normalizado | Cómo lo escribimos para comparar | sala de clases 1 |
| recinto | Dónde está | Baño accesible 1er piso |
| atributo | Qué característica | ancho, alto, material, grado_hormigon, terminación |
| valor_original / valor_normalizado | El dato, tal cual y estandarizado | «0,90 m» → 900 |
| unidad | Unidad normalizada | mm, m², ml, m³, kg, un, gl |
| cita_textual | El texto exacto de donde salió | «Puerta P-3: 0,90 x 2,10 m, MDF» |
| ubicacion | Coordenadas en la página (para resaltar) | (x0, y0, x1, y1) |
| metodo | Cómo se extrajo | regla, tabla, IA |
| confianza | Qué tan seguro está el extractor (0 a 1) | 0,93 |

### 4.3 Variables de cada hallazgo

| Variable | Qué es | Ejemplo |
|---|---|---|
| id_hallazgo | Identificador | H-045 |
| tipo | Tipo de inconsistencia (tabla 4.4) | Dimensión distinta |
| dato_a / dato_b | Las dos fichas que se contradicen | D-1532 vs D-0877 |
| severidad | Alta, media o baja (ver 4.5) | Alta |
| especialidad_responsable | A quién va la consulta | Arquitectura |
| explicacion | Frase en lenguaje simple | El ancho de P-3 no coincide entre cuadro y planta |
| consulta_borrador | Texto de la consulta al proyectista | «Favor aclarar el ancho de la puerta P-3…» |
| estado | Ciclo de vida | nuevo → aprobado / descartado → enviado → resuelto |
| comentario_usuario | Motivo del descarte o nota | «Equivalentes en este proyecto» |

### 4.4 Catálogo de inconsistencias que vamos a detectar

Esto define el alcance. En el hackathon conviene hacer **muy bien los primeros 6** y dejar el resto como «siguiente versión».

| # | Tipo | Ejemplo | Cómo se detecta |
|---|---|---|---|
| 1 | Especificación contradictoria | EETT: G30 · Plano: G25 | Regla: mismo elemento y atributo, distinto valor |
| 2 | Dimensión distinta | Cuadro: P-3 de 90 cm · Planta: 80 cm | Regla con tolerancia (ej. ±5 mm) |
| 3 | Partida sin especificación | Itemizado cobra algo que las EETT no describen | Emparejamiento sin pareja |
| 4 | Especificación sin partida | EETT describe algo que nadie cobra | Emparejamiento sin pareja |
| 5 | Unidad incoherente | EETT en m², itemizado en ml | Regla de compatibilidad de unidades |
| 6 | Referencia rota | EETT dice «ver lámina A-305» y no existe | Regla: la referencia debe existir en el inventario |
| 7 | Recinto huérfano | Recinto en el cuadro que no aparece en planta | Emparejamiento de recintos |
| 8 | Cantidad incoherente | Cerámica 120 m² vs suma de baños 180 m² | Cálculo + tolerancia (ej. ±10%) |
| 9 | Revisión desfasada | Un plano en Rev. A y otro que lo cita en Rev. C | Regla sobre metadatos |
| 10 | Ambigüedad | «o similar», «según indicación ITO» sin criterio | IA: clasifica el texto como ambiguo |

### 4.5 Cómo se asigna la severidad

- **Alta:** afecta estructura, seguridad, costo relevante o hace imposible ofertar correctamente (ej.: grado de hormigón, partida importante sin cobrar).
- **Media:** afecta terminaciones o cantidades con impacto económico moderado (ej.: medida de puerta, tipo de cerámica).
- **Baja:** forma o redacción (ej.: referencia a una lámina mal numerada, ambigüedad menor).

Empiecen con una tabla simple: cada combinación de **tipo + atributo** tiene una severidad por defecto (por ejemplo, «especificación contradictoria + grado_hormigon = Alta»). La IA solo puede **sugerir** subir o bajar la severidad, explicando por qué.

### 4.6 Variables para medir si el agente funciona

| Métrica | Qué mide (en simple) | Meta en el Hack |
|---|---|---|
| Exhaustividad (recall) | De los errores que existen, ¿cuántos encontró? | ≥ 70% en el set sembrado |
| Precisión | De lo que levantó, ¿cuánto era realmente un error? | ≥ 70% |
| Evidencia verificada | % de hallazgos cuya cita existe literalmente en el documento | 100% (obligatorio) |
| Coincidencia con el foro | Preguntas reales del foro que el agente también detectó | Mostrar al menos 2 o 3 casos |
| Tiempo | Minutos del agente vs horas de revisión manual | Ej.: 6 min vs 1 día |
| Costo por revisión | Gasto en IA por proyecto revisado | Calcular y mostrar |

## 5. Cómo funciona por dentro (arquitectura)

La **arquitectura** es el plano del software: qué piezas tiene y cómo se pasan la información. Nuestro agente es una **cadena de 7 etapas** (en inglés, «pipeline»).

| Etapa | Qué hace | Quién la hace |
|---|---|---|
| 1. Ingesta | Recibe los archivos, les asigna id, tipo, especialidad y revisión; arma el inventario. | Código + usuario confirma |
| 2. Extracción | Saca el texto con su ubicación en la página; detecta tablas (cuadros de puertas, itemizado) y la numeración de las EETT. | Código (librerías de PDF); IA solo como respaldo |
| 3. Normalización | Lleva todo al modelo común: «0,90 m» → 900 mm; «SALA CLASES N°1» → «sala de clases 1»; sinónimos. | Código + diccionario |
| 4. Emparejamiento | Decide qué dato del plano corresponde a qué dato de las EETT o del itemizado. | Código exacto → aproximado → IA |
| 5. Cruce y reglas | Compara los pares y aplica las reglas del catálogo (tabla 4.4). | Código (reglas) |
| 6. Razonamiento | Filtra falsos positivos, explica, clasifica y redacta la consulta. | IA (modelo de lenguaje) |
| 7. Revisión humana | El usuario aprueba o descarta; se exporta el informe y las consultas. | Persona + interfaz |

| La decisión técnica clave: reglas + IA, no solo IA <br> Sería tentador darle todos los PDF a un modelo de IA y preguntarle «¿qué inconsistencias hay?». No lo hagan: el modelo inventa errores que no existen (esto se llama «alucinar»), se salta otros, y no se puede auditar. <br> Nuestra regla: lo que se puede comparar con exactitud, lo compara el código (medidas, unidades, códigos, existencia de referencias). La IA se usa donde el lenguaje varía: entender que «revestimiento cerámico en muros de servicios higiénicos» y «cerámica muros baños» son lo mismo, descartar falsos positivos y redactar. <br> Y una regla de oro: ningún hallazgo se muestra si su cita no existe literalmente en el documento. Esto se verifica con código (Paso 8). Es nuestro mejor argumento ante el jurado técnico. |
|---|

### 5.1 Herramientas recomendadas (stack)

El **stack** es el conjunto de herramientas de software. Elegimos herramientas gratuitas, conocidas y rápidas de usar.

| Para qué | Herramienta | Por qué |
|---|---|---|
| Lenguaje | Python 3.11+ | Es el estándar para datos e IA; casi todas las librerías existen. |
| Leer PDF con ubicación | PyMuPDF (fitz) | Muy rápido; entrega cada bloque de texto con sus coordenadas. |
| Leer tablas de PDF | pdfplumber (o Camelot) | Detecta tablas vectoriales como los cuadros de puertas. |
| Leer Excel / Word | pandas + openpyxl, python-docx | El itemizado suele venir en Excel. |
| Comparar nombres parecidos | RapidFuzz | Mide similitud entre textos («SALA CLASES 1» ≈ «Sala de clases N°1»). |
| Comparar por significado | Embeddings (modelo de la API o sentence-transformers) | Convierte frases en números para comparar significado, no solo letras. |
| Modelo de lenguaje (IA) | Un LLM por API (Claude, GPT o Gemini) con salida en JSON | Entiende y redacta; JSON = respuesta con estructura fija, fácil de procesar. |
| Leer imágenes de tablas (respaldo) | El mismo LLM con visión | Solo cuando una tabla no se puede leer como texto. |
| Base de datos | SQLite (o DuckDB) | Un solo archivo, sin servidor, cero configuración. |
| Interfaz | Streamlit | Pantallas web hechas en Python en minutos; ideal para demos. |
| Resaltar en el PDF | PyMuPDF (dibujar rectángulos y exportar imagen) | Mostrar la evidencia marcada en la lámina. |
| Exportar informe | python-docx / openpyxl | Consultas en Word y listado en Excel. |
| Opcional: modelos BIM | IfcOpenShell | Leer archivos IFC si el proyecto los trae (versión 2). |
| Trabajo en equipo | GitHub | Código compartido, historial y evidencia de qué se hizo durante el evento. |

### 5.2 Estructura de carpetas del proyecto

| agente-compatibilizador/ <br> datos/                 <- PDF y Excel originales (NO subir a GitHub si son privados) <br> app/ <br> ingesta.py           <- etapa 1 <br> extraccion/          <- etapa 2 (eett.py, planos.py, itemizado.py) <br> normalizacion.py     <- etapa 3 + diccionario.yaml <br> emparejamiento.py    <- etapa 4 <br> reglas.py            <- etapa 5 (una función por tipo de inconsistencia) <br> razonamiento.py      <- etapa 6 (llamadas a la IA + prompts) <br> verificacion.py      <- control anti-alucinación <br> interfaz.py          <- etapa 7 (Streamlit) <br> exportar.py          <- informe Word / Excel <br> evaluacion/            <- set sembrado + respuestas correctas + script de métricas <br> agente.db              <- base de datos SQLite <br> README.md              <- cómo instalar y correr |
|---|

### 5.3 Tablas de la base de datos

| Tabla | Guarda |
|---|---|
| documentos | Las variables de 4.1 |
| fragmentos | Cada bloque de texto: documento, página, coordenadas, texto |
| datos | Las fichas comunes de 4.2 |
| pares | Qué dato se emparejó con cuál y con qué puntaje |
| hallazgos | Las variables de 4.3 |
| reglas_usuario | Excepciones y equivalencias que agrega el usuario |
| bitacora | Qué hizo el agente, cuándo y con qué costo (trazabilidad) |

## 6. Paso a paso de construcción

Cada paso dice **qué hacer**, **cómo** y **cómo saber que está listo**. Los pasos 0 se hacen antes del evento; el resto, durante las 46 horas.

### Paso 0. Preparación (antes del viernes 18)

Las bases permiten llegar con trabajo previo **si se declara**. Lo que debe construirse en el evento es la solución; lo que sí pueden preparar es el entorno y los datos.

- **Equipo y roles** definidos (ver sección 8).
- **Repositorio GitHub** creado, vacío o solo con la estructura de carpetas. Un repo limpio facilita demostrar que el código se escribió en el evento.
- **Cuentas y claves** de la API de IA, con saldo cargado y un límite de gasto. Ticket de la API de Mercado Público.
- **Elegir 2 o 3 licitaciones** y descargar sus documentos.
- **Revisión manual**: una persona con experiencia en obra lee el foro de preguntas y anota, en una planilla, cada inconsistencia real (documento, página, qué dice cada lado). Esto es la «respuesta correcta».
- **Set sembrado**: preparar la copia con 15 a 20 errores introducidos a propósito y su planilla de respuestas.
- **Probar el entorno**: Python, librerías instaladas, Streamlit abriendo «hola mundo» en todos los computadores.
- **Llenar la declaración del estado inicial** (sección 10).

**Listo cuando:** todos pueden correr el proyecto vacío y los datos están en la carpeta compartida.

### Paso 1. Ingesta e inventario

**Qué:** registrar cada archivo con sus metadatos. **Cómo:** un script recorre la carpeta, deduce el tipo por el nombre o el contenido (por ejemplo, si contiene «ESPECIFICACIONES TÉCNICAS» es EETT) y guarda la fila en «documentos». En la interfaz, el usuario puede corregir el tipo y la especialidad.

También se arma el **índice de láminas**: el código de cada plano (A-101, E-02…) suele estar en el cajetín (el recuadro de la esquina inferior derecha). Se busca con una expresión regular, que es un patrón de texto. Por ejemplo, «una letra, guion, tres dígitos».

**Listo cuando:** la base tiene todos los documentos con tipo correcto y la lista de láminas existentes.

### Paso 2. Extraer las EETT

**Qué:** convertir el documento de especificaciones en una lista de partidas con su texto. **Cómo:** las EETT casi siempre están numeradas («4.2.1 Cerámica de muros»). Se lee el texto página a página y se corta cada vez que aparece un número de partida.

| import fitz, re <br> PATRON = re.compile(r"^(\d+(?:\.\d+)+)\.?\s+(.{3,})$")   # ej: "4.2.1 Ceramica muros" <br> doc = fitz.open("datos/EETT.pdf") <br> partidas, actual = [], None <br> for n_pag, pagina in enumerate(doc, start=1): <br> for x0, y0, x1, y1, texto, *_ in pagina.get_text("blocks"): <br> linea = texto.strip() <br> m = PATRON.match(linea) <br> if m: <br> actual = {"codigo": m[1], "titulo": m[2], "pagina": n_pag, "texto": ""} <br> partidas.append(actual) <br> elif actual: <br> actual["texto"] += " " + linea |
|---|

Luego, para cada partida, se extraen los atributos: materiales, grados de hormigón, medidas y unidades. Primero con **reglas** (por ejemplo, el patrón «G\d{2}» encuentra G25, G30) y, para lo que las reglas no capturan, con la **IA**, pidiéndole que devuelva un JSON y que copie la frase exacta de donde sacó cada dato.

**Listo cuando:** al abrir una partida al azar, su texto y sus atributos son correctos.

### Paso 3. Extraer los planos

Es el paso más difícil, por eso lo acotamos: **no** intentamos entender el dibujo, solo el **texto** del plano:

- **Cuadros** (puertas, ventanas, terminaciones, recintos): son tablas. Se leen con pdfplumber. Si una tabla sale desordenada, se recorta esa zona como imagen y se le pide a la IA con visión que la transcriba a JSON.
- **Notas generales** de cálculo y especialidades: son texto corrido, se tratan como las EETT («hormigón G25», «acero A630-420H»).
- **Etiquetas en planta**: códigos como «P-3» o nombres de recintos dibujados en la planta. Se capturan con sus coordenadas. Sirven para saber qué puertas y recintos aparecen realmente en el dibujo.
- **Cotas** (las medidas dibujadas): se pueden leer como texto, pero asociarlas al elemento correcto es difícil. En el hackathon solo intentenlo con las cotas que están junto a la etiqueta del elemento; si no funciona, dejen la comparación de dimensiones entre **cuadro de puertas y EETT o itemizado**.

**Listo cuando:** el cuadro de puertas de un plano queda como una tabla limpia en la base, con código, ancho, alto y material.

### Paso 4. Extraer el itemizado y el presupuesto

Suelen venir en Excel, lo que es fácil: se leen con pandas. Hay que identificar las columnas (código, descripción, unidad, cantidad, precio). Como cada organismo usa un formato distinto, se puede pedir a la IA que mire las primeras 15 filas y diga cuál columna es cuál. Si viene en PDF, se usa pdfplumber.

**Listo cuando:** cada partida del itemizado está en la base con su unidad normalizada.

### Paso 5. Normalizar (el diccionario)

**Qué:** que el computador entienda que cosas escritas distinto son lo mismo. **Cómo:** un archivo «diccionario.yaml» (un archivo de texto con listas) que el equipo va llenando:

| unidades: <br> m2:  ["m2", "m²", "mt2", "metro cuadrado"] <br> ml:  ["ml", "m.l.", "metro lineal", "mt"] <br> un:  ["un", "u", "c/u", "unidad", "nº"] <br> gl:  ["gl", "global"] <br> sinonimos: <br> baño: ["servicio higienico", "ss.hh.", "sshh", "bano"] <br> ceramica: ["ceramico", "revestimiento ceramico"] <br> equivalencias_hormigon:      # revisar con el ingeniero del equipo <br> G25: ["G25", "H30"]        # ejemplo: nomenclatura antigua vs NCh170 vigente |
|---|

Además: pasar todo a minúsculas, quitar tildes y signos, convertir medidas a milímetros y decimales con coma a punto. Ojo: en Chile «0,90» es noventa centímetros.

| Importante <br> Las equivalencias técnicas (por ejemplo, entre nomenclaturas de hormigón) deben ser validadas por alguien del equipo con formación en construcción o por el mentor sectorial. Un error aquí genera falsos hallazgos o los esconde. |
|---|

### Paso 6. Emparejar datos entre documentos

**Qué:** decidir que la partida «4.2.1 Revestimiento cerámico muros SS.HH.» de las EETT es la misma que «Cerámica muros baños» del itemizado. **Cómo**, en tres niveles, del más seguro al menos seguro:

- **Nivel 1, código exacto:** si ambos documentos usan el mismo código (4.2.1 o P-3), se emparejan directo.
- **Nivel 2, parecido de texto:** se compara el nombre normalizado con RapidFuzz; sobre 85 de 100 se empareja.
- **Nivel 3, significado:** para los que quedan sin pareja, se usan embeddings para proponer los 3 candidatos más parecidos y la IA elige uno o dice «ninguno».

| from rapidfuzz import process, fuzz <br> mejor, puntaje, _ = process.extractOne(nombre_eett, nombres_itemizado, <br> scorer=fuzz.token_sort_ratio) <br> if puntaje >= 85: <br> guardar_par(nombre_eett, mejor, puntaje, metodo="texto") |
|---|

Lo que queda sin pareja después del nivel 3 alimenta los hallazgos tipo 3, 4 y 7 (cosas que existen en un documento y no en el otro).

**Listo cuando:** al revisar 20 pares al azar, al menos 17 están bien.

### Paso 7. Aplicar las reglas

Una función por cada tipo de inconsistencia. Son simples y fáciles de explicar al jurado:

| def regla_valor_distinto(a, b): <br> # Tipo 1 y 2: mismo elemento, mismo atributo, distinto valor <br> if a.atributo != b.atributo: <br> return None <br> if a.unidad == "mm" and abs(a.valor - b.valor) <= 5:   # tolerancia <br> return None <br> if equivalentes(a.valor, b.valor):                       # diccionario + reglas_usuario <br> return None <br> if a.valor != b.valor: <br> return Hallazgo(tipo="valor_distinto", dato_a=a, dato_b=b) <br> def regla_referencia_rota(dato, laminas_existentes): <br> # Tipo 6: las EETT citan una lamina que no esta en el inventario <br> for ref in re.findall(r"\b[A-Z]{1,2}-\d{2,3}\b", dato.cita_textual): <br> if ref not in laminas_existentes: <br> return Hallazgo(tipo="referencia_rota", dato_a=dato, detalle=ref) |
|---|

**Listo cuando:** en el set sembrado, las reglas encuentran la mayoría de los errores introducidos (aunque haya falsos positivos: se filtran en el paso siguiente).

### Paso 8. Razonamiento con IA y verificación de evidencia

La IA recibe cada hallazgo candidato **con sus dos citas** y responde con una estructura fija. Un ejemplo de instrucción (en inglés se llama «prompt»):

| Eres un revisor de proyectos de construcción en Chile. Recibes dos fragmentos <br> de documentos distintos del mismo proyecto y una posible inconsistencia. <br> Reglas: <br> - Usa SOLO la información de los fragmentos. No supongas datos externos. <br> - Si no es una inconsistencia real (ej. son equivalentes o se refieren a <br> recintos distintos), responde es_inconsistencia = false y explica. <br> - Copia textualmente la frase de cada fragmento que prueba tu conclusión. <br> Responde solo este JSON: <br> { "es_inconsistencia": true\|false, <br> "explicacion": "una o dos frases simples", <br> "cita_a": "texto exacto del fragmento A", <br> "cita_b": "texto exacto del fragmento B", <br> "severidad_sugerida": "alta\|media\|baja", <br> "especialidad_responsable": "arquitectura\|calculo\|sanitario\|electrico\|otra", <br> "consulta": "texto formal de la consulta al proyectista" } |
|---|

Después, **siempre**, el control anti-alucinación en código:

| def evidencia_valida(cita, texto_pagina): <br> return normalizar(cita) in normalizar(texto_pagina) <br> if not (evidencia_valida(r["cita_a"], pag_a) and evidencia_valida(r["cita_b"], pag_b)): <br> hallazgo.estado = "descartado_por_verificacion"   # nunca se muestra al usuario |
|---|

Consejos prácticos: usen **temperatura baja** (un parámetro que hace las respuestas más consistentes y menos «creativas»), procesen los hallazgos **en lotes** para ahorrar tiempo y dinero, y guarden en la bitácora cada llamada con su costo.

**Listo cuando:** el 100% de los hallazgos visibles tiene citas verificadas.

### Paso 9. Interfaz de revisión

Con Streamlit, tres pantallas bastan:

- **Cargar proyecto:** subir archivos, ver el inventario, botón «Revisar».
- **Bandeja de hallazgos:** lista filtrable por severidad, tipo y especialidad. Contador arriba («34 hallazgos: 8 altos, 15 medios, 11 bajos»).
- **Detalle del hallazgo:** a la izquierda el fragmento A, a la derecha el fragmento B, cada uno con la imagen de la página y el texto **resaltado**. Abajo, la explicación, la consulta editable y los botones **Aprobar** / **Descartar (con motivo)** / **Agregar regla**.

El jurado no evalúa estética, pero sí que se entienda qué hace, cómo y para quién. Prioricen claridad: pocos colores, la evidencia siempre visible.

### Paso 10. Aprendizaje por correcciones

Cuando el usuario descarta un hallazgo, elige un motivo: «son equivalentes», «recintos distintos», «error de lectura» u «otro». Si elige «son equivalentes», se crea automáticamente una fila en «reglas_usuario» y la próxima revisión ya no lo levanta. Esto responde la pregunta «¿cómo se corrige?» con algo que **se puede mostrar en vivo**: descartar, volver a correr, ver que desaparece.

### Paso 11. Exportar resultados

- **Planilla Excel** de hallazgos aprobados (una fila por hallazgo, con documento, página, citas y estado).
- **Documento Word** de consultas agrupadas por especialidad, en el formato habitual de una consulta al proyectista: número, referencia, consulta y espacio para la respuesta.
### Paso 12. Medir

Un script compara los hallazgos con la planilla de respuestas correctas (set sembrado y foro) y calcula precisión, exhaustividad, tiempo y costo (sección 4.6). Esas cifras van al pitch. Si una cifra es mala, se dice con honestidad junto con la causa: el jurado valora más la claridad que un número inflado.

## 7. Plan de las 46 horas

El evento va del viernes 18 a las 16:00 al domingo 20 a las 14:00. El horario exacto de entrega y del control de avance lo confirmará la organización (Anexo 2): ajusten esta tabla cuando lo publiquen. La regla general: **tener algo que funcione de punta a punta lo antes posible**, aunque sea feo, y después mejorarlo.

| Cuándo | Qué | Entregable |
|---|---|---|
| Vie 16:00–19:00 | Check-in (actualizar declaración), inauguración, confirmar track. Revisar los datos con el mentor sectorial. | Track confirmado |
| Vie 19:00–24:00 | Pasos 1, 2 y 4: inventario, EETT e itemizado a la base. Interfaz vacía levantada. | Base con EETT e itemizado |
| Vie 24:00–Sáb 08:00 | Turnos de descanso (dormir al menos 4 a 5 h por persona). Quien esté despierto: diccionario y set sembrado. | Diccionario v1 |
| Sáb 08:00–13:00 | Paso 3 (cuadros de planos), Paso 5 y Paso 6. Hito: primera revisión de punta a punta, aunque con errores. | Primer hallazgo real en pantalla |
| Sáb 13:00–18:00 | Paso 7 (reglas 1 a 6) y Paso 8 (IA + verificación). Mentoría técnica para validar la arquitectura. | Hallazgos verificados |
| Sáb tarde | Control de avance: mostrar el pipeline funcionando con la licitación real. | Demo corta |
| Sáb noche | Paso 9 (pantalla de detalle con resaltado), Paso 10. Primera medición (Paso 12). | Interfaz usable + métricas v1 |
| Dom 07:30–10:00 | Paso 11, corrección de errores, congelar el código. No agregar funciones nuevas. | Versión final |
| Dom 10:00–entrega | Ensayar la demo 3 veces, grabar un video de respaldo, láminas del pitch, entrega. | Entrega + video |
| Dom tarde | Demo ante el jurado de preselección; si pasan, final. | — |

| Si van atrasados, recorten en este orden <br> 1) Cotas en planta (Paso 3). 2) Tipos 7 a 10 del catálogo. 3) Exportación a Word (basta el Excel). 4) Nivel 3 de emparejamiento. <br> Nunca recorten la verificación de evidencia ni la pantalla de detalle: son el corazón de la demo. |
|---|

## 8. Roles del equipo

| Rol | Responsabilidades | Perfil ideal |
|---|---|---|
| Líder de dominio y producto | Define el catálogo de inconsistencias, valida equivalencias, revisa hallazgos, arma la planilla de respuestas correctas, lidera el pitch. | Constructor civil, ingeniero o arquitecto con experiencia en proyectos |
| Ingeniería de extracción | Pasos 1 a 5: leer PDF, tablas y Excel; normalización. | Python, manejo de datos |
| Ingeniería de IA y reglas | Pasos 6 a 8 y 10: emparejamiento, reglas, prompts, verificación, costos. | Python, APIs de IA |
| Interfaz y demo | Pasos 9 y 11, video de respaldo, láminas. | Front-end o Streamlit, diseño |
| (Si son 5) Calidad y métricas | Set sembrado, Paso 12, pruebas, documentación y declaración. | Cualquier perfil ordenado |

Con 3 integrantes: el líder de dominio también hace calidad y métricas, y la persona de interfaz también hace extracción de Excel.

## 9. Demo y pitch: cómo ganar puntos

### 9.1 Lo que mira la rúbrica

| Criterio (preselección) | Peso | Qué mostrar |
|---|---|---|
| Avance construido durante el hackathon | 30% | Commits de GitHub con horarios, comparación con la declaración inicial, demo en vivo con una licitación real. |
| Pertinencia frente al desafío | 25% | Ejemplo oficial del Track 1; usuario claro; qué cambia en la operación (menos consultas en licitación, menos adicionales). |
| Calidad de decisiones técnicas | 25% | Por qué reglas + IA; la verificación de evidencia; métricas honestas; costo por revisión. |
| Valor de uso y experiencia | 20% | Las 5 preguntas; la pantalla de detalle; descartar y ver que aprende. |

En la final pesa más la **demostración funcional** (30%) y se pide una descripción realista de lo que falta para validar en terreno: llévenla preparada (sección 12).

### 9.2 Guion de demo (3 minutos)

- **0:00 – El dolor (20 s):** «Esta es la licitación X de un CESFAM. 142 documentos. En el foro, los oferentes hicieron 37 preguntas; 11 eran contradicciones entre documentos.»
- **0:20 – Cargar y revisar (30 s):** subir el set, botón «Revisar», el contador sube.
- **0:50 – El hallazgo estrella (60 s):** abrir un hallazgo alto que **coincide con una pregunta real del foro**. Mostrar ambas láminas resaltadas, la explicación y la consulta redactada.
- **1:50 – Se corrige (30 s):** descartar un falso positivo como «equivalentes», volver a revisar y ver que desaparece.
- **2:20 – Números (30 s):** precisión y exhaustividad en el set sembrado, coincidencias con el foro, minutos versus horas, costo por proyecto.
- **2:50 – Cierre (10 s):** las 5 preguntas en una lámina y quién es el dueño.

| Plan B para la demo <br> Graben la demo completa en video el domingo temprano. Si falla internet o la API, la muestran grabada y explican. Tengan también los resultados precalculados en la base de datos para no depender de la API en vivo. |
|---|

## 10. Declaración del estado inicial

Las bases exigen entregarla antes de la inducción del 15 de diciembre, y se puede actualizar en el check-in del viernes. **Trabajar sobre algo no declarado deja al equipo fuera de competencia.** Ante la duda, declárenlo. Modelo sugerido:

| Ítem | Qué declarar (ejemplo) |
|---|---|
| Código existente | «Ninguno. Repositorio creado vacío el [fecha], solo con la estructura de carpetas.» |
| Datos preparados | «Documentos públicos descargados de Mercado Público: licitaciones [códigos]. Planilla manual de inconsistencias basada en el foro de preguntas. Set de prueba con errores introducidos por el equipo.» |
| Componentes a reutilizar | «Librerías de código abierto: PyMuPDF, pdfplumber, pandas, RapidFuzz, Streamlit, SQLite. API de modelo de lenguaje [proveedor].» |
| Herramientas de IA para programar | «Usaremos asistentes de IA para escribir código.» (Las bases lo permiten si se declara y el equipo puede explicar lo que presenta.) |
| Qué construiremos en el evento | «Todo el pipeline: extracción, normalización, emparejamiento, reglas, capa de IA, verificación, interfaz y exportación.» |

Ojo con PyMuPDF: tiene licencia AGPL, que es libre pero impone obligaciones si se distribuye el software. Para el hackathon no es problema; para un producto comercial, evalúen pdfplumber o pypdfium2, que tienen licencias más permisivas, o una licencia comercial. Declárenlo igual.

## 11. Riesgos y cómo enfrentarlos

| Riesgo | Probabilidad | Qué hacer |
|---|---|---|
| Los planos son escaneos (imágenes) y no tienen texto | Media | Elegir licitaciones con PDF vectorial desde el Paso 0. OCR solo como último recurso. |
| Las tablas de los planos salen desordenadas | Alta | Recortar la tabla e interpretarla con IA con visión; validar con una persona. |
| Demasiados falsos positivos | Alta | Tolerancias, diccionario, filtro de IA y descarte con aprendizaje. Mostrar la precisión honestamente. |
| La IA inventa hallazgos | Media | Verificación literal de citas (Paso 8). Sin cita, no hay hallazgo. |
| Costo o límite de la API | Media | Límite de gasto, procesamiento por lotes, guardar resultados (no recalcular). |
| Falla internet el domingo | Baja | Resultados precalculados y video de respaldo. |
| Alcance demasiado grande | Alta | Arquitectura + una especialidad; tipos 1 a 6; orden de recorte de la sección 7. |
| Datos personales en los PDF | Media | No extraer los cajetines con nombres y RUT; enmascarar en la demo. |

## 12. Después del hackathon: implementación real

El jurado de la final y los socios en «Tenemos que Innovar» (13 de enero de 2027) preguntarán qué falta para usarlo de verdad. Esta es una ruta realista.

### 12.1 Piloto (2 a 3 meses)

- **Con quién:** una inmobiliaria o mandante socio de la CChC con 2 o 3 proyectos en etapa de coordinación.
- **Qué se mide:** hallazgos válidos por proyecto, horas de revisión ahorradas, consultas de licitación evitadas y, a mediano plazo, adicionales evitados en obra.
- **Cómo:** comparar un proyecto revisado con el agente contra la revisión tradicional del mismo proyecto.
- **Formalidad:** las bases dicen que un piloto requiere un convenio aparte entre el equipo, la empresa y la CChC, que define datos, indicadores y responsabilidades.
### 12.2 Lo que hay que agregar al producto

- **Más especialidades** y más tipos de inconsistencia (cotas en planta, cantidades).
- **Lectura de modelos BIM (IFC)**, para cruzar propiedades del modelo con las EETT: complementa al clash detection geométrico que ya usan las oficinas.
- **Integración** con los entornos donde las empresas guardan sus documentos (carpetas compartidas o plataformas de gestión documental y BIM), para revisar automáticamente cada nueva emisión.
- **Comparación entre revisiones:** qué cambió de la Rev. B a la Rev. C y qué otros documentos debieron cambiar y no lo hicieron.
- **Usuarios y permisos**, historial y auditoría.
### 12.3 Seguridad y datos

- Los proyectos privados son información sensible: acuerdos de confidencialidad, cifrado, y elegir proveedores de IA cuyas condiciones aseguren que los datos **no se usan para entrenar** sus modelos.
- Cumplir la normativa de protección de datos personales: la Ley 19.628 que citan las bases y su modernización por la Ley 21.719. Revisar sus obligaciones con un abogado antes del piloto.
- Opción de instalación en la nube de la empresa para clientes que lo exijan.
### 12.4 Modelo de negocio (ideas para el pitch)

- **Por proyecto revisado** (precio según metros cuadrados o número de documentos): fácil de entender para inmobiliarias.
- **Suscripción** para oficinas de arquitectura, de coordinación o de estudio de propuestas.
- Argumento de valor: comparar el costo de una revisión con el de un solo adicional evitado en obra.
## 13. Lista de chequeo final

#### Antes del viernes

- Roles definidos
- Repo creado y declarado
- Claves de API con límite de gasto
- 2 o 3 licitaciones descargadas (PDF vectorial)
- Planilla de respuestas del foro
- Set sembrado con su planilla
- Entorno probado en todos los computadores
- Declaración del estado inicial enviada
#### Sábado al control de avance

- Revisión de punta a punta funcionando
- Al menos 5 hallazgos reales verificados
- Primeras métricas
#### Domingo antes de entregar

- Código congelado
- 100% de hallazgos con evidencia verificada
- Demo ensayada 3 veces y cronometrada
- Video de respaldo
- Láminas: problema, solución, demo, 5 preguntas, métricas, próximos pasos
- Cada integrante puede explicar cualquier decisión técnica
## Anexo A. Glosario

| Término | Significado simple |
|---|---|
| Agente | Programa de IA que ejecuta varios pasos por sí mismo para cumplir un objetivo, usando herramientas, y entrega un resultado accionable. |
| API | Puerta para que un programa pida datos o servicios a otro sistema automáticamente. |
| Alucinación | Cuando la IA inventa información que suena correcta pero no existe. |
| BIM / IFC | BIM: forma de trabajar con modelos 3D con información. IFC: formato abierto de archivo de esos modelos. |
| Clash detection | Detección de choques geométricos entre elementos de un modelo 3D (ej. una tubería que atraviesa una viga). |
| EETT | Especificaciones técnicas: documento que describe materiales y procedimientos de cada partida. |
| Embedding | Representación de una frase como lista de números, para comparar significados. |
| Expresión regular | Patrón de texto para buscar cosas con forma conocida (ej. «A-101»). |
| Itemizado | Lista de partidas que se cobrarán, con su unidad y a veces su cantidad. |
| JSON | Formato de texto con estructura fija (campos y valores) que los programas leen fácilmente. |
| LLM | Modelo de lenguaje grande: la IA que entiende y redacta texto (Claude, GPT, Gemini). |
| Normalizar | Escribir los datos siempre de la misma forma para poder compararlos. |
| PDF vectorial | PDF generado desde el software de dibujo, con texto seleccionable; lo contrario de un escaneo. |
| Pipeline | Cadena de etapas por donde pasa la información, una después de otra. |
| Precisión / exhaustividad | Precisión: cuánto de lo detectado era real. Exhaustividad: cuánto de lo real se detectó. |
| Prompt | Instrucción escrita que se le da a la IA. |
| Set sembrado | Copia de un proyecto con errores introducidos a propósito, para medir al agente. |
| Stack | Conjunto de herramientas de software con que se construye la solución. |
| Temperatura | Parámetro de la IA: baja = respuestas más consistentes; alta = más variadas. |

## Anexo B. Fuentes y referencias

- Bases Generales Hack CChC 2026, versión 3 (3 de diciembre de 2026), incluidos los Anexos 1, 2 y 3.
- Mercado Público / ChileCompra: mercadopublico.cl y el sitio de datos abiertos y API de ChileCompra.
- Planbim (Corfo): Estándar BIM para Proyectos Públicos, planbim.cl.
- MINVU: Ley 21.718 sobre agilización de permisos de construcción y circulares DDU; Ley 21.826.
- El Diario Inmobiliario (18 de julio de 2026): herramienta «Revi: Permisos con IA» de la CChC y CENIA.
- Pauta (2022): nudos críticos identificados por la CChC en diseño y planificación de proyectos.
- Pontificia Universidad Católica de Chile: estudio sobre causas de modificaciones de obra en infraestructura vial.
- Normas chilenas del INN (por ejemplo, NCh170 Hormigón) y OGUC.
- Documentación de PyMuPDF, pdfplumber, RapidFuzz, Streamlit y SQLite.
