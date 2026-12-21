"""ΤΟΙΧ-01 φάση 1: ένας τοίχος = ένα IfcWall (χωρισμός των ενιαίων ζωνών τοιχοποιίας σε συνεκτικά κομμάτια).

Η μετατροπή από το C4D βγάζει ένα στοιχείο ανά αντικείμενο· πολλοί τοίχοι του C4D είναι ένα mesh (π.χ.
``ΕΣΩΤ_ΤΟΙΧΟΠΟΙΙΕΣ_10``), άρα ένα ``IfcWall`` με τοίχους που δεν ακουμπούν μεταξύ τους. Εδώ, σε ΑΝΤΙΓΡΑΦΟ του IFC:

* κάθε ``IfcWall`` με ένα ``IfcTriangulatedFaceSet`` στο Body χωρίζεται σε συνεκτικά κομμάτια (κοινές κορυφές)·
* με ≥ 2 κομμάτια, το αρχικό ``IfcWall`` μένει ως **ομάδα** (ίδιο GlobalId, όνομα, ιδιότητες, όροφος), χωρίς δική
  του γεωμετρία, και αποτελείται (``IfcRelAggregates``) από ένα νέο ``IfcWall`` ανά κομμάτι, όπως οι «stacked walls»
  του Revit στο IFC. Κάθε μέρος: δικό του τριγωνικό στερεό, ίδιο PredefinedType / ObjectType, ίδιο υλικό, ίδιες
  ιδιότητες (κοινό ``IfcPropertySet``), ίδιο layer και στυλ, GlobalId ντετερμινιστικό από το αρχικό και το κέντρο του
  κομματιού (στο εκατοστό), ώστε η σύγκριση εκδόσεων (ΕΚΔ-01) να βρίσκει τα ίδια μέρη·
* τοίχος με άλλη γεωμετρία δεν αγγίζεται· γράφεται στην αναφορά.

Φάση 3: τοίχος με ανοίγματα (``IfcRelVoidsElement``) χωρίζεται κι αυτός· κάθε άνοιγμα πηγαίνει στο μέρος με τη
μεγαλύτερη επικάλυψη κουτιών (AABB) με τη γεωμετρία του ανοίγματος, μαζί με το κούφωμα που το γεμίζει
(``IfcRelFillsElement``, μένει στο άνοιγμα). Άνοιγμα χωρίς γεωμετρία ή χωρίς επικάλυψη με κανένα μέρος ⇒ ο τοίχος
μένει ακέραιος, με την αιτία στην αναφορά (ποτέ εικασία). Ο έλεγχος ``synektikotita`` ξαναμετρά το IFC εξόδου:
κάθε ``IfcWall`` με γεωμετρία από τοίχους που δεν ακουμπούν μεταξύ τους είναι εύρημα (κριτήριο αποδοχής #108).

Φάση 2 (``goneies.py``): κομμάτι σε σχήμα Γ / Τ / σταυρού χωρίζεται σε ευθύγραμμους τοίχους (ο μακρύτερος περνά
από τη γωνία, όπως στο Revit / ArchiCAD), με έλεγχο όγκου· ό,τι δεν χωρίζεται με ακρίβεια μένει ακέραιο, μετριέται
(``mi_eythygramma``) και γράφεται με την αιτία (``goneies_parakampsi``).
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
import ifcopenshell.geom
import ifcopenshell.guid
import ifcopenshell.util.placement as upl
import ifcopenshell.util.unit as uun
import numpy as np
from numpy.typing import NDArray
from shapely import MultiPoint, Polygon

from ..dedomena3d.stathmes import orofos_tou
from ..plegma import plegmata as plegmata_ifc
from .goneies import lorides

PROSARMOGEAS = "pagonis_bim.toixoi 3.0"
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


Kouti = tuple[NDArray[np.float64], NDArray[np.float64]]


def _koutia_anoigmaton(f: Any, toixos: Any, kl_m: float) -> list[tuple[Any, Kouti]] | str:
    """(IfcRelVoidsElement, κουτί του ανοίγματος σε τοπικές συντεταγμένες του τοίχου) ή η αιτία αποτυχίας."""
    antistrofos = np.linalg.inv(upl.get_local_placement(toixos.ObjectPlacement))
    sxeseis = sorted(toixos.HasOpenings, key=lambda r: str(r.RelatedOpeningElement.GlobalId))
    xoris = next((r.RelatedOpeningElement for r in sxeseis if r.RelatedOpeningElement.Representation is None), None)
    if xoris is not None:
        return f"άνοιγμα χωρίς γεωμετρία ({xoris.GlobalId})"
    plegmata = plegmata_ifc(f, [r.RelatedOpeningElement for r in sxeseis], nimata=1, kai_kena=True)
    koutia: list[tuple[Any, Kouti]] = []
    for rel in sxeseis:
        anoigma = rel.RelatedOpeningElement
        if anoigma.id() not in plegmata:  # όπως το create_shape: αποτυχία τριγωνισμού = σφάλμα
            raise RuntimeError(f"αδύνατος τριγωνισμός ανοίγματος {anoigma.GlobalId}")
        v = plegmata[anoigma.id()][0] / kl_m
        v = v @ antistrofos[:3, :3].T + antistrofos[:3, 3]
        koutia.append((rel, (v.min(axis=0), v.max(axis=0))))
    return koutia


def _epikalypsi_koution(a: Kouti, b: Kouti) -> float:
    d = np.minimum(a[1], b[1]) - np.maximum(a[0], b[0])
    return float(np.prod(d)) if bool((d > 0).all()) else 0.0


def _antistoixisi(anoigmata: list[tuple[Any, Kouti]], meri: list[NDArray[np.float64]]) -> list[int] | str:
    """Για κάθε άνοιγμα, ο δείκτης του μέρους με τη μεγαλύτερη επικάλυψη κουτιών (ισοπαλία: το πρώτο)."""
    koutia = [(p.min(axis=0), p.max(axis=0)) for p in meri]
    stoxoi: list[int] = []
    for rel, k in anoigmata:
        epik = [_epikalypsi_koution(k, km) for km in koutia]
        if max(epik) <= 0:
            return f"άνοιγμα εκτός κάθε κομματιού ({rel.RelatedOpeningElement.GlobalId})"
        stoxoi.append(int(np.argmax(epik)))
    return stoxoi


AYKSON = "Αύξων_εξαγωγής"  # ιδιότητα του PGH_C4D: ΜΟΝΑΔΙΚΗ ανά στοιχείο (η ροή 3D σταματά σε διπλό)


def _aykson_idiotita(pset: Any) -> Any | None:
    if not pset.is_a("IfcPropertySet"):
        return None
    for pr in pset.HasProperties or ():
        if pr.is_a("IfcPropertySingleValue") and pr.Name == AYKSON and pr.NominalValue is not None:
            return pr
    return None


def megistos_aykson(f: Any) -> int:
    """Ο μεγαλύτερος αύξων εξαγωγής του αρχείου (0 αν δεν υπάρχει)."""
    m = 0
    for ps in f.by_type("IfcPropertySet"):
        pr = _aykson_idiotita(ps)
        if pr is not None and isinstance(pr.NominalValue.wrappedValue, int):
            m = max(m, int(pr.NominalValue.wrappedValue))
    return m


def _idio_pset_me_neo_aykson(f: Any, rel: Any, pr: Any, meros: Any, aykson: int) -> None:
    """Δικό του IfcPropertySet για το μέρος: ίδιες ιδιότητες, νέος μοναδικός αύξων."""
    pset = rel.RelatingPropertyDefinition
    nea = f.create_entity(
        "IfcPropertySingleValue",
        Name=pr.Name,
        NominalValue=f.create_entity(pr.NominalValue.is_a(), aykson),
        Unit=pr.Unit,
    )
    for ap in ("Description", "Specification"):  # IFC4: Description, IFC4X3: Specification
        if hasattr(pr, ap):
            setattr(nea, ap, getattr(pr, ap))
    neo = f.create_entity(
        "IfcPropertySet",
        GlobalId=_guid(meros.GlobalId, "pset-" + str(pset.Name)),
        OwnerHistory=pset.OwnerHistory,
        Name=pset.Name,
        Description=pset.Description,
        HasProperties=[nea if x.id() == pr.id() else x for x in pset.HasProperties],
    )
    f.create_entity(
        "IfcRelDefinesByProperties",
        GlobalId=_guid(meros.GlobalId, "rel-" + str(pset.Name)),
        OwnerHistory=rel.OwnerHistory,
        RelatedObjects=[meros],
        RelatingPropertyDefinition=neo,
    )


def _antikatastasi_sxeseon(f: Any, palio: Any, nea: list[Any], metritis: list[int]) -> None:
    """Τα μέρη μπαίνουν δίπλα στο αρχικό σε υλικό, ιδιότητες, τύπο και ομάδες (όχι σε όροφο / σύνθεση).

    Ο αύξων εξαγωγής δεν κληρονομείται: κάθε μέρος παίρνει νέο, μετά τον μέγιστο του αρχείου (``metritis[0]``).
    """
    klaseis = ("IfcRelAssociatesMaterial", "IfcRelDefinesByProperties", "IfcRelDefinesByType", "IfcRelAssignsToGroup")
    for rel in sorted(f.get_inverse(palio), key=lambda x: x.id()):
        if not any(rel.is_a(k) for k in klaseis):
            continue
        pr = _aykson_idiotita(rel.RelatingPropertyDefinition) if rel.is_a("IfcRelDefinesByProperties") else None
        if pr is None:
            rel.RelatedObjects = [*rel.RelatedObjects, *nea]
            continue
        for meros in nea:
            metritis[0] += 1
            _idio_pset_me_neo_aykson(f, rel, pr, meros, metritis[0])


def _kommatia_toixou(
    simeia: NDArray[np.float64], tri: NDArray[np.int64], onoma: dict[str, Any], anafora: dict[str, Any]
) -> tuple[list[tuple[NDArray[np.float64], NDArray[np.int64]]], int]:
    """(σημεία, τρίγωνα από 0) ανά ευθύγραμμο τοίχο, και πόσα κομμάτια έμειναν μη ευθύγραμμα."""
    kommatia_: list[tuple[NDArray[np.float64], NDArray[np.int64]]] = []
    mi_eythygramma = 0
    for om in kommatia(tri, simeia):
        t = tri[om]
        idx = np.unique(t)
        neos = np.full(len(simeia), -1, dtype=np.int64)
        neos[idx] = np.arange(len(idx))
        p, tl = simeia[idx], neos[t]
        if _eythygrammo(p):
            kommatia_.append((p, tl))
            continue
        lor = lorides(p, tl, anafora["_xiliosto"], ogkos(p, tl))
        if isinstance(lor, str):
            anafora["goneies_parakampsi"].append({**onoma, "aitia": lor})
            kommatia_.append((p, tl))
            mi_eythygramma += 1
        else:
            anafora["goneies"].append({**onoma, "lorides": len(lor)})
            kommatia_.extend(lor)
    return kommatia_, mi_eythygramma


def _chorise(
    f: Any, toixos: Any, sr: Any, fs: Any, orofos: str, anafora: dict[str, Any], anoigmata: list[tuple[Any, Kouti]]
) -> int:
    simeia = np.asarray(fs.Coordinates.CoordList, dtype=np.float64)
    tri = np.asarray(fs.CoordIndex, dtype=np.int64) - 1
    stats = anafora["ana_orofo"][orofos]
    stats["ogkos_prin"] += ogkos(simeia, tri)
    onoma = {"global_id": toixos.GlobalId, "onoma": toixos.Name}
    omades, mi_eythygramma = _kommatia_toixou(simeia, tri, onoma, anafora)
    stats["mi_eythygramma"] += mi_eythygramma
    if len(omades) < 2:
        stats["toixoi_meta"] += 1
        stats["ogkos_meta"] += ogkos(simeia, tri)
        return 0
    styl = [s for s in f.get_inverse(fs) if s.is_a("IfcStyledItem")]
    layers = [ly for ly in f.get_inverse(sr) if ly.is_a("IfcPresentationLayerAssignment")]
    kentra: list[tuple[tuple[int, int, int], NDArray[np.float64], NDArray[np.int64]]] = []
    e = anafora["_ekatosto"]
    for p, t in omades:
        c = p.mean(axis=0)
        kentra.append(((round(c[0] / e), round(c[1] / e), round(c[2] / e)), p, t))
    kentra.sort(key=lambda k: k[0])
    stoxoi = _antistoixisi(anoigmata, [p for _, p, _ in kentra]) if anoigmata else []
    if isinstance(stoxoi, str):
        anafora["parakampsi"].append({**onoma, "aitia": stoxoi})
        stats["toixoi_meta"] += 1
        stats["ogkos_meta"] += ogkos(simeia, tri)
        return 0
    meri: list[Any] = []
    xrisimopoiimena: dict[str, int] = {}
    for kentro, p, t in kentra:
        cl = f.create_entity("IfcCartesianPointList3D", CoordList=[tuple(map(float, x)) for x in p])
        nfs = f.create_entity(
            "IfcTriangulatedFaceSet",
            Coordinates=cl,
            Closed=fs.Closed,
            CoordIndex=[tuple(int(i) + 1 for i in tr) for tr in t],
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
        stats["ogkos_meta"] += ogkos(p, t)
    _antikatastasi_sxeseon(f, toixos, meri, anafora["_aykson"])
    for (rel, _), i in zip(anoigmata, stoxoi, strict=True):
        rel.RelatingBuildingElement = meri[i]
        anafora["anoigmata"].append({"anoigma": rel.RelatedOpeningElement.GlobalId, "meros": meri[i].GlobalId})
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
        "goneies": [],
        "goneies_parakampsi": [],
        "anoigmata": [],
        "_aykson": [megistos_aykson(f)],
        "_ekatosto": 0.01 / kl_m,
        "_xiliosto": 0.001 / kl_m,
    }
    toixoi: list[Any] = sorted(f.by_type("IfcWall"), key=lambda e: str(e.GlobalId))
    for toixos in toixoi:
        if toixos.Decomposes:  # ήδη μέρος (π.χ. δεύτερο πέρασμα)
            continue
        orofos = orofos_tou(toixos)
        onoma_orofou = "—" if orofos is None else str(orofos.Name or orofos.GlobalId)
        anafora["ana_orofo"][onoma_orofou]["toixoi_prin"] += 1
        fset = _faceset(toixos)
        anoigmata = _koutia_anoigmaton(f, toixos, kl_m) if fset is not None and toixos.HasOpenings else []
        if fset is None or isinstance(anoigmata, str):
            aitia = anoigmata if isinstance(anoigmata, str) else "όχι ένα IfcTriangulatedFaceSet"
            anafora["parakampsi"].append({"global_id": toixos.GlobalId, "onoma": toixos.Name, "aitia": aitia})
            anafora["ana_orofo"][onoma_orofou]["toixoi_meta"] += 1
            continue
        _chorise(f, toixos, fset[0], fset[1], onoma_orofou, anafora, anoigmata)
    exodos.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(exodos))
    m3 = kl_m**3
    anafora["ana_orofo"] = {
        k: {**v, "ogkos_prin": round(v["ogkos_prin"] * m3, 4) + 0.0, "ogkos_meta": round(v["ogkos_meta"] * m3, 4) + 0.0}
        for k, v in sorted(anafora["ana_orofo"].items())
    }
    del anafora["_ekatosto"], anafora["_xiliosto"], anafora["_aykson"]
    anafora["exodos"] = {"arxeio": exodos.name, "sha256": _sha(exodos)}
    return Apotelesma(arxeio=exodos, anafora=anafora)


def synektikotita(ifc: Path) -> list[dict[str, Any]]:
    """Κάθε ``IfcWall`` με τριγωνικό Body σε ≥ 2 συνεκτικά κομμάτια (τοίχοι που δεν ακουμπούν μεταξύ τους)."""
    f = ifcopenshell.open(str(ifc))
    evrimata: list[dict[str, Any]] = []
    toixoi: list[Any] = sorted(f.by_type("IfcWall"), key=lambda e: str(e.GlobalId))
    for toixos in toixoi:
        fset = _faceset(toixos)
        if fset is None:
            continue
        fs = fset[1]
        n = len(kommatia(np.asarray(fs.CoordIndex, dtype=np.int64) - 1, np.asarray(fs.Coordinates.CoordList)))
        if n > 1:
            evrimata.append({"global_id": toixos.GlobalId, "onoma": toixos.Name, "kommatia": n})
    return evrimata
