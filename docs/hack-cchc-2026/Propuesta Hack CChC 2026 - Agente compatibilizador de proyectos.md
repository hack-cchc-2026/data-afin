<!-- Réplica en Markdown de «Propuesta Hack CChC 2026 - Agente compatibilizador de proyectos.docx». El original manda. -->

## Propuesta Hack CChC 2026 – Agente compatibilizador de proyectos

### Resumen

Proponemos un agente de inteligencia artificial que revisa el set de documentos de un proyecto antes de licitarlo o construirlo. Detecta dónde los documentos se contradicen entre sí y redacta la consulta para el especialista que debe corregir.

El agente cruza cuatro fuentes que en Chile casi nunca se revisan juntas: especificaciones técnicas (EETT), planos (cuadros de terminaciones, puertas y ventanas), itemizado y presupuesto oficial. Cada hallazgo muestra su evidencia (documento y página), su gravedad y a quién le corresponde. Una persona aprueba o descarta antes de que salga cualquier consulta.

Corresponde al Track 1, Agentes para el desarrollo del proyecto, y toma directamente uno de sus ejemplos: detectar inconsistencias entre arquitectura, cálculo y especialidades.

### Contexto del concurso

El Hack CChC 2026 se hace del 18 al 20 de diciembre de 2026, de forma presencial, en Apoquindo 6750, Las Condes. Va desde el viernes a las 16:00 hasta el domingo a las 14:00: unas 46 horas de trabajo.

El concurso pide **agentes**: soluciones de IA que ejecutan una parte de un trabajo real, con un dueño definido y reglas claras sobre cuándo actúan y hasta dónde llegan solas. Las bases lo dicen explícitamente: un agente que hace parte de un trabajo real, no un chatbot que responde preguntas.

**Track 1 – Agentes para el desarrollo del proyecto.** Cubre el diseño y la definición del proyecto, que siguen vigentes durante toda la construcción con cambios, consultas y ajustes. La meta es un proyecto completo y bien coordinado en cada etapa.

- **Quién lo vive:** mandantes, inmobiliarias, oficinas de arquitectura y cálculo, especialistas y estudios de propuesta.
- **Ejemplos del track:** un agente que lee una licitación y arma la primera versión de la oferta; uno que detecta inconsistencias entre arquitectura, cálculo y especialidades.
- **Insumos permitidos:** documentos públicos reales (bases de licitaciones, normativa, EETT tipo), material anonimizado de las empresas y datos propios con su origen declarado.
#### Cómo nos evalúan

| Etapa | Criterio | Peso |
|---|---|---|
| Preselección (top 10) | Avance construido durante la hackathon | 30% |
| Preselección (top 10) | Pertinencia frente al desafío | 25% |
| Preselección (top 10) | Calidad y adecuación de las decisiones técnicas | 25% |
| Preselección (top 10) | Valor de uso y experiencia (incluye las 5 preguntas) | 20% |
| Final | Demostración funcional | 30% |
| Final | Pertinencia y potencial de impacto | 25% |
| Final | Calidad y adecuación de las decisiones técnicas | 25% |
| Final | Claridad de la presentación y del uso previsto | 20% |

La conclusión para nuestra estrategia: lo que más pesa es mostrar algo que funcione en vivo con datos reales, construido durante el evento. Ante un empate, decide primero el avance construido (en la preselección) o la demostración funcional (en la final).

### Problemáticas

El problema central: en Chile los proyectos se licitan y se construyen con documentos que se contradicen entre sí, y esas contradicciones se descubren tarde, en obra, donde cuestan más. Lo desglosamos en cinco problemas concretos.

#### 1. Se invierte poco en diseño y se nota

La CChC ha dicho públicamente que los problemas de los proyectos parten por la baja calidad del diseño, y que en Chile se invierte en diseño entre cinco y siete veces menos que en países referentes. Con menos horas de diseño, hay menos horas de revisión cruzada.

#### 2. Cada especialidad trabaja por separado

Arquitectura, cálculo, sanitario, eléctrico y climatización entregan sus documentos por separado y en distintos momentos. Cada revisión nueva de un plano puede dejar desactualizada la EETT o el itemizado de otro especialista. Nadie tiene como tarea explícita verificar que todo calce.

**Ejemplos típicos:**

- La EETT pide hormigón G30 y el plano de cálculo indica G25.
- La puerta P-3 mide 90 cm en el cuadro de puertas y 80 cm en la planta.
- El cuadro de terminaciones dice porcelanato en un baño y el itemizado lo cubica como cerámica.
- Una partida aparece en la EETT, pero no existe en el presupuesto oficial (o al revés).
#### 3. Las herramientas actuales no ven el texto

El BIM y su detección de choques (clash detection) comparan geometrías: si una viga choca con un ducto. No leen que la EETT y el plano dicen cosas distintas. Además, gran parte de los proyectos, sobre todo los municipales, de SERVIU y de constructoras medianas, todavía se entrega en PDF y no en modelos BIM completos.

#### 4. Los errores se pagan en obra

Un estudio de la UC sobre obras viales encontró que, en la etapa de diseño, el 43% de las causas de modificaciones de obra se relaciona con el diseñador. Una inconsistencia que no se detecta antes de licitar termina como consulta en el proceso de preguntas y respuestas, como RDI (requerimiento de información) en obra, como aumento de obra o como disputa contractual.

#### 5. Quienes ofertan no tienen tiempo de revisar todo

Los estudios de propuesta de las constructoras tienen pocos días para leer cientos de páginas. Una contradicción que no ven al ofertar se convierte en riesgo de costo que asume la constructora, o en un reclamo posterior contra el mandante.

#### A quién afecta

| Actor | Cómo lo sufre |
|---|---|
| Mandante e inmobiliaria | Aumentos de obra, atrasos y reclamos por un proyecto mal coordinado |
| Oficinas de arquitectura y especialistas | Rehacen trabajo y responden RDI que se podían evitar |
| Estudios de propuesta | Ofertan con riesgos ocultos y poco tiempo para revisar |
| Oficina técnica en obra | Detiene partidas esperando respuesta a consultas |

### La solución

El Agente Compatibilizador revisa automáticamente que todos los documentos de un proyecto digan lo mismo, y prepara las consultas para corregir lo que no calza. La decisión final siempre la toma una persona.

#### Qué hace en cada paso

- **Carga del set.** El usuario sube los documentos de una revisión del proyecto: planos en PDF, EETT, itemizado y presupuesto oficial. Puede venir de una licitación pública o de un proyecto privado.
- **Extracción.** El agente lee cada documento y saca los datos útiles: cuadros de terminaciones, cuadros de puertas y ventanas, partidas del itemizado, materiales y calidades de la EETT. Guarda siempre de dónde salió cada dato (documento y página).
- **Modelo común.** Ordena todo en una misma estructura: por recinto (baño 1, dormitorio 2), por partida (radier, cerámica de muro) y por material o medida. Así se pueden comparar fuentes que están escritas de forma distinta.
- **Cruce y detección.** Compara las fuentes entre sí con dos herramientas: reglas fijas para lo exacto (medidas, códigos, cantidades) e IA para lo que requiere interpretar lenguaje ("cerámica esmaltada" frente a "revestimiento cerámico"). Cada diferencia se vuelve un hallazgo.
- **Revisión humana.** El coordinador ve la lista de hallazgos, cada uno con su evidencia lado a lado. Lo aprueba, lo descarta o lo edita.
- **Consulta y registro.** Por cada hallazgo aprobado, el agente redacta la consulta para el especialista responsable y la deja registrada con su estado (abierta, respondida, cerrada).

Si un hallazgo se descarta, el agente guarda el motivo y ajusta sus reglas para ese proyecto. Así no repite el mismo falso positivo.

### Variables y características

El agente se define por lo que recibe, lo que compara, cómo decide la gravedad y lo que entrega. Estas son sus variables principales.

#### Entradas

| Variable | Qué es | Formato |
|---|---|---|
| Planos | Plantas, cortes y cuadros (terminaciones, puertas, ventanas) | PDF vectorial (con texto seleccionable) |
| Especificaciones técnicas (EETT) | Materiales, calidades y procedimientos por partida | PDF o Word |
| Itemizado y presupuesto oficial | Partidas, unidades y cantidades | Excel o PDF |
| Memoria de cálculo (opcional) | Calidades de hormigón y acero | PDF |
| Revisión del set | Qué versión de cada documento se está revisando | Nombre o fecha de emisión |

#### Tipos de inconsistencia que busca

- **Material o calidad distinta:** la misma partida con distinto material en dos documentos (G30 frente a G25).
- **Medida distinta:** la misma puerta, ventana o recinto con medidas distintas.
- **Partida huérfana:** algo especificado en la EETT que no tiene precio en el presupuesto, o al revés.
- **Código o nomenclatura que no calza:** un plano cita la puerta P-7 y el cuadro de puertas llega hasta la P-6.
- **Unidad distinta:** una partida en m² en un documento y en m³ en otro.
#### Cómo clasifica la gravedad

| Gravedad | Criterio | Ejemplo |
|---|---|---|
| Alta | Afecta estructura, seguridad o una partida de alto costo | Calidad de hormigón distinta |
| Media | Cambia el costo o la terminación, pero no la seguridad | Revestimiento distinto en un baño |
| Baja | Error de forma sin efecto en obra | Nombre de recinto escrito distinto |

#### Salidas

- **Informe de compatibilización:** lista de hallazgos con evidencia, gravedad y responsable. Descargable en Excel o PDF.
- **Borradores de consulta:** un texto por hallazgo aprobado, listo para enviar al especialista o para el proceso de consultas de una licitación.
- **Registro de seguimiento:** estado de cada consulta (abierta, respondida, cerrada).
#### Características clave

- **Trazable:** cada hallazgo cita documento y página. Sin evidencia, no hay hallazgo.
- **Supervisado:** nunca modifica planos ni envía nada por su cuenta.
- **Configurable:** el usuario elige qué especialidades cruzar y qué gravedad mínima ver.
- **Aprende por proyecto:** recuerda los hallazgos descartados para no repetirlos.
- **En español técnico chileno:** entiende términos como radier, sobrecimiento, tabiquería o ITO.
#### Cómo medimos si funciona

| Métrica | Qué mide | Cómo la mostramos en la demo |
|---|---|---|
| Hallazgos verdaderos | Cuántos de los hallazgos son errores reales | Revisión de los hallazgos de una licitación real |
| Errores sembrados detectados | Si encuentra errores que sabemos que existen | Introducimos 10 errores en un set y contamos cuántos detecta |
| Tiempo de revisión | Cuánto tarda frente a una revisión manual | Cronómetro en vivo sobre un set completo |

### Por qué esta solución

Elegimos este agente porque ataca un problema que el propio gremio ha nombrado, no compite con lo que ya existe y se puede demostrar con datos reales en 46 horas. Estas son las razones, una por una.

#### Calza exacto con el Track 1

Es uno de los dos ejemplos que el Anexo 1 entrega para este track. Eso asegura el puntaje de **Pertinencia** (25%): el jurado no tiene que imaginar la conexión con el desafío.

#### Es un agente, no un chatbot

Las bases piden un agente que hace parte de un trabajo real. El nuestro hace una tarea que hoy hace una persona (revisar y cruzar documentos), actúa cuando se emite una revisión y produce un entregable concreto. No espera que alguien le haga preguntas.

#### No compite con lo que ya existe

| Herramienta | Qué revisa | Qué no revisa |
|---|---|---|
| Revi (CChC y CENIA) | Expedientes de permiso de edificación frente a la normativa (LGUC, OGUC, planes reguladores) | Si los documentos del proyecto calzan entre sí |
| BIM con detección de choques (Navisworks, Solibri) | Choques geométricos en un modelo 3D | Texto de EETT, itemizado y presupuesto; proyectos que solo están en PDF |
| Agente Compatibilizador | Coherencia entre EETT, planos, itemizado y presupuesto | Normativa urbana y choques geométricos |

Revi, desarrollado por la CChC junto a CENIA, ya opera en 12 municipios (). Proponer otro agente de permisos sería competir con la herramienta del organizador. El nuestro la complementa: Revi mira hacia afuera (la norma) y el nuestro mira hacia adentro (el propio proyecto).

#### Se puede probar con documentos públicos reales

Las licitaciones de obras del MOP, SERVIU y municipios en Mercado Público incluyen planos, EETT e itemizados descargables. Las bases aceptan explícitamente documentos públicos reales como insumo. Podemos mostrar hallazgos en un proyecto real y no en un caso inventado, lo que sube el puntaje de **Avance construido** y **Demostración funcional** (30% cada uno).

#### El alcance cabe en un fin de semana

La parte difícil (leer PDFs y tablas) es acotada si elegimos bien: cuadros y tablas, no dibujos. La comparación con reglas es directa, y la IA se usa solo donde hace falta interpretar lenguaje. Eso nos permite llegar a algo que funcione completo, en vez de algo ambicioso a medias.

#### Tiene impacto económico claro

Cada inconsistencia detectada antes de licitar evita una consulta en obra, un aumento de obra o un reclamo. Para el pitch, el argumento es simple: es más barato corregir un PDF que demoler un muro.

#### Tiene dueños en ambos lados del contrato

Lo puede usar el mandante antes de licitar (para entregar un proyecto mejor) y la constructora antes de ofertar (para detectar riesgos). Eso amplía el interés de las empresas socias de la CChC que estarán mirando.

### Las 5 preguntas

El Anexo 1 exige que toda solución responda estas cinco preguntas, y la rúbrica las evalúa en Valor de uso (20%) y en Claridad de la presentación de la final (20%). Estas son nuestras respuestas.

#### 1. ¿Quién es su dueño?

**El coordinador o la coordinadora de proyecto** del mandante o de la inmobiliaria. Es quien recibe los documentos de todos los especialistas y responde por que el proyecto llegue completo a licitación.

**Dueño secundario:** el jefe o la jefa del estudio de propuestas en una constructora, que lo usa para revisar una licitación antes de ofertar.

**Por qué:** son las personas que hoy hacen esta revisión a mano, o que pagan cuando no se hace.

#### 2. ¿Cuándo actúa?

- Cuando se carga una nueva revisión del set (por ejemplo, "emitido para licitación" o "emitido para construcción").
- Cuando un especialista sube un documento actualizado: el agente revisa solo lo que ese cambio afecta.
- A pedido, cuando el usuario quiere revisar un set descargado de una licitación.

**Por qué:** las inconsistencias nacen cuando un documento cambia y los demás no. Ese es el momento de revisar.

#### 3. ¿Hasta dónde llega sola?

| Lo hace solo | Necesita aprobación humana | Nunca lo hace |
|---|---|---|
| Leer y extraer datos de los documentos | Enviar una consulta a un especialista | Modificar planos o especificaciones |
| Comparar fuentes y detectar diferencias | Cerrar un hallazgo como resuelto | Decidir cuál de las dos versiones es la correcta |
| Clasificar gravedad y sugerir responsable | Cambiar la gravedad asignada | Comunicarse con terceros por su cuenta |
| Redactar el borrador de la consulta |  |  |

**Por qué:** decidir cuál versión es la correcta es una decisión técnica y contractual. Le corresponde a un profesional con responsabilidad, no a la IA.

#### 4. ¿Cómo se corrige?

- **Cada hallazgo muestra su evidencia** (documento, página y texto exacto). El usuario puede verificarlo en segundos.
- **El usuario descarta un hallazgo y dice por qué** ("son recintos distintos", "la EETT manda sobre el plano"). El agente guarda esa regla para el resto del proyecto.
- **El usuario puede editar** la gravedad, el responsable o el texto de la consulta antes de enviarla.
- **Todo queda registrado:** quién aprobó, quién descartó y cuándo.

**Por qué:** un agente que se equivoca y no se puede corregir pierde la confianza del usuario en una semana.

#### 5. ¿Qué necesita para funcionar en una empresa real?

- **Documentos en PDF con texto seleccionable** (no escaneados) o en Excel y Word.
- **Una nomenclatura mínima:** que recintos, puertas y partidas tengan códigos o nombres consistentes.
- **Un responsable que valide** los hallazgos, con 30 a 60 minutos por revisión del set.
- **Acuerdos de confidencialidad y seguridad de datos:** los proyectos privados son información sensible.
- **Integración futura (no para el hackathon):** conexión con el gestor documental de la empresa o con la plataforma donde se reciben las consultas de licitación.

**Por qué:** responder esto con honestidad muestra al jurado que entendemos qué falta entre un prototipo y un piloto real.

**Fuentes**

- Bases Generales Hack CChC 2026, versión 3 (3 de diciembre de 2026), incluidos los Anexos 1, 2 y 3.
- Pauta: CChC sobre trabas y nudos críticos de los proyectos de construcción
- UC: propuestas para reducir atrasos y aumentos de costo en infraestructura pública
- El Diario Inmobiliario vía FEN U. de Chile: Revi, IA para revisión de permisos
- El Desconcierto: BIM, gemelos digitales e IA en Chile
- ChileCompra: nuevo portal API de Mercado Público
