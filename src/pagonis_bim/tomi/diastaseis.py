"""ΤΟΜ-02.3: διαστάσεις και τίτλος της τομής (ISO 129-1, ISO 7200 για τον τίτλο).

Κοινός κώδικας με τα αναπτύγματα ΣΧΕ-01 (μία πηγή): `diastasi` = γραμμή διάστασης, λοξές απολήξεις 45°, κείμενο στη
μέση· `katheti_alysida` = κατακόρυφη αλυσίδα ανάμεσα σε διαδοχικά υψόμετρα (π.χ. στάθμες ορόφων) και, στη δεύτερη
στήλη, η ολική. Κείμενα σε εκατοστά, όπως στα αναπτύγματα. Οι αποστάσεις είναι παράμετροι (ΠΑΡ-01), σε mm στο χαρτί.
"""

from __future__ import annotations

from itertools import pairwise

from shapely.geometry import LineString

from .ekdosi import Zichnos

LAYER_DIASTASEON = "A-ANNO-DIMS"
LAYER_TITLOU = "A-ANNO-TTLB"

# Προεπιλογές (mm στο χαρτί). Πηγή: ISO 129-1 (αλυσίδες, απολήξεις, τοποθέτηση κειμένου)· οι αριθμοί των
# αποστάσεων είναι της πρακτικής των γραφείων («χωρίς πηγή» ως προς την ακριβή τιμή).
APOSTASI_SEIRAS_MM = 8.0  # ανάμεσα σε διαδοχικές σειρές διαστάσεων
APOSTASI_APO_SXEDIO_MM = 8.0  # από το δεξιότερο σημείο του σχεδίου ως την πρώτη σειρά
APOLIXI_MM = 1.2  # μισό μήκος λοξής απόληξης


def _cm(m: float) -> int:
    return round(m * 100)


def diastasi(
    z: Zichnos,
    a: tuple[float, float],
    b: tuple[float, float],
    keimeno: str,
    katheti: bool,
    apolixi_mm: float = APOLIXI_MM,
) -> None:
    """Διάσταση ISO 129-1: γραμμή, λοξές απολήξεις 45°, κείμενο στη μέση."""
    t = apolixi_mm / 1000 * z.klimaka
    z.akmes.append((LAYER_DIASTASEON, LineString((a, b))))
    for p in (a, b):
        z.akmes.append((LAYER_DIASTASEON, LineString(((p[0] - t, p[1] - t), (p[0] + t, p[1] + t)))))
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    thesi = (mx + t, my) if katheti else (mx, my + t)
    z.keimena.append((LAYER_DIASTASEON, round(thesi[0], 6), round(thesi[1], 6), keimeno))


def katheti_alysida(
    z: Zichnos,
    x: float,
    ypsometra: list[float],
    *,
    apostasi_seiras_mm: float = APOSTASI_SEIRAS_MM,
    apolixi_mm: float = APOLIXI_MM,
) -> dict[str, object]:
    """Αλυσίδα διαστάσεων στη θέση ``x`` ανάμεσα σε διαδοχικά υψόμετρα (μ.) και ολική στη στήλη δεξιά της.

    Επιστρέφει ``{"alysida_cm": [...], "synolo_cm": n}`` (κενά υψόμετρα ⇒ κενή αλυσίδα, χωρίς σχέδιο)."""
    ys = sorted({round(y, 6) for y in ypsometra})
    if len(ys) < 2:
        return {"alysida_cm": [], "synolo_cm": 0}
    alysida = []
    for a, b in pairwise(ys):
        d = _cm(b) - _cm(a)
        alysida.append(d)
        diastasi(z, (x, a), (x, b), str(d), katheti=True, apolixi_mm=apolixi_mm)
    synolo = _cm(ys[-1]) - _cm(ys[0])
    if len(alysida) > 1:
        x2 = round(x + apostasi_seiras_mm / 1000 * z.klimaka, 6)
        diastasi(z, (x2, ys[0]), (x2, ys[-1]), str(synolo), katheti=True, apolixi_mm=apolixi_mm)
    return {"alysida_cm": alysida, "synolo_cm": synolo}


def titlos(z: Zichnos, onoma: str, x: float, y: float) -> str:
    """Τίτλος «ΤΟΜΗ <όνομα> · 1:<κλίμακα>» στη θέση (x, y)· επιστρέφει το κείμενο."""
    keimeno = f"ΤΟΜΗ {onoma} · 1:{z.klimaka}"
    z.keimena.append((LAYER_TITLOU, round(x, 6), round(y, 6), keimeno))
    return keimeno
