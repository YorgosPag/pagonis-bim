"""Έλεγχος πληρότητας των δωματίων του IFC (ΧΩΡ-01 φάση β, #241). Μόνο ανάγνωση."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel

from ..xoroi_domation import einai_domatio, einai_zoni_domation, xoroi_akiniton
from .katigoria import KATIGORIES

PSET_COMMON = "Pset_SpaceCommon"
QTO = "Qto_SpaceBaseQuantities"
QTO_APAITOUMENES = ("NetFloorArea", "GrossFloorArea", "Height", "NetPerimeter", "GrossPerimeter", "NetVolume")

# Ρύθμιση: επιτρεπτό ποσοστό (%) Σ NetFloorArea δωματίων προς GrossFloorArea χώρου ΝΟΚ (ΧΩΡ-01 β2, #241).
ATHROISMA_ORIO = (70.0, 95.0)
ONOMA_ZONIS = "ΔΩΜΑΤΙΑ "  # πρόθεμα του `Name` της ζώνης (το γράφει το `grafi.py`)


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _orofos(s: Any) -> str:
    p = uel.get_aggregate(s) or uel.get_container(s)
    return str(getattr(p, "Name", None) or "?")


def elegxe(f: Any) -> list[dict[str, str]]:
    """Ευρήματα για κάθε δωμάτιο (`IfcSpace` «ΔΩΜΑΤΙΟ»): λείπει Pset_SpaceCommon / Category / Qto / ζώνη ακινήτου,
    ή διπλό όνομα (`Name`) στον ίδιο όροφο. Κάθε εύρημα: κωδικός, GlobalId, Name, κείμενο."""
    ev: list[dict[str, str]] = []

    def vale(kod: str, s: Any, keimeno: str) -> None:
        ev.append({"kodikos": kod, "globalid": str(s.GlobalId), "onoma": str(s.Name), "keimeno": keimeno})

    ana_onoma: dict[tuple[str, str], int] = {}
    for s in f.by_type("IfcSpace"):
        if not einai_domatio(s):
            continue
        ps = uel.get_psets(s)
        koino = ps.get(PSET_COMMON)
        if koino is None:
            vale("XOR-PSET", s, f"λείπει το {PSET_COMMON}")
        elif koino.get("Category") not in KATIGORIES:
            vale("XOR-KATIGORIA", s, f"άγνωστη ή κενή Category: {koino.get('Category')!r}")
        qto = ps.get(QTO)
        if qto is None:
            vale("XOR-QTO", s, f"λείπει το {QTO}")
        else:
            lipoun = [n for n in QTO_APAITOUMENES if n not in qto]
            if lipoun:
                vale("XOR-QTO", s, f"λείπουν ποσότητες: {', '.join(lipoun)}")
        if not any(
            r.is_a("IfcRelAssignsToGroup") and einai_zoni_domation(r.RelatingGroup) for r in s.HasAssignments or ()
        ):
            vale("XOR-ZONI", s, "δεν ανήκει σε ζώνη «ΔΩΜΑΤΙΑ_ΑΚΙΝΗΤΟΥ»")
        k = (_orofos(s), str(s.Name))
        ana_onoma[k] = ana_onoma.get(k, 0) + 1
    for (orofos, onoma), n in sorted(ana_onoma.items()):
        if n > 1:
            ev.append(
                {
                    "kodikos": "XOR-DIPLO",
                    "globalid": "",
                    "onoma": onoma,
                    "keimeno": f"{n} δωμάτια με το ίδιο Name στον όροφο {orofos}",
                }
            )
    ev.extend(elegxe_athroisma(f))
    return ev


def _qto_timi(s: Any, onoma: str) -> float | None:
    v = (uel.get_psets(s).get(QTO) or {}).get(onoma)
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def elegxe_athroisma(f: Any, orio: tuple[float, float] = ATHROISMA_ORIO) -> list[dict[str, str]]:
    """`XOR-ATHROISMA`: το άθροισμα NetFloorArea των δωματίων κάθε ζώνης ακινήτου, ως ποσοστό του GrossFloorArea των
    χώρων ΝΟΚ με `Name` = κωδικός ακινήτου (A-DI / A-ME· οι μεζονέτες έχουν έναν ανά όροφο, αθροίζονται), πρέπει να
    είναι μέσα στο `orio` (%). Χωρίς χώρο ΝΟΚ ή χωρίς εμβαδά δεν βγαίνει εύρημα (τα καλύπτουν άλλοι έλεγχοι)."""
    nok: dict[str, list[Any]] = {}
    for s in xoroi_akiniton(f):
        nok.setdefault(str(s.Name), []).append(s)
    ev: list[dict[str, str]] = []
    for z in f.by_type("IfcZone"):
        if not einai_zoni_domation(z) or not str(z.Name).startswith(ONOMA_ZONIS):
            continue
        kod = str(z.Name)[len(ONOMA_ZONIS) :].strip()
        domatia = [
            o
            for r in z.IsGroupedBy or ()
            for o in r.RelatedObjects
            if einai_domatio(o) and _qto_timi(o, "NetFloorArea") is not None
        ]
        xoroi = [x for x in nok.get(kod, []) if _qto_timi(x, "GrossFloorArea")]
        if not domatia or not xoroi:
            continue
        net = sum(_qto_timi(d, "NetFloorArea") or 0.0 for d in domatia)
        gross = sum(_qto_timi(x, "GrossFloorArea") or 0.0 for x in xoroi)
        pos = 100.0 * net / gross
        if not orio[0] <= pos <= orio[1]:
            ev.append(
                {
                    "kodikos": "XOR-ATHROISMA",
                    "globalid": str(z.GlobalId),
                    "onoma": kod,
                    "keimeno": (
                        f"άθροισμα NetFloorArea δωματίων {net:.2f} m² = {pos:.1f} % του GrossFloorArea {gross:.2f} m² "
                        f"του χώρου ΝΟΚ ({', '.join(str(x.GlobalId) for x in xoroi)})· όριο {orio[0]:g}–{orio[1]:g} %"
                    ),
                }
            )
    return ev


def anafora(ifc: Path) -> dict[str, Any]:
    sha = sha256(ifc)
    f = ifcopenshell.open(str(ifc))
    domatia = [s for s in f.by_type("IfcSpace") if einai_domatio(s)]
    return {"ifc": ifc.name, "sha256": sha, "domatia": len(domatia), "euremata": elegxe(f)}
