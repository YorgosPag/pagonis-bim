"""ΥΔΡ-ΟΡΟΦ-01 (#519): σωληνώσεις στον όροφο όπου βρίσκονται, σε ΝΕΟ IFC (η είσοδος μόνο διαβάζεται).

Κάθε ``IfcPipeSegment`` / ``IfcPipeFitting`` μπαίνει με ``IfcRelContainedInSpatialStructure`` στον όροφο όπου
βρίσκεται, με κριτήριο τη γεωμετρία (πλέγμα σε μ. κόσμου) και τις στάθμες των ορόφων (``orofoi_kosmou``, ΣΤΑΘ-01:
Elevation · μονάδα του IFC + θέση του IfcBuilding). Ζώνη ορόφου = [FFL του, FFL του επόμενου)· ο χαμηλότερος
όροφος πιάνει και ό,τι είναι πιο κάτω, ο ψηλότερος ό,τι είναι πιο πάνω.

- Στοιχείο που διασχίζει ορόφους περιέχεται στον όροφο με το μεγαλύτερο κατακόρυφο τμήμα (``kritirio``)· σε
  ισοπαλία ο χαμηλότερος (``isopalia``). Στους άλλους ορόφους που διασχίζει δηλώνεται με
  ``IfcRelReferencedInSpatialStructure`` (IFC 4.3: ένα στοιχείο έχει ένα μόνο container, αναφορές σε πολλούς).
- Τμήμα έως ``anoxi_stathmis_m`` σε άλλο όροφο δεν μετρά (μούφα στο ύψος της πλάκας, επαφή χιλιοστών). Αν κανένα
  τμήμα δεν ξεπερνά την ανοχή, κρίνει το μέσο του ύψους του.
- Μέρη ``IfcRelAggregates`` ακολουθούν το γονικό τους (δεν αλλάζουν)· γονικό χωρίς δική του γεωμετρία κρίνεται από
  τα μέρη του. Στοιχείο χωρίς γεωμετρία, ή μοντέλο χωρίς ορόφους με στάθμη, πάει στο ``den_krithike``.
- Ίδια GlobalId και γεωμετρία (η θέση ξαναγράφεται ως προς τον νέο όροφο, ίδια στον κόσμο). Η στήλη μένει ενιαία
  μέσω του ``IfcDistributionSystem`` (δεν αγγίζεται).
- Επανεκτέλεση: δεύτερο τρέξιμο δεν αλλάζει τίποτα· ίδια είσοδος → ίδια bytes εξόδου.

Ο έλεγχος ``OROF-EKTOS`` (προειδοποίηση, κάθε κλάση ``IfcElement``): στοιχείο που ολόκληρο βρίσκεται έξω από τη ζώνη
του ορόφου του (με περιθώριο ``anoxi_elegxou_m``).
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.spatial
import ifcopenshell.util.element as ue

from ..dedomena3d.stathmes import orofoi_kosmou
from ..ifc_koina import guid_apo, sha256_arxeiou
from ..plegma import plegmata

PROSARMOGEAS = "pagonis_bim.ydrorroes.orofoi 1.0"
ARXEIO = "ydrorroes_orofoi.json"
KLASEIS = ("IfcPipeSegment", "IfcPipeFitting")
_NS = uuid.UUID("5b0e4c55-6f1d-4b1e-9a51-9e0d5a7f0519")
_EPS = 1e-9


def parametroi_arxeiou() -> dict[str, dict[str, Any]]:
    """Οι παράμετροι (ΠΑΡ-01) με την πηγή τους, από το ``parametroi_orofon.json``."""
    d: dict[str, dict[str, Any]] = json.loads(
        (Path(__file__).parent / "parametroi_orofon.json").read_text(encoding="utf-8")
    )
    return d


@dataclass(frozen=True)
class Zoni:
    """Ζώνη ορόφου σε μ. κόσμου: [kato, pano)."""

    orofos: Any
    ffl: float
    kato: float
    pano: float

    @property
    def onoma(self) -> str:
        return str(self.orofos.Name or self.orofos.GlobalId)


def zones(f: Any) -> list[Zoni]:
    """Οι ζώνες των ορόφων, κατά στάθμη (η ίδια πηγή με τις στάθμες της σελίδας, ΣΤΑΘ-01)."""
    oo = orofoi_kosmou(f)
    return [
        Zoni(o, h, h if i else float("-inf"), oo[i + 1][1] if i + 1 < len(oo) else float("inf"))
        for i, (o, h) in enumerate(oo)
    ]


def _zoni_simeiou(zz: list[Zoni], z: float) -> int:
    """Η ζώνη που περιέχει το z (στο όριο: η πάνω)."""
    k = 0
    for i, zn in enumerate(zz):
        if zn.kato <= z + _EPS:
            k = i
    return k


def tmimata(zz: list[Zoni], zmin: float, zmax: float, anoxi: float) -> list[tuple[int, float]]:
    """(δείκτης ζώνης, κατακόρυφο μήκος μέσα της) για όσες ζώνες το μήκος ξεπερνά την ανοχή· αλλιώς η ζώνη του μέσου."""
    t = [(i, min(zmax, zn.pano) - max(zmin, zn.kato)) for i, zn in enumerate(zz)]
    t = [(i, m) for i, m in t if m > anoxi + _EPS]
    return t or [(_zoni_simeiou(zz, (zmin + zmax) / 2), max(zmax - zmin, 0.0))]


def epilogi(t: list[tuple[int, float]], kritirio: str, isopalia: str) -> int:
    """Η ζώνη που περιέχει το στοιχείο: μεγαλύτερο μήκος, σε ισοπαλία ο χαμηλότερος (ή ο ψηλότερος) όροφος."""
    if kritirio != "megalytero_mikos":
        raise ValueError(f"άγνωστο κριτήριο: {kritirio}")
    if isopalia not in ("xamiloteros", "psiloteros"):
        raise ValueError(f"άγνωστη ισοπαλία: {isopalia}")
    megisto = max(m for _, m in t)
    ypopsifioi = [i for i, m in t if m >= megisto - 1e-6]
    return min(ypopsifioi) if isopalia == "xamiloteros" else max(ypopsifioi)


def _meri(e: Any) -> list[Any]:
    return [m for r in getattr(e, "IsDecomposedBy", ()) or () for m in r.RelatedObjects]


def _goneas(e: Any) -> Any | None:
    """Το γονικό στοιχείο αν το ``e`` είναι μέρος σύνθεσης (όχι χωρικό στοιχείο)."""
    g: Any = ue.get_aggregate(e)
    return g if g is not None and g.is_a("IfcElement") else None


def _ypsi(f: Any, stoixeia: list[Any]) -> dict[int, tuple[float, float]]:
    """step id → (zmin, zmax) σε μ. κόσμου· το γονικό χωρίς πλέγμα παίρνει το εύρος των μερών του."""
    oles = {e.id(): e for e in stoixeia}
    for e in stoixeia:
        for m in _meri(e):
            oles.setdefault(m.id(), m)
    pl = plegmata(f, list(oles.values()))
    ypsi: dict[int, tuple[float, float]] = {}
    for e in stoixeia:
        kom = [pl[x.id()][0] for x in [e] if x.id() in pl and len(pl[x.id()][0])]
        if not kom:  # γονικό χωρίς δική του γεωμετρία: το εύρος των μερών του
            kom = [pl[m.id()][0] for m in _meri(e) if m.id() in pl and len(pl[m.id()][0])]
        if kom:
            ypsi[e.id()] = (min(float(v[:, 2].min()) for v in kom), max(float(v[:, 2].max()) for v in kom))
    return ypsi


def _anafores(e: Any) -> list[Any]:
    """Οι όροφοι όπου το στοιχείο δηλώνεται με IfcRelReferencedInSpatialStructure."""
    return [
        r.RelatingStructure
        for r in getattr(e, "ReferencedInStructures", ()) or ()
        if r.RelatingStructure.is_a("IfcBuildingStorey")
    ]


def _orofos_xorou(e: Any) -> Any:
    """Ο όροφος της χωρικής ένταξης (IfcRelContainedInSpatialStructure) ή None."""
    c: Any = ue.get_container(e)
    return c if c is not None and c.is_a("IfcBuildingStorey") else None


def ektos_orofou(f: Any, zz: list[Zoni], perithorio: float) -> list[dict[str, Any]]:
    """OROF-EKTOS (προειδοποίηση): κάθε IfcElement που ολόκληρο είναι έξω από τη ζώνη του ορόφου του."""
    stoixeia = [e for e in f.by_type("IfcElement") if not e.is_a("IfcFeatureElement") and _orofos_xorou(e) is not None]
    if not zz or not stoixeia:
        return []
    thesi = {zn.orofos.id(): zn for zn in zz}
    ypsi = _ypsi(f, stoixeia)
    euremata: list[dict[str, Any]] = []
    for e in stoixeia:
        zn = thesi.get(_orofos_xorou(e).id())
        if zn is None or e.id() not in ypsi:
            continue
        zmin, zmax = ypsi[e.id()]
        if zmax < zn.kato - perithorio or zmin > zn.pano + perithorio:
            euremata.append(
                {
                    "kodikos": "OROF-EKTOS",
                    "varytita": "proeidopoiisi",
                    "global_id": str(e.GlobalId),
                    "klasi": e.is_a(),
                    "onoma": e.Name,
                    "orofos": zn.onoma,
                    "z_m": [round(zmin, 4), round(zmax, 4)],
                    "perigrafi": f"{e.is_a()} ολόκληρο έξω από τον όροφό του ({zn.onoma})",
                }
            )
    euremata.sort(key=lambda x: (x["klasi"], x["global_id"]))
    return euremata


def anathesi(f: Any, par: dict[str, Any]) -> dict[str, Any]:
    """Βάζει τις σωληνώσεις στον όροφό τους μέσα στο ανοιχτό ``f``· επιστρέφει τις αλλαγές και ό,τι δεν κρίθηκε."""
    zz = zones(f)
    stoixeia = sorted((e for k in KLASEIS for e in f.by_type(k)), key=lambda e: str(e.GlobalId))
    den_krithike: list[dict[str, Any]] = []
    akolouthoun = [e for e in stoixeia if _goneas(e) is not None]
    stoixeia = [e for e in stoixeia if _goneas(e) is None]
    if not zz:
        den_krithike = [
            {"global_id": str(e.GlobalId), "klasi": e.is_a(), "onoma": e.Name, "aitia": "κανένας όροφος με στάθμη"}
            for e in stoixeia
        ]
        return {"allages": [], "den_krithike": den_krithike, "meri": len(akolouthoun), "zz": zz}
    ypsi = _ypsi(f, stoixeia)
    allages: list[dict[str, Any]] = []
    for e in stoixeia:
        if e.id() not in ypsi:
            den_krithike.append(
                {"global_id": str(e.GlobalId), "klasi": e.is_a(), "onoma": e.Name, "aitia": "χωρίς γεωμετρία"}
            )
            continue
        zmin, zmax = ypsi[e.id()]
        t = tmimata(zz, zmin, zmax, float(par["anoxi_stathmis_m"]))
        k = epilogi(t, str(par["kritirio"]), str(par["isopalia"]))
        stoxos = zz[k].orofos
        anafores = sorted({zz[i].orofos.id() for i, _ in t if i != k})
        prin = ue.get_container(e)
        prin_anafores = {o.id() for o in _anafores(e)}
        nees = [f.by_id(i) for i in anafores if i not in prin_anafores]
        # οι αναφορές σε ορόφους γίνονται ακριβώς οι όροφοι διέλευσης εκτός του container: φεύγει και ο container
        # (δεν γίνεται να περιέχεται και να αναφέρεται στον ίδιο όροφο) και κάθε όροφος που το στοιχείο δεν διασχίζει
        # πια (#531)· αναφορές σε άλλα χωρικά στοιχεία (IfcSpace, IfcBuilding…) δεν αγγίζονται
        perisseues = [f.by_id(i) for i in sorted(prin_anafores - set(anafores))]
        allagi_xorou = prin is None or prin.id() != stoxos.id()
        if allagi_xorou:
            ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=stoxos)
        for o in perisseues:
            ifcopenshell.api.spatial.dereference_structure(f, products=[e], relating_structure=o)
        for o in nees:
            ifcopenshell.api.spatial.reference_structure(f, products=[e], relating_structure=o)
        if allagi_xorou or nees or perisseues:
            allages.append(
                {
                    "global_id": str(e.GlobalId),
                    "klasi": e.is_a(),
                    "onoma": e.Name,
                    "apo": None if prin is None else str(prin.Name or prin.GlobalId),
                    "se": zz[k].onoma,
                    "anafores": sorted(str(f.by_id(i).Name or f.by_id(i).GlobalId) for i in anafores),
                    "afairethikan": sorted(str(o.Name or o.GlobalId) for o in perisseues),
                    "z_m": [round(zmin, 4), round(zmax, 4)],
                }
            )
    return {"allages": allages, "den_krithike": den_krithike, "meri": len(akolouthoun), "zz": zz}


def _statheropoiisi(f: Any, megisto_prin: int) -> None:
    """Ντετερμινιστικά GlobalId στις νέες σχέσεις και σταθερή σειρά στα σύνολα (ίδια bytes σε κάθε τρέξιμο)."""
    xrisimopoiimena = {str(e.GlobalId) for e in f.by_type("IfcRoot") if e.id() <= megisto_prin}
    for e in sorted((e for e in f.by_type("IfcRoot") if e.id() > megisto_prin), key=lambda e: e.id()):
        domi = getattr(e, "RelatingStructure", None)
        kleidi = f"{e.is_a()}/{domi.GlobalId if domi is not None else e.id() - megisto_prin}"
        g = guid_apo(_NS, "ydr-orofoi", kleidi)
        if g in xrisimopoiimena:
            g = guid_apo(_NS, "ydr-orofoi", f"{kleidi}/{e.id() - megisto_prin}")
        e.GlobalId = g
        xrisimopoiimena.add(g)
    for klasi in ("IfcRelContainedInSpatialStructure", "IfcRelReferencedInSpatialStructure"):
        for r in f.by_type(klasi):
            meli = list(r.RelatedElements)
            taxinomimena = sorted(meli, key=lambda m: str(m.GlobalId))
            if meli != taxinomimena:
                r.RelatedElements = taxinomimena


def orofoi_solinon(ifc_eisodos: Path, ifc_exodos: Path, par: dict[str, Any] | None = None) -> dict[str, Any]:
    """Διαβάζει την είσοδο, γράφει το ΝΕΟ IFC και επιστρέφει την αναφορά (σύνολα ανά όροφο, ό,τι δεν κρίθηκε)."""
    p = {k: v["timi"] for k, v in parametroi_arxeiou().items()}
    p.update(par or {})
    f = ifcopenshell.open(str(ifc_eisodos))
    megisto_prin = max((e.id() for e in f), default=0)
    zz0 = zones(f)
    prin_elegxos = ektos_orofou(f, zz0, float(p["anoxi_elegxou_m"]))
    ap = anathesi(f, p)
    _statheropoiisi(f, megisto_prin)
    f.header.file_name.time_stamp = "2000-01-01T00:00:00"
    ifc_exodos.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(ifc_exodos))
    meta = ektos_orofou(f, zones(f), float(p["anoxi_elegxou_m"]))
    ana_orofo: dict[str, int] = {}
    for a in ap["allages"]:
        ana_orofo[a["se"]] = ana_orofo.get(a["se"], 0) + 1
    return {
        "ekdosi_sxhmatos": 1,
        "prosarmogeas": PROSARMOGEAS,
        "eisodos": {"onoma": ifc_eisodos.name, "sha256": sha256_arxeiou(ifc_eisodos)},
        "exodos": {"onoma": ifc_exodos.name, "sha256": sha256_arxeiou(ifc_exodos)},
        "parametroi": {k: {"timi": p[k], "pigi": v["pigi"]} for k, v in parametroi_arxeiou().items()},
        "orofoi": [
            {"onoma": zn.onoma, "global_id": str(zn.orofos.GlobalId), "ffl_m": round(zn.ffl, 4)} for zn in ap["zz"]
        ],
        "synolo": {
            "allages": len(ap["allages"]),
            "ana_orofo": dict(sorted(ana_orofo.items())),
            "den_krithike": len(ap["den_krithike"]),
            "meri_akolouthoun_gonea": ap["meri"],
            "orof_ektos_prin": len(prin_elegxos),
            "orof_ektos_meta": len(meta),
        },
        "allages": ap["allages"],
        "den_krithike": ap["den_krithike"],
        "proeidopoiiseis": meta,
    }


def grapse_anafora(anafora: dict[str, Any], fakelos: Path) -> Path:
    fakelos.mkdir(parents=True, exist_ok=True)
    q = fakelos / ARXEIO
    q.write_bytes((json.dumps(anafora, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8"))
    return q
