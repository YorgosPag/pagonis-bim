"""Οι έξοδοι της εύρεσης δωματίων: πίνακας CSV / MD, εικόνα PNG ανά όροφο (ΔΩΜ-01, #262)."""

from __future__ import annotations

import csv
import io
from typing import Any

from shapely.geometry import Point

from ..symfiliosi.eikona import GKRI, KOKKINO, MAVRO, MPLE, ROZ, Kamvas
from .perioxes import XORIS_ETIKETA, Domatio

STILES = ("όροφος", "α/α_εικόνας", "αριθμός", "όνομα", "ακίνητο", "εμβαδό_m2", "ύψος_m", "ετικέτα_DWG", "πηγή_ύψους")
PRASINO = (200, 230, 200)
KITRINO = (255, 235, 150)


def grammi(d: Domatio, aa: int) -> list[str]:
    return [
        d.orofos,
        str(aa),
        d.arithmos,
        d.onoma,
        d.akinito or "",
        f"{d.emvado:.2f}",
        f"{d.ypsos:.2f}",
        " / ".join(d.etiketes) if d.etiketes else XORIS_ETIKETA,
        d.pigi_ypsous,
    ]


def aukson(domatia: list[Domatio]) -> list[tuple[Domatio, int]]:
    """Κάθε δωμάτιο με τον αύξοντα αριθμό του στον όροφό του (ο αριθμός που γράφει η εικόνα)."""
    ap: list[tuple[Domatio, int]] = []
    metritis: dict[str, int] = {}
    for d in domatia:
        metritis[d.orofos] = metritis.get(d.orofos, 0) + 1
        ap.append((d, metritis[d.orofos]))
    return ap


def pinakas_csv(domatia: list[Domatio]) -> str:
    s = io.StringIO()
    w = csv.writer(s, lineterminator="\n")
    w.writerow(STILES)
    for d, aa in aukson(domatia):
        w.writerow(grammi(d, aa))
    return s.getvalue()


def _md(timi: str) -> str:
    return timi.replace("|", "\\|")


def pinakas_md(domatia: list[Domatio], anafora: dict[str, Any]) -> str:
    """Πίνακας δωματίων και λίστα όσων δεν έκλεισαν / δεν έχουν ετικέτα, σε Markdown."""
    g = [
        "# Δωμάτια (ΔΩΜ-01) — ΥΠΟΨΗΦΙΟ, όχι αναθεώρηση",
        "",
        f"Πηγή: `{anafora['ifc']}` (sha256 `{anafora['sha256_ifc']}`).",
        f"Αποτύπωμα ΝΟΚ πριν / μετά: `{anafora['nok']['prin']}` / `{anafora['nok']['meta']}`"
        f" — {'ΙΔΙΟ' if anafora['nok']['idio'] else 'ΔΙΑΦΟΡΕΤΙΚΟ'}.",
        "",
        "| " + " | ".join(STILES) + " |",
        "|" + "---|" * len(STILES),
    ]
    g += ["| " + " | ".join(_md(x) for x in grammi(d, aa)) + " |" for d, aa in aukson(domatia)]
    g += [
        "",
        "## Ανά όροφο",
        "",
        "| όροφος | δωμάτια | χωρίς ετικέτα | με πολλές ετικέτες | ετικέτες χωρίς κλειστό χώρο |",
    ]
    g.append("|---|---|---|---|---|")
    for o in anafora["orofoi"]:
        g.append(
            f"| {o['orofos']} | {o['domatia']} | {o['xoris_etiketa']} | {len(o['syxonevmena'])}"
            f" | {len(o['xoris_kleisimo'])} |"
        )
    g += ["", "## Ετικέτες χωρίς κλειστό χώρο (ο χώρος δεν έκλεισε: άνοιγμα χωρίς τοίχο / κούφωμα στο IFC)", ""]
    for o in anafora["orofoi"]:
        for e in o["xoris_kleisimo"]:
            g.append(f"- όροφος {o['orofos']}: «{_md(e['keimeno'])}» στο ({e['x']:.2f}, {e['y']:.2f})")
    g += ["", "## Δωμάτια με πάνω από μία ετικέτα (πιθανό άνοιγμα χωρίς πόρτα ανάμεσα)", ""]
    for o in anafora["orofoi"]:
        for s in o["syxonevmena"]:
            g.append(f"- όροφος {o['orofos']}: {s['arithmos']} — {_md(' / '.join(s['etiketes']))}")
    g += ["", "## Δωμάτια χωρίς ετικέτα", ""]
    for d in domatia:
        if not d.etiketes:
            g.append(f"- {d.arithmos} (όροφος {d.orofos}, {d.emvado:.2f} m²)")
    if anafora.get("paraleiftikan"):
        g += ["", "## Όροφοι χωρίς κάτοψη DXF (χωρίς δωμάτια)", ""]
        g += [f"- {o}" for o in anafora["paraleiftikan"]]
    return "\n".join(g) + "\n"


def eikona(
    sterea: Any,
    gefyres: list[Any],
    domatia: list[Domatio],
    etiketes: list[tuple[str, float, float]],
    oria: tuple[float, float, float, float] | None = None,
) -> bytes:
    """Κάτοψη ορόφου: στερεά γκρι, γέφυρες κόκκινες, δωμάτια πράσινα (κίτρινα χωρίς ετικέτα) με αύξοντα αριθμό,
    ετικέτες της κάτοψης ως μπλε κουκκίδες (ροζ όσες δεν έπεσαν σε δωμάτιο)."""
    if oria is None:
        b = sterea.bounds if not sterea.is_empty else (0.0, 0.0, 1.0, 1.0)
        oria = (b[0] - 1, b[1] - 1, b[2] + 1, b[3] + 1)
    k = Kamvas(oria)
    for d in domatia:
        k.gemise(d.poly, PRASINO if d.etiketes else KITRINO)
    k.gemise(sterea, GKRI)
    k.perigramma(sterea, MAVRO)
    for g in gefyres:
        k.gemise(g, KOKKINO)
    for d in domatia:
        k.perigramma(d.poly, MPLE)
    for _, x, y in etiketes:
        if oria[0] <= x <= oria[2] and oria[1] <= y <= oria[3]:
            mesa = any(d.poly.covers(Point(x, y)) for d in domatia)
            k.gemise(Point(x, y).buffer(0.12), MPLE if mesa else ROZ)
    for i, d in enumerate(domatia, 1):
        q = d.poly.representative_point()
        k.keimeno(q.x, q.y, str(i), MAVRO)
    return k.png()
