#!/usr/bin/env python3
"""Genera la página de anotación ciega (una sola página, offline) del paquete WU22b.

Uso:
    python tools/annotator_html.py wu22b/packet_blind.csv --out wu22b/anotador.html

La persona que anota abre el HTML, decide cláusula por cláusula con el teclado
(1/2/3 = bucket, 0/1/2 = severidad), y descarga `respuestas_anotador2.csv`, que es
exactamente lo que `tools/kappa_report.py` espera. El progreso queda en el
navegador por sha del paquete, así se puede cerrar y retomar.

No imprime etiquetas, no llama a la API, no toca la red.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from jev_norma.annotator import load_blind_csv, packet_sha, render_html  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Página de anotación ciega de una sola página")
    ap.add_argument("packet", help="paquete ciego CSV (id, source, text sin etiquetas)")
    ap.add_argument("--out", default="wu22b/anotador.html", help="HTML de salida")
    args = ap.parse_args(argv)

    pkt = Path(args.packet)
    rows = load_blind_csv(pkt)
    html = render_html(rows, packet_sha=packet_sha(pkt))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print("anotador %s: %d cláusulas, %.1f KB, exporta respuestas_anotador2.csv"
          % (out, len(rows), out.stat().st_size / 1024))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
