"use strict";
// Botón para la barra de marcadores. Corre en la página de adjuntos, en el navegador de la persona y
// solo cuando ella lo pulsa: marca casillas. No descarga, no toca el captcha y no envía nada.
// La función viaja entera dentro del marcador: no puede usar nada de afuera.
function marcarAdjuntos() {
  const TOPE = 19 * 1024;
  const plano = (t) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const kb = (t) => {
    const m = /^\s*(\d[\d.,]*)\s*(bytes?|b|kb|mb|gb)\s*$/i.exec(t);
    if (!m) return null;
    const miles = /^\d{1,3}([.,]\d{3})+$/.test(m[1]);
    const n = Number(miles ? m[1].replace(/[.,]/g, "") : m[1].replace(",", "."));
    return n * { b: 1 / 1024, k: 1, m: 1024, g: 1048576 }[m[2][0].toLowerCase()];
  };
  const enMb = (n) => (n / 1024).toLocaleString("es-CL", { maximumFractionDigits: 1 }) + " MB";
  const LEE = /\.(pdf|docx|xlsx|xls|zip|rar|7z)$/;
  const SOBRA = /certificad|foto|declaraci|dominio|garantia|curricul|imagen/;
  const SIRVE = /eett|especific|itemiz|presup|ppto|partidas|plano|planim|lamina|arquitec|calculo|estructur|sanitari|electric|alcantar|bases|aclara|respuesta|circular/;
  const TRAMITE = /anexo|formulario|carta|boleta|caratula|resoluci|decreto|comision|identificaci/;
  const archivos = [];
  for (const casilla of document.querySelectorAll('input[type="checkbox"]')) {
    const fila = casilla.closest("tr");
    if (!fila || casilla.disabled || fila.querySelectorAll('input[type="checkbox"]').length !== 1) continue;
    const celdas = [...fila.cells].map((c) => c.textContent.replace(/\s+/g, " ").trim());
    const nombre = celdas.filter((c) => /\.[a-z0-9]{2,4}$/i.test(c)).sort((a, b) => b.length - a.length)[0];
    const peso = celdas.map(kb).find((n) => n !== null);
    if (!nombre || peso === undefined) continue;
    const n = plano(nombre);
    archivos.push({ casilla, nombre, peso, clase: !LEE.test(n) || SOBRA.test(n) ? "no" : SIRVE.test(n) ? "si" : TRAMITE.test(n) ? "no" : "quizas" });
  }
  const grandes = archivos.filter((a) => a.clase !== "no" && a.peso > TOPE);
  const tandas = [];
  for (const clase of ["si", "quizas"]) {
    for (const a of archivos.filter((x) => x.clase === clase && x.peso <= TOPE).sort((x, y) => y.peso - x.peso)) {
      let tanda = tandas.find((t) => t.peso + a.peso <= TOPE);
      if (!tanda) tandas.push((tanda = { peso: 0, archivos: [], extra: clase === "quizas" }));
      tanda.archivos.push(a);
      tanda.peso += a.peso;
    }
  }
  document.getElementById("compatibilizador")?.remove();
  const nodo = (tipo, estilo, texto) => {
    const x = document.createElement(tipo);
    x.style.cssText = "all:revert;box-sizing:border-box;font:15px/1.45 system-ui,sans-serif;color:#1d1d1f;" + estilo;
    if (texto) x.textContent = texto;
    return x;
  };
  const panel = nodo("div", "position:fixed;right:20px;top:20px;z-index:2147483647;width:340px;max-width:calc(100vw - 40px);max-height:calc(100vh - 40px);overflow:auto;background:#fff;border-radius:18px;padding:20px;box-shadow:0 12px 40px rgb(0 0 0/.28)");
  panel.id = "compatibilizador";
  panel.setAttribute("role", "dialog");
  panel.setAttribute("aria-label", "Documentos que sirven");
  const aviso = nodo("p", "margin:12px 0 0");
  aviso.setAttribute("role", "status");
  const linea = (texto) => panel.append(nodo("p", "margin:12px 0 0;font-size:13px;color:#55555a;overflow-wrap:anywhere", texto));
  if (!archivos.length) {
    panel.append(nodo("strong", "", "No encontré la lista de archivos"));
    linea("Pulsa el marcador en la página de adjuntos, cuando ya se vea la lista.");
  } else {
    const total = archivos.reduce((s, a) => s + a.peso, 0), util = tandas.reduce((s, t) => s + t.peso, 0);
    panel.append(nodo("strong", "display:block;font-size:17px;font-weight:600", `Basta con ${enMb(util)} de ${enMb(total)}`));
    tandas.forEach((t, i) => {
      const boton = nodo("button", "display:block;width:100%;margin:12px 0 0;padding:10px 14px;border:0;border-radius:12px;background:#0066cc;color:#fff;font-weight:600;text-align:left;cursor:pointer", `Marcar tanda ${i + 1} de ${tandas.length}${t.extra ? " (opcional)" : ""} · ${t.archivos.length} ${t.archivos.length === 1 ? "archivo" : "archivos"} · ${enMb(t.peso)}`);
      boton.type = "button";
      boton.onclick = () => {
        for (const a of archivos) if (a.casilla.checked !== t.archivos.includes(a)) a.casilla.click();
        const mal = archivos.some((a) => a.casilla.checked !== t.archivos.includes(a));
        aviso.textContent = mal ? "Alguna casilla no quedó bien marcada. Revísalas antes de descargar."
          : `Tanda ${i + 1} marcada. Descárgala y escribe el captcha.${i + 1 < tandas.length ? ` Después marca la tanda ${i + 2}.` : ""}`;
        boton.style.background = "#1d7a3e";
      };
      panel.append(boton);
    });
    panel.append(aviso);
    if (grandes.length) linea(`Pasan de 19 MB y hay que bajarlos aparte: ${grandes.map((a) => a.nombre).join(", ")}.`);
    const fuera = archivos.filter((a) => a.clase === "no");
    if (fuera.length) linea(`No se marcan (${fuera.length}), porque el agente no los lee o no los usa: ${fuera.map((a) => a.nombre).join(", ")}.`);
  }
  const cerrar = nodo("button", "margin:14px 0 0;padding:8px 14px;border:1px solid #c7c7cc;border-radius:12px;background:#fff;cursor:pointer", "Cerrar");
  cerrar.type = "button";
  cerrar.onclick = () => panel.remove();
  panel.append(cerrar);
  document.body.append(panel);
}
