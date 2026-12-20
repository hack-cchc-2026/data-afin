# Cumplimiento de los lineamientos del Hack CChC 2026

Revisión del 19 de diciembre de 2026 para la Plataforma 1, según la guía y la propuesta del equipo
en `docs/hack-cchc-2026/`, en la raíz del repositorio (no viene si se copia solo esta carpeta).
**Las bases originales no se han revisado**: antes de entregar hay que
contrastar esta lista con ellas.

| Lineamiento | Estado | Respaldo o lo que falta |
|---|---|---|
| Trabajo previo declarado | Por confirmar | El equipo debe confirmar qué declaró y actualizarlo con la organización |
| IA para programar declarada | Por confirmar | Se usó Claude (Anthropic); está en `bitacora.md`. Falta confirmarlo en la declaración |
| Modelos, API y librerías declarados | Por confirmar | Lista más abajo |
| Avance durante el evento | En curso | Commits con su hora real. El commit inicial reúne trabajo hecho desde otras cuentas del equipo |
| El equipo puede explicar lo que presenta | Por preparar | Repasar `plan.md`, `bitacora.md` y las reglas del cruce |
| Agente que lee la licitación y prepara la primera oferta | Cumple en parte | Excel con partidas, plazos, requisitos y consultas; los precios los pone una persona. Con una licitación real dejó 149 partidas por cotizar |
| Agente que detecta inconsistencias entre arquitectura, cálculo y especialidades | Cumple en parte | Compara grados de hormigón y medidas escritas en los planos; no interpreta el dibujo. En la licitación real las diferencias salieron entre EETT y planos, no entre especialidades |
| Evidencia en cada hallazgo | Cumple | Sin cita ubicada literal en el texto leído del documento, el hallazgo no se muestra. En páginas escaneadas ese texto sale de leer la imagen y puede traer errores: se compara con el recorte |
| Aprobación de una persona | Cumple | Nada se envía solo; cada hallazgo se aprueba o descarta, y lo decidido lo ve todo el equipo. No se guarda quién decidió. El Excel de oferta se arma antes de esas decisiones: es un borrador |
| Sin datos personales en pantalla | Cumple en parte | Se tapan líneas con RUT y rótulos de profesionales; revisar a ojo los recortes de la demostración |
| Origen de los datos declarado | Por confirmar | La demostración usa documentos públicos de Mercado Público. Las pruebas automáticas usan textos inventados por el equipo |
| Demostración con una licitación real | Cumple | `4318-24-LP26` (Rauco), con EETT, planos e itemizado: 7 hallazgos. Falta que los valide un profesional |
| Cinco hallazgos reales verificados | En curso | Hay 10 en tres licitaciones reales, con sus citas ubicadas. Uno es falso. Falta la validación profesional |
| Set sembrado de 15 a 20 errores y métricas | Pendiente | No hay precisión ni exhaustividad medidas |
| El descarte afecta revisiones siguientes | Cumple en parte | La decisión vale para otra revisión de los mismos documentos. No se aplica a otra licitación ni si cambia un documento |
| Video de respaldo, láminas y preguntas | Cumple | Láminas en `laminas.pdf` y respuestas en `presentacion.md`. El video lo guarda el equipo, fuera del repositorio |

## Para la declaración

- **Programación asistida:** Claude (Anthropic).
- **Modelo dentro de la aplicación:** DeepSeek, `deepseek-chat`. Recibe fragmentos de EETT y planos.
- **Librerías:** PyMuPDF (licencia AGPL o comercial), python-docx, openpyxl, xlrd, httpx, tenacity,
  pydantic, RapidOCR con sus modelos PP-OCR y ONNX Runtime.
- **Publicación:** túnel rápido de Cloudflare.
- **Datos:** listado, fichas y documentos públicos de Mercado Público y EETT públicas de Renca. Las
  pruebas automáticas usan textos inventados.
