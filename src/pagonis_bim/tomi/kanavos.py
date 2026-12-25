"""ΤΟΜ-02.3: κάναβος στην τομή, από το `IfcGrid` του μοντέλου (όπως στο Revit και στο ArchiCAD).

Κάθε άξονας του κανάβου που διασταυρώνει το επίπεδο της τομής σχεδιάζεται ως κατακόρυφη γραμμή με κύκλο και την
ετικέτα του (`AxisTag`) πάνω από το σχέδιο, στο layer `A-GRID`. Άξονας παράλληλος στο επίπεδο ή εκτός των άκρων του δεν
διασταυρώνεται, άρα δεν σχεδιάζεται. Αν το μοντέλο δεν έχει καθόλου `IfcGrid`, βγαίνει εύρημα (Κ-099: ό,τι λείπει
μπαίνει στο IFC, όχι στο σχέδιο). Οι αποστάσεις είναι παράμετροι (ΠΑΡ-01), σε mm στο χαρτί.
"""

from __future__ import annotations

import math
from typing import Any

import ifcopenshell.util.placement as upl
import ifcopenshell.util.unit as uun
from shapely.geometry import LineString

from ..dedomena3d.exagogi import _akra
from . import geometria as geo
from .ekdosi import Zichnos, _ypsos_keimenou

LAYER_KANAVOU = "A-GRID"
LAYER_KYKLOU = "A-GRID-IDEN"  # κύκλοι και ετικέτες (συνεχείς)· οι άξονες στο A-GRID είναι μακριά παύλα – τελεία

# Προεπιλογές (mm στο χαρτί)· ΠΑΡ-01. Η μορφή (γραμμή + κύκλος με ετικέτα) είναι της πρακτικής των εφαρμογών BIM·
# οι ακριβείς αριθμοί είναι «χωρίς πηγή».
EKTASI_KATO_MM = 5.0  # η γραμμή κατεβαίνει κάτω από το χαμηλότερο σημείο του σχεδίου
EKTASI_PANO_MM = 6.0  # και ανεβαίνει πάνω από το υψηλότερο, ως τον κύκλο
AKTINA_KYKLOU_MM = 4.0
ANOCHI_TAYTOTITAS_M = 0.001  # ίδια ετικέτα και θέση ως 1 χιλ. = ίδιος άξονας (ένας IfcGrid ανά όροφο)
PLITHOS_SIMEION_KYKLOU = 32
_AKRIVEIA = 6


def axones_kosmou(f: Any) -> tuple[list[tuple[str, tuple[float, float], tuple[float, float]]], int, int]:
    """(άξονες, πλήθος IfcGrid, άξονες που δεν διαβάστηκαν): (ετικέτα, άκρο α, άκρο β) σε μέτρα, σειρά GlobalId."""
    klimaka = float(uun.calculate_unit_scale(f))
    kanavoi = sorted(f.by_type("IfcGrid"), key=lambda g: g.GlobalId)
    axones: list[tuple[str, tuple[float, float], tuple[float, float]]] = []
    agnostoi = 0
    for g in kanavoi:
        pinakas = upl.get_local_placement(g.ObjectPlacement)
        for lista in (g.UAxes, g.VAxes, g.WAxes):
            for axonas in lista or ():
                akra = _akra(axonas.AxisCurve)
                if akra is None:
                    agnostoi += 1
                    continue
                kosmou = []
                for simeio in akra:
                    x, y, z = (*(float(v) for v in simeio), 0.0, 0.0)[:3]
                    p = pinakas @ [x, y, z, 1.0]
                    kosmou.append((float(p[0]) * klimaka, float(p[1]) * klimaka))
                axones.append((str(axonas.AxisTag or ""), kosmou[0], kosmou[1]))
    return axones, len(kanavoi), agnostoi


def tomes_kanavou(
    axones: list[tuple[str, tuple[float, float], tuple[float, float]]],
    location: tuple[float, float, float],
    n: tuple[float, float, float],
    oria: tuple[float, float] | None,
    *,
    anochi_m: float = ANOCHI_TAYTOTITAS_M,
) -> list[tuple[str, float]]:
    """(ετικέτα, x στη σελίδα) για κάθε άξονα που διασταυρώνει το επίπεδο της τομής, με σειρά x."""
    r = geo.dexia(n)
    apo: list[tuple[str, float]] = []
    for etiketa, a, b in axones:
        da = (a[0] - location[0]) * n[0] + (a[1] - location[1]) * n[1]
        db = (b[0] - location[0]) * n[0] + (b[1] - location[1]) * n[1]
        if (da >= 0.0) == (db >= 0.0):
            continue  # παράλληλος ή ολόκληρος στη μία πλευρά: δεν διασταυρώνει
        lam = da / (da - db)
        px, py = a[0] + lam * (b[0] - a[0]), a[1] + lam * (b[1] - a[1])
        x = round((px - location[0]) * r[0] + (py - location[1]) * r[1], _AKRIVEIA)
        if oria is not None and not oria[0] <= x <= oria[1]:
            continue
        apo.append((etiketa, x))
    monadikoi: list[tuple[str, float]] = []
    for etiketa, x in sorted(apo, key=lambda t: (t[1], t[0])):
        if not any(e == etiketa and abs(x - x2) <= anochi_m for e, x2 in monadikoi):
            monadikoi.append((etiketa, x))
    return monadikoi


def etiketes_se_diafores_theseis(tomes: list[tuple[str, float]]) -> list[str]:
    """Ετικέτες που εμφανίζονται σε περισσότερες από μία θέσεις (αντίφαση στο IFC), με σειρά."""
    return sorted({e for e, _ in tomes if sum(1 for e2, _ in tomes if e2 == e) > 1})


def sxediase(
    z: Zichnos,
    tomes: list[tuple[str, float]],
    ymin: float,
    ymax: float,
    *,
    ektasi_kato_mm: float = EKTASI_KATO_MM,
    ektasi_pano_mm: float = EKTASI_PANO_MM,
    aktina_mm: float = AKTINA_KYKLOU_MM,
) -> None:
    """Γραμμή, κύκλος και ετικέτα ανά άξονα, στο `A-GRID`."""
    k = z.klimaka / 1000
    kato, pano, akt = ymin - ektasi_kato_mm * k, ymax + ektasi_pano_mm * k, aktina_mm * k
    ypsos = _ypsos_keimenou(z.klimaka)
    for etiketa, x in tomes:
        z.akmes.append((LAYER_KANAVOU, LineString(((x, round(kato, 6)), (x, round(pano, 6))))))
        kentro = (x, pano + akt)
        kyklos = [
            (
                round(kentro[0] + akt * math.cos(2 * math.pi * i / PLITHOS_SIMEION_KYKLOU), 6),
                round(kentro[1] + akt * math.sin(2 * math.pi * i / PLITHOS_SIMEION_KYKLOU), 6),
            )
            for i in range(PLITHOS_SIMEION_KYKLOU + 1)
        ]
        z.akmes.append((LAYER_KYKLOU, LineString(kyklos)))
        z.keimena.append(
            (LAYER_KYKLOU, round(x - 0.3 * ypsos * len(etiketa), 6), round(kentro[1] - 0.5 * ypsos, 6), etiketa)
        )
