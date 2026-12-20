"use strict";

// Primera versión de la oferta: lo que el agente pudo llenar y lo que falta. El Excel lo arma el servidor.
const enPesos = new Intl.NumberFormat("es-CL", { maximumFractionDigits: 2 });

function vistaOferta() {
  const o = paquete.oferta;
  const titulo = el("h1", null, "Primera versión de la oferta");
  if (!o) {
    return [titulo, el("div", { class: "hoja" }, el("p", { class: "vacio" },
      "No hay borrador: este proyecto no trae partidas legibles, o se revisó antes de que existiera esta función. Súbelo de nuevo en «Proyectos»."))];
  }
  const { plazos = [], requisitos = [] } = paquete.condiciones || {};
  const cobradas = o.filas.filter((f) => !f.titulo);
  const fecha = (p) => `${p.fecha.slice(8, 10)}/${p.fecha.slice(5, 7)}/${p.fecha.slice(0, 4)}${p.con_hora ? " " + p.fecha.slice(11, 16) : ""}`;
  const origen = (c) => `${c.documento}, pág. ${c.pagina}`;
  const claveDe = (f) => f.clave || f.item;
  const avisosDe = (clave) => (o.dudas[clave] || []).map((id) => {
    const h = paquete.hallazgos.find((x) => x.id === id);
    return el("div", null, el("a", { href: "#detalle/" + encodeURIComponent(id) }, h ? h.titulo : id));
  });
  const fuera = Object.keys(o.dudas).filter((i) => !o.filas.some((f) => claveDe(f) === i));
  return [
    el("div", { class: "cabecera" }, titulo,
      el("a", { class: "boton", href: `datos/${encodeURIComponent(codigo)}/${o.archivo}`, download: `oferta_borrador_${codigo}.xlsx` }, "Descargar en Excel")),
    el("p", null, "El agente leyó la licitación y llenó lo que está escrito en ella. No inventa precios: los completa una persona, junto con gastos generales y utilidad. El Excel calcula los totales."),
    el("div", { class: "cifras" },
      cifra(cobradas.length, o.origen === "itemizado" ? "partidas del itemizado" : "partidas de las EETT, sin cantidades"),
      cifra(cobradas.filter((f) => f.precio === null).length, "sin precio", "media"),
      cifra(Object.keys(o.dudas).length, "con algo que aclarar antes", "alta"),
      cifra(requisitos.length, "requisitos encontrados en las bases")),
    el("h2", null, "Plazos"),
    plazos.length
      ? tabla(["Hito", "Fecha", "Dónde lo dice"], plazos.map((p) => el("tr", null,
        el("td", null, p.nombre), el("td", null, fecha(p)), el("td", { class: "archivo" }, origen(p.cita)))))
      : el("p", { class: "aviso" }, "No se encontraron plazos en los documentos. Revisa las bases antes de ofertar."),
    el("h2", null, "Requisitos para presentar"),
    requisitos.length
      ? tabla(["Qué piden", "Dónde lo dice"], requisitos.map((r) => el("tr", null,
        el("td", null, r.cita.texto, r.causal && el("div", { class: "error" }, "Puede dejar la oferta fuera")),
        el("td", { class: "archivo" }, origen(r.cita)))))
      : el("p", { class: "aviso" }, "No se encontraron requisitos por reglas. Lee las bases completas."),
    el("h2", null, "Presupuesto por completar"),
    tabla(["Ítem", "Partida", "Cantidad", "Precio del documento", "Aclarar antes"], [
      ...o.filas.map((f) => el("tr", null,
        el("td", null, f.item), el("td", null, f.titulo ? el("b", null, f.nombre) : f.nombre),
        el("td", null, f.cantidad === null ? (f.titulo ? "" : "—") : `${enPesos.format(f.cantidad)} ${f.unidad.toLowerCase()}`),
        el("td", null, f.precio === null ? (f.titulo ? "" : "Por cotizar") : "$" + enPesos.format(f.precio)),
        el("td", null, avisosDe(claveDe(f))))),
      ...fuera.map((i) => el("tr", null, el("td", null, i), el("td", null, "No está en el itemizado"),
        el("td"), el("td"), el("td", null, avisosDe(i))))]),
  ];
}
