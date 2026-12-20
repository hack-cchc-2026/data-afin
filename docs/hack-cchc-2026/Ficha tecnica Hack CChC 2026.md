<!-- Réplica en Markdown de «Ficha tecnica Hack CChC 2026.docx». El original manda. -->

# Ficha técnica

**Agente compatibilizador de proyecto**

| Concurso | Hack CChC 2026 · 18 al 20 de diciembre de 2026, Santiago |
|---|---|
| Track | 01 · Agentes para el desarrollo del proyecto |
| Equipo | Data Afín |
| Integrantes | [Nombre y rol de cada integrante] |
| En una frase | Un agente que revisa que los documentos de un proyecto digan lo mismo antes de licitarlo o construirlo, y prepara las consultas para corregir lo que no calza. |

## 1. Problema

Un proyecto de construcción se describe en muchos documentos hechos por equipos distintos: planos de arquitectura, planos de cálculo, planos de especialidades, especificaciones técnicas (EETT), itemizado y presupuesto. Cuando esos documentos no coinciden entre sí, el error no se ve en la oficina: aparece en la obra.

Ejemplos típicos:

- La EETT pide un hormigón G30 y el plano de cálculo indica G25.
- La puerta P-3 tiene un ancho en el cuadro de puertas y otro en la planta.
- Un recinto tiene porcelanato en el cuadro de terminaciones, pero la partida no está en el itemizado.

Cada inconsistencia que llega a obra se transforma en una consulta (RDI), en espera, en una modificación de contrato o en un adicional. La revisión cruzada hoy se hace a mano, con poco tiempo y depende de la experiencia de quien revisa.

**Por qué importa en Chile.** La CChC ha señalado que buena parte de los problemas de los proyectos parte por la baja calidad del diseño, y que en Chile se invierte en diseño entre cinco y siete veces menos que en países de referencia [1]. Un estudio de la Universidad Católica sobre obras viales públicas encontró que, en la etapa de diseño, las causas ligadas al diseñador explican el 43% de las modificaciones que generan atrasos y mayores costos [2].

**Lo que hoy no está cubierto.** Las herramientas BIM detectan choques geométricos entre modelos 3D, pero no comparan textos, cuadros y cantidades. La herramienta Revi, de la CChC y CENIA, revisa expedientes de permisos frente a la normativa urbanística [3]. Ninguna de las dos revisa la coherencia interna entre los documentos del proyecto.

## 2. Usuario

| Usuario | Qué gana |
|---|---|
| Coordinador de proyecto (inmobiliaria o mandante) | Detecta inconsistencias antes de licitar o emitir para construcción, cuando corregir es barato. |
| Estudio de propuestas (constructora) | Identifica riesgos y vacíos del proyecto antes de ofertar, y formula consultas en el período de preguntas de la licitación. |
| Oficinas de arquitectura, cálculo y especialidades | Reciben consultas concretas, con la página y el documento exactos, en vez de observaciones vagas. |

**Dueño del agente:** el coordinador de proyecto. Es quien lo activa, revisa sus hallazgos y decide qué consultas se envían.

## 3. Desafío elegido

Track 01, Agentes para el desarrollo del proyecto. Su meta declarada es un proyecto completo y bien coordinado en cada etapa. Nuestra propuesta corresponde a uno de los ejemplos que publica el propio track: un agente que detecta inconsistencias entre arquitectura, cálculo y especialidades.

**Problema específico que resolvemos:** la falta de coherencia entre especificaciones técnicas, cuadros de los planos e itemizado en el momento en que el proyecto se emite para licitación o para construcción.

## 4. Solución

### Cómo funciona

- **Recibe el set de documentos.** El usuario sube los PDF del proyecto: EETT, planos e itemizado.
- **Extrae los datos.** Convierte cada documento en una lista ordenada de elementos: recinto, partida, material, medida y cantidad, guardando de qué documento y página viene cada dato.
- **Cruza la información.** Compara el mismo elemento en todos los documentos donde aparece y marca las diferencias.
- **Clasifica y explica.** Ordena cada hallazgo por gravedad (alta, media o baja), indica qué especialista debe responder y muestra la evidencia lado a lado.
- **Redacta las consultas.** Prepara un borrador de consulta para cada especialista, listo para revisar.
- **Espera la aprobación.** El coordinador aprueba, edita o descarta cada hallazgo. Nada se envía sin su visto bueno.
### Las cinco preguntas del track

| Pregunta | Respuesta |
|---|---|
| ¿Quién es su dueño? | El coordinador de proyecto de la inmobiliaria o del mandante. |
| ¿Cuándo actúa? | Cada vez que se emite una revisión del set de documentos (para licitación o para construcción) o se sube un documento nuevo. |
| ¿Hasta dónde llega solo? | Detecta, clasifica, muestra la evidencia y redacta. No modifica planos ni envía consultas: eso lo decide una persona. |
| ¿Cómo se corrige? | El usuario marca cada hallazgo como válido o como falso positivo. Esas marcas quedan como reglas del proyecto y el agente no repite el mismo error. |
| ¿Qué necesita para funcionar en una empresa real? | Documentos en PDF con texto (no escaneados) o modelos IFC, una nomenclatura común de recintos y partidas, y una persona responsable de validar los resultados. |

### Alcance del prototipo

Durante las tres jornadas construiremos el flujo completo para arquitectura y una especialidad, probado con documentos de licitaciones públicas reales. Preferimos una revisión profunda y verificable de pocos documentos antes que una revisión superficial de muchos.

## 5. Uso de inteligencia artificial

La IA se usa donde aporta, y las comparaciones se hacen con reglas que se pueden auditar.

| Etapa | Qué hace | Herramienta |
|---|---|---|
| Lectura de EETT | Entiende texto libre y lo convierte en datos ordenados (partida, material, exigencia). | Modelo de lenguaje (LLM) |
| Lectura de cuadros en planos | Reconoce tablas de puertas, ventanas y terminaciones dentro de los planos. | Extracción de texto del PDF y, si hace falta, modelo de visión |
| Comparación | Compara el mismo elemento entre documentos. | Reglas programadas (sin IA), para que cada resultado sea reproducible |
| Clasificación | Distingue diferencias relevantes de diferencias de redacción y asigna gravedad. | Modelo de lenguaje (LLM) |
| Redacción | Escribe la consulta para cada especialista, citando documento y página. | Modelo de lenguaje (LLM) |

**Control de errores de la IA.** Cada hallazgo muestra el texto original de donde salió, para que el usuario pueda verificarlo en segundos. Si el agente no encuentra evidencia en el documento, no reporta el hallazgo.

**Declaración.** Declararemos en el check-in los modelos, APIs y librerías utilizados, como piden las bases del concurso [4].

## 6. Datos utilizados

| Dato | Uso | Origen |
|---|---|---|
| Bases, EETT, planos e itemizados de licitaciones públicas de edificación | Casos reales para construir y demostrar el agente. | Mercado Público (documentos públicos) |
| Inconsistencias sembradas a propósito | Medir cuántos errores conocidos detecta el agente y cuántas falsas alarmas genera. | Creadas por el equipo, declaradas como tales |
| Material anonimizado de empresas socias | Probar con documentos de proyectos privados, si la organización lo facilita. | Empresas socias de la CChC, vía organización |
| Normativa de referencia (OGUC, NCh) | Contexto para clasificar la gravedad de un hallazgo. | Fuentes oficiales públicas |

**Datos personales:** el prototipo no usa datos personales. Si un documento contiene nombres o RUT, se eliminan antes de procesarlo, conforme a la Ley N° 19.628 y a las bases del concurso [4].

## 7. Fuentes

- Pauta (2022). Presidente de la CChC: “Es urgente que el Estado genere un nuevo trato a los proyectos de construcción”.
- Pontificia Universidad Católica de Chile. Investigadores UC presentan propuestas para reducir atrasos y aumento de costos en proyectos de infraestructura pública en Chile.
- El Diario Inmobiliario / FEN U. de Chile (julio 2026). IA para revisión de permisos de edificación (Revi).
- Cámara Chilena de la Construcción. Bases Generales Hack CChC 2026, versión 3 (3 de diciembre de 2026), incluido el Anexo 1 (Líneas temáticas).
- El Desconcierto (agosto 2026). BIM, gemelos digitales e IA: las tecnologías que impulsan la construcción sostenible en Chile.
- Mercado Público, plataforma de compras públicas del Estado de Chile.
