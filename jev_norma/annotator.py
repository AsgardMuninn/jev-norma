"""Anotador de una sola página para el paquete ciego (WU22c).

El bloqueo de κ no es técnico: falta que una persona distinta a Juan etiquete 52
cláusulas y devuelva `respuestas_anotador2.csv`. En hoja de cálculo son 104 celdas
tecleadas a mano y un formato que se puede romper en silencio (`kappa_report.py`
aborta si falta un `bucket`). Este módulo genera una página HTML autocontenida,
offline y de teclado: 1/2/3 elige bucket, 0/1/2 elige severidad, avanza sola,
guarda progreso por sha del paquete y exporta exactamente el CSV que el reporte
de κ ya sabe leer.

Puro: lectura de CSV y generación de texto. 0 red, 0 llamadas a la API, 0 etiquetas
del gold (sólo viajan `id`, `source` y `text`).
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from pathlib import Path

BUCKETS = ("obligacion", "riesgo", "sin_accion")
SEVERITIES = (0, 1, 2)

# Campos del paquete ciego; cualquier etiqueta rellena invalida la medición.
BLIND_COLS = ("id", "source", "text")
LABEL_COLS = ("bucket", "severity", "nota")


def load_blind_csv(path: str | Path) -> list[dict]:
    """Lee el paquete ciego exigiendo que no venga etiquetado."""
    path = Path(path)
    rows: list[dict] = []
    with path.open(encoding="utf-8", newline="") as fh:
        for raw in csv.DictReader(fh):
            row = {(k or "").strip(): (v or "").strip() for k, v in raw.items()}
            if not row.get("id"):
                continue
            trae = [c for c in LABEL_COLS if row.get(c)]
            if trae:
                raise ValueError(
                    "el paquete ya trae etiqueta en %r (%s): anotar sobre etiquetas "
                    "existentes rompe la independencia de κ" % (row["id"], ", ".join(trae)))
            rows.append({c: row.get(c, "") for c in BLIND_COLS})
    if not rows:
        raise ValueError("paquete vacío: %s" % path)
    return rows


def packet_sha(path: str | Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def payload_json(rows: list[dict]) -> str:
    """JSON embebido en la página: sólo id/source/text, en el orden del paquete."""
    return json.dumps([{c: r.get(c, "") for c in BLIND_COLS} for r in rows],
                      ensure_ascii=False)


def export_csv(rows: list[dict]) -> str:
    """CSV con el formato que `kappa_report.load_labels` acepta (id, bucket, severity, nota)."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["id", "bucket", "severity", "nota"])
    for row in rows:
        bucket = (row.get("bucket") or "").strip()
        if bucket not in BUCKETS:
            raise ValueError("bucket inválido en %r: %r" % (row.get("id"), bucket))
        raw_sev = row.get("severity")
        if raw_sev is None or str(raw_sev).strip() == "":
            raise ValueError("severity vacía en %r" % (row.get("id"),))
        try:
            sev = int(str(raw_sev).strip())
        except (TypeError, ValueError):
            raise ValueError("severity no numérica en %r: %r" % (row.get("id"), raw_sev))
        if sev not in SEVERITIES:
            raise ValueError("severity fuera de rango en %r: %r" % (row.get("id"), sev))
        w.writerow([row.get("id", ""), bucket, sev, (row.get("nota") or "").strip()])
    return buf.getvalue()


_TEMPLATE = """<!doctype html>
<html lang="es">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Anotador ciego · jev-norma</title>
<style>
  :root { color-scheme: light dark; --bg:#fbfbfa; --fg:#1b1b1a; --mut:#6b6b68;
          --card:#fff; --line:#e3e3df; --ok:#0f7b4f; --warn:#a8620a; --acc:#1f5fd1; }
  @media (prefers-color-scheme: dark) {
    :root { --bg:#141413; --fg:#ececeb; --mut:#9a9a96; --card:#1d1d1b;
            --line:#2e2e2b; --ok:#4ade80; --warn:#fbbf24; --acc:#7aa2f7; }
  }
  * { box-sizing: border-box; }
  body { margin:0; padding:16px; background:var(--bg); color:var(--fg);
         font:15px/1.55 ui-sans-serif,-apple-system,"Segoe UI",Roboto,sans-serif; }
  .wrap { max-width: 760px; margin: 0 auto; }
  header { display:flex; align-items:baseline; gap:10px; flex-wrap:wrap; margin-bottom:10px; }
  h1 { font-size:15px; margin:0; font-weight:650; }
  .mut { color:var(--mut); font-size:13px; }
  .bar { height:4px; background:var(--line); border-radius:99px; overflow:hidden; margin:8px 0 16px; }
  .bar > i { display:block; height:100%; width:0; background:var(--ok); transition:width .15s; }
  .card { background:var(--card); border:1px solid var(--line); border-radius:14px; padding:18px; }
  .meta { display:flex; justify-content:space-between; gap:12px; font-size:12px; color:var(--mut);
          text-transform:uppercase; letter-spacing:.04em; margin-bottom:10px; }
  .text { white-space:pre-wrap; overflow-wrap:anywhere; font-size:17px; line-height:1.6; margin:0 0 18px; }
  .row { display:flex; gap:8px; flex-wrap:wrap; margin-bottom:10px; }
  button { font:inherit; padding:10px 14px; border-radius:10px; border:1px solid var(--line);
           background:transparent; color:inherit; cursor:pointer; }
  button:hover { border-color:var(--acc); }
  button.on { border-color:var(--ok); background:color-mix(in srgb, var(--ok) 14%, transparent); }
  button.sel { border-color:var(--acc); background:color-mix(in srgb, var(--acc) 16%, transparent); }
  .k { font-size:11px; color:var(--mut); margin-left:6px; }
  .lbl { font-size:12px; color:var(--mut); text-transform:uppercase; letter-spacing:.05em;
         margin:16px 0 8px; }
  .lbl.off { opacity:.4; }
  input[type=text] { width:100%; padding:10px 12px; border-radius:10px; border:1px solid var(--line);
                     background:transparent; color:inherit; font:inherit; }
  footer { display:flex; gap:10px; flex-wrap:wrap; align-items:center; margin-top:18px;
           padding-top:14px; border-top:1px solid var(--line); }
  .status { font-size:12px; color:var(--mut); margin-left:auto; }
  details { margin-top:14px; font-size:13px; color:var(--mut); }
  summary { cursor:pointer; }
  .danger { color:var(--warn); border-color:var(--warn); }
</style>
<div class="wrap">
  <header>
    <h1>Anotador ciego · jev-norma</h1>
    <span class="mut" id="count"></span>
    <span class="mut" style="margin-left:auto">paquete <code>__SHA8__</code></span>
  </header>
  <div class="bar"><i id="bar"></i></div>

  <div class="card">
    <div class="meta"><span id="src"></span><span id="idx"></span></div>
    <p class="text" id="text"></p>

    <div class="lbl" id="lbl1">1 · ¿Qué hace la cláusula?</div>
    <div class="row" id="buckets">
      <button data-b="obligacion">Obligación<span class="k">1</span></button>
      <button data-b="riesgo">Riesgo<span class="k">2</span></button>
      <button data-b="sin_accion">Sin acción<span class="k">3</span></button>
    </div>

    <div class="lbl off" id="lbl2">2 · Severidad</div>
    <div class="row" id="sevs">
      <button data-s="0">0 · informativa<span class="k">0</span></button>
      <button data-s="1">1 · deber genérico<span class="k">1</span></button>
      <button data-s="2">2 · exigible / sancionable<span class="k">2</span></button>
    </div>

    <div class="lbl">Nota (opcional, si dudaste)</div>
    <input type="text" id="nota" placeholder="p. ej. lista de finalidades: la rúbrica no alcanza">

    <footer>
      <button id="prev">← Anterior <span class="k">←</span></button>
      <button id="next">Siguiente →</button>
      <button id="dl" class="on">Descargar CSV</button>
      <span class="status" id="status"></span>
    </footer>
  </div>

  <details>
    <summary>Rúbrica v1 (la misma del gold) — abrir sólo si hace falta</summary>
    <p><b>obligacion</b>: impone al responsable o encargado un deber concreto y exigible
    (obtener autorización, atender derechos del titular, conservar prueba, aplicar medidas
    de seguridad, avisar incidentes).<br>
    <b>riesgo</b>: describe una práctica que puede lesionar al titular o exponer a sanción si
    no se controla (transferencia a terceros, recolección amplia, videovigilancia, retención
    sin plazo, deslinde de responsabilidad, uso secundario).<br>
    <b>sin_accion</b>: información, definición, vigencia, marco normativo, contacto o
    descripción del documento, sin deber ni riesgo operativo.</p>
    <p>Severidad: 0 sin obligación ni riesgo · 1 deber genérico o carga menor · 2 exigible o
    sancionable. Si dudas, elige lo más cercano y anótalo en la nota: esa duda es el dato.</p>
    <p>No abras el gold ni reportes de evaluación: el acuerdo deja de medir la rúbrica.
    Reglas completas en <code>wu22b/GUIA-ANOTACION.md</code>.</p>
  </details>
</div>

<script>
const DATA = __DATA__;
const SHA = "__SHA__";
const KEY = "jev-anotador2-" + SHA;

let st = { i: 0, labels: {} };
try { const raw = localStorage.getItem(KEY); if (raw) st = JSON.parse(raw); } catch (e) {}
if (!st || typeof st.i !== "number") st = { i: 0, labels: {} };
st.labels = st.labels || {};
if (st.i >= DATA.length) st.i = DATA.length - 1;
if (st.i < 0) st.i = 0;

const $ = (id) => document.getElementById(id);
const cur = () => DATA[st.i];
const lab = () => st.labels[cur().id] || (st.labels[cur().id] = { b: "", s: "", n: "" });
const done = () => DATA.filter(d => (st.labels[d.id] || {}).b && (st.labels[d.id] || {}).s !== "").length;

function save() { try { localStorage.setItem(KEY, JSON.stringify(st)); } catch (e) {} }

function paint() {
  const d = cur(), L = lab();
  $("text").textContent = d.text;
  $("src").textContent = d.source;
  $("idx").textContent = (st.i + 1) + " / " + DATA.length + "  ·  " + d.id;
  [...$("buckets").children].forEach(b => b.classList.toggle("sel", b.dataset.b === L.b));
  [...$("sevs").children].forEach(b => b.classList.toggle("on", String(L.s) === b.dataset.s));
  $("sevs").querySelectorAll("button").forEach(b => b.disabled = !L.b);
  $("lbl2").classList.toggle("off", !L.b);
  $("nota").value = L.n || "";
  const n = done();
  $("count").textContent = n + " de " + DATA.length + " etiquetadas";
  $("bar").style.width = (100 * n / DATA.length) + "%";
  $("status").textContent = n === DATA.length ? "listo para exportar" : (DATA.length - n) + " pendientes";
  $("dl").classList.toggle("on", n === DATA.length);
}

function go(delta) { st.i = Math.min(DATA.length - 1, Math.max(0, st.i + delta)); save(); paint(); }

function setBucket(b) {
  lab().b = b;
  if (lab().s === "" || lab().s === null) lab().s = "";
  save(); paint();
  setTimeout(() => $("sevs").querySelector('[data-s="1"]').focus(), 0);
}

function setSev(s) {
  const L = lab();
  if (!L.b) return;
  L.s = String(s); save();
  if (st.i < DATA.length - 1) { go(1); } else { paint(); }
}

$("buckets").addEventListener("click", e => { const b = e.target.closest("button"); if (b) setBucket(b.dataset.b); });
$("sevs").addEventListener("click", e => { const b = e.target.closest("button"); if (b) setSev(b.dataset.s); });
$("prev").addEventListener("click", () => go(-1));
$("next").addEventListener("click", () => go(1));
$("nota").addEventListener("input", e => { lab().n = e.target.value; save(); });

document.addEventListener("keydown", e => {
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  const t = e.target.tagName;
  if (t === "INPUT" && e.key !== "Enter" && e.key !== "Escape") return;
  if (t === "INPUT" && e.key === "Escape") { $("text").focus(); return; }
  if (t === "INPUT" && e.key === "Enter") { e.preventDefault(); go(1); return; }
  if (e.key === "1") { e.preventDefault(); setBucket("obligacion"); }
  else if (e.key === "2") { e.preventDefault(); setBucket("riesgo"); }
  else if (e.key === "3") { e.preventDefault(); setBucket("sin_accion"); }
  else if (["0", "1", "2"].includes(e.key)) { e.preventDefault(); setSev(e.key); }
  else if (e.key === "ArrowLeft") { e.preventDefault(); go(-1); }
  else if (e.key === "ArrowRight") { e.preventDefault(); go(1); }
  else if (e.key.toLowerCase() === "n") { e.preventDefault(); $("nota").focus(); }
});

function csvCell(v) {
  const s = String(v == null ? "" : v);
  return /[",\\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
}

$("dl").addEventListener("click", () => {
  const missing = DATA.filter(d => !(st.labels[d.id] || {}).b || (st.labels[d.id] || {}).s === "");
  if (missing.length && !confirm("Faltan " + missing.length + " cláusulas por etiquetar. " +
        "Exportar así hará que el reporte κ aborte. ¿Descargar de todos modos?")) return;
  const lines = ["id,bucket,severity,nota"];
  for (const d of DATA) {
    const L = st.labels[d.id] || {};
    lines.push([d.id, L.b || "", L.s === "" || L.s == null ? "" : L.s, L.n || ""].map(csvCell).join(","));
  }
  const blob = new Blob([lines.join("\\n") + "\\n"], { type: "text/csv;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "respuestas_anotador2.csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 4000);
});

paint();
</script>
</html>
"""


def render_html(rows: list[dict], packet_sha: str = "") -> str:
    """Página autocontenida (offline) con las cláusulas ciegas y el exportador CSV."""
    sha = packet_sha or hashlib.sha256(payload_json(rows).encode("utf-8")).hexdigest()
    data = payload_json(rows).replace("</", "<\\/")
    return (_TEMPLATE
            .replace("__DATA__", data)
            .replace("__SHA8__", sha[:8])
            .replace("__SHA__", sha))
