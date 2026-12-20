"use strict";

// Portada, íconos y carrusel de hallazgos. Las cifras y citas salen del paquete abierto.
const quieto = matchMedia("(prefers-reduced-motion: reduce)");
const DIBUJOS = {
  flecha: "M9 5l7 7-7 7",
  abajo: "M5 9l7 7 7-7",
  zip: "M12 15V4M8 8l4-4 4 4M4 14v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4",
  hoja: "M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8zM14 3v5h5M9 13h6M9 17h4",
  lupa: "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM20 20l-4-4M8.5 11l2 2 3.5-4",
  busca: "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM20 20l-4-4",
  moneda: "M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8zM14 3v5h5M8.5 14.5l2.5 2.5 4.5-5",
  regla: "M4 5h16v14H4zM4 10h16M4 14.5h16M10 5v14",
  plano: "M4 4h16v16H4zM10 4v7H4M20 13h-6v7M10 16H7",
  chip: "M7 7h10v10H7zM10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4M10.5 10.5h3v3h-3z",
  distinto: "M5 9h14M5 15h14M16 5L8 19",
  bases: "M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6",
  escudo: "M12 3l7 3v5c0 4.5-3 8-7 10-4-2-7-5.5-7-10V6zM9 12l2 2 4-4",
  fuera: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM9 9l6 6M15 9l-6 6",
  lista: "M9 6h11M9 12h11M9 18h11M4.5 6h.01M4.5 12h.01M4.5 18h.01",
  persona: "M12 4a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM4.5 20c.8-3.6 3.8-5.5 7.5-5.5s6.7 1.9 7.5 5.5",
  reloj: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 7v5l3.5 2",
};

function icono(nombre, lado = 28) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const trazo = document.createElementNS("http://www.w3.org/2000/svg", "path");
  trazo.setAttribute("d", DIBUJOS[nombre]);
  for (const [a, v] of Object.entries({ viewBox: "0 0 24 24", width: lado, height: lado, class: "icono", "aria-hidden": "true" })) {
    svg.setAttribute(a, v);
  }
  svg.append(trazo);
  return svg;
}

// La luz de las tarjetas sigue al puntero.
addEventListener("pointermove", (e) => {
  const pieza = e.target.closest?.(".luz");
  if (!pieza || quieto.matches) return;
  const caja = pieza.getBoundingClientRect();
  pieza.style.setProperty("--mx", `${((e.clientX - caja.left) / caja.width) * 100}%`);
  pieza.style.setProperty("--my", `${((e.clientY - caja.top) / caja.height) * 100}%`);
}, { passive: true });

// Las cifras enteras suben desde cero al entrar a una vista.
function contarCifras(raiz) {
  if (quieto.matches || document.hidden) return;
  for (const nodo of raiz.querySelectorAll(".cifra b")) {
    const final = nodo.textContent;
    if (!/^[1-9]\d{0,3}$/.test(final)) continue;
    const inicio = performance.now();
    const paso = (t) => {
      const avance = Math.min(1, Math.max(0, (t - inicio) / 800));
      nodo.textContent = avance < 1 ? Math.round(final * (1 - (1 - avance) ** 3)) : final;
      if (avance < 1 && nodo.isConnected) requestAnimationFrame(paso);
    };
    requestAnimationFrame(paso);
  }
}

// Repite mientras el nodo siga en pantalla: al cambiar de vista se detiene solo.
function latir(nodo, cada, tarea) {
  const id = setInterval(() => (nodo.isConnected ? tarea() : clearInterval(id)), cada);
}

const fechaLegible = (t) => `${t.slice(8, 10)}/${t.slice(5, 7)}/${t.slice(0, 4)} ${t.slice(11, 16)}`;
const ahoraEnChile = () => new Date().toLocaleString("sv-SE", { timeZone: "America/Santiago" }).slice(0, 16).replace(" ", "T");

const CARAS = { eett: "EETT", itemizado: "Itemizado", bases: "Bases", plano_arquitectura: "Arquitectura", plano_calculo: "Cálculo", plano_especialidad: "Especialidad" };

function tarjetas() {
  const propias = (paquete?.hallazgos || [])
    .filter((h) => decision(h).estado !== "descartado")
    .sort((a, b) => b.citas.length - a.citas.length || (ORDEN[a.severidad] ?? 3) - (ORDEN[b.severidad] ?? 3))
    .slice(0, 8)
    .map((h) => [h.titulo, h.severidad,
      h.citas.slice(0, 2).map((c) => [CARAS[c.tipo_documento] || "Plano", c.texto]), h.id]);
  return propias;
}

function carrusel() {
  const datos = tarjetas();
  if (!datos.length) return [];
  let actual = 0, pausa = false;
  const piezas = datos.map(([titulo, gravedad, caras, id], n) => el("button", {
    type: "button", class: "tarjeta luz",
    onclick: () => { if (n !== actual) mover(n); else if (id) ir("detalle/" + encodeURIComponent(id)); },
  }, nivel(gravedad), el("strong", null, titulo),
  caras.map(([de, texto]) => el("span", { class: "cara" }, el("b", null, de), el("span", null, texto)))));
  function mover(n) {
    actual = (n + piezas.length) % piezas.length;
    piezas.forEach((pieza, i) => {
      let d = i - actual;
      if (d > piezas.length / 2) d -= piezas.length;
      if (d < -piezas.length / 2) d += piezas.length;
      const lejos = Math.abs(d);
      const x = Math.sign(d) * (lejos === 1 ? 62 : lejos === 2 ? 96 : 110);
      pieza.style.transform = `translateX(${x}%) scale(${Math.max(0.5, 1 - lejos * 0.16)}) rotateY(${-Math.sign(d) * Math.min(lejos, 2) * 9}deg)`;
      pieza.style.opacity = lejos > 2 ? 0 : 1 - lejos * 0.12;
      pieza.style.filter = lejos ? `blur(${lejos * 1.2}px)` : "";
      pieza.style.zIndex = 10 - lejos;
      pieza.style.visibility = lejos > 2 ? "hidden" : "";
      pieza.classList.toggle("frente", d === 0);
      pieza.tabIndex = d === 0 ? 0 : -1;
    });
  }
  const mando = (clase, rotulo, paso) => el("button", { type: "button", class: "mando " + clase, "aria-label": rotulo, onclick: () => { pausa = true; mover(actual + paso); } }, icono("flecha", 16));
  const nodo = el("div", { class: "carrusel", role: "group", "aria-label": "Hallazgos del proyecto abierto",
    onpointerenter: () => { pausa = true; }, onpointerleave: () => { pausa = false; } }, piezas);
  mover(0);
  if (!quieto.matches && piezas.length > 1) {
    latir(nodo, 3800, () => { if (!pausa && !document.hidden && !nodo.contains(document.activeElement)) mover(actual + 1); });
  }
  return [nodo, el("div", { class: "mandos" },
    piezas.length > 1 && mando("atras", "Hallazgo anterior", -1),
    el("span", null, `Hallazgos de ${paquete.licitacion.nombre}`),
    piezas.length > 1 && mando("", "Hallazgo siguiente", 1))];
}

function cuentaRegresiva(cierre) {
  // Las fechas de las bases son hora de Chile; se comparan en esa misma hora.
  const falta = () => Math.floor((Date.parse(cierre + "Z") - Date.parse(ahoraEnChile() + "Z")) / 1000) - new Date().getSeconds();
  if (!(falta() > 0)) return null;
  const numeros = ["días", "horas", "min", "seg"].map((r) => [el("b"), r]);
  const pintarReloj = () => {
    const s = Math.max(0, falta());
    [Math.floor(s / 86400), Math.floor(s / 3600) % 24, Math.floor(s / 60) % 60, s % 60]
      .forEach((v, i) => { numeros[i][0].textContent = i ? String(v).padStart(2, "0") : v; });
  };
  const nodo = el("div", { class: "reloj", role: "timer", "aria-label": `Cierre de ofertas: ${fechaLegible(cierre)}` },
    icono("reloj", 30), numeros.map(([b, r]) => el("div", null, b, el("span", null, r))));
  pintarReloj();
  latir(nodo, 1000, pintarReloj);
  return nodo;
}

function vistaInicio() {
  const pasos = [
    ["busca", "Elige una obra", "El agente busca cada día las licitaciones de construcción abiertas en Mercado Público. También puedes subir un ZIP.", "buscar"],
    ["lupa", "Revisa las diferencias", "Cada una muestra su página y el texto exacto del documento.", "bandeja"],
    ["moneda", "Parte con la oferta hecha", "Un Excel con partidas, plazos, requisitos y consultas. Tú pones los precios.", "oferta"],
  ];
  const salida = [
    el("section", { class: "ancha portada" },
      el("h1", null, "Encuentra lo que no calza antes de ofertar"),
      ...carrusel(),
      el("p", null, "El agente lee la licitación, prepara la primera versión de la oferta y detecta las diferencias entre arquitectura, cálculo y especialidades. Todo con su cita."),
      el("div", { class: "acciones" },
        el("a", { class: "boton", href: servidor ? "#buscar" : "#proyectos" }, servidor ? "Buscar licitaciones" : "Ver proyectos"),
        el("a", { class: "boton claro", href: "#agente" }, "Cómo trabaja el agente")),
      el("span", { class: "baja" }, icono("abajo", 28))),
    el("div", { class: "titular" }, el("h2", null, "De la licitación a la decisión")),
    el("ol", { class: "pasos" }, pasos.map(([dibujo, titulo, texto, destino]) => el("li", null,
      el("a", { class: "luz", href: "#" + destino }, icono(dibujo, 28), el("h3", null, titulo), el("span", null, texto))))),
  ];
  if (!paquete) return salida;
  const cierre = (paquete.condiciones?.plazos || []).find((p) => p.clave === "cierre_ofertas")?.fecha;
  const reloj = cierre && cuentaRegresiva(cierre);
  return [...salida,
    el("section", { class: "ancha abierto" },
      el("div", { class: "cabecera" }, el("h2", null, paquete.licitacion.nombre), el("span", null, el("a", { href: "#proyecto" }, "Documentos leídos"), " · ", el("a", { href: "#proyectos" }, "Cambiar de proyecto"))),
      reloj && el("div", { class: "titular" }, el("span", null, "Falta para el cierre de ofertas"), reloj),
      el("div", { class: "cifras" },
        cifra(paquete.hallazgos.length, "hallazgos con evidencia verificada"),
        cifra(paquete.hallazgos.filter((h) => decision(h).estado === "nuevo").length, "por revisar", "media"),
        cierre && cifra(fechaLegible(cierre).slice(0, 10), reloj ? "cierre de ofertas" : "cerró la recepción de ofertas", "alta"))),
  ];
}
