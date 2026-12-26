"""Οι έξοδοι της εύρεσης δωματίων: πίνακας CSV / MD, εικόνα PNG ανά όροφο (ΔΩΜ-01, #262· ΔΩΜ-02, #264· ΔΩΜ-03).

Ο πίνακας είναι ο ΤΕΛΙΚΟΣ πίνακας για έγκριση: μία γραμμή ανά δωμάτιο, με πηγή ονόματος (ετικέτα DWG / πρόταση /
διπλό→χωρίστηκε / διπλό→ενιαίο / διπλό→ενιαίο (απόφαση Γιώργου)) και στήλη «Έγκριση» για τον ιδιοκτήτη: κενή, εκτός
από όσα καλύπτει καταγεγραμμένη απόφαση (`onomata.APOFASEIS_ENIAIA`)."""

from __future__ import annotations

import csv
import io
import math
from itertools import pairwise
from typing import Any

from shapely.geometry import Point

from ..symfiliosi.eikona import GKRI, KOKKINO, MAVRO, MPLE, ROZ, Kamvas
from . import grammatoseira
from .onomata import PIGI_ENIAIO, PIGI_PROTASI
from .perioxes import XORIS_ETIKETA, Domatio

STILES = (
    "όροφος",
    "α/α_εικόνας",
    "αριθμός",
    "όνομα",
    "εμβαδό_m2",
    "πηγή",
    "αιτιολόγηση",
    "ακίνητο",
    "ύψος_m",
    "ετικέτα_DWG",
    "πηγή_ύψους",
    "Έγκριση",
)
MATZENTA = (200, 0, 200)
PAVLA_M = 0.25  # μήκος παύλας / κενού των γραμμών διαχωρισμού στην εικόνα
PRASINO = (200, 230, 200)
KITRINO = (255, 235, 150)


def grammi(d: Domatio, aa: int) -> list[str]:
    return [
        d.orofos,
        str(aa),
        d.arithmos,
        d.onoma,
        f"{d.emvado:.2f}",
        d.pigi,
        d.aitiologia,
        d.akinito or "",
        f"{d.ypsos:.2f}",
        " / ".join(d.etiketes) if d.etiketes else XORIS_ETIKETA,
        d.pigi_ypsous,
        d.egkrisi,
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
        "# Δωμάτια (ΔΩΜ-03) — ΤΕΛΙΚΟΣ ΠΙΝΑΚΑΣ ΓΙΑ ΕΓΚΡΙΣΗ — ΥΠΟΨΗΦΙΟ, όχι αναθεώρηση",
        "",
        "Στη στήλη «Έγκριση» γράψτε ΝΑΙ ή το σωστό όνομα. «πρόταση» = όνομα που μάντεψε το πρόγραμμα από μέγεθος /"
        " θέση / γειτονικά δωμάτια· «διπλό→χωρίστηκε» = δωμάτιο με δύο ετικέτες που χωρίστηκε με γραμμή διαχωρισμού"
        " από το DWG· «διπλό→ενιαίο» = δεν βρέθηκε πού χωρίζει, μένει ένα δωμάτιο με το ενωμένο όνομα·"
        " «διπλό→ενιαίο (απόφαση Γιώργου)» = ένα δωμάτιο ανοιχτής κάτοψης με απόφαση"
        " (ΚΟΥΖΙΝΑ – ΣΑΛΟΝΙ, 22/12/2026), ήδη εγκεκριμένο.",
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
        "| όροφος | δωμάτια | χωρίς ετικέτα (πρόταση) | με πολλές ετικέτες | ετικέτες χωρίς κλειστό χώρο"
        " | γραμμές διαχωρισμού | μήκος γραμμών m |",
    ]
    g.append("|---|---|---|---|---|---|---|")
    for o in anafora["orofoi"]:
        g.append(
            f"| {o['orofos']} | {o['domatia']} | {o['xoris_etiketa']} | {len(o['syxonevmena'])}"
            f" | {len(o['xoris_kleisimo'])} | {o.get('grammes_diaxorismou', 0)} | {o.get('mikos_grammon_m', 0)} |"
        )
    pr = anafora.get("prosvasi", [])
    g += ["", "## Πρόσβαση (ΠΡΟΣΒ-01)", ""]
    if not pr:
        g.append("Κάθε χώρος έχει πόρτα ή ανοιχτό πέρασμα και φτάνεται από την είσοδο.")
    else:
        g += ["| όροφος | ακίνητο | αριθμός | χώρος | βαθμός | αιτία |", "|---|---|---|---|---|---|"]
        g += [
            f"| {e['orofos']} | {e['akinito']} | {e['arithmos']} | {_md(e['onoma'])} | {e['vathmos']} | {e['aitia']} |"
            for e in pr
        ]
    g += ["", "## Πηγή ονόματος", ""]
    for k, v in anafora.get("ana_pigi", {}).items():
        g.append(f"- {k}: {v}")
    g += [
        "",
        "## Ακόμη δεν κλείνουν",
        "",
        "Ό,τι δεν λύθηκε με τις γραμμές διαχωρισμού: ετικέτες χωρίς κλειστό χώρο, δωμάτια που έμειναν ενιαία με"
        " δύο ή περισσότερες ετικέτες, ετικέτες σε πολύ μικρές περιοχές.",
        "",
    ]
    ekkremi = 0
    for o in anafora["orofoi"]:
        for e in o["xoris_kleisimo"]:
            g.append(f"- όροφος {o['orofos']}: ετικέτα «{_md(e['keimeno'])}» χωρίς κλειστό χώρο")
            ekkremi += 1
        for e in o.get("se_mikres", []):
            g.append(f"- όροφος {o['orofos']}: ετικέτα «{_md(e['keimeno'])}» σε πολύ μικρή περιοχή")
            ekkremi += 1
    for d in domatia:
        if d.pigi == PIGI_ENIAIO:
            g.append(f"- {d.arithmos} (όροφος {d.orofos}): ενιαίο με «{_md(d.onoma)}», δεν βρέθηκε γραμμή διαχωρισμού")
            ekkremi += 1
    if not ekkremi:
        g.append("- τίποτα")
    g += ["", "## Ετικέτες χωρίς κλειστό χώρο (ο χώρος δεν έκλεισε: άνοιγμα χωρίς τοίχο / κούφωμα στο IFC)", ""]
    for o in anafora["orofoi"]:
        for e in o["xoris_kleisimo"]:
            g.append(f"- όροφος {o['orofos']}: «{_md(e['keimeno'])}» στο ({e['x']:.2f}, {e['y']:.2f})")
    g += ["", "## Δωμάτια με πάνω από μία ετικέτα (πιθανό άνοιγμα χωρίς πόρτα ανάμεσα)", ""]
    for o in anafora["orofoi"]:
        for s in o["syxonevmena"]:
            g.append(f"- όροφος {o['orofos']}: {s['arithmos']} — {_md(' / '.join(s['etiketes']))}")
    g += ["", "## Δωμάτια χωρίς ετικέτα (όνομα = πρόταση, θέλει επιβεβαίωση)", ""]
    for d in domatia:
        if not d.etiketes:
            g.append(f"- {d.arithmos} (όροφος {d.orofos}, {d.emvado:.2f} m²): «{_md(d.protasi)}» — {_md(d.aitiologia)}")
    if anafora.get("paraleiftikan"):
        g += ["", "## Όροφοι χωρίς κάτοψη DXF (χωρίς δωμάτια)", ""]
        g += [f"- {o}" for o in anafora["paraleiftikan"]]
    return "\n".join(g) + "\n"


def diakekommeni(k: Kamvas, geom: Any, xroma: tuple[int, int, int], pachos: int = 2) -> None:
    """Διακεκομμένη γραμμή (παύλες των PAVLA_M) πάνω στη (πολυ)γραμμή `geom`."""
    for c in _grammes_coords(geom):
        ypoloipo, zografizei = PAVLA_M, True
        for (xa, ya), (xb, yb) in pairwise(c):
            mikos = math.hypot(xb - xa, yb - ya)
            t = 0.0
            while t < mikos - 1e-9:
                vima = min(ypoloipo, mikos - t)
                if zografizei:
                    a = (xa + (xb - xa) * t / mikos, ya + (yb - ya) * t / mikos)
                    b = (xa + (xb - xa) * (t + vima) / mikos, ya + (yb - ya) * (t + vima) / mikos)
                    k.grammi(a, b, xroma, pachos)
                t += vima
                ypoloipo -= vima
                if ypoloipo <= 1e-9:
                    ypoloipo, zografizei = PAVLA_M, not zografizei


def _grammes_coords(geom: Any) -> list[list[tuple[float, float]]]:
    if geom.is_empty:
        return []
    if hasattr(geom, "geoms"):
        return [c for g in geom.geoms for c in _grammes_coords(g)]
    return [list(geom.coords)]


def eikona(
    sterea: Any,
    gefyres: list[Any],
    domatia: list[Domatio],
    etiketes: list[tuple[str, float, float]],
    oria: tuple[float, float, float, float] | None = None,
    grammes: list[Any] | None = None,
) -> bytes:
    """Κάτοψη ορόφου: στερεά γκρι, γέφυρες κόκκινες, δωμάτια πράσινα (κίτρινα με προτεινόμενο όνομα) με περίγραμμα,
    αύξοντα αριθμό, όνομα («?» στις προτάσεις) και εμβαδό· γραμμές διαχωρισμού διακεκομμένες ματζέντα· ετικέτες της
    κάτοψης ως μπλε κουκκίδες (ροζ όσες δεν έπεσαν σε δωμάτιο)."""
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
    for gr in grammes or []:
        diakekommeni(k, gr, MATZENTA)
    for _, x, y in etiketes:
        if oria[0] <= x <= oria[2] and oria[1] <= y <= oria[3]:
            mesa = any(d.poly.covers(Point(x, y)) for d in domatia)
            k.gemise(Point(x, y).buffer(0.12), MPLE if mesa else ROZ)
    vima = 10 / k.k  # μέτρα ανά 10 εικονοστοιχεία (απόσταση γραμμών κειμένου)
    for i, d in enumerate(domatia, 1):
        q = d.poly.representative_point()
        onoma = d.onoma + ("?" if d.pigi == PIGI_PROTASI else "")
        k.keimeno(q.x, q.y + 1.6 * vima, str(i), MAVRO, klimaka=2)
        grammatoseira.grapse(k, q.x, q.y, onoma, MAVRO, klimaka=1)
        grammatoseira.grapse(k, q.x, q.y - 1.2 * vima, f"{d.emvado:.1f}", MAVRO, klimaka=1)
    return k.png()
