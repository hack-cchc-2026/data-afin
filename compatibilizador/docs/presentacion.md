# Presentación del proyecto

Hack CChC 2026, Track 01. Las láminas están en [laminas.pdf](laminas.pdf).

## El problema

Los documentos de una obra se contradicen entre sí. En una licitación pública real, el Centro Comunitario
Rauco de Chonchi (`4318-24-LP26`), las especificaciones piden el alero de 6 mm y el plano dice 8 mm. Quien
estudia la propuesta tiene que encontrar eso en 32 documentos y 146 páginas, con pocos días.

## Cómo responde a la rúbrica

| Criterio | Qué se puede ver |
|---|---|
| Avance construido, 30 % | La aplicación completa: subir un ZIP, ver los hallazgos con su cita, aprobar o descartar y descargar la oferta en Excel. El historial de commits guarda la hora de cada avance |
| Pertinencia, 25 % | Dos ejemplos del Track 01: detectar inconsistencias y preparar la primera versión de la oferta |
| Decisiones técnicas, 25 % | La IA solo empareja; el código compara y verifica cada cita en su página |
| Valor de uso, 20 % | Subir, revisar, decidir y descargar, con la evidencia al lado |

## Cómo funciona

1. El navegador envía el ZIP al servidor, escrito en Python.
2. Se extrae el texto con PyMuPDF, openpyxl, xlrd y python-docx. Las páginas escaneadas se leen con
   RapidOCR en el propio equipo.
3. Se cruzan las especificaciones con el itemizado y con los planos, y las láminas entre especialidades.
4. DeepSeek responde una sola pregunta: qué textos hablan del mismo elemento. No compara ni escribe citas.
5. El código compara los valores y busca cada cita en su página. Lo que no se ubica se descarta.
6. Una persona aprueba o descarta. Lo aprobado queda como consulta para el proyectista. Quien entra con el
   enlace común también puede hacerlo, pero sus decisiones quedan solo en su navegador.

## Qué se midió

Medido el 19 de diciembre de 2026. Las primeras tres corridas por licitación dieron los mismos hallazgos.
Al repetir seis más, Lin Lin dio lo mismo en las seis y Rauco dio 7 en cinco y 6 en una: la IA no siempre
empareja igual. Desde entonces se guarda cada respuesta completa de la IA, y revisar otra vez los mismos
documentos da el mismo resultado.

| Licitación | Documentos | Páginas | Hallazgos | Citas en su página |
|---|---|---|---|---|
| Rauco, `4318-24-LP26` | 32 | 146 | 7 | 13 de 13 |
| Lin Lin, `3768-26-LP26` | 10 | 108 | 3 | 6 de 6 |
| Tierra Amarilla, `4483-33-LP26` | 22 | 144 | 0 | Sin hallazgos |

Hay 206 pruebas automáticas: 197 en Python y 9 en JavaScript. La IA cuesta diez centavos de dólar o
menos por licitación, con la tarifa publicada más alta.

## Preguntas frecuentes

**¿Por qué esta solución?** El Track 01 la pone como ejemplo y el problema existe: apareció en una
licitación pública real.

**¿Por qué estas tecnologías?** Python tiene buenas librerías para leer PDF, Excel y Word. A la IA se le deja
solo lo que el código hace mal: reconocer que dos nombres distintos son la misma cosa.

**¿Qué la diferencia de un chat?** Un chat puede inventar una cita. Aquí cada cita se busca en su página y, si
no está, el hallazgo no se muestra.

**¿Qué pasa si aumentan los usuarios?** Hoy corre en un computador: revisa un proyecto a la vez y deja hasta
10 en fila. Para crecer habría que llevarlo a un servidor y revisar varios en paralelo. No se ha probado con
carga.

**¿Cómo beneficia al usuario?** Le dice dónde mirar, con la página exacta, y le deja redactada la consulta y
armado el Excel. Cuánto tiempo ahorra no se ha medido.

## Límites conocidos

- Lee el texto de los planos, no el dibujo. Los archivos de AutoCAD hay que pasarlos a PDF.
- Ningún profesional ha validado los hallazgos: la precisión no está medida.
- En Rauco, «Dado de hormigón: G25 en EETT y G20 en plano» es falso: compara una fundación con la base de un
  poste del cerco. Se descarta en la aplicación con su motivo.
- En Rauco se le escapó una diferencia: el estacionamiento pide G25 en las especificaciones y G20 en la
  lámina 5.
- En estas tres licitaciones no aparecieron diferencias entre arquitectura y cálculo.
- Guardar las respuestas de la IA hace repetible el resultado, no más correcto: si se equivocó, el error también
  se repite.
- Los precios de la oferta los pone una persona.
