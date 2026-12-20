# Plan

Estados: pendiente, en curso, hecho. Un módulo se cierra con las pruebas de su fila.

| Id | Módulo | Qué hace | Depende de | Estado | Criterio de cierre |
|---|---|---|---|---|---|
| M01 | `config.py` | Rutas de datos, entorno y escritura atómica | — | hecho | `tests/test_config.py`: variable de entorno, códigos inválidos, escritura atómica, secreto ausente |
| M02 | `recepcion.py` | Guarda y extrae el ZIP subido | M01 | hecho | `tests/test_recepcion.py`: duplicados, no ZIP, ruta que se sale, tope de tamaño |
| M03 | `extraccion.py` | Texto por página con la posición de cada línea | M01, M02 | hecho | `tests/test_extraccion.py`: posiciones, páginas sin texto, hojas, formato no admitido, sin repetir |
| M04 | `itemizado.py` | Lee el itemizado `.xls` o `.xlsx` | M03 | hecho | `tests/test_itemizado.py`: celdas, números de partida, líneas literales, capítulos |
| M05 | `reglas.py` | Reglas entre EETT e itemizado | M03, M04 | hecho | `tests/test_reglas.py`: salen los seis identificadores esperados y ninguno más |
| M06 | `planos.py` | Cruce de EETT con planos, por código y con DeepSeek | M05 | hecho | `tests/test_planos.py`: diferencias, un solo candidato por código, respuestas inválidas, sin modelo; `tests/test_escaneos.py`: descartes con motivo, atributos distintos, nombres que el modelo inventa |
| M07 | `cruce.py` | Corre los cruces posibles de un proyecto | M04, M05, M06 | hecho | `tests/test_cruce.py`: sin EETT, solo EETT, archivo siempre escrito, varias EETT e itemizados |
| M08 | `paquete.py` | Verifica las citas y arma lo que lee el sitio | M03, M07 | hecho | `tests/test_paquete.py`: cita literal, descartes con motivo, recortes, índice |
| M09 | `flujo.py` | Encadena extracción, cruce y paquete | M03, M07, M08 | hecho | Prueba de punta a punta |
| M10 | `servidor.py` | Sirve el sitio y recibe el ZIP | M02, M09 | hecho | `tests/test_servidor.py`: subida, turno, errores, clave, rutas |
| M11 | sitio web | Proyecto, hallazgos, oferta, consultas y proyectos | M08, M10 | hecho | Revisión en el navegador sin errores de consola |
| M12 | `condiciones.py` | Plazos, requisitos y costos de las bases, con su cita | M03 | hecho | `tests/test_condiciones.py`: plazo, requisito y causal con su cita |
| M13 | `oferta.py` | Primera versión de la oferta en Excel | M04, M07, M08, M12 | hecho | `tests/test_oferta.py`: no inventa precios, marca lo dudoso, texto que no se vuelve fórmula |
| M14 | `planos.py` | Cruce entre arquitectura, cálculo y especialidades | M06 | hecho | `tests/test_oferta.py`: por código, con modelo, una sola especialidad |
| M15 | `imagen.py` | Lee páginas escaneadas en el mismo servidor | M03 | hecho | `tests/test_escaneos.py`: página escaneada, lecturas dudosas, itemizado «N° / ITEM», parejas falsas |
| M16 | `mercado.py` | Busca obras de construcción y recoge los documentos descargados | M02, M10 | hecho | `tests/test_mercado.py`: solo construcción, permisos, subida a mano, rechazo del sitio, del listado a la revisión |
| M17 | `decisiones.py` | Guarda en el servidor lo aprobado y lo descartado | M08, M10 | hecho | `tests/test_decisiones.py`: se comparte, vale para otra revisión, permisos, datos inválidos |
| M18 | `web/marcador.js` | Marca en Mercado Público los adjuntos útiles, en tandas de menos de 20 MB | M16 | en curso | `tests/web.test.js` en una página simulada; falta probarlo en la página real |
