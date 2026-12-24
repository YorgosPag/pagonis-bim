# mypy: disallow-untyped-calls=False
"""ΚΑΓ-01 διόρθωση: κάτω ράβδος κάγκελου με καθαρό κενό 2–3 εκ. από την επιφάνεια που πατά (νέο IFC).

Σήμερα κάθε κάγκελο είναι ένα ``IfcRailing`` με ένα τριγωνικό mesh (μετατροπή από το C4D) και η κάτω ράβδος
κάθεται πάνω στο μάρμαρο της ποδιάς. Εδώ, σε ΑΝΤΙΓΡΑΦΟ του IFC, γίνεται ό,τι κάνουν τα Revit / ArchiCAD με το
«ύψος κάτω ράβδου» του τύπου κάγκελου:

* το mesh χωρίζεται σε συνεκτικά κομμάτια και το κάγκελο γίνεται **ομάδα** (``IfcRelAggregates``) από μέρη
  ``IfcMember`` (κουπαστή, κάτω ράβδος, ενδιάμεσες ράβδοι, κάγκελα / ορθοστάτες) και ``IfcPlate`` (πλήρωση):
  ίδιο GlobalId, όνομα, ιδιότητες και όροφος για το ``IfcRailing``· GlobalId των μερών ντετερμινιστικό από το
  κάγκελο και το κέντρο του αρχικού κομματιού (στο εκατοστό)·
* η κάτω ράβδος μετακινείται κατακόρυφα ώστε το καθαρό κενό να γίνει ``keno`` (προεπιλογή 4 εκ.,
  παράμετρος έργου #151)· τα κομμάτια που πατούν πάνω της (κάγκελα) ή τη στηρίζουν από κάτω αλλάζουν μόνο
  στην άκρη που την ακουμπά (κονταίνουν ή
  μακραίνουν), όπως τα κάγκελα όταν αλλάζει το ύψος της κάτω ράβδου στον τύπο. Κουπαστή και ύψος δεν αλλάζουν
  (Κ-060)·
* **γωνία** (ΚΑΤ-01 #151): δύο κάγκελα που οι οριζόντιες ράβδοι τους (κουπαστή, κάτω ράβδος, ενδιάμεσες) συναντιούνται
  υπό γωνία (30°–150°) κόβονται **φάλτσα** στο κατακόρυφο επίπεδο της διχοτόμου, από το σημείο τομής των αξόνων:
  καμία επικάλυψη, κανένα κενό, όπως η «mitre» ένωση των Revit / ArchiCAD· ορθοστάτες που πέφτουν ο ένας πάνω στον
  άλλο γίνονται **ένας κοινός** (κρατιέται του πρώτου κάγκελου κατά GlobalId). Κάγκελο ήδη με σωστό κενό χωρίζεται σε
  μέρη μόνο αν έχει τέτοια γωνία. Σκαλοπάτι ύψους μεταξύ ζευγαριών ράβδων μόνο γράφεται (Κ-060: το ύψος δεν αλλάζει)·
* παράκαμψη (με αιτία στην αναφορά), χωρίς καμία αλλαγή: κουπαστή σκάλας (HANDRAIL), κάγκελο ήδη σε μέρη, όχι ένα
  ``IfcTriangulatedFaceSet``, τοποθέτηση όχι κατακόρυφη, ενιαίο σώμα, χωρίς επιφάνεια από κάτω, κενό ήδη μέσα στα
  όρια, ή σύγκρουση με άλλο μέρος μετά τη μετακίνηση.

Η αναφορά γράφει ανά κάγκελο GlobalId, κενό πριν / μετά (μετρημένο ξανά στο νέο αρχείο με τον έλεγχο ΚΑΓ-01),
μετακίνηση και τα μέρη με τα GlobalId τους· και ανά γωνία τα δύο κάγκελα, σημείο, γωνία και τα ζευγάρια ράβδων.

Έξοδος (όπως στο ``kagkela.vivliothiki``): ποτέ το ίδιο αρχείο με την είσοδο (``samefile``), ποτέ κάτω από
φάκελο ``public``, και άρνηση αν το αρχείο εξόδου ή η αναφορά του (``<όνομα>.kagkela_keno.json``) υπάρχει ήδη, εκτός
με ``antikatastasi=True`` (``--force``).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.geometry
import ifcopenshell.api.pset
import ifcopenshell.util.placement as upl
import ifcopenshell.util.unit as uun
import numpy as np
from numpy.typing import NDArray

from ..dedomena3d.stathmes import orofos_tou
from ..plegma import plegmata as plegmata_ifc
from ..toixoi.xorismos import Apotelesma, _guid, _sha, kommatia
from .elegxos import (
    _ORTHOSTATIS_MIN,
    KATO_SYSTASI_M,
    KENO_KATO_STOXOS_M,
    _Aktines,
    _domika,
    _epifaneies,
    _katataxi,
    _Kommati,
    _meri,
)
from .elegxos import elegxos as kagkela_elegxos
from .kampti import ELAXISTO_SKELOS_M, GONIA_SIN_MIN, KAMPTI_PLATOS_M, Skelos, kopse
from .parametroi import IDIOTITA_KENO, PSET

PROSARMOGEAS = "pagonis_bim.kagkela.diorthosi 1.2"
KENO_STOXOS_M = KENO_KATO_STOXOS_M  # ΚΑΓ-01: ενιαία τιμή στόχος 4 εκ. (απόφαση συντονιστή 21/12/2026)
KENO_ORIA_M = KATO_SYSTASI_M
_EPAFI_M = 0.002  # κομμάτια σε απόσταση έως 2 χιλ. ακουμπούν
_ELAXISTO_M = ELAXISTO_SKELOS_M  # κανένα κομμάτι δεν κονταίνει κάτω από 1 εκ. (μία πηγή: kampti)
_SYGKOLLISI_M = 1e-4
_GONIA_ANOXI_M = 0.10  # η άκρη της ράβδου έως 10 εκ. από το σημείο τομής των αξόνων
_GONIA_SIN_MIN = GONIA_SIN_MIN  # γωνία μεταξύ των ράβδων 30°–150° (μία πηγή: kampti)
_KOINO_EMBADO_M2 = 1e-6  # ορθοστάτες που επικαλύπτονται σε κάτοψη
_APAGOREYMENOS_FAKELOS = "public"
_PEDIO = {"IfcQuantityLength": "LengthValue", "IfcQuantityArea": "AreaValue", "IfcQuantityVolume": "VolumeValue"}


@dataclass
class _Meros:
    simeia: NDArray[np.float64]  # τοπικές συντεταγμένες (μονάδες αρχείου)
    tri: NDArray[np.int64]  # δείκτες από 0
    k: _Kommati  # μετρήσεις σε συντεταγμένες κόσμου (μέτρα)
    eidos: str = "MEMBER"
    object_type: str | None = None
    allagi: str | None = None


@dataclass
class _Sxedio:
    """Κάγκελο έτοιμο να γίνει μέρη (η εγγραφή γίνεται αφού λυθούν οι γωνίες)."""

    r: Any
    g: dict[str, Any]
    sr: Any
    fs: Any
    m: NDArray[np.float64]
    meri: list[_Meros]
    entos: bool
    gonies: int = 0


def _faceset(r: Any) -> tuple[Any, Any] | str:
    """(αναπαράσταση Body, IfcTriangulatedFaceSet), αλλιώς η αιτία της παράκαμψης."""
    if r.Representation is None:
        return "XORIS-GEOMETRIA"
    body = [x for x in r.Representation.Representations if x.RepresentationIdentifier == "Body"]
    if len(body) != 1 or len(body[0].Items) != 1:
        return "OXI-FACESET"
    item = body[0].Items[0]
    if item.is_a("IfcMappedItem"):
        return "MAPPED"
    if not item.is_a("IfcTriangulatedFaceSet") or getattr(item, "PnIndex", None):
        return "OXI-FACESET"
    return body[0], item


def _pinakas(r: Any) -> NDArray[np.float64] | None:
    """Πίνακας τοποθέτησης 4×4 (μονάδες αρχείου), μόνο αν ο τοπικός άξονας z είναι ο κατακόρυφος του κόσμου."""
    m = np.asarray(upl.get_local_placement(r.ObjectPlacement), dtype=np.float64)
    if not np.allclose(m[:3, 2], (0.0, 0.0, 1.0), atol=1e-9) or not np.allclose(m[2, :3], (0.0, 0.0, 1.0), atol=1e-9):
        return None
    return m


def _kosmos(simeia: NDArray[np.float64], m: NDArray[np.float64], kl_m: float) -> NDArray[np.float64]:
    return (simeia @ m[:3, :3].T + m[:3, 3]) * kl_m


def _xorise(fs: Any, m: NDArray[np.float64], kl_m: float) -> list[_Meros]:
    simeia = np.asarray(fs.Coordinates.CoordList, dtype=np.float64)
    tri = np.asarray(fs.CoordIndex, dtype=np.int64) - 1
    kleidia = np.round(simeia * kl_m / _SYGKOLLISI_M)
    meri: list[_Meros] = []
    for om in kommatia(tri, kleidia):
        t = tri[om]
        idx = np.unique(t)
        neos = np.full(len(simeia), -1, dtype=np.int64)
        neos[idx] = np.arange(len(idx))
        p = simeia[idx].copy()
        meri.append(_Meros(simeia=p, tri=neos[t], k=_katataxi(_kosmos(p, m, kl_m))))
    return meri


def _onomasia(meri: list[_Meros], kato: _Meros, koupasti: _Meros) -> None:
    for me in meri:
        if me is koupasti:
            me.eidos, me.object_type = "USERDEFINED", "HANDRAIL"
        elif me is kato:
            me.eidos, me.object_type = "USERDEFINED", "BOTTOMRAIL"
        elif me.k.eidos == "orizontio":
            me.eidos, me.object_type = "USERDEFINED", "RAIL"
        elif me.k.eidos == "katakoryfo":
            if me.k.platos >= _ORTHOSTATIS_MIN:
                me.eidos = "POST"
            else:
                me.eidos, me.object_type = "USERDEFINED", "BALUSTER"
        elif me.k.eidos == "plirosi":  # ΚΑΤ-01: η πλήρωση είναι IfcPlate
            me.eidos, me.object_type = "USERDEFINED", "INFILL"


def _metakinisi(meri: list[_Meros], kato: _Meros, dz_m: float, kl_m: float) -> str | None:
    """Μετακινεί την κάτω ράβδο κατά dz και τις άκρες όσων την ακουμπούν· αλλιώς η αιτία (χωρίς αλλαγή)."""
    kz = kato.k
    allages: list[tuple[_Meros, str]] = []
    for me in meri:
        if me is kato:
            continue
        q = me.k
        if q.kalyma.distance(kz.kalyma) > _EPAFI_M:
            continue
        if abs(q.zmin - kz.zmax) <= _EPAFI_M:  # πατά πάνω της (κάγκελο): η κάτω άκρη ακολουθεί
            if q.zmax - (q.zmin + dz_m) < _ELAXISTO_M:
                return "SYGKROUSI"
            allages.append((me, "kato_akri"))
        elif abs(q.zmax - kz.zmin) <= _EPAFI_M:  # τη στηρίζει από κάτω: η πάνω άκρη ακολουθεί
            if (q.zmax + dz_m) - q.zmin < _ELAXISTO_M:
                return "SYGKROUSI"
            allages.append((me, "pano_akri"))
        else:
            apo_pano = q.zmin >= kz.zmax and kz.zmax + dz_m > q.zmin - _EPAFI_M  # χτυπά το επόμενο μέρος από πάνω
            apo_kato = q.zmax <= kz.zmin and kz.zmin + dz_m < q.zmax + _EPAFI_M  # ή από κάτω
            if apo_pano or apo_kato:
                return "SYGKROUSI"
    dz = dz_m / kl_m
    kato.simeia[:, 2] += dz
    kato.allagi = "metakinisi"
    for me, allagi in allages:
        # οι κορυφές της άκρης που ακουμπά (τοπικό z = κόσμου z, βλ. _pinakas)
        z = me.simeia[:, 2]
        akri = z <= z.min() + _EPAFI_M / kl_m if allagi == "kato_akri" else z >= z.max() - _EPAFI_M / kl_m
        me.simeia[akri, 2] += dz
        me.allagi = allagi
    return None


def _ogkos_m3(simeia_m: NDArray[np.float64], tri: NDArray[np.int64]) -> float | None:
    """Όγκος κλειστού πλέγματος (μ³)· ``None`` αν κάποια ακμή δεν μοιράζεται από ακριβώς δύο τρίγωνα."""
    akmes: dict[tuple[int, int], int] = defaultdict(int)
    for a, b, c in tri:
        for u, v in ((a, b), (b, c), (c, a)):
            akmes[(min(int(u), int(v)), max(int(u), int(v)))] += 1
    if len(tri) == 0 or any(n != 2 for n in akmes.values()):
        return None
    p = simeia_m[tri]
    return abs(float(np.einsum("ij,ij->i", p[:, 0], np.cross(p[:, 1], p[:, 2])).sum()) / 6.0)


def _posotites(me: _Meros, kl_m: float) -> dict[str, float]:
    """Ποσότητες IFC του μέρους, από το πλέγμα ΜΕΤΑ τις αλλαγές (ΚΑΤ-01 Κ3): 1 χιλ. / 1 εκ.² / 1 εκ.³."""
    p = me.simeia * kl_m
    k = _katataxi(p)
    ogkos = _ogkos_m3(p, me.tri)
    q: dict[str, float] = {}
    if me.object_type == "INFILL":
        q["Width"] = round(k.platos, 3)
        # εμβαδό όψης: όγκος / πάχος (ακριβές και για φαλτσωμένη άκρη)· χωρίς κλειστό πλέγμα, περίβλημα × ύψος
        q["GrossArea"] = round(ogkos / k.platos if ogkos and k.platos > 0 else k.mikos * (k.zmax - k.zmin), 4)
    else:
        q["Length"] = round(k.mikos if k.eidos != "katakoryfo" else k.zmax - k.zmin, 3)
    if ogkos is not None:
        q["GrossVolume"] = round(ogkos, 6)
    return {n: v + 0.0 for n, v in q.items()}


_MONADA = {"IfcQuantityLength": "LENGTHUNIT", "IfcQuantityArea": "AREAUNIT", "IfcQuantityVolume": "VOLUMEUNIT"}


def _grapse_posotites(f: Any, r: Any, meros: Any, me: _Meros, kl_m: float) -> dict[str, float]:
    """Γράφει τις ποσότητες στις μονάδες του έργου (LENGTHUNIT / AREAUNIT / VOLUMEUNIT του IfcUnitAssignment, #365)·
    επιστρέφει τις ίδιες σε m / m² / m³ για την αναφορά."""
    q = _posotites(me, kl_m)
    onoma = "Qto_PlateBaseQuantities" if meros.is_a("IfcPlate") else "Qto_MemberBaseQuantities"
    typoi = {"Length": "IfcQuantityLength", "Width": "IfcQuantityLength", "GrossArea": "IfcQuantityArea"}
    pos = []
    for n, v in q.items():
        t = typoi.get(n, "IfcQuantityVolume")
        pos.append(f.create_entity(t, Name=n, **{_PEDIO[t]: v / float(uun.calculate_unit_scale(f, _MONADA[t]))}))
    eq = f.create_entity(
        "IfcElementQuantity",
        GlobalId=_guid(meros.GlobalId, "kag/qto"),
        OwnerHistory=r.OwnerHistory,
        Name=onoma,
        Quantities=pos,
    )
    f.create_entity(
        "IfcRelDefinesByProperties",
        GlobalId=_guid(meros.GlobalId, "kag/qto/rel"),
        OwnerHistory=r.OwnerHistory,
        RelatedObjects=[meros],
        RelatingPropertyDefinition=eq,
    )
    return q


def _ftiakse_meri(f: Any, r: Any, sr: Any, fs: Any, meri: list[_Meros], kl_m: float) -> list[dict[str, Any]]:
    styl = [s for s in f.get_inverse(fs) if s.is_a("IfcStyledItem")]
    layers = [ly for ly in f.get_inverse(sr) if ly.is_a("IfcPresentationLayerAssignment")]
    ek = 0.01
    seira = sorted(
        meri,
        key=lambda me: (round(me.k.zmin / ek), round(me.k.kentro[0] / ek), round(me.k.kentro[1] / ek), me.k.mikos),
    )
    nea: list[Any] = []
    lista: list[dict[str, Any]] = []
    xrisimopoiimena: dict[str, int] = {}
    for i, me in enumerate(seira, start=1):
        cl = f.create_entity("IfcCartesianPointList3D", CoordList=[tuple(map(float, x)) for x in me.simeia])
        nfs = f.create_entity(
            "IfcTriangulatedFaceSet",
            Coordinates=cl,
            Closed=fs.Closed,
            CoordIndex=[tuple(int(j) + 1 for j in tr) for tr in me.tri],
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
        # κλειδί από το ΑΡΧΙΚΟ κομμάτι (πριν από τη μετακίνηση): ίδια GlobalId για κάθε τιμή κενού
        kleidi = f"{round(me.k.kentro[0] / ek)},{round(me.k.kentro[1] / ek)},{round((me.k.zmin + me.k.zmax) / 2 / ek)}"
        xrisimopoiimena[kleidi] = xrisimopoiimena.get(kleidi, 0) + 1
        if xrisimopoiimena[kleidi] > 1:
            kleidi += f"#{xrisimopoiimena[kleidi]}"
        thesi = f.create_entity(
            "IfcLocalPlacement",
            PlacementRelTo=r.ObjectPlacement,
            RelativePlacement=f.create_entity(
                "IfcAxis2Placement3D", Location=f.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0))
            ),
        )
        meros = f.create_entity(
            "IfcPlate" if me.object_type == "INFILL" else "IfcMember",
            GlobalId=_guid(r.GlobalId, f"kag/{kleidi}"),
            OwnerHistory=r.OwnerHistory,
            Name=f"{r.Name or r.GlobalId}_{me.object_type or me.eidos}_{i:02d}",
            ObjectType=me.object_type,
            ObjectPlacement=thesi,
            Representation=f.create_entity("IfcProductDefinitionShape", Representations=[nsr]),
            Tag=r.Tag,
            PredefinedType=me.eidos,
        )
        nea.append(meros)
        posotites = _grapse_posotites(f, r, meros, me, kl_m)
        z = me.simeia[:, 2] * kl_m
        lista.append(
            {
                "global_id": meros.GlobalId,
                "onoma": meros.Name,
                "eidos": me.object_type or me.eidos,
                "allagi": me.allagi,
                "zmin_prin_m": round(me.k.zmin, 3) + 0.0,
                "ypsos_meta_m": round(float(z.max() - z.min()), 3) + 0.0,
                "posotites": posotites,
            }
        )
    # υλικό και ομάδες ακολουθούν τα μέρη· τύπος και ιδιότητες κάγκελου μένουν μόνο στο IfcRailing
    for rel in f.get_inverse(r):
        if rel.is_a("IfcRelAssociatesMaterial") or rel.is_a("IfcRelAssignsToGroup"):
            rel.RelatedObjects = [*rel.RelatedObjects, *nea]
    f.create_entity(
        "IfcRelAggregates",
        GlobalId=_guid(r.GlobalId, "kag/omada"),
        OwnerHistory=r.OwnerHistory,
        Name="ΚΑΓ-01",
        RelatingObject=r,
        RelatedObjects=nea,
    )
    ifcopenshell.api.geometry.unassign_representation(f, product=r, representation=sr)
    ifcopenshell.api.geometry.remove_representation(f, representation=sr)
    return lista


def _kagkelo(r: Any, aktines: _Aktines, kl_m: float, keno: float) -> tuple[dict[str, Any], _Sxedio | None]:
    orofos = orofos_tou(r)
    g: dict[str, Any] = {
        "global_id": r.GlobalId,
        "onoma": r.Name,
        "orofos": None if orofos is None else (orofos.Name or orofos.GlobalId),
        "energeia": "paraleipsi",
        "aitia": None,
        "keno_prin_m": None,
        "keno_meta_m": None,
        "dz_m": None,
        "kato_ravdos_z_prin_m": None,
        "kato_ravdos_z_meta_m": None,
        "meri": [],
    }
    if getattr(r, "PredefinedType", None) == "HANDRAIL":
        g["aitia"] = "KOUPASTI"
        return g, None
    if _meri(r):
        g["aitia"] = "MERI"
        return g, None
    fset = _faceset(r)
    if isinstance(fset, str):
        g["aitia"] = fset
        return g, None
    sr, fs = fset
    m = _pinakas(r)
    if m is None:
        g["aitia"] = "OXI-KATAKORYFO"
        return g, None
    meri = _xorise(fs, m, kl_m)
    oriz = [me for me in meri if me.k.eidos == "orizontio"]
    if len(meri) < 2 or len(oriz) < 2:
        g["aitia"] = "ENIAIO"
        return g, None
    kampti = [me for me in oriz if me.k.platos > KAMPTI_PLATOS_M]
    kopes = 0
    if kampti:  # ΚΑΤ-01 Κ2β: κοπή στη διχοτόμο όταν αναλύεται σε σκέλη· αλλιώς μόνο αναφορά (ποτέ εικασία)
        anafores: list[str] = []
        for me in kampti:
            perigrafi = f"z={me.k.zmin:.3f} μήκος {me.k.mikos:.3f} πλάτος {me.k.platos:.3f} μ."
            skele = kopse(_kosmos(me.simeia, m, kl_m), me.tri)
            nea = None if isinstance(skele, str) else _skele_se_meri(skele, m, kl_m)
            if nea is None:
                anafores.append(
                    f"KAG-RAVDOS-KAMPTI: {perigrafi} ({skele if isinstance(skele, str) else 'ΜΗ-ΟΡΙΖΟΝΤΙΟ-ΣΚΕΛΟΣ'})"
                )
                continue
            i = next(j for j, x in enumerate(meri) if x is me)
            meri[i : i + 1] = nea
            kopes += 1
            anafores.append(f"KAG-RAVDOS-KOPIKE: {perigrafi} σε {len(nea)} σκέλη")
        g["anafores"] = sorted(anafores)
        oriz = [me for me in meri if me.k.eidos == "orizontio"]
    kato = min(oriz, key=lambda me: (me.k.zmin, -me.k.mikos))
    koupasti = max(oriz, key=lambda me: (me.k.zmax, me.k.mikos))
    epif = _epifaneies(aktines, kato.k)
    if not epif:
        g["aitia"] = "XORIS-EPIFANEIA"
        return g, None
    keno_prin = kato.k.zmin - max(epif)
    g["keno_prin_m"] = round(keno_prin, 3) + 0.0
    g["kato_ravdos_z_prin_m"] = round(kato.k.zmin, 3) + 0.0
    if KENO_ORIA_M[0] - 1e-6 <= keno_prin <= KENO_ORIA_M[1] + 1e-6:
        # σωστό κενό: γίνεται μέρη μόνο αν βρεθεί σε γωνία (βλ. _gonies)
        g["energeia"], g["aitia"] = "entos", "ENTOS"
        _onomasia(meri, kato, koupasti)
        return g, _Sxedio(r, g, sr, fs, m, meri, entos=True, gonies=kopes)
    dz = keno - keno_prin
    aitia = _metakinisi(meri, kato, dz, kl_m)
    if aitia is not None:
        g["aitia"] = aitia
        return g, None
    _onomasia(meri, kato, koupasti)
    g["energeia"] = "diorthothike"
    g["dz_m"] = round(dz, 3) + 0.0
    g["kato_ravdos_z_meta_m"] = round(kato.k.zmin + dz, 3) + 0.0
    return g, _Sxedio(r, g, sr, fs, m, meri, entos=False)


def _skele_se_meri(skele: list[Skelos], m: NDArray[np.float64], kl_m: float) -> list[_Meros] | None:
    """Τα σκέλη της κοπής ως μέρη (τοπικές συντεταγμένες)· None αν κάποιο δεν είναι οριζόντιο."""
    nea = [_Meros(simeia=_apo_kosmo(sk.simeia, m, kl_m), tri=sk.tri, k=_katataxi(sk.simeia)) for sk in skele]
    return nea if all(me.k.eidos == "orizontio" for me in nea) else None


def _apo_kosmo(w: NDArray[np.float64], m: NDArray[np.float64], kl_m: float) -> NDArray[np.float64]:
    """Αντίστροφο του _kosmos: συντεταγμένες κόσμου (μέτρα) → τοπικές (μονάδες αρχείου)."""
    return np.asarray((w / kl_m - m[:3, 3]) @ np.linalg.inv(m[:3, :3].T), dtype=np.float64)


def _pros_gonia(
    w: NDArray[np.float64], kentro: NDArray[np.float64], axonas: NDArray[np.float64], p: NDArray[np.float64]
) -> NDArray[np.float64] | None:
    """Ο άξονας με φορά προς το σημείο p, αν η μία άκρη της ράβδου είναι κοντά στο p· αλλιώς None."""
    s = (w[:, :2] - p) @ axonas
    a = axonas if abs(float(s.max())) <= abs(float(s.min())) else -axonas
    s = (w[:, :2] - p) @ a
    return a if abs(float(s.max())) <= _GONIA_ANOXI_M else None


def _falt(
    w: NDArray[np.float64], a: NDArray[np.float64], p: NDArray[np.float64], n: NDArray[np.float64]
) -> NDArray[np.float64] | None:
    """Η άκρη της ράβδου (κορυφές με τη μεγαλύτερη αξονική θέση) προβάλλεται κατά τον άξονα στο επίπεδο (p, n)."""
    s = (w[:, :2] - p) @ a
    akri = s >= s.max() - _EPAFI_M
    t = -((w[akri, :2] - p) @ n) / float(n @ a)
    if (~akri).any() and float((s[akri] + t).min()) <= float(s[~akri].max()) + _ELAXISTO_M:  # pragma: no cover
        return None  # η φάλτσα θα «περνούσε» την άλλη άκρη: μόνο σε ράβδο πιο κοντή από το πλάτος της
    neo = w.copy()
    neo[akri, :2] += t[:, None] * a
    return neo


def _onoma(me: _Meros) -> str:
    return me.object_type or me.eidos


def _gonia(sa: _Sxedio, sb: _Sxedio, kl_m: float) -> dict[str, Any] | None:
    """Φάλτσα ένωση των οριζόντιων ράβδων δύο κάγκελων και κοινοί ορθοστάτες· None αν δεν σχηματίζουν γωνία."""
    wa = [_kosmos(me.simeia, sa.m, kl_m) for me in sa.meri]
    wb = [_kosmos(me.simeia, sb.m, kl_m) for me in sb.meri]
    ypopsifia: list[tuple[float, int, int]] = []
    lyseis: dict[tuple[int, int], tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]] = {}
    for i, ma in enumerate(sa.meri):
        if ma.k.eidos != "orizontio":
            continue
        for j, mb in enumerate(sb.meri):
            if mb.k.eidos != "orizontio" or ma.k.kalyma.distance(mb.k.kalyma) > _GONIA_ANOXI_M:
                continue
            za = (float(wa[i][:, 2].min()), float(wa[i][:, 2].max()))
            zb = (float(wb[j][:, 2].min()), float(wb[j][:, 2].max()))
            if min(za[1], zb[1]) - max(za[0], zb[0]) <= 0.0:  # όχι στο ίδιο ύψος
                continue
            a0, b0 = np.asarray(ma.k.axonas), np.asarray(mb.k.axonas)
            det = float(a0[0] * b0[1] - a0[1] * b0[0])
            if abs(det) < _GONIA_SIN_MIN:  # παράλληλες ή σχεδόν
                continue
            ca, cb = np.asarray(ma.k.kentro), np.asarray(mb.k.kentro)
            t, _ = np.linalg.solve(np.column_stack([a0, -b0]), cb - ca)
            p = ca + t * a0
            a, b = _pros_gonia(wa[i], ca, a0, p), _pros_gonia(wb[j], cb, b0, p)
            if a is None or b is None:
                continue
            ypopsifia.append((abs(sum(za) - sum(zb)) / 2, i, j))
            lyseis[(i, j)] = (p, a, b)
    if not ypopsifia:
        return None
    zeugaria: list[tuple[int, int]] = []
    piasmena_a: set[int] = set()
    piasmena_b: set[int] = set()
    for _, i, j in sorted(ypopsifia):
        if i not in piasmena_a and j not in piasmena_b:
            zeugaria.append((i, j))
            piasmena_a.add(i)
            piasmena_b.add(j)
    p0, a0, b0 = lyseis[zeugaria[0]]
    gonia: dict[str, Any] = {
        "kagkela": [sa.r.GlobalId, sb.r.GlobalId],
        "simeio_m": [round(float(x), 3) + 0.0 for x in p0],
        "gonia_deg": round(float(np.degrees(np.arccos(np.clip(a0 @ b0, -1.0, 1.0)))), 1) + 0.0,
        "energeia": "fali",
        "aitia": None,
        "ravdoi": [],
        "koinoi_orthostates": [],
    }
    nea: list[tuple[_Meros, NDArray[np.float64], _Meros, NDArray[np.float64]]] = []
    for i, j in zeugaria:
        p, a, b = lyseis[(i, j)]
        n = (a - b) / float(np.linalg.norm(a - b))  # κάθετο στη διχοτόμο: η Α μένει από την αρνητική πλευρά
        na, nb = _falt(wa[i], a, p, n), _falt(wb[j], b, p, n)
        if na is None or nb is None:  # pragma: no cover - βλ. _falt
            gonia["energeia"], gonia["aitia"] = "paraleipsi", "GONIA-SYGKROUSI"
            return gonia
        nea.append((sa.meri[i], na, sb.meri[j], nb))
        gonia["ravdoi"].append(
            {
                "a": _onoma(sa.meri[i]),
                "b": _onoma(sb.meri[j]),
                "skali_m": round(float(wa[i][:, 2].max() - wb[j][:, 2].max()), 3) + 0.0,
            }
        )
    for ma, na, mb, nb in nea:
        for me, w, sx in ((ma, na, sa), (mb, nb, sb)):
            me.simeia = _apo_kosmo(w, sx.m, kl_m)
            me.allagi = "fali" if me.allagi is None else f"{me.allagi}+fali"
    # ορθοστάτες στο ίδιο σημείο: μένει ένας, του πρώτου κάγκελου
    orth_a = [me for me in sa.meri if me.k.eidos == "katakoryfo"]
    diplo = [
        me
        for me in sb.meri
        if me.k.eidos == "katakoryfo"
        and any(ma.k.kalyma.intersection(me.k.kalyma).area > _KOINO_EMBADO_M2 for ma in orth_a)
    ]
    sb.meri = [me for me in sb.meri if all(me is not d for d in diplo)]
    gonia["koinoi_orthostates"] = [_onoma(me) for me in diplo]
    sa.gonies += 1
    sb.gonies += 1
    return gonia


def _gonies(sxedia: list[_Sxedio], kl_m: float) -> list[dict[str, Any]]:
    lista: list[dict[str, Any]] = []
    for i, sa in enumerate(sxedia):
        for sb in sxedia[i + 1 :]:
            gonia = _gonia(sa, sb, kl_m)
            if gonia is not None:
                lista.append(gonia)
    return lista


def arxeio_anaforas(exodos: Path) -> Path:
    """Η αναφορά γράφεται δίπλα στο νέο IFC: ``<όνομα>.kagkela_keno.json``."""
    return exodos.with_name(exodos.name + ".kagkela_keno.json")


def _elegxos_exodou(eisodos: Path, exodos: Path, antikatastasi: bool) -> None:
    """Ασφάλεια εξόδου, όπως στο ``kagkela.vivliothiki``: το IFC εισόδου δεν γράφεται ποτέ."""
    pliris = exodos.resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in pliris.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {pliris}")
    if eisodos.resolve() == pliris or (exodos.exists() and eisodos.samefile(exodos)):
        raise ValueError("η έξοδος πρέπει να είναι νέο αρχείο: το IFC εισόδου μόνο διαβάζεται")
    if not antikatastasi:
        for p in (exodos, arxeio_anaforas(exodos)):
            if p.exists():
                raise ValueError(f"υπάρχει ήδη: {p} (για αντικατάσταση: --force)")


def diorthosi(
    eisodos: Path,
    exodos: Path,
    keno: float = KENO_STOXOS_M,
    antikatastasi: bool = False,
    ola_se_meri: bool = False,
) -> Apotelesma:
    """Διαβάζει το IFC (μόνο ανάγνωση), διορθώνει το κάτω κενό των κάγκελων και γράφει ΝΕΟ αρχείο.

    ``ola_se_meri=True`` (ΚΑΤ-01 Κ1): και το κάγκελο με σωστό κενό χωρίς γωνία γίνεται μέρη, χωρίς μετακίνηση
    (``energeia = "meri"``, ``dz_m = 0``). Οι παρακάμψεις (κουπαστή, μέρη ήδη, ενιαίο …) μένουν ίδιες."""
    eisodos, exodos = Path(eisodos), Path(exodos)
    if not eisodos.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {eisodos}")
    _elegxos_exodou(eisodos, exodos, antikatastasi)
    if not KENO_ORIA_M[0] - 1e-9 <= keno <= KENO_ORIA_M[1] + 1e-9:
        raise ValueError(f"το κενό πρέπει να είναι {KENO_ORIA_M[0]:.2f}–{KENO_ORIA_M[1]:.2f} μ. (δόθηκε {keno})")
    f = ifcopenshell.open(str(eisodos))
    kl_m = float(uun.calculate_unit_scale(f, "LENGTHUNIT"))
    kagkela: list[Any] = sorted(f.by_type("IfcRailing"), key=lambda e: str(e.GlobalId))
    kagkela_ids = {int(e.id()) for e in kagkela} | {int(m.id()) for r in kagkela for m in _meri(r)}
    domika = _domika(f, kagkela_ids)
    plegmata = plegmata_ifc(f, domika)
    aktines = _Aktines([plegmata[e.id()] for e in domika if e.id() in plegmata])
    lista: list[dict[str, Any]] = []
    sxedia: list[_Sxedio] = []
    for r in kagkela:
        g, sx = _kagkelo(r, aktines, kl_m, keno)
        lista.append(g)
        if sx is not None:
            sxedia.append(sx)
    gonies = _gonies(sxedia, kl_m)
    for sx in sxedia:
        if sx.entos and not sx.gonies and not ola_se_meri:
            continue
        if sx.entos:
            sx.g["energeia"], sx.g["aitia"], sx.g["dz_m"] = ("gonia" if sx.gonies else "meri"), None, 0.0
            sx.g["kato_ravdos_z_meta_m"] = sx.g["kato_ravdos_z_prin_m"]
        sx.g["meri"] = _ftiakse_meri(f, sx.r, sx.sr, sx.fs, sx.meri, kl_m)
    for r in kagkela:  # η τιμή του έργου γράφεται στο Pset κάθε IfcRailing (#151)
        ps = ifcopenshell.api.pset.add_pset(f, product=r, name=PSET)
        ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={IDIOTITA_KENO: float(keno)})
        ps.GlobalId = _guid(r.GlobalId, "kag/parametroi")  # ντετερμινιστικό αρχείο εξόδου
        for rel in ps.DefinesOccurrence:
            rel.GlobalId = _guid(r.GlobalId, "kag/parametroi/rel")
    exodos.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(exodos))
    # επαλήθευση: το νέο αρχείο μετριέται ξανά με τον έλεγχο ΚΑΓ-01
    meta = {g["global_id"]: g for g in kagkela_elegxos(exodos).dedomena["kagkela"]}
    for g in lista:
        if g["energeia"] in ("diorthothike", "gonia", "meri"):
            g["keno_meta_m"] = meta[g["global_id"]]["kato_keno_min_m"]
    lista.sort(key=lambda g: (str(g["orofos"]), str(g["onoma"]), g["global_id"]))
    aities: dict[str, int] = defaultdict(int)
    for g in lista:
        if g["energeia"] == "paraleipsi":
            aities[str(g["aitia"])] += 1
    anafora: dict[str, Any] = {
        "prosarmogeas": PROSARMOGEAS,
        "eisodos": {"arxeio": eisodos.name, "sha256": _sha(eisodos)},
        "exodos": {"arxeio": exodos.name, "sha256": _sha(exodos)},
        "oria": {"keno_stoxos_m": keno, "keno_oria_m": list(KENO_ORIA_M)},
        "synopsi": {
            "kagkela": len(lista),
            "diorthothikan": sum(1 for g in lista if g["energeia"] == "diorthothike"),
            "entos": sum(1 for g in lista if g["energeia"] == "entos"),
            "mono_gonia": sum(1 for g in lista if g["energeia"] == "gonia"),
            "gonies": sum(1 for x in gonies if x["energeia"] == "fali"),
            "paraleipsi": dict(sorted(aities.items())),
        },
        "kagkela": lista,
        "gonies": gonies,
    }
    if ola_se_meri:
        anafora["oria"]["ola_se_meri"] = True
        anafora["synopsi"]["mono_meri"] = sum(1 for g in lista if g["energeia"] == "meri")
    return Apotelesma(arxeio=exodos, anafora=anafora)
