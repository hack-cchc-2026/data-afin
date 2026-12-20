"use strict";

const lienzo = document.getElementById("lienzo");
const ORDEN = { alta: 0, media: 1, baja: 2 };
const ESTADOS = { nuevo: "Por revisar", aprobado: "Aprobado", descartado: "Descartado" };
const MOTIVOS = ["Son equivalentes", "Se refieren a elementos distintos", "Error de lectura", "Otro"];
const TIPOS = {
  eett: "Especificaciones técnicas", bases: "Bases", plano_calculo: "Plano de cálculo",
  plano_arquitectura: "Plano de arquitectura", plano_especialidad: "Plano de especialidad",
  plano: "Plano", itemizado: "Itemizado", anexo: "Anexo", otro: "Otro",
};

let indice = [];
let paquete = null;
let codigo = null;
let fallo = "";
let servidor = null; // respuesta de api/trabajos, o null si el sitio es estático
let reloj = null;
let vistaPrevia = "";

// El enlace personal trae la clave tras el «#»: esa parte no viaja al servidor. Se guarda en este
// navegador y se saca de la dirección.
function claveGuardada(nueva) {
  try {
    if (nueva === "") localStorage.removeItem("clave");
    else if (nueva) localStorage.setItem("clave", nueva);
    return localStorage.getItem("clave") || "";
  } catch {
    return nueva || "";
  }
}
function tomarClave() {
  if (!location.hash.startsWith("#clave=")) return;
  claveGuardada(location.hash.slice(7));
  history.replaceState(null, "", location.pathname + location.search);
}
tomarClave();
const cabeceraClave = () => (claveGuardada() ? { "X-Clave": encodeURIComponent(claveGuardada()) } : {});
const sinPermiso = () => Boolean(servidor?.pide_clave && (!claveGuardada() || servidor.permiso === false));
const puedeSubir = () => !sinPermiso() || Boolean(servidor?.subida_abierta);
const SIN_PERMISO = "Este navegador entró con el enlace común, que no permite esto. Abre aquí tu enlace con permiso: en el computador del servidor, entra a «Proyectos» y pulsa «Copiar enlace con permiso».";
const filtro = { gravedad: "", estado: "" };

// Todo texto entra como texto: nunca como HTML.
function el(etiqueta, atributos, ...hijos) {
  const nodo = document.createElement(etiqueta);
  for (const [nombre, valor] of Object.entries(atributos || {})) {
    if (valor === null || valor === undefined || valor === false) continue;
    if (nombre.startsWith("on")) nodo.addEventListener(nombre.slice(2), valor);
    else if (nombre === "value") nodo.value = valor;
    else nodo.setAttribute(nombre, valor === true ? "" : valor);
  }
  nodo.append(...hijos.flat().filter((h) => h !== null && h !== undefined && h !== false));
  return nodo;
}

// ---- decisiones de la persona ----
// Viven en el servidor, para todo el equipo. Quien entra con el enlace común también puede decidir, pero
// lo suyo queda en su navegador y no cambia lo del equipo. En una copia estática del sitio, igual.

const clave = () => (sinPermiso() ? "prueba:" : "decisiones:") + codigo;

let delServidor = {};

function enNavegador() {
  try {
    return JSON.parse(localStorage.getItem(clave())) || {};
  } catch {
    return {};
  }
}
const decisiones = () => {
  if (!servidor) return enNavegador();
  return sinPermiso() ? { ...delServidor, ...enNavegador() } : delServidor;
};

async function decidir(id, cambio) {
  if (!servidor || sinPermiso()) {
    const todas = enNavegador();
    if (cambio) todas[id] = { ...cambio, momento: new Date().toISOString() };
    else if (delServidor[id]) todas[id] = null; // tapa, solo aquí, lo que decidió el equipo
    else delete todas[id];
    localStorage.setItem(clave(), JSON.stringify(todas));
    return;
  }
  const respuesta = await fetch("api/decisiones/" + encodeURIComponent(codigo), {
    method: "POST", headers: { "Content-Type": "application/json", ...cabeceraClave() }, body: JSON.stringify({ id, cambio }),
  }).catch(() => null);
  const datos = await respuesta?.json().catch(() => null);
  if (!respuesta?.ok) {
    throw new Error(respuesta?.status === 401 ? SIN_PERMISO : datos?.error || "No se pudo guardar la decisión. Revisa la conexión e intenta de nuevo.");
  }
  delServidor = datos;
}

// Trae lo que decidió el equipo. Lo que este navegador guardaba antes se sube una sola vez.
async function cargarDecisiones() {
  if (!servidor || !paquete) return false;
  const nuevas = await pedir("api/decisiones/" + encodeURIComponent(codigo)).catch(() => null);
  if (!nuevas) return false;
  const cambio = JSON.stringify(nuevas) !== JSON.stringify(delServidor);
  delServidor = nuevas;
  if (sinPermiso()) return cambio;
  const previas = Object.entries(enNavegador());
  if (!previas.length) return cambio;
  try {
    for (const [id, d] of previas) {
      if (!delServidor[id] && paquete.hallazgos.some((h) => h.id === id)) {
        await decidir(id, { estado: d.estado, motivo: d.motivo, consulta: d.consulta });
      }
    }
    localStorage.removeItem(clave());
  } catch {
    // Se intenta de nuevo la próxima vez: en el navegador siguen guardadas.
  }
  return true;
}

const decision = (h) => decisiones()[h.id] || { estado: "nuevo" };
const consultaDe = (h) => decision(h).consulta ?? h.consulta;

// ---- piezas ----

const cifra = (numero, rotulo, clase = "") =>
  el("div", { class: "cifra " + clase }, el("b", null, String(numero)), el("span", null, rotulo));
const nivel = (gravedad) => el("span", { class: "nivel " + gravedad }, gravedad);
const tabla = (columnas, filas) =>
  el("div", { class: "hoja" }, el("table", null,
    el("thead", null, el("tr", null, columnas.map((c) => el("th", { scope: "col" }, c)))),
    el("tbody", null, filas)));

function selector(rotulo, opciones, actual, alCambiar) {
  return el("label", null, rotulo, el("select", { onchange: (e) => alCambiar(e.target.value) },
    opciones.map(([valor, texto]) => {
      const opcion = el("option", { selected: valor === actual }, texto);
      opcion.value = valor;
      return opcion;
    })));
}

const avisos = () => (paquete.avisos || []).map((a) => el("p", { class: "aviso" }, a));

// ---- vistas ----

function listaDescartes() {
  const filas = [
    ...(paquete.descartados || []).map((d) => [d.titulo, d.motivo, d.citas]),
    ...paquete.sin_verificar.map((d) => [d.id, `Sin cita literal: ${d.motivo}.`, []]),
  ];
  if (!filas.length) return [];
  return [
    el("h2", null, "Qué descartó el agente"),
    el("p", null, "No son hallazgos. Se listan para que una persona pueda comprobar que no se dejó fuera nada importante."),
    tabla(["Diferencia", "Por qué se descartó", "Dónde estaba"], filas.map(([titulo, motivo, citas]) => el("tr", null,
      el("td", null, titulo), el("td", null, motivo),
      el("td", { class: "archivo" }, citas.map((c) => el("div", null, `${c.documento}, pág. ${c.pagina}: «${c.texto}»`)))))),
  ];
}

function vistaProyecto() {
  const docs = paquete.documentos;
  const escaneados = docs.filter((d) => d.paginas_sin_texto > 0).length;
  return [
    el("div", { class: "cabecera" }, el("h1", null, paquete.licitacion.nombre)),
    el("div", { class: "cifras" },
      cifra(docs.length, "documentos leídos"),
      cifra(docs.reduce((n, d) => n + d.paginas, 0), "páginas"),
      cifra(paquete.hallazgos.length, "hallazgos con evidencia verificada", "ok"),
      cifra(paquete.sin_verificar.length + (paquete.descartados || []).length, "candidatos descartados")),
    ...avisos(),
    escaneados > 0 && el("p", { class: "aviso" },
      `Documentos escaneados o con páginas sin texto: ${escaneados}. Esas páginas quedan fuera de la revisión hasta aplicar OCR.`),
    tabla(["Documento", "Tipo", "Páginas", "Tablas", "Lectura"], docs.map((d) => el("tr", null,
      el("td", { class: "archivo" }, d.nombre),
      el("td", null, TIPOS[d.tipo] || d.tipo),
      el("td", null, String(d.paginas)),
      el("td", null, String(d.tablas)),
      el("td", null, d.paginas_sin_texto ? `Escaneado: ${d.paginas_sin_texto} pág. sin texto` : "Texto completo")))),
    ...listaDescartes(),
  ];
}

function vistaBandeja() {
  const todos = paquete.hallazgos;
  const vigentes = todos.filter((h) => decision(h).estado !== "descartado");
  const cuantos = (g) => vigentes.filter((h) => h.severidad === g).length;
  const lista = todos
    .filter((h) => (!filtro.gravedad || h.severidad === filtro.gravedad)
      && (!filtro.estado || decision(h).estado === filtro.estado))
    .sort((a, b) => (ORDEN[a.severidad] ?? 3) - (ORDEN[b.severidad] ?? 3) || a.id.localeCompare(b.id));
  const filtrar = (campo) => (valor) => { filtro[campo] = valor; pintar(); };
  return [
    el("div", { class: "cabecera" }, el("h1", null, "Hallazgos"),
      el("div", { class: "filtros" },
        selector("Gravedad", [["", "Todas"], ["alta", "Alta"], ["media", "Media"], ["baja", "Baja"]], filtro.gravedad, filtrar("gravedad")),
        selector("Estado", [["", "Todos"], ...Object.entries(ESTADOS)], filtro.estado, filtrar("estado")))),
    el("div", { class: "cifras" },
      cifra(cuantos("alta"), "gravedad alta", "alta"),
      cifra(cuantos("media"), "gravedad media", "media"),
      cifra(cuantos("baja"), "gravedad baja", "baja"),
      cifra(todos.filter((h) => decision(h).estado === "aprobado").length, "aprobados", "ok")),
    ...avisos(),
    el("div", { class: "hoja" }, lista.length
      ? lista.map((h) => {
        const { estado } = decision(h);
        return el("button", { type: "button", class: "fila " + estado, onclick: () => ir("detalle/" + encodeURIComponent(h.id)) },
          nivel(h.severidad),
          el("span", null, el("strong", null, h.titulo),
            el("span", { class: "meta" }, `${h.id} · ${h.tipo} · ${h.especialidad} · ${h.citas.length} ${h.citas.length === 1 ? "cita" : "citas"}`)),
          el("span", { class: "estado " + estado }, ESTADOS[estado]));
      })
      : el("p", { class: "vacio" }, todos.length ? "No hay hallazgos con ese filtro." : "La revisión no dejó hallazgos con evidencia verificada.")),
  ];
}

function vistaDetalle(id) {
  const h = paquete.hallazgos.find((x) => x.id === id);
  const volver = el("a", { href: "#bandeja" }, "← Volver a los hallazgos");
  if (!h) return [volver, el("p", { class: "vacio" }, "Ese hallazgo no está en este proyecto.")];
  const previa = decision(h);
  const consulta = el("textarea", { id: "consulta", value: consultaDe(h) });
  const motivo = el("select", null, MOTIVOS.map((m) => el("option", { selected: previa.motivo === m }, m)));
  const vacia = el("option", { selected: !previa.motivo }, "Elige un motivo");
  vacia.value = "";
  motivo.prepend(vacia);
  const error = el("p", { class: "error", role: "alert" });
  const guardar = async (cambio, boton) => {
    boton.disabled = true;
    error.textContent = "";
    try {
      await decidir(h.id, cambio);
      ir("bandeja");
    } catch (e) {
      error.textContent = e.message;
      boton.disabled = false;
    }
  };
  return [
    el("div", null, volver),
    el("p", { class: "meta" }, `${h.id} · ${h.tipo} · Responde: ${h.especialidad} · Origen: ${h.origen}`),
    el("div", { class: "cabecera" }, el("h1", null, h.titulo), nivel(h.severidad)),
    el("p", null, h.explicacion),
    el("div", { class: "evidencias" }, h.citas.map((c) => el("figure", null,
      el("figcaption", null,
        el("strong", null, c.etiqueta),
        el("span", { class: "archivo" }, `${c.documento} · página ${c.pagina}`),
        el("span", { class: "verificada" }, "✓ cita verificada en el documento"),
        c.de_imagen && el("span", { class: "meta" }, "Página escaneada: el texto se leyó de la imagen. Compáralo con el recorte.")),
      c.imagen && el("img", {
        src: `datos/${encodeURIComponent(codigo)}/${c.imagen}`, loading: "lazy",
        alt: `Recorte de ${c.documento}, página ${c.pagina}, con la cita resaltada`,
      }),
      el("blockquote", null, `«${c.texto}»`)))),
    el("div", { class: "bloque" },
      el("h2", null, el("label", { for: "consulta", class: "rotulo" }, "Consulta al proyectista")),
      el("p", { class: "meta" }, "Borrador redactado por el agente. Edítalo antes de aprobar; no se envía solo."),
      consulta,
      el("div", { class: "acciones" },
        el("button", { type: "button", class: "boton", onclick: (e) => guardar({ estado: "aprobado", consulta: consulta.value.trim() }, e.target) }, "Aprobar hallazgo"),
        el("label", null, "Motivo para descartar", motivo),
        el("button", {
          type: "button", class: "boton rojo", onclick: (e) => {
            if (!motivo.value) { error.textContent = "Elige un motivo para descartar."; motivo.focus(); return; }
            guardar({ estado: "descartado", motivo: motivo.value, consulta: consulta.value.trim() }, e.target);
          },
        }, "Descartar"),
        previa.estado !== "nuevo" && el("button", { type: "button", class: "boton claro", onclick: (e) => guardar(null, e.target) }, "Volver a «por revisar»")),
      error,
      sinPermiso() && el("p", { class: "meta" }, "Entraste con el enlace común: lo que decidas queda solo en este navegador."),
      previa.de_otra && el("p", { class: "aviso" }, "Esta decisión se tomó en otra revisión de los mismos documentos. Puedes cambiarla."),
      previa.estado !== "nuevo" && el("p", { class: "meta" },
        `Estado actual: ${ESTADOS[previa.estado]}${previa.estado === "descartado" ? ` (${previa.motivo})` : ""}.`)),
  ];
}

const evidenciaDe = (h) => h.citas.map((c) => `${c.documento}, pág. ${c.pagina}`).join(" · ");

function textoCsv(aprobados) {
  const celda = (v) => {
    let texto = String(v).replace(/\r?\n/g, " ");
    if (/^[=+\-@\t]/.test(texto)) texto = "'" + texto; // que Excel no lo lea como fórmula
    return `"${texto.replaceAll('"', '""')}"`;
  };
  const filas = [["N°", "Hallazgo", "Gravedad", "Especialidad", "Consulta", "Evidencia"],
    ...aprobados.map((h, n) => [n + 1, h.titulo, h.severidad, h.especialidad, consultaDe(h),
      h.citas.map((c) => `${c.documento}, pág. ${c.pagina}: «${c.texto}»`).join(" | ")])];
  return "\ufeff" + filas.map((f) => f.map(celda).join(";")).join("\r\n") + "\r\n";
}

function descargarCsv(aprobados) {
  const url = URL.createObjectURL(new Blob([textoCsv(aprobados)], { type: "text/csv;charset=utf-8" }));
  el("a", { href: url, download: `consultas_${codigo}.csv` }).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function vistaConsultas() {
  const aprobados = paquete.hallazgos.filter((h) => decision(h).estado === "aprobado");
  return [
    el("div", { class: "cabecera" }, el("h1", null, "Consultas"),
      aprobados.length > 0 && el("button", { type: "button", class: "boton", onclick: () => descargarCsv(aprobados) }, "Descargar planilla (CSV)")),
    aprobados.length
      ? tabla(["N°", "Consulta", "Responde", "Evidencia"], aprobados.map((h, n) => el("tr", null,
        el("td", null, String(n + 1)), el("td", null, consultaDe(h)), el("td", null, h.especialidad),
        el("td", { class: "archivo" }, evidenciaDe(h)))))
      : el("div", { class: "hoja" }, el("p", { class: "vacio" }, "Todavía no apruebas ningún hallazgo. Revísalos en «Hallazgos».")),
  ];
}

// El formulario es un solo nodo que se reutiliza: repintar no borra lo escrito.
let formulario = null;

// Devuelve el motivo si no se pudo, o nada si quedó en la fila.
async function enviarZip(titulo, zip) {
  try {
    const respuesta = await fetch("api/proyectos?nombre=" + encodeURIComponent(titulo), {
      method: "POST", headers: { "Content-Type": "application/zip", ...cabeceraClave() }, body: zip,
    });
    if (respuesta.ok) return "";
    const datos = await respuesta.json().catch(() => ({}));
    if (respuesta.status !== 401) return datos.error || "No se pudo subir el archivo.";
    claveGuardada("");
    return "El enlace con permiso ya no sirve. Abre el más reciente.";
  } catch {
    return "No se pudo conectar con el servidor. Revisa la conexión e intenta de nuevo.";
  }
}

// Para dar permiso a otro navegador. Desde el computador del servidor, el enlace lo entrega él.
async function copiarEnlace(aviso) {
  try {
    const enlace = claveGuardada() ? `${location.origin}/#clave=${claveGuardada()}` : (await pedir("api/enlace")).enlace;
    if (!enlace) throw new Error("sin enlace");
    await navigator.clipboard.writeText(enlace);
    aviso.textContent = "Copiado. Ábrelo en el otro navegador. Quien lo tenga puede subir y decidir: no lo publiques.";
  } catch {
    aviso.textContent = "No se pudo copiar. Usa el archivo MI_ENLACE.url del computador del servidor.";
  }
}

function darPermiso() {
  const aviso = el("p", { class: "meta", role: "status" });
  return el("div", { class: "bloque" }, el("h2", null, "Usar el sitio en otro navegador"),
    el("p", null, servidor.subida_abierta ? "Con el enlace común se puede mirar y subir. Este deja además aprobar, descartar y abrir obras de Mercado Público." : "El enlace común solo deja mirar. Este deja subir proyectos y decidir."),
    el("button", { type: "button", class: "boton claro", onclick: () => copiarEnlace(aviso) }, "Copiar enlace con permiso"), aviso);
}

function crearFormulario() {
  const nombre = el("input", { name: "nombre", maxlength: "120", required: true, autocomplete: "off" });
  const archivo = el("input", { type: "file", name: "archivo", accept: ".zip", required: true, multiple: true });
  const permiso = el("p", { class: "aviso" }, SIN_PERMISO);
  const error = el("p", { class: "error", role: "alert" });
  const boton = el("button", { class: "boton" }, "Subir y revisar");
  let subiendo = "";

  function ajustar() {
    boton.disabled = Boolean(subiendo) || !puedeSubir();
    boton.textContent = subiendo || "Subir y revisar";
    permiso.hidden = puedeSubir();
  }

  async function subir(evento) {
    evento.preventDefault();
    error.textContent = "";
    const zips = [...archivo.files], fallas = [];
    for (const [n, zip] of zips.entries()) {
      subiendo = zips.length > 1 ? `Subiendo ${n + 1} de ${zips.length}…` : "Subiendo…";
      ajustar();
      const titulo = zips.length > 1 ? `${nombre.value} · ${zip.name.replace(/\.zip$/i, "")}` : nombre.value;
      const motivo = await enviarZip(titulo, zip);
      if (motivo) fallas.push(zips.length > 1 ? `${zip.name}: ${motivo}` : motivo);
      if (!puedeSubir()) break;
    }
    if (!fallas.length) {
      nombre.value = "";
      archivo.value = "";
    }
    error.textContent = fallas.join(" ");
    subiendo = "";
    await consultarServidor();
    pintar();
  }

  const nodo = el("form", { class: "formulario", onsubmit: subir },
    el("label", null, "Nombre del proyecto", nombre),
    el("label", null, "Archivos ZIP con los documentos (hasta 64 MB cada uno)", archivo),
    el("p", { class: "meta" }, "Puedes elegir varios: cada ZIP se revisa como un proyecto aparte, en fila. Si un proyecto viene en partes, júntalas en un solo ZIP."),
    el("p", { class: "meta" }, "Los resultados quedan a la vista de cualquiera que tenga el enlace: no subas documentos reservados."),
    permiso, error, el("div", null, boton));
  return { nodo, ajustar };
}

const enlaceA = (cod) => `?licitacion=${encodeURIComponent(cod)}#bandeja`;

function vistaProyectos() {
  const trabajos = servidor ? [...servidor.trabajos].reverse() : [];
  if (servidor) {
    formulario ||= crearFormulario();
    formulario.ajustar();
  }
  const clases = { "en curso": "girando", "en espera": "meta", error: "error", listo: "verificada" };
  return [
    el("div", { class: "cabecera" }, el("h1", null, "Proyectos"),
      paquete && el("a", { href: "#proyecto" }, `Documentos leídos de ${paquete.licitacion.nombre}`)),
    !servidor && el("p", { class: "aviso" }, "Esta copia del sitio es de solo lectura: no recibe archivos."),
    trabajos.length > 0 && el("h2", null, "Revisiones de esta sesión"),
    trabajos.length > 0 && el("div", { class: "hoja" }, trabajos.map((t) => el("div", { class: "trabajo" },
      el("strong", null, t.nombre), el("span", { class: "meta" }, t.codigo),
      el("span", { class: clases[t.estado] }, t.paso + (t.detalle ? `: ${t.detalle}` : "")),
      t.avisos.map((a) => el("span", { class: "meta" }, "Aviso: " + a)),
      t.estado === "listo" && el("a", { class: "boton", href: enlaceA(t.codigo) }, "Ver hallazgos")))),
    indice.length
      ? tabla(["Proyecto", "Código", "Hallazgos", "Resultados"], indice.map((p) => el("tr", null,
        el("td", null, p.nombre), el("td", { class: "archivo" }, p.codigo), el("td", null, String(p.hallazgos)),
        el("td", null, el("a", { href: enlaceA(p.codigo) }, "Abrir")))))
      : el("div", { class: "hoja" }, el("p", { class: "vacio" }, "Todavía no hay proyectos revisados.")),
    servidor && el("div", { class: "bloque" }, el("h2", null, "Revisar proyectos nuevos"), formulario.nodo),
    servidor?.protegido && !sinPermiso() && darPermiso(),
  ];
}

// ---- navegación ----

function ir(destino) {
  if (location.hash === "#" + destino) pintar();
  else location.hash = destino;
}

function vistaSinPaquete() {
  return [el("div", { class: "hoja" }, el("p", { class: "vacio" },
    fallo || "Todavía no hay proyectos revisados. ", el("a", { href: "#proyectos" }, "Ir a Proyectos")))];
}

function pintar() {
  const [vista, ...resto] = (location.hash.slice(1) || "inicio").split("/");
  const vistas = {
    proyecto: vistaProyecto, bandeja: vistaBandeja, consultas: vistaConsultas, oferta: vistaOferta,
    detalle: () => vistaDetalle(decodeURIComponent(resto.join("/"))),
  };
  const dibujar = vista === "inicio" ? vistaInicio : vista === "agente" ? vistaAgente : vista === "buscar" ? vistaBuscar : vista === "proyectos" ? vistaProyectos
    : paquete ? vistas[vista] || vistaBandeja : vistaSinPaquete;
  // La entrada animada es solo al cambiar de vista, no al repintar la misma.
  lienzo.classList.toggle("entra", vista !== vistaPrevia);
  vistaPrevia = vista;
  lienzo.replaceChildren(...dibujar().filter(Boolean));
  if (lienzo.classList.contains("entra")) contarCifras(lienzo);

  const activa = { detalle: "bandeja", proyecto: "proyectos" }[vista] || vista;
  for (const boton of document.querySelectorAll("nav button")) {
    if (boton.dataset.vista === activa) boton.setAttribute("aria-current", "page");
    else boton.removeAttribute("aria-current");
  }
  document.getElementById("obra").textContent = paquete ? paquete.licitacion.nombre : "";
  const faltan = paquete ? paquete.hallazgos.filter((h) => decision(h).estado === "nuevo").length : 0;
  document.getElementById("cuenta").textContent = faltan || "";
  vigilar(vista === "proyectos" && servidor !== null);
  vigilarEspera(vista === "buscar" && servidor !== null);
}

// ---- datos ----

async function pedir(ruta) {
  const respuesta = await fetch(ruta, { cache: "no-cache", headers: ruta.startsWith("api/") ? cabeceraClave() : {} });
  if (!respuesta.ok) throw new Error(String(respuesta.status));
  return respuesta.json();
}

async function cargarIndice() {
  indice = await pedir("datos/indice.json").catch(() => []);
}

// Devuelve si algo cambió. Un corte pasajero no borra lo que ya se sabía.
async function consultarServidor() {
  try {
    const nuevo = await pedir("api/trabajos");
    if (!Array.isArray(nuevo.trabajos)) return false;
    const cambio = JSON.stringify(nuevo) !== JSON.stringify(servidor);
    servidor = nuevo;
    if (cambio) await cargarIndice();
    return cambio;
  } catch {
    return false;
  }
}

function vigilar(activo) {
  if (!activo) {
    clearInterval(reloj);
    reloj = null;
    return;
  }
  reloj ||= setInterval(async () => {
    if (await consultarServidor() && reloj) pintar();
  }, 2000);
}

async function iniciar() {
  for (const boton of document.querySelectorAll("nav button")) {
    boton.addEventListener("click", () => ir(boton.dataset.vista));
  }
  await Promise.all([cargarIndice(), consultarServidor()]);
  codigo = new URLSearchParams(location.search).get("licitacion") || (indice.find((p) => p.hallazgos > 0) || indice[0])?.codigo || null;
  if (codigo && !indice.some((p) => p.codigo === codigo)) {
    fallo = "Ese proyecto no está en este sitio. ";
  } else if (codigo) {
    paquete = await pedir(`datos/${encodeURIComponent(codigo)}/paquete.json`).catch(() => null);
    if (!paquete) fallo = "No se pudieron cargar los resultados de este proyecto. ";
    await cargarDecisiones();
  }
  // Otra persona pudo decidir mientras tanto. En la ficha no se repinta: borraría lo escrito.
  addEventListener("focus", async () => {
    if (await cargarDecisiones() && !location.hash.startsWith("#detalle/")) pintar();
  });
  // El enlace personal puede abrirse en otra pestaña: esta se entera sola.
  addEventListener("storage", (e) => { if (e.key === "clave") consultarServidor().then(pintar); });
  addEventListener("hashchange", () => {
    tomarClave();
    pintar();
    scrollTo(0, 0);
    lienzo.focus({ preventScroll: true });
  });
  pintar();
}

iniciar();
