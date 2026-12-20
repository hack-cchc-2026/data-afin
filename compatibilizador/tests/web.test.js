"use strict";
// Las funciones del sitio se cargan tal como llegan al navegador, con un documento mínimo.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const fuente = (nombre) => fs.readFileSync(path.join(__dirname, "..", "web", nombre), "utf8");

function nodo() {
  return {
    style: {}, hijos: [], atributos: {},
    setAttribute(n, v) { this.atributos[n] = v; },
    append(...h) { this.hijos.push(...h); },
    remove() {},
  };
}

// ---- marcador ----

function pagina(filas) {
  const casillas = filas.map(([nombre, peso]) => {
    const c = { checked: false, disabled: false, click() { this.checked = !this.checked; } };
    const fila = { cells: ["", nombre, "Anexo", peso].map((textContent) => ({ textContent })), querySelectorAll: () => [c] };
    c.closest = () => fila;
    c.nombre = nombre;
    return c;
  });
  const cuerpo = nodo();
  const contexto = vm.createContext({ document: { body: cuerpo, createElement: nodo, getElementById: () => null, querySelectorAll: () => casillas } });
  vm.runInContext(fuente("marcador.js") + "\nmarcarAdjuntos();", contexto);
  const panel = cuerpo.hijos[0];
  return {
    tandas: panel.hijos.filter((h) => h.onclick && h.textContent.startsWith("Marcar")),
    texto: panel.hijos.map((h) => h.textContent || "").join("\n"),
    marcadas: () => casillas.filter((c) => c.checked).map((c) => c.nombre),
  };
}

test("el marcador arma tandas bajo el tope y deja fuera lo que no sirve", () => {
  const p = pagina([
    ["Planos arquitectura.pdf", "12.450 Kb"], ["Planos cálculo.pdf", "9,5 MB"], ["EETT.pdf", "2048 KB"],
    ["Certificado disponibilidad presupuestaria.pdf", "300 Kb"], ["Planta.dwg", "15.000 Kb"], ["Lámina gigante.pdf", "25.000 Kb"],
  ]);
  assert.equal(p.tandas.length, 2);
  p.tandas[0].onclick();
  assert.deepEqual(p.marcadas(), ["Planos arquitectura.pdf", "EETT.pdf"]);
  p.tandas[1].onclick();
  assert.deepEqual(p.marcadas(), ["Planos cálculo.pdf"]);
  assert.match(p.texto, /bajarlos aparte: Lámina gigante\.pdf/);
  assert.match(p.texto, /No se marcan \(2\)/);
});

test("el marcador también elige los comprimidos que el agente abre", () => {
  const p = pagina([["Planimetría.rar", "8 MB"], ["Especialidades.7z", "4 MB"], ["Fotos terreno.rar", "3 MB"]]);
  p.tandas[0].onclick();
  assert.deepEqual(p.marcadas(), ["Planimetría.rar", "Especialidades.7z"]);
});

test("el marcador avisa si no hay lista", () => {
  assert.match(pagina([]).texto, /No encontré la lista/);
});

// ---- sitio ----

function sitio({ servidor, respuestas = {}, guardado = {} } = {}) {
  const pedidos = [];
  const contexto = vm.createContext({
    document: { getElementById: nodo, createElement: nodo, querySelectorAll: () => [] },
    location: { hash: "", search: "", pathname: "/" },
    history: { replaceState() {} },
    localStorage: {
      getItem: (c) => guardado[c] ?? null,
      setItem: (c, v) => { guardado[c] = v; },
      removeItem: (c) => { delete guardado[c]; },
    },
    addEventListener() {}, setInterval() {}, clearInterval() {}, URLSearchParams,
    fetch: async (ruta, opciones = {}) => {
      pedidos.push([opciones.method || "GET", ruta, opciones.body && JSON.parse(opciones.body)]);
      const r = respuestas[`${opciones.method || "GET"} ${ruta}`];
      return r ? { ok: r[0] < 400, status: r[0], json: async () => r[1] } : { ok: false, status: 404, json: async () => ({}) };
    },
  });
  vm.runInContext(fuente("buscar.js") + fuente("app.js").replace(/\niniciar\(\);\s*$/, "\n"), contexto);
  contexto.entrada = servidor;
  vm.runInContext('servidor = entrada ?? null; codigo = "P1"; paquete = { hallazgos: [{ id: "R1", consulta: "original" }] };', contexto);
  return { correr: (codigo) => vm.runInContext(codigo, contexto), pedidos, guardado };
}

test("la planilla no deja pasar fórmulas ni rompe las comillas", () => {
  const { correr } = sitio();
  const csv = correr(`textoCsv([{ id: "R1", titulo: '=SUMA(1)', severidad: "alta", especialidad: 'dice "x"', consulta: "a\\nb", citas: [] }])`);
  assert.match(csv, /"'=SUMA\(1\)"/);
  assert.match(csv, /"dice ""x"""/);
  assert.match(csv, /"a b"/);
});

test("los días que faltan para el cierre", () => {
  const { correr } = sitio();
  correr('var ahoraEnChile = () => "2026-12-19T12:00"');
  assert.equal(correr('diasPara("2026-12-19T18:00")'), "cierra en menos de un día");
  assert.equal(correr('diasPara("2026-12-20T12:00")'), "queda 1 día");
  assert.equal(correr('diasPara("2026-12-19T11:00")'), "ya cerró");
});

test("sin servidor la decisión queda en el navegador", async () => {
  const s = sitio();
  await s.correr('decidir("R1", { estado: "aprobado" })');
  assert.equal(s.correr('decision({ id: "R1" }).estado'), "aprobado");
  assert.equal(s.pedidos.length, 0);
});

test("lo decidido antes en el navegador se sube una vez y no pisa al equipo", async () => {
  const subida = { R1: { estado: "aprobado", consulta: "mía" } };
  const s = sitio({
    servidor: { trabajos: [], pide_clave: false },
    guardado: { "decisiones:P1": JSON.stringify({ ...subida, otro: { estado: "aprobado" } }) },
    respuestas: { "GET api/decisiones/P1": [200, {}], "POST api/decisiones/P1": [200, subida] },
  });
  await s.correr("cargarDecisiones()");
  assert.deepEqual(s.pedidos.filter(([m]) => m === "POST").map((p) => p[2].id), ["R1"]);
  assert.equal(s.guardado["decisiones:P1"], undefined);
  assert.equal(s.correr('consultaDe({ id: "R1", consulta: "original" })'), "mía");
});

test("si el servidor rechaza, la decisión no se da por guardada", async () => {
  const s = sitio({
    servidor: { trabajos: [], pide_clave: true, permiso: true },
    guardado: { clave: "vieja" },
    respuestas: { "POST api/decisiones/P1": [401, {}] },
  });
  await assert.rejects(s.correr('decidir("R1", { estado: "aprobado" })'), /enlace con permiso/);
  assert.equal(s.correr('decision({ id: "R1" }).estado'), "nuevo");
});

test("con el enlace común se decide sin tocar lo del equipo", async () => {
  const s = sitio({
    servidor: { trabajos: [], pide_clave: true },
    respuestas: { "GET api/decisiones/P1": [200, { R1: { estado: "aprobado", consulta: "del equipo" } }] },
  });
  await s.correr("cargarDecisiones()");
  assert.equal(s.correr('decision({ id: "R1" }).estado'), "aprobado");
  await s.correr('decidir("R1", { estado: "descartado", motivo: "Otro" })');
  assert.equal(s.correr('decision({ id: "R1" }).estado'), "descartado");
  await s.correr('decidir("R1", null)');
  assert.equal(s.correr('decision({ id: "R1" }).estado'), "nuevo");
  await s.correr("cargarDecisiones()");
  assert.equal(s.pedidos.filter(([m]) => m === "POST").length, 0);
  assert.equal(s.guardado["decisiones:P1"], undefined); // no se sube si después entra con permiso
});
