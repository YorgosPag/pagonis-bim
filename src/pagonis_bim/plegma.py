"""Κοινός τριγωνισμός IFC: πλέγματα σε συντεταγμένες κόσμου (μέτρα) ανά step id.

Ένα σημείο για όλα τα εργαλεία που θέλουν τρίγωνα στον κόσμο (κάγκελα, λιμνάσματα, όψεις, υδρορροές, εξώστες, κέλυφος,
πλάκες, εμπορικό εμβαδό, κατάλογος κοπής, τομές, τοίχοι, θραύσματα):
``ifcopenshell.geom.iterator`` με ``use-world-coords``, μόνο για στοιχεία με ``Representation``. Ίδιο IFC ⇒ ίδια
τρίγωνα ανά id, με όσα νήματα κι αν τρέξει· η *σειρά* των κλειδιών είναι η σειρά του iterator, άρα σταθερή μόνο με
``nimata=1`` (έτσι δουλεύει το `trigona`, όπως πριν στα λιμνάσματα).
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from typing import Any

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import ifcopenshell.util.unit as uun
import numpy as np
from numpy.typing import NDArray

Trigono = tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]


def rythmiseis(*, xoris_anoigmata: bool = False) -> Any:
    """Οι ρυθμίσεις του τριγωνιστή (μπαίνουν και στο κλειδί του `plegma_apothiki`)."""
    ry = ifcopenshell.geom.settings()
    ry.set("use-world-coords", True)
    if xoris_anoigmata:
        ry.set("disable-opening-subtractions", True)
    return ry


def roi_plegmaton(
    f: Any, stoixeia: list[Any], *, nimata: int | None = None, xoris_anoigmata: bool = False
) -> Iterator[tuple[int, NDArray[np.float64], NDArray[np.int64]]]:
    """(step id, κορυφές, τρίγωνα) ένα ένα, όπως βγαίνουν από τον iterator, και όσα δεν έχουν τρίγωνα."""
    lista = [e for e in stoixeia if getattr(e, "Representation", None) is not None]
    if not lista:
        return
    ry = rythmiseis(xoris_anoigmata=xoris_anoigmata)
    it = ifcopenshell.geom.iterator(ry, f, nimata or max(1, os.cpu_count() or 1), include=lista)
    if it.initialize():
        while True:
            forma = it.get()
            g = forma.geometry
            v = np.asarray(g.verts, dtype=np.float64).reshape(-1, 3)
            t = np.asarray(g.faces, dtype=np.int64).reshape(-1, 3)
            yield int(forma.id), v, t
            if not it.next():
                break


def plegmata(
    f: Any,
    stoixeia: list[Any],
    *,
    nimata: int | None = None,
    kai_kena: bool = False,
    xoris_anoigmata: bool = False,
) -> dict[int, tuple[NDArray[np.float64], NDArray[np.int64]]]:
    """(κορυφές N × 3, τρίγωνα M × 3) ανά step id. `nimata`: προεπιλογή όλοι οι πυρήνες. Πλέγματα χωρίς τρίγωνα
    μόνο με `kai_kena`. `xoris_anoigmata`: χωρίς αφαίρεση των ανοιγμάτων (``disable-opening-subtractions``)."""
    roi = roi_plegmaton(f, stoixeia, nimata=nimata, xoris_anoigmata=xoris_anoigmata)
    return {i: (v, t) for i, v, t in roi if len(t) or kai_kena}


def trigona(f: Any, stoixeia: list[Any]) -> dict[int, list[Trigono]]:
    """Τα ίδια ως λίστες τριγώνων με κορυφές-πλειάδες (float), και για πλέγματα χωρίς τρίγωνα (κενή λίστα).

    Ένα νήμα: σταθερή σειρά κλειδιών, όπως ο παλιός τριγωνιστής των λιμνασμάτων."""
    ap: dict[int, list[Trigono]] = {}
    for k, (v, t) in plegmata(f, stoixeia, nimata=1, kai_kena=True).items():
        korifes = [(float(x), float(y), float(z)) for x, y, z in v.tolist()]
        ap[k] = [(korifes[a], korifes[b], korifes[c]) for a, b, c in t.tolist()]
    return ap


def etoima_trigona(
    f: Any, stoixeia: list[Any], *, xoris_anoigmata: bool = False
) -> dict[int, tuple[NDArray[np.float64], NDArray[np.int64]]]:
    """Πλέγματα ανά step id για όσα στοιχεία είναι ήδη τρίγωνα στο IFC (``IfcTriangulatedFaceSet``), χωρίς τριγωνιστή.

    Ο τριγωνιστής χτίζει πρώτα στερεό από κάθε έτοιμο τρίγωνο, περίπου 1 ms το ένα: σε αναλυτικό μοντέλο είναι όλος ο
    χρόνος. Δεν βγαίνει εδώ ό,τι έχει άλλη γεωμετρία ή πάνω από μία αναπαράσταση, ούτε στοιχείο με ανοίγματα να
    αφαιρεθούν, εκτός με `xoris_anoigmata`."""
    kl = float(uun.calculate_unit_scale(f, "LENGTHUNIT"))
    simeia: dict[int, NDArray[np.float64]] = {}
    r = {}
    for e in stoixeia:
        an = getattr(e, "Representation", None)
        if an is None or len(an.Representations) != 1 or an.Representations[0].RepresentationIdentifier != "Body":
            continue
        if not xoris_anoigmata and _exei_anoigmata(e):
            continue
        kommatia = _trigona_antikeimenon(an.Representations[0], np.eye(4), simeia)
        if not kommatia:
            continue
        p = e.ObjectPlacement
        m = np.eye(4) if p is None else np.array(upl.get_local_placement(p), dtype=np.float64)
        v, t, n = [], [], 0
        for k, tr, topiko in kommatia:
            w = m @ topiko
            v.append((k @ w[:3, :3].T + w[:3, 3]) * kl)
            t.append(tr + n)
            n += len(k)
        r[int(e.id())] = np.vstack(v), np.vstack(t)
    return r


def _exei_anoigmata(e: Any) -> bool:
    """Και του στοιχείου όπου ανήκει ως μέρος: ο τριγωνιστής αφαιρεί και εκείνα."""
    while e is not None:
        if getattr(e, "HasOpenings", None):
            return True
        e = uel.get_aggregate(e)
    return False


def _mesa(t: NDArray[np.int64], plithos: int) -> bool:
    """Όλοι οι δείκτες μέσα στα όρια. Δείκτης 0 στο IFC θα διάβαζε σιωπηλά το τελευταίο σημείο."""
    return not t.size or bool(t.min() >= 0 and t.max() < plithos)


def _trigona_antikeimenon(an: Any, m: NDArray[np.float64], simeia: dict[int, NDArray[np.float64]]) -> list[Any]:
    """[(κορυφές, τρίγωνα, μετασχηματισμός)] μιας αναπαράστασης, ή κενό αν έχει έστω ένα άλλο είδος γεωμετρίας."""
    r: list[Any] = []
    for i in an.Items:
        if i.is_a("IfcMappedItem"):
            meros = _trigona_antikeimenon(
                i.MappingSource.MappedRepresentation, m @ np.array(upl.get_mappeditem_transformation(i)), simeia
            )
            if not meros:
                return []
            r += meros
        elif i.is_a("IfcTriangulatedFaceSet"):
            c = i.Coordinates
            if c.id() not in simeia:
                simeia[c.id()] = np.array(c.CoordList, dtype=np.float64)
            t = np.array(i.CoordIndex, dtype=np.int64) - 1
            if i.PnIndex:
                pn = np.array(i.PnIndex, dtype=np.int64) - 1
                if not _mesa(t, len(pn)):
                    return []
                t = pn[t]
            if not _mesa(t, len(simeia[c.id()])):
                return []
            r.append((simeia[c.id()], t, m))
        else:
            return []
    return r
