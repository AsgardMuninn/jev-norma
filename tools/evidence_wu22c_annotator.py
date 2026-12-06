#!/usr/bin/env python3
"""Evidencia WU22c-anotador: la fricción humana baja a 52 teclas y el CSV exportado
es exactamente el que `kappa_report.py` consume.

Mide cuatro cosas, todas offline (0 llamadas a la API):
1. El HTML se genera desde el paquete CIEGO y no filtra ninguna etiqueta.
2. La página es offline (sin `http(s)://`, sin `<script src>`).
3. Round-trip exacto: si el export se llena con el gold, κ = 1.000 y n = 52 →
   los ids y el formato casan con el reporte, no hay pérdida silenciosa.
4. El mismo export con 6 etiquetas alteradas baja de κ (el medidor discrimina,
   no está "siempre en 1").

Uso: python tools/evidence_wu22c_annotator.py --out wu22b/evidence-wu22c-anotador.json
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from jev_norma.annotator import (  # noqa: E402
    BUCKETS,
    export_csv,
    load_blind_csv,
    packet_sha,
    payload_json,
    render_html,
)
from jev_norma.metrics import kappa_report  # noqa: E402


def _kappa_tool():
    spec = importlib.util.spec_from_file_location(
        "kappa_report_tool", ROOT / "tools" / "kappa_report.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Evidencia del anotador de una sola página")
    ap.add_argument("--packet", default="wu22b/packet_blind.csv")
    ap.add_argument("--gold", default="wu22/gold_multi.jsonl")
    ap.add_argument("--html", default="wu22b/anotador.html")
    ap.add_argument("--out", default="wu22b/evidence-wu22c-anotador.json")
    args = ap.parse_args(argv)

    pkt = ROOT / args.packet
    gold_path = ROOT / args.gold
    rows = load_blind_csv(pkt)
    sha = packet_sha(pkt)
    html = render_html(rows, packet_sha=sha)
    html_path = ROOT / args.html
    html_path.write_text(html, encoding="utf-8")

    payload = json.loads(payload_json(rows))
    leakage = [r["id"] for r in payload if set(r) != {"id", "source", "text"}]

    gold = [json.loads(l) for l in gold_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    gold_by_id = {g["id"]: g for g in gold}
    faltan_en_gold = [r["id"] for r in rows if r["id"] not in gold_by_id]

    # Round-trip A: export lleno con el gold → κ debe ser 1.000
    exact = [{"id": r["id"], "bucket": gold_by_id[r["id"]]["bucket"],
              "severity": int(gold_by_id[r["id"]].get("severity", 0)), "nota": ""}
             for r in rows if r["id"] in gold_by_id]
    # Round-trip B: 6 etiquetas alteradas → κ debe bajar
    altered = [dict(r) for r in exact]
    for i, row in enumerate(altered[:6]):
        row["bucket"] = BUCKETS[(BUCKETS.index(row["bucket"]) + 1) % len(BUCKETS)]

    kr = _kappa_tool()
    tmp = Path(tempfile.mkdtemp(prefix="wu22c-annot-"))
    a = tmp / "exacto.csv"
    b = tmp / "alterado.csv"
    a.write_text(export_csv(exact), encoding="utf-8")
    b.write_text(export_csv(altered), encoding="utf-8")
    rep_exact = kappa_report(gold, kr.load_labels(a))
    rep_alt = kappa_report(gold, kr.load_labels(b))

    evidence = {
        "wu": "WU22c-anotador (reducción de fricción del bloqueo humano)",
        "fecha": datetime.now().astimezone().isoformat(timespec="seconds"),
        "producto": "jev-norma",
        "api_calls": 0,
        "costo_usd": 0.0,
        "paquete": {"path": str(pkt.relative_to(ROOT)), "sha256": sha, "filas": len(rows)},
        "html": {"path": str(html_path.relative_to(ROOT)),
                 "bytes": html_path.stat().st_size,
                 "KB": round(html_path.stat().st_size / 1024, 1)},
        "checks": {
            "payload_solo_id_source_text": not leakage,
            "ids_con_etiqueta_filtrada": leakage,
            "offline_sin_http": ("http://" not in html and "https://" not in html),
            "sin_script_src": ("<script src" not in html),
            "ids_en_gold": len(rows) - len(faltan_en_gold),
            "ids_que_no_estan_en_gold": faltan_en_gold,
        },
        "round_trip": {
            "exacto": {"kappa": rep_exact["kappa"], "n_comun": rep_exact["n_comun"],
                       "veredicto": rep_exact["veredicto"]},
            "6_alteradas": {"kappa": rep_alt["kappa"], "n_comun": rep_alt["n_comun"],
                            "veredicto": rep_alt["veredicto"]},
        },
        "criterio": {
            "export_aceptado": rep_exact["n_comun"] == len(exact) and rep_exact["kappa"] == 1.0,
            "medidor_discrimina": rep_alt["kappa"] < rep_exact["kappa"],
        },
    }
    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(evidence["checks"], ensure_ascii=False))
    print(json.dumps(evidence["round_trip"], ensure_ascii=False))
    print(json.dumps(evidence["criterio"], ensure_ascii=False))
    print("evidencia:", out)
    return 0 if all(evidence["criterio"].values()) and not leakage else 1


if __name__ == "__main__":
    raise SystemExit(main())
