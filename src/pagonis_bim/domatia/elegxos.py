"""Έλεγχος πληρότητας των δωματίων του IFC (ΧΩΡ-01 φάση β, #241). Μόνο ανάγνωση."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel

from ..xoroi_domation import einai_domatio, einai_zoni_domation
from .katigoria import KATIGORIES

PSET_COMMON = "Pset_SpaceCommon"
QTO = "Qto_SpaceBaseQuantities"
QTO_APAITOUMENES = ("NetFloorArea", "GrossFloorArea", "Height", "NetPerimeter", "GrossPerimeter", "NetVolume")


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
    return ev


def anafora(ifc: Path) -> dict[str, Any]:
    sha = sha256(ifc)
    f = ifcopenshell.open(str(ifc))
    domatia = [s for s in f.by_type("IfcSpace") if einai_domatio(s)]
    return {"ifc": ifc.name, "sha256": sha, "domatia": len(domatia), "euremata": elegxe(f)}
