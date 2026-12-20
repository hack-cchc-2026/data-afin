"use strict";

// Búsqueda de licitaciones de construcción. El servidor ya las entrega filtradas por rubro.
const busqueda = { texto: "", region: "", datos: null, error: "", cargando: false, pedido: 0, abriendo: "" };
let espera = null, relojEspera = null;
const SIN_CONEXION = "No se pudo conectar con el servidor. Revisa la conexión e intenta de nuevo.";

async function ordenar(ruta, metodo = "POST") {
  const cabeceras = metodo === "POST" ? { "Content-Type": "application/json", ...cabeceraClave() } : cabeceraClave();
  const respuesta = await fetch(ruta, { method: metodo, headers: cabeceras, cache: "no-store" });
  const datos = await respuesta.json().catch(() => ({}));
  if (respuesta.status === 401) claveGuardada("");
  if (!respuesta.ok) throw new Error(respuesta.status === 401 ? SIN_PERMISO : datos.error || "No se pudo completar.");
  return datos;
}
const motivoDe = (e) => (e instanceof TypeError ? SIN_CONEXION : e.message);

async function buscar() {
  const turno = ++busqueda.pedido;
  busqueda.cargando = true;
  busqueda.error = "";
  mostrarResultados();
  try {
    const datos = await ordenar("api/licitaciones?" + new URLSearchParams({ q: busqueda.texto, region: busqueda.region }), "GET");
    if (turno === busqueda.pedido) busqueda.datos = datos;
  } catch (e) {
    if (turno === busqueda.pedido) busqueda.error = motivoDe(e);
  }
  if (turno !== busqueda.pedido) return;
  busqueda.cargando = false;
  mostrarResultados();
}

async function prepararObra(codigo, deNuevo = false) {
  busqueda.abriendo = codigo;
  busqueda.error = "";
  mostrarResultados();
  try {
    espera = await ordenar("api/licitaciones/" + encodeURIComponent(codigo) + (deNuevo ? "?nuevo=1" : ""));
    busqueda.abriendo = "";
    pintar();
    scrollTo({ top: 0, behavior: quieto.matches ? "auto" : "smooth" });
  } catch (e) {
    busqueda.abriendo = "";
    busqueda.error = motivoDe(e);
    mostrarResultados();
  }
}

function diasPara(cierre) {
  const dias = Math.floor((Date.parse(cierre + "Z") - Date.parse(ahoraEnChile() + "Z")) / 864e5);
  if (dias < 0) return "ya cerró";
  return dias < 1 ? "cierra en menos de un día" : dias === 1 ? "queda 1 día" : `quedan ${dias} días`;
}

const filaObra = (x, detalle) => el("button", {
  type: "button", class: "fila obra", disabled: Boolean(busqueda.abriendo) || sinPermiso(), onclick: () => prepararObra(x.codigo),
}, el("span", null, el("strong", null, x.nombre), el("span", { class: "meta" }, [x.organismo, x.region].filter(Boolean).join(" · ")),
  el("span", { class: "meta" }, detalle)),
el("span", { class: "cuando" }, el("b", null, busqueda.abriendo === x.codigo ? "Abriendo…" : x.cierre ? diasPara(x.cierre) : "sin fecha"),
  el("span", { class: "meta" }, x.cierre && fechaLegible(x.cierre))));

// Los resultados se repintan solos: así no se pierde el foco de lo que se está escribiendo.
let zonaResultados = null;
function mostrarResultados() {
  if (!zonaResultados) return;
  const d = busqueda.datos;
  const partes = [busqueda.error && el("p", { class: "aviso", role: "alert" }, busqueda.error)];
  if (d?.guardadas.length) {
    partes.push(el("h2", null, "Listas para revisar"),
      el("p", { class: "meta" }, "Alguien del equipo ya descargó sus documentos. El agente hace el resto."),
      el("div", { class: "hoja" }, d.guardadas.map((x) => filaObra(x, `${x.codigo} · documentos del ${fechaLegible(x.guardada)}`))),
      el("h2", null, "Abiertas en Mercado Público"));
  }
  if (d) {
    partes.push(el("p", { class: "meta", role: "status" },
      `${d.halladas} ${d.halladas === 1 ? "obra abierta" : "obras abiertas"}${d.halladas > d.licitaciones.length ? `, se muestran ${d.licitaciones.length}` : ""}. `,
      `De ${d.publicadas} licitaciones publicadas, ${d.construccion} son obras de construcción abiertas. `,
      d.fecha && `Listado de Mercado Público del ${fechaLegible(d.fecha)}${d.atrasado ? ". El sitio no respondió y puede faltar lo más nuevo" : ""}.`));
    partes.push(d.licitaciones.length
      ? el("div", { class: "hoja" }, d.licitaciones.map((x) => filaObra(x, `${x.codigo} · ${x.razon}`)))
      : el("div", { class: "hoja" }, el("p", { class: "vacio" }, "Ninguna obra abierta calza con esa búsqueda. Prueba con menos palabras.")));
  } else if (busqueda.cargando) {
    partes.push(el("p", { class: "girando", role: "status" }, "Buscando en Mercado Público…"));
  }
  zonaResultados.replaceChildren(...partes.filter(Boolean));
  zonaResultados.setAttribute("aria-busy", String(busqueda.cargando));
}

function textoEspera() {
  if (espera.error) return [el("strong", { class: "error" }, espera.error), "Vuelve a descargar los documentos."];
  if (espera.guardados) return [el("strong", { class: "verificada" }, `Documentos guardados el ${fechaLegible(espera.ficha.guardada)}`), "No hay que descargarlos otra vez. La revisión parte sola en unos segundos."];
  if (!espera.vigila) return [el("strong", null, "Cuando los tengas, sube el ZIP aquí")];
  if (!espera.zips.length) return [el("strong", { class: "girando" }, "Esperando tu descarga"), "El agente los recoge solo de tu carpeta de descargas."];
  const n = espera.zips.length;
  const falta = espera.falta || [];
  return [el("strong", { class: "verificada" }, n === 1 ? "Llegó 1 tanda" : `Llegaron ${n} tandas`),
    "El agente ya la está leyendo.",
    falta.length > 0 && el("span", { class: "aviso" }, `Por los nombres de los archivos, falta: ${falta.join(", ")}. Baja otra tanda.`),
    espera.parte_en ? `La revisión parte sola en ${espera.parte_en} s. Si bajas otra tanda, espera de nuevo.` : "La revisión parte en cuanto haya lugar en la fila."];
}

let zonaEspera = null, zipObra = null;
function mostrarEspera() {
  if (!zonaEspera || !espera) return;
  zonaEspera.replaceChildren(...textoEspera().filter(Boolean), el("span", { class: "acciones" },
    espera.zips.length > 0 && el("button", { type: "button", class: "boton", onclick: () => ordenar("api/espera/revisar").catch(() => {}) }, "Revisar ahora")));
}

async function subirObra() {
  const archivo = zipObra.files[0];
  if (!archivo) return;
  zonaEspera.replaceChildren(el("strong", { class: "girando" }, "Subiendo los documentos"));
  try {
    const respuesta = await fetch("api/proyectos?licitacion=" + encodeURIComponent(espera.ficha.codigo), {
      method: "POST", headers: { "Content-Type": "application/zip", ...cabeceraClave() }, body: archivo,
    });
    const datos = await respuesta.json().catch(() => ({}));
    if (!respuesta.ok) throw new Error(datos.error || "No se pudo subir el archivo.");
    espera = null;
    await consultarServidor();
    ir("proyectos");
  } catch (e) {
    espera.error = motivoDe(e);
    mostrarEspera();
  }
}

function enlaceMarcador() {
  const enlace = el("a", { class: "boton claro", draggable: "true", onclick: (e) => { e.preventDefault(); avisar.textContent = " Arrástralo a la barra de marcadores: aquí no hace nada."; } }, "Marcar lo que sirve");
  const avisar = el("span", { class: "meta", role: "status" });
  enlace.setAttribute("href", "javascript:(" + encodeURIComponent(marcarAdjuntos.toString()) + ")()");
  return [enlace, avisar];
}

function fichaObra() {
  const f = espera.ficha;
  const dato = (rotulo, valor) => valor && el("div", null, el("dt", null, rotulo), el("dd", null, valor));
  zonaEspera = el("div", { class: "llegada", role: "status" });
  zipObra = el("input", { type: "file", accept: ".zip", onchange: subirObra });
  mostrarEspera();
  return el("section", { class: "bloque elegida" },
    el("div", { class: "cabecera" }, el("h2", null, f.nombre),
      el("button", { type: "button", class: "boton claro", onclick: async () => {
        await ordenar("api/espera/cancelar").catch(() => {});
        espera = null;
        pintar();
      } }, "Elegir otra")),
    f.descripcion && el("p", { class: "meta" }, f.descripcion),
    el("dl", null, dato("Organismo", f.organismo), dato("Lugar", [f.comuna, f.region].filter(Boolean).join(", ")),
      dato("Preguntas hasta", f.fin_preguntas && fechaLegible(f.fin_preguntas)), dato("Respuestas", f.respuestas && fechaLegible(f.respuestas)),
      dato("Cierre de ofertas", f.cierre && `${fechaLegible(f.cierre)} (${diasPara(f.cierre)})`),
      dato("Código", el("a", { href: f.url, target: "_blank", rel: "noopener noreferrer" }, f.codigo))),
    !espera.guardados && el("p", null, "Mercado Público pide un captcha para entregar los documentos. Ese paso es tuyo. Cada descarga admite hasta 20 MB: el marcador elige solo lo que sirve y arma las tandas."),
    !espera.guardados && el("details", null, el("summary", null, "Agrega el marcador (una sola vez)"),
      el("p", null, "Muestra la barra de marcadores con Ctrl + Shift + B y arrastra este botón hasta ella:"),
      el("p", null, enlaceMarcador()),
      el("p", { class: "meta" }, "En la página de adjuntos, cuando se vea la lista, púlsalo: marca los archivos de cada tanda. No descarga ni responde el captcha.")),
    el("div", { class: "acciones" },
      espera.guardados ? el("button", { type: "button", class: "boton claro", onclick: () => prepararObra(f.codigo, true) }, "Descargar de nuevo")
      : el("a", { class: "boton", href: f.url_adjuntos || f.url, target: "_blank", rel: "noopener noreferrer" }, f.url_adjuntos ? "Abrir los documentos" : "Abrir la ficha")),
    zonaEspera,
    !espera.guardados && el("details", { open: !espera.vigila }, el("summary", null, "Subir el ZIP a mano"), el("label", null, "ZIP descargado de Mercado Público", zipObra)));
}

function vistaBuscar() {
  if (!servidor) return [el("h1", null, "Buscar licitaciones"), el("p", { class: "aviso" }, "Esta copia del sitio es de solo lectura: no busca licitaciones.")];
  const titulo = el("div", { class: "cabecera" }, el("h1", null, "Buscar licitaciones de construcción"));
  // Sin permiso se puede buscar y mirar; abrir una obra para revisarla pide el enlace personal.
  const soloMirar = sinPermiso() && el("p", { class: "aviso" }, "Puedes buscar y ver las obras abiertas. Para abrir una y revisar sus documentos, entra con tu enlace con permiso: se copia en «Proyectos», en el computador del servidor.");
  let pausa;
  const opciones = [["", "Todas las regiones"], ...(busqueda.datos?.regiones || []).map((r) => [r, r])];
  const texto = el("input", { type: "search", value: busqueda.texto, maxlength: "120", placeholder: "Sede social, escuela, Chonchi…", oninput: () => {
    busqueda.texto = texto.value;
    clearTimeout(pausa);
    pausa = setTimeout(buscar, 350);
  } });
  zonaResultados = el("div", { class: "resultados" });
  const region = el("div", null, selector("Región", opciones, busqueda.region, (r) => { busqueda.region = r; buscar(); }));
  if (!busqueda.datos && !busqueda.cargando) {
    buscar().then(() => { if (busqueda.datos && region.isConnected) pintar(); });
  } else mostrarResultados();
  return [titulo, soloMirar, !sinPermiso() && espera && fichaObra(),
    el("div", { class: "filtros" }, el("label", { class: "ancho" }, "Obra, organismo o código", texto), region), zonaResultados];
}

// Mientras la pestaña está abierta, pregunta si ya llegaron los documentos.
function vigilarEspera(activo) {
  clearInterval(relojEspera);
  if (!activo) return;
  const mirar = async () => {
    const nueva = (await pedir("api/espera").catch(() => null))?.espera;
    if (nueva === undefined) return;
    const antes = espera;
    if (antes && !nueva) {
      await consultarServidor();
      espera = null;
      if (servidor.trabajos.some((t) => t.estado.startsWith("en "))) ir("proyectos");
      else pintar();
      return;
    }
    const otra = nueva?.ficha.codigo !== antes?.ficha.codigo;
    espera = nueva;
    if (otra) pintar();
    else if (antes && JSON.stringify(antes) !== JSON.stringify(nueva)) mostrarEspera();
  };
  relojEspera = setInterval(mirar, 2000);
  if (!espera) mirar();
}
