"use strict";

// Diagrama interactivo del agente. Describe lo que hace el código en src/compatibilizador.
// x e y: fracción del ancho y fila, en pantalla ancha y en pantalla angosta.
const NODOS = {
  buscar: { dibujo: "busca", nombre: "Busca la obra", ancho: [0.07, 0.17], angosto: [0.27, 0],
    hace: "Baja cada día el listado de Mercado Público, deja solo las obras de construcción abiertas y lee la ficha de la que elijas.",
    entra: "Listado público de licitaciones", sale: "Obras abiertas, con sus fechas", cuida: "Trabaja solo con construcción: lo de otro rubro no aparece ni se puede abrir.",
    dato: () => (paquete.licitacion.origen ? `Licitación ${paquete.licitacion.origen.codigo}` : "Se subió a mano") },
  descarga: { dibujo: "persona", nombre: "Descarga una persona", quien: "persona", ancho: [0.07, 0.45], angosto: [0.73, 0],
    hace: "Mercado Público pide un captcha para entregar los documentos. La persona lo responde y descarga; el agente los recoge y sigue solo.",
    entra: "Página de adjuntos de la licitación", sale: "El ZIP con los documentos", cuida: "El agente no salta el captcha. Una obra se descarga una sola vez: después usa los documentos guardados.",
    dato: () => (paquete.licitacion.origen ? "Documentos recogidos tras la descarga" : "No hizo falta") },
  zip: { dibujo: "zip", nombre: "Recibe el ZIP", ancho: [0.07, 0.73], angosto: [0.5, 1],
    hace: "Guarda el archivo, extrae también los ZIP, RAR, 7z y KMZ que vengan adentro y registra cada documento una sola vez.",
    entra: "El ZIP del proyecto", sale: "Lista de documentos", cuida: "Rechaza rutas que se salen de la carpeta, archivos dañados y los que se inflan de más.",
    dato: () => `${paquete.documentos.length} documentos leídos` },
  leer: { dibujo: "hoja", nombre: "Lee el texto", ancho: [0.23, 0.5], angosto: [0.5, 2],
    hace: "Saca el texto de PDF, Word y Excel y guarda en qué página y lugar está cada línea.",
    entra: "PDF, DOCX y XLSX; el itemizado, también en XLS", sale: "Texto con su posición", cuida: "Las páginas escaneadas se leen de la imagen en este mismo servidor, con la tarjeta gráfica si hay. Pueden traer errores: se avisa y se compara con el recorte. Un documento ya leído no se vuelve a leer, aunque llegue en otro proyecto.",
    dato: () => `${paquete.documentos.reduce((n, d) => n + d.paginas, 0)} páginas` },
  reglas: { dibujo: "regla", nombre: "EETT contra itemizado", ancho: [0.42, 0.09], angosto: [0.27, 3],
    hace: "Compara cada partida de las especificaciones con su fila del itemizado: grado de hormigón, medidas, numeración y si falta en uno de los dos. No compara cantidades ni unidades.",
    entra: "Títulos de EETT y filas del Excel", sale: "Diferencias candidatas", cuida: "Solo reglas de código. Si se leyeron muy pocos títulos, no afirma que falten partidas. Con varias EETT o varios itemizados los cruza todos y avisa lo que no pudo comparar.",
    dato: () => `${contar((h) => /^R\d/.test(h.id))} hallazgos por esta vía` },
  nombres: { dibujo: "plano", nombre: "EETT contra planos", ancho: [0.42, 0.295], angosto: [0.73, 3],
    hace: "Busca en los planos los rótulos que nombran una partida y compara sus valores.",
    entra: "Rótulos de los planos", sale: "Diferencias candidatas", cuida: "Lo que el código resuelve aquí no se envía a DeepSeek.",
    dato: () => `${contar((h) => h.id.startsWith("RP-"))} hallazgos por esta vía` },
  laminas: { dibujo: "distinto", nombre: "Plano contra plano", ancho: [0.42, 0.5], angosto: [0.27, 4],
    hace: "Compara arquitectura, cálculo y especialidades entre sí: el mismo rótulo con otro valor en otra lámina.",
    entra: "Rótulos de dos especialidades", sale: "Diferencias candidatas", cuida: "Si un elemento tiene varios valores en su propio plano, no se compara: no se sabe cuál es.",
    dato: () => `${contar((h) => h.id.startsWith("RL-"))} hallazgos por esta vía` },
  ia: { dibujo: "chip", nombre: "DeepSeek empareja", quien: "ia", ancho: [0.42, 0.705], angosto: [0.73, 4],
    hace: "Responde una sola pregunta: qué rótulo y qué texto, de las EETT o de otro plano, hablan del mismo elemento.",
    entra: "Fragmentos cortos, sin líneas con RUT ni rótulos de profesionales", sale: "Parejas de elementos", cuida: "No compara valores, no escribe citas y no redacta.",
    dato: () => (sinModelo() ? "No se usó en esta revisión" : `${contar((h) => /^I[AL]-/.test(h.id))} hallazgos partieron de una pareja suya`) },
  comparar: { dibujo: "distinto", nombre: "El código compara", ancho: [0.585, 0.705], angosto: [0.73, 5],
    hace: "Toma cada pareja y compara los valores. Si coinciden, no hay hallazgo. Si difiere, redacta la consulta.",
    entra: "Parejas de DeepSeek", sale: "Diferencias candidatas", cuida: "Deja fuera los textos con varias dimensiones: no se sabe cuál es cuál. También las diferencias que otro documento explica, y anota el motivo.",
    dato: () => (sinModelo() ? "Sin parejas que comparar" : `${contar((h) => /^I[AL]-/.test(h.id))} diferencias confirmadas`) },
  bases: { dibujo: "bases", nombre: "Lee las bases", ancho: [0.42, 0.91], angosto: [0.27, 5],
    hace: "Busca plazos, requisitos, costos y el orden de prelación.",
    entra: "Bases administrativas", sale: "Condiciones de la oferta", cuida: "Puede haber exigencias redactadas de otra forma: hay que leer las bases completas.",
    dato: () => { const c = paquete.condiciones || {}; return `${(c.plazos || []).length} plazos y ${(c.requisitos || []).length} requisitos con cita`; } },
  verificar: { dibujo: "escudo", nombre: "Verifica cada cita", ancho: [0.75, 0.4], angosto: [0.5, 6],
    hace: "Busca el texto exacto de cada cita en la página que dice, sin distinguir mayúsculas, tildes ni espacios repetidos. Es la regla central: sin cita literal no hay hallazgo.",
    entra: "Todos los candidatos", sale: "Solo lo que se puede comprobar", cuida: "Vale igual para las reglas y para lo que partió de DeepSeek.",
    dato: () => `${paquete.hallazgos.reduce((n, h) => n + h.citas.length, 0)} citas comprobadas` },
  fuera: { dibujo: "fuera", nombre: "Descartado", ancho: [0.75, 0.8], angosto: [0.27, 7],
    hace: "Queda fuera lo que no aparece literal en el documento y las parejas de DeepSeek que otra parte de los documentos explica o que repiten otra.",
    entra: "Candidatos sin cita o ya explicados", sale: "Un registro con el motivo", cuida: "Nada se borra en silencio: cada motivo se lee en «Documentos leídos».",
    dato: () => `${paquete.sin_verificar.length + (paquete.descartados || []).length} candidatos descartados` },
  hallazgos: { dibujo: "lista", nombre: "Hallazgo con recorte", ancho: [0.925, 0.13], angosto: [0.73, 7],
    hace: "Arma la ficha con el texto, la página y el recorte resaltado de cada documento.",
    entra: "Diferencias verificadas", sale: "Bandeja de hallazgos", cuida: "Los recortes tapan las líneas con RUT y los rótulos de profesionales.",
    dato: () => `${paquete.hallazgos.length} hallazgos` },
  oferta: { dibujo: "moneda", nombre: "Primera oferta", ancho: [0.925, 0.43], angosto: [0.73, 8],
    hace: "Arma un Excel con las partidas, los plazos, los requisitos y las consultas, y marca qué aclarar antes de poner precio.",
    entra: "Partidas, bases y hallazgos verificados", sale: "Borrador de oferta en Excel", cuida: "No inventa precios: los deja en amarillo para que los ponga una persona.",
    dato: () => (paquete.oferta ? `${paquete.oferta.filas.filter((f) => !f.titulo).length} partidas listas para cotizar` : "Sin borrador en esta revisión") },
  persona: { dibujo: "persona", nombre: "Decide una persona", quien: "persona", ancho: [0.925, 0.73], angosto: [0.73, 9],
    hace: "Aprueba, edita o descarta cada hallazgo, descarga las consultas y completa los precios.",
    entra: "Hallazgos y su evidencia", sale: "Consultas y oferta completa", cuida: "El agente no envía nada por su cuenta. Lo decidido vale para todo el equipo y para otra revisión de los mismos documentos. Cambiarlo exige el enlace con permiso.",
    dato: () => `${contar((h) => decision(h).estado !== "nuevo")} de ${paquete.hallazgos.length} ya revisados` },
};
const VIAS = [["buscar", "descarga"], ["descarga", "zip"], ["zip", "leer"], ["leer", "reglas"], ["leer", "nombres"], ["leer", "laminas"], ["leer", "ia"], ["leer", "bases"], ["ia", "comparar"], ["comparar", "fuera"],
  ["reglas", "verificar"], ["nombres", "verificar"], ["laminas", "verificar"], ["comparar", "verificar"], ["bases", "verificar"],
  ["verificar", "fuera"], ["verificar", "hallazgos"], ["hallazgos", "oferta"], ["oferta", "persona"]];
const QUIEN = { ia: "Lo hace DeepSeek", persona: "Lo hace una persona" };

const contar = (filtra) => paquete.hallazgos.filter(filtra).length;
const sinModelo = () => !paquete.documentos.some((d) => d.tipo.startsWith("plano")) || (paquete.avisos || []).some((a) => a.includes("sin modelo"));

function rutaDe(hallazgo) {
  const medio = /^I[AL]-/.test(hallazgo.id) ? ["ia", "comparar"] : [{ "RP-": "nombres", "RL-": "laminas" }[hallazgo.id.slice(0, 3)] || "reglas"];
  return [...(paquete.licitacion.origen ? ["buscar", "descarga"] : []), "zip", "leer", ...medio, "verificar", "hallazgos", "oferta", "persona"];
}

function vistaAgente() {
  let activo = "verificar", ruta = null, andando = false, turno = 0;
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", "vias");
  svg.setAttribute("aria-hidden", "true");
  const botones = Object.fromEntries(Object.entries(NODOS).map(([id, n]) => [id, el("button", {
    type: "button", class: "nodo " + (n.quien || ""), onclick: () => { parar(); elegir(id); },
  }, icono(n.dibujo, 26), n.nombre)]));
  const mapa = el("div", { class: "mapa" }, svg, Object.values(botones));
  const ficha = el("div", { class: "ficha", "aria-live": "polite" });
  let vias = [];

  function trazar() {
    const ancho = mapa.clientWidth;
    if (!ancho) return;
    const angosto = ancho < 1000;
    const alto = angosto ? 10 * 112 : 560;
    mapa.style.height = alto + "px";
    const centro = {};
    for (const [id, n] of Object.entries(NODOS)) {
      const [x, y] = angosto ? n.angosto : n.ancho;
      centro[id] = [Math.round(x * ancho), Math.round(angosto ? y * 112 + 56 : y * alto)];
      botones[id].style.left = centro[id][0] + "px";
      botones[id].style.top = centro[id][1] + "px";
    }
    svg.replaceChildren();
    mapa.querySelectorAll(".bit").forEach((b) => b.remove());
    vias = VIAS.map(([de, a], n) => {
      const [x1, y1] = centro[de], [x2, y2] = centro[a];
      const vertical = angosto || x1 === x2;
      const d = vertical ? `M${x1} ${y1}C${x1} ${(y1 + y2) / 2} ${x2} ${(y1 + y2) / 2} ${x2} ${y2}` : `M${x1} ${y1}C${(x1 + x2) / 2} ${y1} ${(x1 + x2) / 2} ${y2} ${x2} ${y2}`;
      const via = document.createElementNS("http://www.w3.org/2000/svg", "path");
      via.setAttribute("d", d);
      svg.append(via);
      const bit = el("span", { class: `bit ${de === "ia" || a === "ia" ? "ia" : a === "fuera" ? "fuera" : ""}` });
      bit.style.offsetPath = `path("${d}")`;
      bit.style.animationDelay = `${-n * 0.55}s`;
      svg.after(bit);
      return { de, a, via, bit };
    });
    marcar();
  }

  function marcar() {
    mapa.classList.toggle("ruta", Boolean(ruta));
    for (const [id, boton] of Object.entries(botones)) {
      boton.setAttribute("aria-pressed", String(id === activo));
      boton.classList.toggle("en-ruta", Boolean(ruta?.includes(id)));
    }
    for (const { de, a, via, bit } of vias) {
      const dentro = Boolean(ruta?.includes(de) && ruta.includes(a));
      via.setAttribute("class", `via ${a === "fuera" ? "cruda" : ""} ${dentro ? "en-ruta" : ""} ${dentro || (!ruta && (de === activo || a === activo)) ? "viva" : ""}`);
      bit.classList.toggle("en-ruta", dentro);
    }
  }

  function elegir(id) {
    activo = id;
    const n = NODOS[id];
    const dato = (rotulo, valor) => [el("dt", null, rotulo), el("dd", null, valor)];
    ficha.replaceChildren(
      el("div", null, el("h2", null, n.nombre), el("p", null, n.hace),
        el("p", null, el("b", null, n.quien ? QUIEN[n.quien] : "Lo hace el código"), ". ", n.cuida)),
      el("dl", null, dato("Entra", n.entra), dato("Sale", n.sale),
        paquete ? dato(`En «${paquete.licitacion.nombre}»`, n.dato()) : null));
    marcar();
  }

  const orden = () => ruta || Object.keys(NODOS);
  function parar() {
    andando = false;
    recorrer.textContent = "Recorrer paso a paso";
  }
  const recorrer = el("button", { type: "button", class: "boton", onclick: () => {
    if (andando) { parar(); return; }
    andando = true;
    turno = 0;
    recorrer.textContent = "Detener recorrido";
    elegir(orden()[0]);
  } }, "Recorrer paso a paso");

  const hallazgos = paquete?.hallazgos || [];
  const seguir = hallazgos.length > 0 && selector("Sigue el camino de un hallazgo",
    [["", "Ver el agente completo"], ...hallazgos.map((h) => [h.id, h.titulo])], "", (id) => {
      parar();
      const h = hallazgos.find((x) => x.id === id);
      ruta = h ? rutaDe(h) : null;
      elegir(ruta ? ruta[2] : "verificar");
    });

  elegir(activo);
  latir(mapa, 2600, () => {
    if (!andando || document.hidden) return;
    turno += 1;
    if (turno >= orden().length) parar();
    else elegir(orden()[turno]);
  });
  // El observador avisa al entrar en pantalla y en cada cambio de ancho.
  let previo = 0;
  new ResizeObserver(() => {
    if (mapa.clientWidth !== previo) { previo = mapa.clientWidth; trazar(); }
  }).observe(mapa);

  return [el("section", { class: "ancha agente" },
    el("div", { class: "titular" }, el("h1", null, "Así trabaja el agente"),
      el("p", null, "El código lee, compara y comprueba. DeepSeek solo reconoce cuándo dos textos hablan de lo mismo. Toca cualquier etapa para ver el detalle.")),
    el("div", { class: "acciones" }, recorrer, seguir),
    mapa,
    el("div", { class: "claves" }, el("span", null, "Código"), el("span", { class: "ia" }, "DeepSeek"), el("span", { class: "persona" }, "Persona")),
    ficha)];
}
