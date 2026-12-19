"""ΤΟΙΧ-01 φάση 1: ένας τοίχος = ένα IfcWall (χωρισμός των ενιαίων ζωνών τοιχοποιίας σε συνεκτικά κομμάτια).

Η μετατροπή από το C4D βγάζει ένα στοιχείο ανά αντικείμενο· πολλοί τοίχοι του C4D είναι ένα mesh (π.χ.
``ΕΣΩΤ_ΤΟΙΧΟΠΟΙΙΕΣ_10``), άρα ένα ``IfcWall`` με τοίχους που δεν ακουμπούν μεταξύ τους. Εδώ, σε ΑΝΤΙΓΡΑΦΟ του IFC:

* κάθε ``IfcWall`` με ένα ``IfcTriangulatedFaceSet`` στο Body χωρίζεται σε συνεκτικά κομμάτια (κοινές κορυφές)·
* με ≥ 2 κομμάτια, το αρχικό ``IfcWall`` μένει ως **ομάδα** (ίδιο GlobalId, όνομα, ιδιότητες, όροφος), χωρίς δική
  του γεωμετρία, και αποτελείται (``IfcRelAggregates``) από ένα νέο ``IfcWall`` ανά κομμάτι, όπως οι «stacked walls»
  του Revit στο IFC. Κάθε μέρος: δικό του τριγωνικό στερεό, ίδιο PredefinedType / ObjectType, ίδιο υλικό, ίδιες
  ιδιότητες (κοινό ``IfcPropertySet``), ίδιο layer και στυλ, GlobalId ντετερμινιστικό από το αρχικό και το κέντρο του
  κομματιού (στο εκατοστό), ώστε η σύγκριση εκδόσεων (ΕΚΔ-01) να βρίσκει τα ίδια μέρη·
* τοίχος με ανοίγματα (``IfcRelVoidsElement``) ή με άλλη γεωμετρία δεν αγγίζεται· γράφεται στην αναφορά.

Ο χωρισμός στις γωνίες και στις διασταυρώσεις (κομμάτι σε σχήμα Γ / Τ) είναι επόμενη φάση: τα κομμάτια που δεν
είναι ευθύγραμμα (πλήρωση ελάχιστου ορθογωνίου κάτοψης < 90 %) μετριούνται στην αναφορά (``mi_eythygramma``).
Όγκοι πριν / μετά ανά όροφο στην αναφορά (ίδιοι εξ ορισμού: κανένα τρίγωνο δεν αλλάζει).
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.geometry
import ifcopenshell.guid
import ifcopenshell.util.unit as uun
import numpy as np
from numpy.typing import NDArray
from shapely import MultiPoint, Polygon

from ..dedomena3d.stathmes import orofos_tou

PROSARMOGEAS = "pagonis_bim.toixoi 1.0"
_NS = uuid.UUID("0b7e3c1e-6f0a-4a43-9d51-7d0c6a1b0108")  # ΤΟΙΧ-01: χώρος ονομάτων για τα GlobalId των μερών
_EYTHYGRAMMO = 0.90


@dataclass(frozen=True)
class Apotelesma:
    arxeio: Path
    anafora: dict[str, Any]

    @property
    def periexomeno(self) -> bytes:
        return (json.dumps(self.anafora, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8")


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _guid(vasi: str, kleidi: str) -> str:
    return str(ifcopenshell.guid.compress(uuid.uuid5(_NS, f"{vasi}/{kleidi}").hex))


def kommatia(tri: NDArray[np.int64], simeia: NDArray[np.float64]) -> list[NDArray[np.int64]]:
    """Τρίγωνα (δείκτες από 0) ανά συνεκτικό κομμάτι· κορυφές με ίδιες συντεταγμένες θεωρούνται κοινές."""
    _, ena = np.unique(simeia, axis=0, return_inverse=True)
    ena = ena.reshape(-1)
    goneas = list(range(len(simeia)))

    def riza(i: int) -> int:
        while goneas[i] != i:
            goneas[i] = goneas[goneas[i]]
            i = goneas[i]
        return i

    for a, b, c in ena[tri]:
        ra = riza(int(a))
        for x in (b, c):
            rx = riza(int(x))
            if rx != ra:
                goneas[rx] = ra
    omades: dict[int, list[int]] = defaultdict(list)
    for i, t in enumerate(tri):
        omades[riza(int(ena[t[0]]))].append(i)
    return [np.asarray(o, dtype=np.int64) for o in omades.values()]


def ogkos(simeia: NDArray[np.float64], tri: NDArray[np.int64]) -> float:
    """Όγκος κλειστού τριγωνικού στερεού (θεώρημα απόκλισης), σε μονάδες αρχείου³."""
    a, b, c = simeia[tri[:, 0]], simeia[tri[:, 1]], simeia[tri[:, 2]]
    return float(abs(np.einsum("ij,ij->i", a, np.cross(b, c)).sum()) / 6.0)


def _eythygrammo(p: NDArray[np.float64]) -> bool:
    kalyma = MultiPoint([tuple(x) for x in np.unique(np.round(p[:, :2], 3), axis=0)]).convex_hull
    orth = kalyma.minimum_rotated_rectangle
    if not isinstance(kalyma, Polygon) or not isinstance(orth, Polygon) or orth.area <= 0:
        return True
    # πλήρωση: κυρτό περίβλημα κάτοψης / ελάχιστο ορθογώνιο (Γ ή Τ ⇒ < 90 %)
    return bool(kalyma.area / orth.area >= _EYTHYGRAMMO)


def _faceset(el: Any) -> tuple[Any, Any] | None:
    """(αναπαράσταση Body, IfcTriangulatedFaceSet) αν το Body είναι ακριβώς ένα τέτοιο στερεό."""
    if el.Representation is None:
        return None
    body = [r for r in el.Representation.Representations if r.RepresentationIdentifier == "Body"]
    if len(body) != 1 or len(body[0].Items) != 1 or not body[0].Items[0].is_a("IfcTriangulatedFaceSet"):
        return None
    return body[0], body[0].Items[0]


def _antikatastasi_sxeseon(f: Any, palio: Any, nea: list[Any]) -> None:
    """Τα μέρη μπαίνουν δίπλα στο αρχικό σε υλικό, ιδιότητες, τύπο και ομάδες (όχι σε όροφο / σύνθεση)."""
    klaseis = ("IfcRelAssociatesMaterial", "IfcRelDefinesByProperties", "IfcRelDefinesByType", "IfcRelAssignsToGroup")
    for rel in f.get_inverse(palio):
        if any(rel.is_a(k) for k in klaseis):
            rel.RelatedObjects = [*rel.RelatedObjects, *nea]


def _chorise(f: Any, toixos: Any, sr: Any, fs: Any, orofos: str, anafora: dict[str, Any]) -> int:
    simeia = np.asarray(fs.Coordinates.CoordList, dtype=np.float64)
    tri = np.asarray(fs.CoordIndex, dtype=np.int64) - 1
    omades = kommatia(tri, simeia)
    stats = anafora["ana_orofo"][orofos]
    stats["ogkos_prin"] += ogkos(simeia, tri)
    if len(omades) < 2:
        stats["toixoi_meta"] += 1
        stats["ogkos_meta"] += ogkos(simeia, tri)
        if not _eythygrammo(simeia[np.unique(tri)]):
            stats["mi_eythygramma"] += 1
        return 0
    styl = [s for s in f.get_inverse(fs) if s.is_a("IfcStyledItem")]
    layers = [ly for ly in f.get_inverse(sr) if ly.is_a("IfcPresentationLayerAssignment")]
    kentra: list[tuple[tuple[int, int, int], NDArray[np.int64]]] = []
    for om in omades:
        t = tri[om]
        c = simeia[np.unique(t)].mean(axis=0)
        e = anafora["_ekatosto"]
        kentra.append(((round(c[0] / e), round(c[1] / e), round(c[2] / e)), t))
    kentra.sort(key=lambda k: k[0])
    meri: list[Any] = []
    xrisimopoiimena: dict[str, int] = {}
    for kentro, t in kentra:
        idx = np.unique(t)
        neos = {int(o): i for i, o in enumerate(idx)}
        cl = f.create_entity("IfcCartesianPointList3D", CoordList=[tuple(map(float, simeia[i])) for i in idx])
        nfs = f.create_entity(
            "IfcTriangulatedFaceSet",
            Coordinates=cl,
            Closed=fs.Closed,
            CoordIndex=[tuple(neos[int(i)] + 1 for i in tr) for tr in t],
        )
        for s in styl:
            f.create_entity("IfcStyledItem", Item=nfs, Styles=s.Styles, Name=s.Name)
        nsr = f.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=sr.ContextOfItems,
            RepresentationIdentifier="Body",
            RepresentationType=sr.RepresentationType,
            Items=[nfs],
        )
        for ly in layers:
            ly.AssignedItems = [*ly.AssignedItems, nsr]
        kleidi = ",".join(map(str, kentro))
        xrisimopoiimena[kleidi] = xrisimopoiimena.get(kleidi, 0) + 1
        if xrisimopoiimena[kleidi] > 1:
            kleidi += f"#{xrisimopoiimena[kleidi]}"
        thesi = f.create_entity(
            "IfcLocalPlacement",
            PlacementRelTo=toixos.ObjectPlacement,
            RelativePlacement=f.create_entity(
                "IfcAxis2Placement3D", Location=f.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0))
            ),
        )
        meros = f.create_entity(
            "IfcWall",
            GlobalId=_guid(toixos.GlobalId, kleidi),
            OwnerHistory=toixos.OwnerHistory,
            Name=f"{toixos.Name or toixos.GlobalId}_{len(meri) + 1:02d}",
            ObjectType=toixos.ObjectType,
            ObjectPlacement=thesi,
            Representation=f.create_entity("IfcProductDefinitionShape", Representations=[nsr]),
            Tag=toixos.Tag,
            PredefinedType=toixos.PredefinedType,
        )
        meri.append(meros)
        stats["ogkos_meta"] += ogkos(simeia, t)
        if not _eythygrammo(simeia[idx]):
            stats["mi_eythygramma"] += 1
    _antikatastasi_sxeseon(f, toixos, meri)
    f.create_entity(
        "IfcRelAggregates",
        GlobalId=_guid(toixos.GlobalId, "omada"),
        OwnerHistory=toixos.OwnerHistory,
        Name="ΤΟΙΧ-01",
        RelatingObject=toixos,
        RelatedObjects=meri,
    )
    ifcopenshell.api.geometry.unassign_representation(f, product=toixos, representation=sr)
    ifcopenshell.api.geometry.remove_representation(f, representation=sr)
    stats["toixoi_meta"] += len(meri)
    anafora["xorismenoi"].append({"global_id": toixos.GlobalId, "onoma": toixos.Name, "meri": len(meri)})
    return len(meri)


def xorismos(eisodos: Path, exodos: Path) -> Apotelesma:
    """Διαβάζει το IFC (μόνο ανάγνωση), χωρίζει τους τοίχους και γράφει ΝΕΟ αρχείο."""
    eisodos, exodos = Path(eisodos), Path(exodos)
    if not eisodos.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {eisodos}")
    if exodos.resolve() == eisodos.resolve():
        raise ValueError("η έξοδος πρέπει να είναι νέο αρχείο: το IFC εισόδου μόνο διαβάζεται")
    f = ifcopenshell.open(str(eisodos))
    kl_m = float(uun.calculate_unit_scale(f, "LENGTHUNIT"))
    anafora: dict[str, Any] = {
        "prosarmogeas": PROSARMOGEAS,
        "eisodos": {"arxeio": eisodos.name, "sha256": _sha(eisodos)},
        "ana_orofo": defaultdict(
            lambda: {"toixoi_prin": 0, "toixoi_meta": 0, "ogkos_prin": 0.0, "ogkos_meta": 0.0, "mi_eythygramma": 0}
        ),
        "xorismenoi": [],
        "parakampsi": [],
        "_ekatosto": 0.01 / kl_m,
    }
    toixoi: list[Any] = sorted(f.by_type("IfcWall"), key=lambda e: str(e.GlobalId))
    for toixos in toixoi:
        if toixos.Decomposes:  # ήδη μέρος (π.χ. δεύτερο πέρασμα)
            continue
        orofos = orofos_tou(toixos)
        onoma_orofou = "—" if orofos is None else str(orofos.Name or orofos.GlobalId)
        anafora["ana_orofo"][onoma_orofou]["toixoi_prin"] += 1
        fset = _faceset(toixos)
        if fset is None or getattr(toixos, "HasOpenings", None):
            aitia = "ανοίγματα" if fset is not None else "όχι ένα IfcTriangulatedFaceSet"
            anafora["parakampsi"].append({"global_id": toixos.GlobalId, "onoma": toixos.Name, "aitia": aitia})
            anafora["ana_orofo"][onoma_orofou]["toixoi_meta"] += 1
            continue
        _chorise(f, toixos, fset[0], fset[1], onoma_orofou, anafora)
    exodos.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(exodos))
    m3 = kl_m**3
    anafora["ana_orofo"] = {
        k: {**v, "ogkos_prin": round(v["ogkos_prin"] * m3, 4) + 0.0, "ogkos_meta": round(v["ogkos_meta"] * m3, 4) + 0.0}
        for k, v in sorted(anafora["ana_orofo"].items())
    }
    del anafora["_ekatosto"]
    anafora["exodos"] = {"arxeio": exodos.name, "sha256": _sha(exodos)}
    return Apotelesma(arxeio=exodos, anafora=anafora)
