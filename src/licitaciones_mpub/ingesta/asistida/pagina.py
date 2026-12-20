"""Página única de la descarga asistida."""

PAGINA = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Descarga asistida de adjuntos</title>
<style>
  :root { --tinta:#1c2530; --suave:#5d6b7a; --linea:#dfe4ea; --fondo:#f6f7f9; --acento:#0b5cad;
          --ok:#1a7f4b; --espera:#a15c00; }
  * { box-sizing: border-box; }
  body { margin:0; font:15px/1.45 system-ui, "Segoe UI", sans-serif; color:var(--tinta);
         background:var(--fondo); }
  main { max-width:1100px; margin:0 auto; padding:28px 20px 60px; }
  h1 { font-size:22px; margin:0 0 4px; }
  .sub { color:var(--suave); margin:0 0 18px; }
  ol.pasos { margin:0 0 20px; padding:14px 18px 14px 38px; background:#fff;
             border:1px solid var(--linea); border-radius:8px; }
  ol.pasos li { margin:2px 0; }
  .aviso { padding:10px 14px; border-radius:8px; margin:0 0 16px; background:#fff7e6;
           border:1px solid #f0d9a8; color:#6b4300; }
  .aviso[hidden] { display:none; }
  table { width:100%; border-collapse:collapse; background:#fff; border:1px solid var(--linea);
          border-radius:8px; overflow:hidden; }
  th, td { text-align:left; padding:10px 12px; border-bottom:1px solid var(--linea);
           vertical-align:top; }
  th { font-size:12px; text-transform:uppercase; letter-spacing:.04em; color:var(--suave);
       background:#fbfcfd; }
  tr:last-child td { border-bottom:0; }
  tr.activa td { background:#fff9ec; }
  .codigo { font-family:ui-monospace, Consolas, monospace; font-size:13px; white-space:nowrap; }
  .org { color:var(--suave); font-size:13px; }
  .prioridad { font-size:13px; margin-top:4px; color:#34506b; }
  .estado { font-weight:600; white-space:nowrap; }
  .estado.registrada { color:var(--ok); }
  .estado.esperando { color:var(--espera); }
  .estado.pendiente { color:var(--suave); font-weight:400; }
  button { font:inherit; padding:7px 14px; border-radius:6px; border:1px solid var(--acento);
           background:var(--acento); color:#fff; cursor:pointer; white-space:nowrap; }
  button.otra { background:#fff; color:var(--acento); }
  button:focus-visible { outline:3px solid #9cc4ee; outline-offset:2px; }
  .pie { color:var(--suave); font-size:13px; margin-top:14px; }
  @media (max-width:720px) { .org, th:nth-child(3), td:nth-child(3) { display:none; } }
</style>
</head>
<body>
<main>
  <h1>Descarga asistida de adjuntos</h1>
  <p class="sub">Tú descargas en Mercado Público; la app recoge y registra los archivos.</p>
  <ol class="pasos">
    <li>Pulsa <b>Abrir adjuntos</b> en una licitación: se abre una ventana emergente con sus
        archivos.</li>
    <li>Marca archivos hasta <b>20 MB por tanda</b>, escribe el captcha y pulsa
        <b>Descargar seleccionados</b>. Repite hasta bajarlos todos.</li>
    <li>Vuelve aquí y pulsa <b>Subir ZIP</b> en la misma fila para entregar lo descargado.
        La fila pasa a «registrada».</li>
  </ol>
  <p class="aviso" id="aviso" hidden></p>
  <p class="aviso" id="mensaje" hidden></p>
  <table>
    <thead><tr><th>Licitación</th><th>Obra</th><th>Cierre</th><th>Estado</th><th></th></tr></thead>
    <tbody id="filas"><tr><td colspan="5">Cargando…</td></tr></tbody>
  </table>
  <p class="pie" id="pie"></p>
</main>
<script>
const filas = document.getElementById('filas');
const aviso = document.getElementById('aviso');
const mensaje = document.getElementById('mensaje');
const pie = document.getElementById('pie');

function celda(texto, clase) {
  const td = document.createElement('td');
  if (clase) td.className = clase;
  td.textContent = texto;
  return td;
}

function pintar(estado) {
  filas.replaceChildren();
  for (const l of estado.licitaciones) {
    const tr = document.createElement('tr');
    if (l.codigo === estado.activa && l.situacion !== 'registrada') tr.className = 'activa';
    tr.append(celda(l.codigo, 'codigo'));
    const obra = celda(l.nombre);
    const org = document.createElement('div');
    org.className = 'org';
    org.textContent = l.organismo;
    obra.append(org);
    if (l.puntaje !== null && l.puntaje !== undefined) {
      const pr = document.createElement('div');
      pr.className = 'prioridad';
      const n = document.createElement('b');
      n.textContent = 'Prioridad ' + l.puntaje;
      pr.append(n, ' · ' + l.razon);
      obra.append(pr);
    }
    tr.append(obra, celda(l.cierre));
    let texto = l.situacion;
    if (l.situacion === 'registrada') {
      const tipos = Object.entries(l.tipos).map(([t, n]) => n + ' ' + t).join(', ');
      texto = 'registrada · ' + l.documentos + ' documentos (' + tipos + ')';
    }
    tr.append(celda(texto, 'estado ' + l.situacion.split(' ')[0]));
    const accion = document.createElement('td');
    const boton = document.createElement('button');
    boton.textContent = l.situacion === 'registrada' ? 'Abrir de nuevo' : 'Abrir adjuntos';
    if (l.situacion === 'registrada') boton.className = 'otra';
    boton.addEventListener('click', () => abrir(l.codigo));
    const subir = document.createElement('button');
    subir.textContent = 'Subir ZIP';
    subir.className = 'otra';
    subir.addEventListener('click', () => elegir(l.codigo));
    accion.append(boton, ' ', subir);
    tr.append(accion);
    filas.append(tr);
  }
  const listas = estado.licitaciones.filter(l => l.situacion === 'registrada').length;
  pie.textContent = listas + ' de ' + estado.licitaciones.length +
    ' registradas' + (estado.vigila_descargas ? ' · también se recoge solo desde la carpeta de descargas' : '');
  if (estado.activa) {
    const a = estado.licitaciones.find(l => l.codigo === estado.activa);
    aviso.hidden = !a || a.situacion === 'registrada';
    aviso.textContent = 'Abriste ' + estado.activa +
      '. Cuando termine la descarga, pulsa «Subir ZIP» en su fila.';
  }
}

async function refrescar() {
  try {
    pintar(await (await fetch('/api/estado')).json());
  } catch (e) {
    pie.textContent = 'Sin conexión con la app.';
  }
}

async function abrir(codigo) {
  // La pestaña se abre dentro del clic para que el navegador no la bloquee.
  // Ventana emergente propia, siempre la misma, al lado de la app.
  const ancho = Math.min(1100, screen.availWidth - 80);
  const alto = Math.min(850, screen.availHeight - 80);
  const pestana = window.open('about:blank', 'mercadopublico',
    'popup,width=' + ancho + ',height=' + alto + ',left=60,top=40');
  const r = await fetch('/api/abrir', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ codigo }),
  });
  const datos = await r.json();
  if (r.ok && pestana) { pestana.opener = null; pestana.location = datos.url; pestana.focus(); }
  else if (pestana) pestana.close();
  refrescar();
}

function elegir(codigo) {
  const entrada = document.createElement('input');
  entrada.type = 'file';
  entrada.accept = '.zip,application/zip';
  entrada.multiple = true;
  entrada.addEventListener('change', async () => {
    for (const archivo of entrada.files) {
      const r = await fetch('/api/subir?codigo=' + encodeURIComponent(codigo), {
        method: 'POST',
        headers: { 'Content-Type': 'application/zip' },
        body: archivo,
      });
      const datos = await r.json();
      mensaje.hidden = false;
      mensaje.textContent = r.ok
        ? archivo.name + ': guardado en ' + codigo + ' (' + datos.documentos + ' documentos).'
        : archivo.name + ': no se pudo subir (' + datos.error + ').';
    }
    refrescar();
  });
  entrada.click();
}

refrescar();
setInterval(refrescar, 2000);
</script>
</body>
</html>
"""
