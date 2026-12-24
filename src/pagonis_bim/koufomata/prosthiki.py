"""ΚΟΥΦ-P12-01 (#368): οπές και νέα κουφώματα στο IFC, ως επαναλήψιμο βήμα της αλυσίδας παραγωγής (Κ-099).

Τρέχει σε κάθε νέα εξαγωγή του μοντέλου (π.χ. P12 από το C4D, #354): διαβάζει ένα IFC και γράφει ΝΕΟ IFC. Ποτέ
χειροκίνητη αλλαγή στο IFC, ποτέ αντικατάσταση της εισόδου. Όπως ο εμπλουτισμός μοντέλου με Dynamo / Grasshopper
(ISO 19650, «information delivery»): το ίδιο βήμα ξανατρέχει και δίνει το ίδιο αποτέλεσμα.

Δύο βήματα, με αυτή τη σειρά:

1. **Νέα κουφώματα** (`--lista`, ιδιωτική λίστα του έργου, ΠΟΤΕ στο repo): κάθε γραμμή αντιγράφει ένα υπάρχον
   κούφωμα-πρότυπο (κωδικός `protypo`, μαζί με τα μέρη του, τα υλικά, τα χρώματα και τα psets του) στη θέση (x, y)
   του ορόφου, στον άξονα του πλησιέστερου τοίχου, με προαιρετική κλίμακα σε πλάτος / ύψος και φορά
   (`anapoda` = στροφή 180°, `katoptro` = κατοπτρισμός). Η γεωμετρία αντιγράφεται ως tessellation
   (IfcTriangulatedFaceSet / IfcPolygonalFaceSet), όπως την έχει το πρότυπο.
2. **Οπές** (ISO 16739-1:2024, IFC 4.3): κάθε IfcDoor / IfcWindow «σύνολο» χωρίς IfcRelFillsElement παίρνει
   IfcOpeningElement (κουτί στον άξονα του τοίχου, όσο το κούφωμα, σε όλο το πάχος του τοίχου + `perithorio_xil`),
   IfcRelVoidsElement (οπή → τοίχος) και IfcRelFillsElement (κούφωμα → οπή). Φορέας = ο τοίχος του οποίου ο άξονας
   είναι πιο κοντά στο κέντρο του κουφώματος (μέσα στο μήκος του, απόσταση ≤ μισό πάχος + `anoxi_forea_xil`).
   Αν κανένας τοίχος δεν περνά από τη θέση του (ο τοίχος είναι ήδη κομμένος γύρω του), φορέας = το **πρέκι** (από
   πάνω) ή η **ποδιά** (από κάτω) του ίδιου ορόφου, σε κατακόρυφο κενό ≤ `anoxi_preki_podia_xil` (ΠΑΡ-01,
   `parametroi.json` με πηγή)· η αναφορά το σημειώνει (`foreas_eidos`, «φορέας: πρέκι/ποδιά»). Ποτέ οπή χωρίς τοίχο.

**Ταυτοποιήσιμο (idempotent):** κλειδί του νέου κουφώματος = ο κωδικός του (Tag)· κλειδί της οπής = το GlobalId του
κουφώματος. Αν ξανατρέξει πάνω στην έξοδό του, δεν προσθέτει τίποτα. Τα GlobalId είναι ντετερμινιστικά (uuid5
από το κλειδί), άρα ίδια σε κάθε νέα εξαγωγή. Η αναφορά γράφει sha256 εισόδου, λίστας και εξόδου.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.feature
import ifcopenshell.api.geometry
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.geom
import ifcopenshell.guid
import ifcopenshell.util.element
import ifcopenshell.util.placement
import ifcopenshell.util.representation
import ifcopenshell.util.unit
import numpy as np
from numpy.typing import NDArray

from ..entoles_koina.aitima import fortose_parametrous
from .opes import KLASEIS, einai_koufoma

# ΠΑΡ-01, χωρίς πηγή (τιμές του εισιτηρίου #368): η οπή περνά 1 εκ. έξω από κάθε παρειά του τοίχου, για καθαρό
# κόψιμο· κούφωμα πιο μακριά από 5 εκ. έξω από την παρειά τοίχου δεν θεωρείται ότι ανήκει σε αυτόν.
PERITHORIO_XIL = 10.0
ANOXI_FOREA_XIL = 50.0
# ΠΑΡ-01, χωρίς πηγή (τιμή του #368): το πάχος του τοίχου για την οπή μετριέται στις κορυφές του που απέχουν ως
# 30 εκ. πέρα από κάθε άκρη του κουφώματος, κατά μήκος του τοίχου (ώστε να μη μετρά πάχος από άλλο σκέλος του)
ZONI_PAXOUS_XIL = 300.0
# ΠΑΡ-01 με πηγή: η τιμή και η πηγή της ζουν στο `parametroi.json` (φάση 2 του #368)
_PARAMETROI = fortose_parametrous(Path(__file__).parent / "parametroi.json")
ANOXI_PREKI_PODIA_XIL = float(_PARAMETROI["anoxi_preki_podia_xil"])
EPIKALYPSI_PREKI_PODIA_XIL = float(_PARAMETROI["epikalypsi_preki_podia_xil"])
FOREIS = ("IfcWall",)
ANAFORA = ".koufomata_prosthiki.json"
_NS = uuid.UUID("3b8f6c1e-2d47-4a9b-8c55-6e0f1a2b0368")  # σταθερός χώρος ονομάτων GlobalId (#368)

# τα stubs του ifcopenshell δεν δίνουν τύπους στις οντότητες: όπως στο `opes`, ως Any
_geom: Any = ifcopenshell.geom
_el: Any = ifcopenshell.util.element
_api: Any = ifcopenshell.api

Pinakas = NDArray[np.float64]


PSET_ARTHROSI = "PAGONIS_Arthrosi"  # ADR-0014· ίδιο όνομα με το glb_arthroseis.PSET


def guid(kleidi: str) -> str:
    """Ντετερμινιστικό GlobalId από το κλειδί (uuid5): ίδιο σε κάθε εκτέλεση και σε κάθε νέα εξαγωγή."""
    return str(ifcopenshell.guid.compress(uuid.uuid5(_NS, kleidi).hex))


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for kommati in iter(lambda: fh.read(1 << 20), b""):
            h.update(kommati)
    return h.hexdigest()


def _rythmiseis() -> Any:
    s = _geom.settings()
    s.set("use-world-coords", True)
    return s


def _meri(e: Any) -> list[Any]:
    """Τα μέρη του στοιχείου (IfcRelAggregates, αναδρομικά), χωρίς οπές / features, σε σταθερή σειρά."""
    meri = [m for m in _el.get_decomposition(e) if not m.is_a("IfcFeatureElement")]
    return sorted(meri, key=lambda m: (m.Name or "", m.GlobalId))


def _korifes(rythm: Any, e: Any) -> Pinakas:
    """Κορυφές (μ., παγκόσμιες) του στοιχείου και των μερών του· (0, 3) αν δεν έχει γεωμετρία."""
    ola: list[Pinakas] = []
    for x in [e, *_meri(e)]:
        if x.Representation is None:
            continue
        try:
            v = _geom.create_shape(rythm, x).geometry.verts
        except RuntimeError:
            continue
        if v:
            ola.append(np.asarray(v, dtype=np.float64).reshape(-1, 3))
    return np.concatenate(ola) if ola else np.zeros((0, 3))


def plaisio(V: Pinakas) -> tuple[Pinakas, Pinakas]:
    """(u, n) στην κάτοψη: u = κύριος άξονας (PCA) των κορυφών, n = κάθετος (u × n = +Z). Σταθερό πρόσημο."""
    xy = V[:, :2] - V[:, :2].mean(0)
    w, v = np.linalg.eigh(xy.T @ xy)
    u = v[:, int(np.argmax(w))]
    if u[0] < -1e-9 or (abs(u[0]) <= 1e-9 and u[1] < 0):
        u = -u
    return u, np.array([-u[1], u[0]])


class _Toixos:
    def __init__(self, e: Any, V: Pinakas) -> None:
        self.e = e
        self.V = V
        self.u, self.n = plaisio(V)
        s = V[:, :2] @ self.u
        t = V[:, :2] @ self.n
        self.s = (float(s.min()), float(s.max()))
        self.t = (float(t.min()), float(t.max()))
        self.z = (float(V[:, 2].min()), float(V[:, 2].max()))
        c = _el.get_container(e)
        self.orofos: str | None = c.GlobalId if c is not None else None

    @property
    def mesi(self) -> float:
        return (self.t[0] + self.t[1]) / 2.0

    def apostasi(self, xy: Pinakas, z: float | None, anoxi: float) -> float | None:
        """Απόσταση του σημείου από τον άξονα του τοίχου, ή None αν δεν πέφτει πάνω του (μήκος, ύψος, πάχος)."""
        s = float(xy @ self.u)
        if not self.s[0] - anoxi <= s <= self.s[1] + anoxi:
            return None
        if z is not None and not self.z[0] - anoxi <= z <= self.z[1] + anoxi:
            return None
        d = abs(float(xy @ self.n) - self.mesi)
        return d if d <= (self.t[1] - self.t[0]) / 2.0 + anoxi else None


def _toixoi(f: Any, rythm: Any) -> list[_Toixos]:
    out = []
    for k in FOREIS:
        for e in sorted(f.by_type(k), key=lambda x: x.GlobalId):
            V = _korifes(rythm, e)
            if len(V) >= 3:
                out.append(_Toixos(e, V))
    return out


def _foreas(toixoi: list[_Toixos], xy: Pinakas, z: float | None, anoxi: float) -> _Toixos | None:
    kaliteros: tuple[float, str, _Toixos] | None = None
    for t in toixoi:
        d = t.apostasi(xy, z, anoxi)
        if d is not None and (kaliteros is None or (d, t.e.GlobalId) < kaliteros[:2]):
            kaliteros = (d, t.e.GlobalId, t)
    return kaliteros[2] if kaliteros else None


def _preki_podia(
    toixoi: list[_Toixos], kV: Pinakas, orofos: str | None, anoxi_xy: float, anoxi_z: float, epikalypsi_z: float
) -> tuple[_Toixos, str, float] | None:
    """Φορέας όταν κανένας τοίχος δεν περνά από το κούφωμα: τοίχος του ίδιου ορόφου ακριβώς πάνω (πρέκι) ή κάτω
    (ποδιά) από αυτό, στην ίδια κάτοψη, με κατακόρυφο κενό στο [−`epikalypsi_z`, `anoxi_z`] (μ.). Ο «ίδιος όροφος»
    θέλει όροφο και στα δύο: κούφωμα ή τοίχος χωρίς όροφο δεν ταιριάζει ποτέ. Επιστρέφει (τοίχος, είδος, κενό μ.)."""
    if orofos is None:
        return None
    kentro = (kV.min(0) + kV.max(0)) / 2.0
    z0, z1 = float(kV[:, 2].min()), float(kV[:, 2].max())
    kaliteros: tuple[float, str, _Toixos, str] | None = None
    for t in toixoi:
        if t.orofos != orofos:
            continue
        if t.apostasi(kentro[:2], None, anoxi_xy) is None:
            continue
        for eidos, keno in (("preki", t.z[0] - z1), ("podia", z0 - t.z[1])):
            if -epikalypsi_z <= keno <= anoxi_z and (kaliteros is None or (keno, t.e.GlobalId) < kaliteros[:2]):
                kaliteros = (keno, t.e.GlobalId, t, eidos)
    return (kaliteros[2], kaliteros[3], max(kaliteros[0], 0.0)) if kaliteros else None


def _soma(f: Any) -> Any:
    ctx = ifcopenshell.util.representation.get_context(f, "Model", "Body", "MODEL_VIEW")
    ctx = ctx or ifcopenshell.util.representation.get_context(f, "Model", "Body")
    if ctx is None:
        raise ValueError("το IFC δεν έχει πλαίσιο αναπαράστασης Model / Body")
    return ctx


# ---------------------------------------------------------------- βήμα 2: οπές


def _opi(f: Any, ctx: Any, kouf: Any, kV: Pinakas, t: _Toixos, perithorio: float) -> Any:
    """IfcOpeningElement στον άξονα του τοίχου: μήκος / ύψος του κουφώματος, όλο το πάχος + περιθώριο."""
    s = kV[:, :2] @ t.u
    tk = kV[:, :2] @ t.n
    s0, s1 = float(s.min()), float(s.max())
    zoni = ZONI_PAXOUS_XIL / 1000.0
    kontinoi = t.V[np.abs((t.V[:, :2] @ t.u) - (s0 + s1) / 2.0) <= (s1 - s0) / 2.0 + zoni]
    tw = (kontinoi if len(kontinoi) else t.V)[:, :2] @ t.n
    t0 = min(float(tw.min()), float(tk.min())) - perithorio
    t1 = max(float(tw.max()), float(tk.max())) + perithorio
    z0, z1 = float(kV[:, 2].min()), float(kV[:, 2].max())
    o = s0 * t.u + t0 * t.n
    m = np.eye(4)
    m[:2, 0], m[:2, 1], m[:3, 3] = t.u, t.n, (o[0], o[1], z0)
    opi = _api.root.create_entity(f, ifc_class="IfcOpeningElement", predefined_type="OPENING")
    opi.GlobalId = guid(f"opi:{kouf.GlobalId}")
    opi.Name = f"Οπή {kouf.Tag or kouf.Name or kouf.GlobalId}"
    rep = _api.geometry.add_wall_representation(f, context=ctx, length=s1 - s0, height=z1 - z0, thickness=t1 - t0)
    _api.geometry.assign_representation(f, product=opi, representation=rep)
    _api.geometry.edit_object_placement(f, product=opi, matrix=m)
    _api.feature.add_feature(f, feature=opi, element=t.e)
    _api.feature.add_filling(f, opening=opi, element=kouf)
    opi.VoidsElements[0].GlobalId = guid(f"voids:{kouf.GlobalId}")
    opi.HasFillings[0].GlobalId = guid(f"fills:{kouf.GlobalId}")
    return opi


def opes(
    f: Any,
    *,
    perithorio_xil: float = PERITHORIO_XIL,
    anoxi_forea_xil: float = ANOXI_FOREA_XIL,
    anoxi_preki_podia_xil: float = ANOXI_PREKI_PODIA_XIL,
    epikalypsi_preki_podia_xil: float = EPIKALYPSI_PREKI_PODIA_XIL,
) -> list[dict[str, Any]]:
    """Βήμα 2: οπή + IfcRelVoidsElement + IfcRelFillsElement σε κάθε κούφωμα που δεν έχει. Επιστρέφει γραμμές
    αναφοράς (`energeia`: `nea` / `idi` / `xoris_forea` / `xoris_geometria`· με φορέα πρέκι / ποδιά και
    `foreas_eidos`, `keno_m`, `simeiosi`)."""
    rythm = _rythmiseis()
    ctx = _soma(f)
    toixoi = _toixoi(f, rythm)
    gr = []
    for k in sorted((e for kl in KLASEIS for e in f.by_type(kl) if einai_koufoma(e)), key=lambda e: e.GlobalId):
        g: dict[str, Any] = {"gid": k.GlobalId, "ifc": k.is_a(), "tag": k.Tag, "onoma": k.Name}
        uparxousa = _el.get_filled_void(k)
        if uparxousa is not None:
            g["energeia"], g["opi"] = "idi", uparxousa.GlobalId
        elif len(kV := _korifes(rythm, k)) == 0:
            g["energeia"] = "xoris_geometria"
        else:
            kentro = (kV.min(0) + kV.max(0)) / 2.0
            t = _foreas(toixoi, kentro[:2], float(kentro[2]), anoxi_forea_xil / 1000.0)
            if t is None and anoxi_preki_podia_xil > 0:
                c = _el.get_container(k)
                pp = _preki_podia(
                    toixoi,
                    kV,
                    c.GlobalId if c else None,
                    anoxi_forea_xil / 1000.0,
                    anoxi_preki_podia_xil / 1000.0,
                    epikalypsi_preki_podia_xil / 1000.0,
                )
                if pp is not None:
                    t, eidos, keno = pp
                    g.update(
                        foreas_eidos=eidos,
                        keno_m=round(keno, 4),
                        simeiosi=f"φορέας: {'πρέκι' if eidos == 'preki' else 'ποδιά'}",
                    )
            if t is None:
                g["energeia"] = "xoris_forea"
            else:
                opi = _opi(f, ctx, k, kV, t, perithorio_xil / 1000.0)
                g.update(energeia="nea", opi=opi.GlobalId, foreas=t.e.GlobalId)
        gr.append(g)
    return gr


# ---------------------------------------------------------------- βήμα 1: νέα κουφώματα


def _antigrafo_item(f: Any, item: Any, A: Pinakas, anapoda_fora: bool) -> Any:
    """Αντίγραφο ενός tessellation item με μετασχηματισμένες κορυφές (A: 4×4 σε μονάδες αρχείου, τοπικό → νέο)."""
    if not item.is_a("IfcTessellatedFaceSet"):
        raise ValueError(f"η γεωμετρία {item.is_a()} του προτύπου δεν υποστηρίζεται (μόνο tessellation)")
    P = np.asarray(item.Coordinates.CoordList, dtype=np.float64)
    Q = (np.c_[P, np.ones(len(P))] @ A.T)[:, :3]
    syn = f.createIfcCartesianPointList3D([tuple(map(float, q)) for q in Q])
    if item.is_a("IfcTriangulatedFaceSet"):
        idx = [tuple(reversed(tr)) if anapoda_fora else tuple(tr) for tr in item.CoordIndex]
        neo = f.createIfcTriangulatedFaceSet(syn, None, item.Closed, idx, None)
        if getattr(item, "PnIndex", None):
            neo.PnIndex = item.PnIndex
    elif item.is_a("IfcPolygonalFaceSet"):
        opseis = []
        for op in item.Faces:
            ci = tuple(reversed(op.CoordIndex)) if anapoda_fora else tuple(op.CoordIndex)
            if op.is_a("IfcIndexedPolygonalFaceWithVoids"):
                kena = [tuple(reversed(x)) if anapoda_fora else tuple(x) for x in op.InnerCoordIndices]
                opseis.append(f.createIfcIndexedPolygonalFaceWithVoids(ci, kena))
            else:
                opseis.append(f.createIfcIndexedPolygonalFace(ci))
        neo = f.createIfcPolygonalFaceSet(syn, item.Closed, opseis, item.PnIndex)
    else:
        raise ValueError(f"η γεωμετρία {item.is_a()} του προτύπου δεν υποστηρίζεται")
    for st in item.StyledByItem or ():
        f.createIfcStyledItem(neo, st.Styles, st.Name)
    for xr in getattr(item, "HasColours", None) or ():
        f.createIfcIndexedColourMap(neo, xr.Opacity, xr.Colours, xr.ColourIndex)
    return neo


def _kosmos_neou(e: Any, A_kosmos: Pinakas, mon: float) -> Pinakas:
    """Τοπικές συντεταγμένες του `e` (μονάδες αρχείου) → νέες παγκόσμιες (μονάδες αρχείου)."""
    M = np.asarray(ifcopenshell.util.placement.get_local_placement(e.ObjectPlacement), dtype=np.float64)
    S = np.diag([mon, mon, mon, 1.0])
    return np.asarray(np.linalg.inv(S) @ A_kosmos @ S @ M, dtype=np.float64)


def _topiko_se_neo(e: Any, A_kosmos: Pinakas, mon: float, P: Pinakas) -> Pinakas:
    """Τοπικές συντεταγμένες του `e` → τοπικές του νέου κουφώματος (μονάδες αρχείου), με τοποθέτηση `P` (μέτρα)."""
    S = np.diag([mon, mon, mon, 1.0])
    P_arxeiou = np.linalg.inv(S) @ P @ S
    return np.asarray(np.linalg.inv(P_arxeiou) @ _kosmos_neou(e, A_kosmos, mon), dtype=np.float64)


def _korifes_neou(stoixeia: list[Any], A_kosmos: Pinakas, mon: float) -> Pinakas:
    """Οι κορυφές (κόσμος, μέτρα) που θα έχει το νέο κούφωμα: για το πλαίσιο της τοποθέτησής του."""
    out = []
    for e in stoixeia:
        if e.Representation is None:
            continue
        A = _kosmos_neou(e, A_kosmos, mon)
        for r in e.Representation.Representations:
            if r.ContextOfItems.ContextType != "Model":
                continue
            for it in r.Items:
                if it.is_a("IfcTessellatedFaceSet"):
                    P = np.asarray(it.Coordinates.CoordList, dtype=np.float64)
                    out.append((np.c_[P, np.ones(len(P))] @ A.T)[:, :3] * mon)
    return np.vstack(out) if out else np.zeros((0, 3))


def _topothetisi_neou(
    e: Any, A_kosmos: Pinakas, R_akampto: Pinakas, mon: float, anapoda_fora: bool, korifes: Pinakas
) -> Pinakas:
    """`ObjectPlacement` (μέτρα) του νέου κουφώματος (#385): το πλαίσιο του προτύπου μεταφερμένο χωρίς κλίμακα.
    Αρχή = εικόνα της αρχής του προτύπου (με την κλίμακα: γωνία → γωνία)· άξονες = άκαμπτη εικόνα των αξόνων του
    (`R_akampto`: στροφή, και στο κάτοπτρο κατοπτρισμός). Στο κάτοπτρο ο x αντιστρέφεται, ώστε το πλαίσιο να μένει
    δεξιόστροφο (IfcDoor, IFC 4.3: +X κατά το πλάτος, +Y η φορά ανοίγματος), και η αρχή πάει στην απέναντι πλευρά
    κατά x, στην ίδια σχετική θέση με το πρότυπο. Έτσι το `glb-arthroseis` δίνει πλαίσιο στη γωνία του κουφώματος και
    το `OperationType` (LEFT ↔ RIGHT) ταιριάζει."""
    S = np.diag([mon, mon, mon, 1.0])
    M = S @ np.asarray(ifcopenshell.util.placement.get_local_placement(e.ObjectPlacement), dtype=np.float64)
    arxi = (A_kosmos @ np.array([*M[:3, 3], 1.0]))[:3]
    X = R_akampto @ M[:3, :3]
    X = X / np.linalg.norm(X, axis=0)
    if anapoda_fora:
        X[:, 0] = -X[:, 0]
        if len(korifes):
            x = (korifes - arxi) @ X[:, 0]
            arxi = arxi + (float(x.min()) + float(x.max())) * X[:, 0]
    P = np.eye(4)
    P[:3, :3], P[:3, 3] = X, arxi
    return P


def _antigrafo_rep(f: Any, e: Any, A_kosmos: Pinakas, mon: float, anapoda_fora: bool, P: Pinakas) -> Any | None:
    if e.Representation is None:
        return None
    A = _topiko_se_neo(e, A_kosmos, mon, P)
    reps = []
    for r in e.Representation.Representations:
        if r.ContextOfItems.ContextType != "Model":
            continue
        items = [_antigrafo_item(f, it, A, anapoda_fora) for it in r.Items]
        reps.append(
            f.createIfcShapeRepresentation(r.ContextOfItems, r.RepresentationIdentifier, r.RepresentationType, items)
        )
    return f.createIfcProductDefinitionShape(None, None, reps) if reps else None


def _antigrafo_psets(f: Any, apo: Any, se: Any, palios: str | None, neos: str) -> None:
    for onoma, props in sorted(_el.get_psets(apo, psets_only=True).items()):
        if onoma == PSET_ARTHROSI:
            continue  # με τους άξονες μετασχηματισμένους: `_antigrafo_arthroseon`
        times = {
            k: (neos if v == palios and palios else v)
            for k, v in props.items()
            if k != "id" and isinstance(v, (str, int, float, bool))
        }
        if times:
            pset = _api.pset.add_pset(f, product=se, name=onoma)
            pset.GlobalId = guid(f"pset:{se.GlobalId}:{onoma}")
            for rel in pset.DefinesOccurrence or ():
                rel.GlobalId = guid(f"defpset:{se.GlobalId}:{onoma}")
            _api.pset.edit_pset(f, pset=pset, properties=times)


def _times_idiotitas(p: Any) -> list[Any]:
    if p.is_a("IfcPropertySingleValue"):
        return [p.NominalValue] if p.NominalValue is not None else []
    return list(getattr(p, "ListValues", None) or [])


def _elegxos_arthroseon(e: Any) -> None:
    """Πριν φτιαχτεί οτιδήποτε: `AxisLocation` / `AxisDirection` του `PAGONIS_Arthrosi` πρέπει να είναι
    IfcPropertyListValue με αριθμούς, ανά τριάδα (ADR-0014). Αλλιώς ρητό σφάλμα, όχι σιωπηλή απώλεια του άξονα."""
    info = _el.get_psets(e).get(PSET_ARTHROSI)
    if not info:
        return
    for p in e.file.by_id(info["id"]).HasProperties:
        if p.Name not in ("AxisLocation", "AxisDirection"):
            continue
        onoma = f"{PSET_ARTHROSI}.{p.Name} του «{e.Name}»"
        if not p.is_a("IfcPropertyListValue"):
            raise ValueError(f"{onoma}: {p.is_a()} δεν χωρά τριάδα x, y, z· θέλει IfcPropertyListValue (ADR-0014)")
        vals = _times_idiotitas(p)
        if not vals or len(vals) % 3 or not all(isinstance(v.wrappedValue, (int, float)) for v in vals):
            raise ValueError(f"{onoma}: {len(vals)} τιμές, θέλει αριθμούς ανά τριάδα x, y, z")


def _antigrafo_arthroseon(
    f: Any,
    apo: Any,
    se: Any,
    A_kosmos: Pinakas,
    mon: float,
    anapoda_fora: bool,
    gid: dict[str, str],
    P: Pinakas,
    klimaka_ypsous: float,
) -> None:
    """Το `PAGONIS_Arthrosi` (ADR-0014) του προτύπου στο νέο κούφωμα, ιδιότητα προς ιδιότητα (τύποι μέτρου μένουν
    όπως είναι). `AxisLocation` / `AxisDirection` (τοπικά, ανά τριάδα) περνούν από τον ίδιο μετασχηματισμό με τη
    γεωμετρία, στο τοπικό σύστημα του νέου (`P`)· η κατεύθυνση κανονικοποιείται (κλίμακα). Στο κάτοπτρο (det < 0) ο
    άξονας περιστροφής (REVOLUTE) αντιστρέφεται, ώστε τα ίδια όρια να ανοίγουν το φύλλο προς την ίδια μεριά.
    Όρια μήκους (`LowerLimit` / `UpperLimit`, IfcLengthMeasure): PRISMATIC × κλίμακα κατά τον άξονα (το μήκος του
    διανύσματος πριν την κανονικοποίηση)· ROLL × κλίμακα του ύψους· REVOLUTE ίδια (γωνία). Κοινό όριο με διαφορετική
    κλίμακα ανά άρθρωση γίνεται λίστα ανά άρθρωση. `ParentGlobalId` του προτύπου → GlobalId του νέου μέρους."""
    info = _el.get_psets(apo).get(PSET_ARTHROSI)
    if not info:
        return
    A = _topiko_se_neo(apo, A_kosmos, mon, P)
    pal = f.by_id(info["id"])
    idiot = {p.Name: p for p in pal.HasProperties}
    eidi = [str(v.wrappedValue) for v in _times_idiotitas(idiot["JointType"])] if "JointType" in idiot else []
    kat = [float(v.wrappedValue) for v in _times_idiotitas(idiot["AxisDirection"])] if "AxisDirection" in idiot else []
    n = max(len(eidi), len(kat) // 3, 1)

    def _eidos(i: int) -> str:
        return eidi[i] if len(eidi) > i else (eidi[0] if eidi else "")

    def _klimaka(i: int) -> float:
        if _eidos(i) == "ROLL":
            return klimaka_ypsous
        if _eidos(i) != "PRISMATIC" or len(kat) < 3:
            return 1.0
        d = np.array(kat[3 * i : 3 * i + 3] if len(kat) >= 3 * (i + 1) else kat[:3])
        return float(np.linalg.norm(A[:3, :3] @ d) / (np.linalg.norm(d) or 1.0))

    klimakes = [_klimaka(i) for i in range(n)]

    def _orio(p: Any) -> Any:
        vals = _times_idiotitas(p)
        if not any(v.is_a("IfcLengthMeasure") for v in vals) or all(abs(k - 1.0) < 1e-12 for k in klimakes):
            return ifcopenshell.util.element.copy_deep(f, p)
        if len(vals) == 1 and n > 1 and len({round(k, 12) for k in klimakes}) > 1:
            vals = vals * n  # κοινό όριο, διαφορετική κλίμακα ανά άρθρωση → λίστα ανά άρθρωση
        nees = [
            f.create_entity(v.is_a(), float(v.wrappedValue) * klimakes[min(i, n - 1) if len(vals) > 1 else 0])
            if v.is_a("IfcLengthMeasure")
            else f.create_entity(v.is_a(), v.wrappedValue)
            for i, v in enumerate(vals)
        ]
        if len(nees) == 1:
            return f.createIfcPropertySingleValue(p.Name, p.Specification, nees[0], p.Unit)
        return f.createIfcPropertyListValue(p.Name, p.Specification, nees, p.Unit)

    def _nea(p: Any) -> Any:
        if p.Name in ("LowerLimit", "UpperLimit"):
            return _orio(p)
        if p.Name not in ("AxisLocation", "AxisDirection", "ParentGlobalId"):
            return ifcopenshell.util.element.copy_deep(f, p)
        thesi = p.Name == "AxisLocation"
        vals = _times_idiotitas(p)
        if p.Name == "ParentGlobalId":
            nees = [f.create_entity(v.is_a(), gid.get(str(v.wrappedValue), str(v.wrappedValue))) for v in vals]
        else:
            nees = []
            for i in range(0, len(vals), 3):
                v = np.array([float(x.wrappedValue) for x in vals[i : i + 3]])
                if thesi:
                    w = A[:3, :3] @ v + A[:3, 3]
                else:
                    w = A[:3, :3] @ v
                    w = w / (np.linalg.norm(w) or 1.0)
                    if anapoda_fora and _eidos(i // 3) == "REVOLUTE":
                        w = -w
                nees += [f.create_entity(x.is_a(), float(c)) for x, c in zip(vals[i : i + 3], w, strict=True)]
        if p.is_a("IfcPropertySingleValue"):
            return f.createIfcPropertySingleValue(p.Name, p.Specification, nees[0] if nees else None, p.Unit)
        return f.createIfcPropertyListValue(p.Name, p.Specification, nees, p.Unit)

    pset = f.createIfcPropertySet(
        guid(f"pset:{se.GlobalId}:{PSET_ARTHROSI}"), None, PSET_ARTHROSI, None, [_nea(p) for p in pal.HasProperties]
    )
    f.createIfcRelDefinesByProperties(guid(f"defpset:{se.GlobalId}:{PSET_ARTHROSI}"), None, None, None, [se], pset)


def _fora_katoptrou(op: Any) -> Any:
    """LEFT ↔ RIGHT στο OperationType όταν το σχήμα κατοπτρίζεται (det < 0)."""
    if not isinstance(op, str):
        return op
    for a, b in (("LEFT", "RIGHT"), ("RIGHT", "LEFT")):
        if a in op:
            return op.replace(a, "\0").replace(b, a).replace("\0", b)
    return op


def _typos_neou(f: Any, e: Any, anapoda_fora: bool) -> Any | None:
    """Ο τύπος (IfcTypeObject) του νέου κουφώματος: ο ίδιος με του προτύπου· στο κάτοπτρο ένα κατοπτρισμένο αντίγραφό
    του (ένα ανά τύπο, ίδιο GlobalId σε κάθε εκτέλεση), με LEFT ↔ RIGHT στο `OperationType` του τύπου και στα
    `IfcWindowPanelProperties.OperationType` / `PanelPosition` (και `IfcDoorPanelProperties.PanelPosition`). Χωρίς
    `RepresentationMaps`: η γεωμετρία του νέου είναι δική του."""
    t = _el.get_type(e)
    if t is None or not anapoda_fora:
        return t
    gid = guid(f"typos-katoptro:{t.GlobalId}")
    try:
        return f.by_guid(gid)
    except RuntimeError:
        pass
    nt = ifcopenshell.util.element.copy(f, t)
    nt.GlobalId = gid
    nt.Name = f"{t.Name} (κάτοπτρο)" if t.Name else None
    nt.RepresentationMaps = None
    if hasattr(nt, "OperationType"):
        nt.OperationType = _fora_katoptrou(t.OperationType)
    psets = []
    for ps in t.HasPropertySets or ():
        if ps.is_a("IfcWindowPanelProperties") or ps.is_a("IfcDoorPanelProperties"):
            c = ifcopenshell.util.element.copy(f, ps)
            c.GlobalId = guid(f"katoptro:{ps.GlobalId}")
            if ps.is_a("IfcWindowPanelProperties"):
                c.OperationType = _fora_katoptrou(ps.OperationType)
            c.PanelPosition = _fora_katoptrou(ps.PanelPosition)
            psets.append(c)
        else:
            psets.append(ps)
    nt.HasPropertySets = psets or None
    return nt


def _anathesi_typou(f: Any, ne: Any, t: Any) -> None:
    rels = list(getattr(t, "Types", None) or ())
    if rels:
        rels[0].RelatedObjects = [*rels[0].RelatedObjects, ne]
    else:
        f.createIfcRelDefinesByType(guid(f"typos:{t.GlobalId}"), None, None, None, [ne], t)


def _gramma(gr: dict[str, Any]) -> dict[str, Any]:
    for k in ("kodikos", "klasi", "orofos", "protypo"):
        if not isinstance(gr.get(k), str) or not gr[k]:
            raise ValueError(f"λείπει το «{k}»")
    if gr["klasi"] not in KLASEIS:
        raise ValueError(f"klasi {gr['klasi']!r}: μόνο {', '.join(KLASEIS)}")
    for k in ("x", "y"):
        if not isinstance(gr.get(k), (int, float)):
            raise ValueError(f"λείπει το «{k}» (μ.)")
    for k in ("z", "platos", "ypsos"):
        if gr.get(k) is not None and not isinstance(gr[k], (int, float)):
            raise ValueError(f"«{k}» όχι αριθμός")
    for k in ("platos", "ypsos"):
        if gr.get(k) is not None and gr[k] <= 0:
            raise ValueError(f"«{k}» ≤ 0")
    return gr


def _neo(f: Any, rythm: Any, toixoi: list[_Toixos], gr: dict[str, Any], anoxi: float) -> dict[str, Any]:
    kod = gr["kodikos"]
    koufomata = [e for kl in KLASEIS for e in f.by_type(kl) if einai_koufoma(e)]
    idi = [e for e in koufomata if e.Tag == kod]
    if idi:
        return {"energeia": "idi", "gid": idi[0].GlobalId}
    protypa = [e for e in koufomata if e.Tag == gr["protypo"]]
    if len(protypa) != 1:
        raise ValueError(f"πρότυπο {gr['protypo']!r}: βρέθηκαν {len(protypa)} κουφώματα (θέλει ακριβώς 1)")
    pr = protypa[0]
    if not pr.is_a(gr["klasi"]):
        raise ValueError(f"το πρότυπο {gr['protypo']!r} είναι {pr.is_a()}, όχι {gr['klasi']}")
    orofoi = [s for s in f.by_type("IfcBuildingStorey") if s.Name == gr["orofos"]]
    if len(orofoi) != 1:
        raise ValueError(f"όροφος {gr['orofos']!r}: βρέθηκαν {len(orofoi)}")
    orofos = orofoi[0]

    # πλαίσιο του προτύπου: ο τοίχος του (αν έχει οπή) ή ο κύριος άξονας των κορυφών του
    pV = _korifes(rythm, pr)
    if len(pV) == 0:
        raise ValueError(f"το πρότυπο {gr['protypo']!r} δεν έχει γεωμετρία")
    pk = (pV.min(0) + pV.max(0)) / 2.0
    pt = _foreas(toixoi, pk[:2], float(pk[2]), anoxi)
    u_p, n_p = (pt.u, pt.n) if pt is not None else plaisio(pV)
    s, t = pV[:, :2] @ u_p, pV[:, :2] @ n_p
    sc, tc, z0 = (s.min() + s.max()) / 2.0, (t.min() + t.max()) / 2.0, float(pV[:, 2].min())
    platos_p, ypsos_p = float(s.max() - s.min()), float(pV[:, 2].max() - z0)
    ektos_axona = tc - pt.mesi if pt is not None else 0.0

    # θέση: ο τοίχος του ορόφου που περνά από το (x, y)
    xy = np.array([float(gr["x"]), float(gr["y"])])
    stin_orofo = [tx for tx in toixoi if (c := _el.get_container(tx.e)) is not None and c.GlobalId == orofos.GlobalId]
    tt = _foreas(stin_orofo, xy, None, anoxi)
    if tt is None:
        raise ValueError(f"κανένας τοίχος του ορόφου {gr['orofos']!r} στο ({xy[0]:g}, {xy[1]:g})")
    # z: κάτω πλευρά, ΣΧΕΤΙΚΗ με τη στάθμη του ορόφου (όπως στα docs)· χωρίς z, ίδιο ύψος από τη στάθμη με το πρότυπο
    mon_z = ifcopenshell.util.unit.calculate_unit_scale(f)
    z_ne = float(ifcopenshell.util.placement.get_storey_elevation(orofos)) * mon_z
    if gr.get("z") is not None:
        z_neo = z_ne + float(gr["z"])
    else:
        z_pr = float(ifcopenshell.util.placement.get_storey_elevation(_el.get_container(pr) or orofos)) * mon_z
        z_neo = z0 + (z_ne - z_pr)
    kentro = float(xy @ tt.u) * tt.u + (tt.mesi + ektos_axona) * tt.n

    sx = float(gr["platos"]) / platos_p if gr.get("platos") else 1.0
    sz = float(gr["ypsos"]) / ypsos_p if gr.get("ypsos") else 1.0
    F = np.diag([-1.0 if gr.get("anapoda") else 1.0, -1.0 if gr.get("anapoda") else 1.0, 1.0])
    if gr.get("katoptro"):
        F[0, 0] = -F[0, 0]
    Bp = np.array([[u_p[0], n_p[0], 0.0], [u_p[1], n_p[1], 0.0], [0.0, 0.0, 1.0]])
    Bt = np.array([[tt.u[0], tt.n[0], 0.0], [tt.u[1], tt.n[1], 0.0], [0.0, 0.0, 1.0]])
    R = Bt @ np.diag([sx, 1.0, sz]) @ F @ Bp.T
    A = np.eye(4)
    A[:3, :3] = R
    A[:3, 3] = np.array([kentro[0], kentro[1], z_neo]) - R @ np.array([*(sc * u_p + tc * n_p), z0])
    anapoda_fora = bool(np.linalg.det(R) < 0)
    R_akampto = Bt @ F @ Bp.T  # χωρίς κλίμακα: για τα πλαίσια (τοποθετήσεις) των νέων

    mon = ifcopenshell.util.unit.calculate_unit_scale(f)
    palia = [pr, *_meri(pr)]
    for e in palia:
        _elegxos_arthroseon(e)  # πριν φτιαχτεί οτιδήποτε
    korifes_ola = _korifes_neou(palia, A, mon)
    nea: dict[int, Any] = {}
    topothetiseis: dict[int, Pinakas] = {}
    for i, e in enumerate(palia):
        ne = _api.root.create_entity(f, ifc_class=e.is_a(), predefined_type=getattr(e, "PredefinedType", None))
        ne.GlobalId = guid(f"kouf:{kod}" if i == 0 else f"kouf:{kod}:{i}")
        ne.Name = kod if i == 0 else e.Name
        ne.Description, ne.ObjectType = e.Description, e.ObjectType
        ne.Tag = kod if i == 0 else None
        for attr in ("OperationType", "PartitioningType", "UserDefinedOperationType", "UserDefinedPartitioningType"):
            if hasattr(e, attr):
                timi = getattr(e, attr)
                setattr(ne, attr, _fora_katoptrou(timi) if anapoda_fora and attr == "OperationType" else timi)
        if i == 0:
            if gr.get("platos"):
                ne.OverallWidth = float(gr["platos"]) / mon
            elif e.OverallWidth:
                ne.OverallWidth = e.OverallWidth
            if gr.get("ypsos"):
                ne.OverallHeight = float(gr["ypsos"]) / mon
            elif e.OverallHeight:
                ne.OverallHeight = e.OverallHeight
        kor = _korifes_neou([e], A, mon) if i else korifes_ola
        P = _topothetisi_neou(e, A, R_akampto, mon, anapoda_fora, kor if len(kor) else korifes_ola)
        _api.geometry.edit_object_placement(f, product=ne, matrix=P)
        topothetiseis[e.id()] = P
        ne.Representation = _antigrafo_rep(f, e, A, mon, anapoda_fora, P)
        if (typos := _typos_neou(f, e, anapoda_fora)) is not None:
            _anathesi_typou(f, ne, typos)
        for rel in e.HasAssociations or ():
            if rel.is_a("IfcRelAssociatesMaterial"):
                rel.RelatedObjects = [*rel.RelatedObjects, ne]
        _antigrafo_psets(f, e, ne, pr.Tag, kod)
        nea[e.id()] = ne
    gid = {e.GlobalId: nea[e.id()].GlobalId for e in palia}
    for e in palia:
        _antigrafo_arthroseon(f, e, nea[e.id()], A, mon, anapoda_fora, gid, topothetiseis[e.id()], sz)
    _api.spatial.assign_container(f, products=[nea[pr.id()]], relating_structure=orofos)
    for e in palia[1:]:
        goneas = _el.get_aggregate(e)
        if goneas is not None and goneas.id() in nea:
            rel = _api.aggregate.assign_object(f, products=[nea[e.id()]], relating_object=nea[goneas.id()])
            rel.GlobalId = guid(f"agg:{kod}:{nea[goneas.id()].GlobalId}")
        if goneas is None and getattr(e, "ContainedInStructure", None):  # μόνο άμεση ένταξη, όχι μέσω γονέα
            _api.spatial.assign_container(f, products=[nea[e.id()]], relating_structure=orofos)
    return {
        "energeia": "neo",
        "gid": nea[pr.id()].GlobalId,
        "foreas": tt.e.GlobalId,
        "meri": len(palia) - 1,
        "klimaka": [round(sx, 4), round(sz, 4)],
        **_proeidopoiiseis_goneon(palia, gid),
    }


def _proeidopoiiseis_goneon(palia: list[Any], gid: dict[str, str]) -> dict[str, Any]:
    """#385: `ParentGlobalId` του `PAGONIS_Arthrosi` που δεν είναι μέρος του προτύπου κρατά το παλιό GlobalId (ο
    γονέας δεν αντιγράφεται)· το λέει η αναφορά (`proeidopoiiseis`), αντί να περνά σιωπηλά."""
    out = []
    for e in palia:
        pset = _el.get_psets(e).get(PSET_ARTHROSI) or {}
        timi = pset.get("ParentGlobalId")
        for g in timi if isinstance(timi, (list, tuple)) else [timi] if timi is not None else []:
            if str(g) not in gid:
                out.append(
                    f"{e.Name or e.GlobalId}: ParentGlobalId {g} έξω από το κούφωμα-πρότυπο· μένει το παλιό GlobalId"
                )
    return {"proeidopoiiseis": out} if out else {}


def nea_koufomata(
    f: Any, lista: list[dict[str, Any]], *, anoxi_forea_xil: float = ANOXI_FOREA_XIL
) -> list[dict[str, Any]]:
    """Βήμα 1: τα κουφώματα της λίστας, ως αντίγραφα προτύπων. Γραμμή με λάθος μένει έξω (`energeia` = `sfalma`)."""
    rythm = _rythmiseis()
    toixoi = _toixoi(f, rythm)
    out = []
    for i, gr in enumerate(lista):
        g: dict[str, Any] = {"grammi": i + 1, "kodikos": gr.get("kodikos") if isinstance(gr, dict) else None}
        try:
            if not isinstance(gr, dict):
                raise ValueError("η γραμμή δεν είναι αντικείμενο JSON")
            g.update(_neo(f, rythm, toixoi, _gramma(gr), anoxi_forea_xil / 1000.0))
        except ValueError as e:
            g.update(energeia="sfalma", aitia=str(e))
        out.append(g)
    return out


# ---------------------------------------------------------------- ολόκληρο το βήμα


def _taxinomisi(f: Any) -> None:
    """Σταθερή σειρά στις λίστες των σχέσεων (το ifcopenshell.api τις χτίζει από set): ίδια είσοδος ⇒ ίδια bytes."""
    for kl, pedio in (
        ("IfcRelContainedInSpatialStructure", "RelatedElements"),
        ("IfcRelAggregates", "RelatedObjects"),
        ("IfcRelAssociatesMaterial", "RelatedObjects"),
        ("IfcRelDefinesByProperties", "RelatedObjects"),
    ):
        for rel in f.by_type(kl):
            setattr(rel, pedio, sorted(getattr(rel, pedio), key=lambda x: x.id()))


def arxeio_anaforas(exodos: Path) -> Path:
    return exodos.with_name(exodos.stem + ANAFORA)


def _elegxos_diadromon(eisodos: Path, exodos: Path, antikatastasi: bool) -> None:
    if not eisodos.is_file():
        raise ValueError(f"δεν υπάρχει το IFC: {eisodos}")
    if exodos.resolve() == eisodos.resolve():
        raise ValueError("η έξοδος πρέπει να είναι ΝΕΟ αρχείο, όχι η είσοδος")
    for p in (exodos, arxeio_anaforas(exodos)):
        if "public" in {x.casefold() for x in p.resolve().parts}:
            raise ValueError("η έξοδος δεν γράφεται σε φάκελο «public»")
        if p.exists() and not antikatastasi:
            raise ValueError(f"υπάρχει ήδη: {p} (για αντικατάσταση: --force)")


def prosthiki(
    eisodos: Path,
    exodos: Path,
    *,
    lista: Path | None = None,
    perithorio_xil: float = PERITHORIO_XIL,
    anoxi_forea_xil: float = ANOXI_FOREA_XIL,
    anoxi_preki_podia_xil: float = ANOXI_PREKI_PODIA_XIL,
    epikalypsi_preki_podia_xil: float = EPIKALYPSI_PREKI_PODIA_XIL,
    antikatastasi: bool = False,
) -> dict[str, Any]:
    """Είσοδος IFC → νέα κουφώματα (λίστα) → οπές → ΝΕΟ IFC + αναφορά JSON δίπλα του. Επιστρέφει την αναφορά."""
    eisodos, exodos = Path(eisodos), Path(exodos)
    _elegxos_diadromon(eisodos, exodos, antikatastasi)
    if not epikalypsi_preki_podia_xil >= 0:  # και NaN
        raise ValueError(f"--epikalypsi-preki-podia-xil θέλει ≥ 0 (δόθηκε {epikalypsi_preki_podia_xil:g})")
    grammes: Any = []
    if lista is not None:
        dedomena = json.loads(Path(lista).read_text(encoding="utf-8"))
        grammes = dedomena.get("koufomata") if isinstance(dedomena, dict) else dedomena
        if not isinstance(grammes, list):
            raise ValueError("η λίστα θέλει πίνακα «koufomata»")
    f = ifcopenshell.open(str(eisodos))
    neoi = nea_koufomata(f, grammes, anoxi_forea_xil=anoxi_forea_xil)
    op = opes(
        f,
        perithorio_xil=perithorio_xil,
        anoxi_forea_xil=anoxi_forea_xil,
        anoxi_preki_podia_xil=anoxi_preki_podia_xil,
        epikalypsi_preki_podia_xil=epikalypsi_preki_podia_xil,
    )
    _taxinomisi(f)
    f.header.file_name.name = exodos.name
    exodos.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(exodos))

    def plithos(gr: list[dict[str, Any]], en: str) -> int:
        return sum(1 for g in gr if g["energeia"] == en)

    anafora = {
        "ekdosi": 1,
        "eisodos": {"arxeio": eisodos.name, "sha256": sha256(eisodos)},
        "lista": {"arxeio": Path(lista).name, "sha256": sha256(Path(lista))} if lista is not None else None,
        "exodos": {"arxeio": exodos.name, "sha256": sha256(exodos)},
        "parametroi": {
            "perithorio_xil": perithorio_xil,
            "anoxi_forea_xil": anoxi_forea_xil,
            "anoxi_preki_podia_xil": anoxi_preki_podia_xil,
            "epikalypsi_preki_podia_xil": epikalypsi_preki_podia_xil,
        },
        "synolo": {
            "nea_koufomata": plithos(neoi, "neo"),
            "koufomata_idi": plithos(neoi, "idi"),
            "koufomata_sfalma": plithos(neoi, "sfalma"),
            "nees_opes": plithos(op, "nea"),
            "opes_idi": plithos(op, "idi"),
            "foreas_preki": sum(1 for g in op if g.get("foreas_eidos") == "preki"),
            "foreas_podia": sum(1 for g in op if g.get("foreas_eidos") == "podia"),
            "xoris_forea": plithos(op, "xoris_forea"),
            "xoris_geometria": plithos(op, "xoris_geometria"),
        },
        "nea_koufomata": neoi,
        "opes": op,
    }
    arxeio_anaforas(exodos).write_text(json.dumps(anafora, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return anafora
