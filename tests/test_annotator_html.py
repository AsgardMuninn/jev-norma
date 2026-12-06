"""Tests del anotador HTML de una sola página (WU22c, reducción de fricción humana).

El bloqueo de WU22c no es técnico: hace falta que una persona distinta a Juan
etiquete 52 cláusulas y devuelva `respuestas_anotador2.csv`. Un CSV en hoja de
cálculo exige teclear 104 celdas y respetar el formato. El anotador reduce eso a
52 decisiones de teclado y exporta exactamente el archivo que `kappa_report.py`
ya sabe leer.

Contratos que se fijan aquí (0 red, 0 API):
1. El payload embebido NO lleva etiquetas: sólo `id`, `source`, `text`.
2. Un paquete con etiquetas ya rellenas se rechaza (evita contaminar la medición).
3. El CSV exportado es aceptado tal cual por `kappa_report.load_labels`.
4. La página es offline: sin `http(s)://`, sin `<script src>`.
5. El progreso se guarda por sha del paquete, así dos paquetes no se mezclan.
"""

import csv
import importlib.util
import io
import json
from pathlib import Path

import pytest

from jev_norma.annotator import (
    BUCKETS,
    export_csv,
    load_blind_csv,
    payload_json,
    render_html,
)

ROOT = Path(__file__).resolve().parent.parent


def _write_packet(path: Path, rows: list[dict]) -> Path:
    cols = ["id", "source", "text", "bucket", "severity", "nota"]
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols)
    w.writeheader()
    for r in rows:
        w.writerow({c: r.get(c, "") for c in cols})
    path.write_text(buf.getvalue(), encoding="utf-8")
    return path


def _sample_rows(n: int = 3) -> list[dict]:
    return [
        {"id": "L%03d" % (i + 1), "source": "doc-a" if i % 2 else "doc-b",
         "text": "Cláusula número %d con texto legal de prueba." % (i + 1)}
        for i in range(n)
    ]


def _load_kappa_report():
    spec = importlib.util.spec_from_file_location(
        "kappa_report_tool", ROOT / "tools" / "kappa_report.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_payload_no_lleva_etiquetas(tmp_path):
    pkt = _write_packet(tmp_path / "packet.csv", _sample_rows(4))
    rows = load_blind_csv(pkt)
    blob = json.loads(payload_json(rows))
    assert len(blob) == 4
    for row in blob:
        assert set(row) == {"id", "source", "text"}


def test_rechaza_paquete_ya_etiquetado(tmp_path):
    rows = _sample_rows(2)
    rows[0]["bucket"] = "obligacion"
    rows[0]["severity"] = "2"
    pkt = _write_packet(tmp_path / "packet.csv", rows)
    with pytest.raises(ValueError, match="etiqueta"):
        load_blind_csv(pkt)


def test_export_csv_lo_acepta_kappa_report(tmp_path):
    rows = [
        {"id": "L001", "bucket": "obligacion", "severity": 2, "nota": ""},
        {"id": "L002", "bucket": "riesgo", "severity": 1, "nota": "duda: lista de finalidades"},
        {"id": "L003", "bucket": "sin_accion", "severity": 0, "nota": ""},
    ]
    out = tmp_path / "respuestas_anotador2.csv"
    out.write_text(export_csv(rows), encoding="utf-8")

    kr = _load_kappa_report()
    loaded = kr.load_labels(out)
    assert [r["id"] for r in loaded] == ["L001", "L002", "L003"]
    assert [r["bucket"] for r in loaded] == ["obligacion", "riesgo", "sin_accion"]
    assert [r["severity"] for r in loaded] == [2, 1, 0]
    assert loaded[1]["nota"] == "duda: lista de finalidades"


def test_export_csv_rechaza_incompletos():
    with pytest.raises(ValueError, match="bucket"):
        export_csv([{"id": "L001", "bucket": "", "severity": 1, "nota": ""}])
    with pytest.raises(ValueError, match="severity"):
        export_csv([{"id": "L001", "bucket": "obligacion", "severity": 7, "nota": ""}])


def test_html_es_offline_y_conserva_las_clausulas(tmp_path):
    pkt = _write_packet(tmp_path / "packet.csv", _sample_rows(2))
    rows = load_blind_csv(pkt)
    html = render_html(rows, packet_sha="deadbeef" * 8)

    assert "http://" not in html and "https://" not in html
    assert "<script src" not in html
    for row in rows:
        assert row["id"] in html
        assert row["text"][:20] in html
    # progreso aislado por paquete
    assert "deadbeef" in html
    # la rúbrica visible coincide con las etiquetas del contrato
    for b in BUCKETS:
        assert b in html
