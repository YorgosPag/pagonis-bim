"""Έλεγχος πληρότητας των δωματίων του IFC (ΧΩΡ-01 φάση β, #241). Μόνο ανάγνωση."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel

from ..xoroi_domation import ONOMA_ZONIS_KOINOXRISTON, einai_domatio, einai_zoni_domation, xoroi_akiniton
from .katigoria import KATIGORIES

PSET_COMMON = "Pset_SpaceCommon"
QTO = "Qto_SpaceBaseQuantities"
KLASEIS_ORIOU_DAPEDOU = ("IfcSlab", "IfcCovering")  # όριο δαπέδου (χωρίς πηγή· επιλογή γραφείου, ΠΑΡ-01)
ATHROISMA_ELAXISTO = 0.70  # ρύθμιση (προεπιλογή): Σ NetFloorArea δωματίων / GrossFloorArea χώρου ΝΟΚ
ATHROISMA_MEGISTO = 0.95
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


def _posotita(s: Any, onoma: str) -> float | None:
    v = uel.get_psets(s).get(QTO, {}).get(onoma)
    return float(v) if isinstance(v, (int, float)) else None


def _athroisma(f: Any, vale: Any, elaxisto: float, megisto: float, domatia: list[Any]) -> None:
    """Ανά ζώνη ακινήτου: Σ NetFloorArea των δωματίων / GrossFloorArea του χώρου ΝΟΚ με το ίδιο όνομα (κωδικός)."""
    for z in f.by_type("IfcZone"):
        if not einai_zoni_domation(z):
            continue
        if z.Name == ONOMA_ZONIS_KOINOXRISTON:
            continue  # δεν έχει χώρο ΝΟΚ για σύγκριση
        kod = str(z.Name).removeprefix("ΔΩΜΑΤΙΑ ").strip()
        meli = {m.id() for r in z.IsGroupedBy or () for m in r.RelatedObjects if einai_domatio(m)}
        net = sum(_posotita(m, "NetFloorArea") or 0.0 for m in domatia if m.id() in meli)
        xoroi = [s for s in xoroi_akiniton(f) if str(s.Name) == kod]
        gross = sum(_posotita(s, "GrossFloorArea") or 0.0 for s in xoroi)
        if not xoroi or gross <= 0:
            vale("XOR-ATHROISMA", z, f"δεν βρέθηκε χώρος ΝΟΚ «{kod}» με GrossFloorArea για σύγκριση")
            continue
        pos = net / gross
        if not elaxisto <= pos <= megisto:
            gids = ", ".join(str(s.GlobalId) for s in xoroi)
            vale(
                "XOR-ATHROISMA",
                z,
                f"Σ NetFloorArea δωματίων {net:.2f} m² / GrossFloorArea χώρου ΝΟΚ {gross:.2f} m² = {pos:.1%}"
                f" (όρια {elaxisto:.0%}–{megisto:.0%}, χώρος ΝΟΚ {gids})",
            )


def elegxe(
    f: Any, athroisma_elaxisto: float = ATHROISMA_ELAXISTO, athroisma_megisto: float = ATHROISMA_MEGISTO
) -> list[dict[str, str]]:
    """Ευρήματα για κάθε δωμάτιο (`IfcSpace` «ΔΩΜΑΤΙΟ»): λείπει Pset_SpaceCommon / Category / Qto / ζώνη ακινήτου,
    ή διπλό όνομα (`Name`) στον ίδιο όροφο. Κάθε εύρημα: κωδικός, GlobalId, Name, κείμενο."""
    ev: list[dict[str, str]] = []

    def vale(kod: str, s: Any, keimeno: str) -> None:
        ev.append({"kodikos": kod, "globalid": str(s.GlobalId), "onoma": str(s.Name), "keimeno": keimeno})

    me_dapedo = {
        r.RelatingSpace.id()
        for r in f.by_type("IfcRelSpaceBoundary")
        if r.RelatingSpace is not None
        and r.RelatedBuildingElement is not None
        and r.RelatedBuildingElement.is_a() in KLASEIS_ORIOU_DAPEDOU
    }
    ana_onoma: dict[tuple[str, str], int] = {}
    domatia = [s for s in f.by_type("IfcSpace") if einai_domatio(s)]
    for s in domatia:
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
        if s.id() not in me_dapedo:
            vale("XOR-ORIO", s, "κανένα IfcRelSpaceBoundary προς πλάκα ή επίστρωση (όριο δαπέδου)")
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
    _athroisma(f, vale, athroisma_elaxisto, athroisma_megisto, domatia)
    return ev


def anafora(
    ifc: Path, athroisma_elaxisto: float = ATHROISMA_ELAXISTO, athroisma_megisto: float = ATHROISMA_MEGISTO
) -> dict[str, Any]:
    sha = sha256(ifc)
    f = ifcopenshell.open(str(ifc))
    domatia = [s for s in f.by_type("IfcSpace") if einai_domatio(s)]
    return {
        "ifc": ifc.name,
        "sha256": sha,
        "domatia": len(domatia),
        "euremata": elegxe(f, athroisma_elaxisto, athroisma_megisto),
        "orio_athroismatos": [athroisma_elaxisto, athroisma_megisto],
    }
