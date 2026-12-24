# mypy: disallow-untyped-calls=False
"""ΦΩΤ-ΧΩΝ-01 (#106) βήμα 4: διόρθωση χωνευτών φωτιστικών σε ΝΕΟ IFC (οπή, θήκη σκυροδέτησης).

Για κάθε χωνευτό ``IfcLightFixture`` κάτω από πλάκα που η διάγνωση (``fotistika.xoneuta``) βρίσκει χωρίς εσοχή ή
χωρίς θήκη, σε ΑΝΤΙΓΡΑΦΟ του IFC, όπως ένα «void-based family» του Revit / ArchiCAD:

* ``IfcOpeningElement`` (``OPENING``) + ``IfcRelVoidsElement`` στην πλάκα: η πλάκα χάνει όγκο·
* θήκη ``IfcJunctionBox`` (``POWER``) με γεωμετρία ``SweptSolid``, ``IfcRelFillsElement`` στην οπή,
  ``IfcRelContainedInSpatialStructure`` στον όροφο του φωτιστικού και Pset ``Pagonis_XwneytoThiki`` με τις τιμές
  που χρησιμοποιήθηκαν (ΠΑΡ-01).

Η θέση: αν υπάρχει ήδη εσοχή, η θήκη παίρνει το κουτί της· αν υπάρχει ήδη θήκη, η οπή παίρνει το κουτί της· αλλιώς
το αποτύπωμα του φωτιστικού (+ ``perithorio_m`` γύρω γύρω) από την κάτω παρειά της πλάκας ως ``vathos_m``. Νέα
θήκη που δεν χωρά στο πάχος με την επικάλυψη → παράκαμψη ``den_xwraei``· νέα θήκη που μπαίνει μέσα σε ``IfcBeam``
→ παράκαμψη ``sygkrousi_dokari``. Οι έλεγχοι γίνονται πριν από κάθε αλλαγή, όποια κι αν είναι η πηγή της θέσης.

GlobalId ντετερμινιστικά (uuid5 από το GlobalId του φωτιστικού): ίδια είσοδος → ίδιο αποτέλεσμα, και η δεύτερη
εκτέλεση πάνω στο νέο IFC δεν προσθέτει τίποτα. Έξοδος όπως στο ``kagkela.diorthosi``: ποτέ το ίδιο αρχείο με την
είσοδο, ποτέ κάτω από ``public``, άρνηση αν υπάρχει ήδη έξοδος ή αναφορά (``<όνομα>.xoneuta_diorthosi.json``),
εκτός με ``antikatastasi=True``.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import ifcopenshell.util.representation as urep
import ifcopenshell.util.unit as uun
import numpy as np

from ..toixoi.xorismos import Apotelesma, _guid, _sha
from .xoneuta import ANOXI_M, ANOXI_SYGKROUSIS_M, EPIKALYPSI_M, Kouti, _dokaria, _koutia, exagogi

PROSARMOGEAS = "pagonis_bim.fotistika.xoneuta_diorthosi 1.0"
PSET = "Pagonis_XwneytoThiki"
# Βάθος νέας θήκης από την κάτω παρειά της πλάκας, χωρίς πηγή (ΠΑΡ-01· αλλάζει με --vathos-m)
VATHOS_M = 0.10
# Περιθώριο οπής / θήκης γύρω από το αποτύπωμα του φωτιστικού, χωρίς πηγή (ΠΑΡ-01· --perithorio-m)
PERITHORIO_M = 0.01
# Η οπή ξεκινά τόσο κάτω από την κάτω παρειά για καθαρή αφαίρεση όγκου (ανοχή γεωμετρίας, όχι σχεδιαστική τιμή)
_YPERVASI_M = 0.001
_APAGOREYMENOS_FAKELOS = "public"
_PROS_DIORTHOSI = ("xoris_esoxi", "me_esoxi")


def arxeio_anaforas(exodos: Path) -> Path:
    """Η αναφορά γράφεται δίπλα στο νέο IFC: ``<όνομα>.xoneuta_diorthosi.json``."""
    return exodos.with_name(exodos.name + ".xoneuta_diorthosi.json")


def _elegxos_exodou(eisodos: Path, exodos: Path, antikatastasi: bool) -> None:
    pliris = exodos.resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in pliris.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {pliris}")
    if eisodos.resolve() == pliris or (exodos.exists() and eisodos.samefile(exodos)):
        raise ValueError("η έξοδος πρέπει να είναι νέο αρχείο: το IFC εισόδου μόνο διαβάζεται")
    if not antikatastasi:
        for p in (exodos, arxeio_anaforas(exodos)):
            if p.exists():
                raise ValueError(f"υπάρχει ήδη: {p} (για αντικατάσταση: --force)")


class _Grafeas:
    """Νέες οντότητες σε μονάδες αρχείου· η γεωμετρία σε συντεταγμένες κόσμου."""

    def __init__(self, f: Any) -> None:
        self.f = f
        self.kl = float(uun.calculate_unit_scale(f, "LENGTHUNIT"))  # μονάδα αρχείου → μ.
        self.soma = urep.get_context(f, "Model", "Body", "MODEL_VIEW") or urep.get_context(f, "Model", "Body")
        if self.soma is None:
            raise ValueError("το IFC δεν έχει πλαίσιο γεωμετρίας Model / Body")

    def _u(self, x_m: float) -> float:
        return float(x_m) / self.kl

    def topothetisi(self, sxetika: Any = None) -> Any:
        """Τοποθέτηση με συνολικό μετασχηματισμό την ταυτότητα· με ``sxetika`` (π.χ. της πλάκας) δένεται σε αυτήν
        (PlacementRelTo) με τον αντίστροφό της, ώστε η γεωμετρία να μένει σε συντεταγμένες κόσμου."""
        f = self.f
        if sxetika is None:
            return f.create_entity(
                "IfcLocalPlacement", RelativePlacement=f.create_entity(
                    "IfcAxis2Placement3D", Location=f.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0))
                )
            )  # fmt: skip
        an = np.linalg.inv(np.asarray(upl.get_local_placement(sxetika), dtype=float))
        return f.create_entity(
            "IfcLocalPlacement",
            PlacementRelTo=sxetika,
            RelativePlacement=f.create_entity(
                "IfcAxis2Placement3D",
                Location=f.create_entity("IfcCartesianPoint", Coordinates=tuple(float(v) for v in an[:3, 3])),
                Axis=f.create_entity("IfcDirection", DirectionRatios=tuple(float(v) for v in an[:3, 2])),
                RefDirection=f.create_entity("IfcDirection", DirectionRatios=tuple(float(v) for v in an[:3, 0])),
            ),
        )

    def kouti(self, k: Kouti) -> Any:
        f = self.f
        (x0, y0, z0), (x1, y1, z1) = k[0], k[1]
        profil = f.create_entity(
            "IfcRectangleProfileDef",
            ProfileType="AREA",
            Position=f.create_entity(
                "IfcAxis2Placement2D",
                Location=f.create_entity(
                    "IfcCartesianPoint", Coordinates=(self._u((x0 + x1) / 2), self._u((y0 + y1) / 2))
                ),
            ),
            XDim=self._u(x1 - x0),
            YDim=self._u(y1 - y0),
        )
        stereo = f.create_entity(
            "IfcExtrudedAreaSolid",
            SweptArea=profil,
            Position=f.create_entity(
                "IfcAxis2Placement3D",
                Location=f.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, self._u(z0))),
            ),
            ExtrudedDirection=f.create_entity("IfcDirection", DirectionRatios=(0.0, 0.0, 1.0)),
            Depth=self._u(z1 - z0),
        )
        sr = f.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=self.soma,
            RepresentationIdentifier="Body",
            RepresentationType="SweptSolid",
            Items=[stereo],
        )
        return f.create_entity("IfcProductDefinitionShape", Representations=[sr])


def _m(x: float) -> float:
    return round(float(x), 4)


def _kouti_json(k: Kouti) -> list[float]:
    return [_m(v) for v in (*k[0], *k[1])]


def _pset(f: Any, fot: Any, thiki: Any, times: dict[str, float]) -> None:
    ps = f.create_entity(
        "IfcPropertySet",
        GlobalId=_guid(fot.GlobalId, "xwn/thiki/pset"),
        Name=PSET,
        HasProperties=[
            f.create_entity("IfcPropertySingleValue", Name=k, NominalValue=f.create_entity("IfcLengthMeasure", v))
            for k, v in times.items()
        ],
    )
    f.create_entity(
        "IfcRelDefinesByProperties",
        GlobalId=_guid(fot.GlobalId, "xwn/thiki/pset/rel"),
        RelatedObjects=[thiki],
        RelatingPropertyDefinition=ps,
    )


def diorthosi(
    eisodos: Path,
    exodos: Path,
    vathos_m: float = VATHOS_M,
    perithorio_m: float = PERITHORIO_M,
    epikalypsi_m: float = EPIKALYPSI_M,
    antikatastasi: bool = False,
    anoxi_sygkrousis_m: float = ANOXI_SYGKROUSIS_M,
) -> Apotelesma:
    """Διαβάζει το IFC (μόνο ανάγνωση), προσθέτει οπές και θήκες όπου λείπουν και γράφει ΝΕΟ αρχείο."""
    eisodos, exodos = Path(eisodos), Path(exodos)
    if not eisodos.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {eisodos}")
    _elegxos_exodou(eisodos, exodos, antikatastasi)
    if vathos_m <= 0:
        raise ValueError(f"το βάθος θήκης πρέπει να είναι > 0 μ. (δόθηκε {vathos_m})")
    if perithorio_m < 0 or epikalypsi_m < 0:
        raise ValueError(f"περιθώριο / επικάλυψη < 0 (δόθηκαν {perithorio_m}, {epikalypsi_m})")
    diagnosi = exagogi(eisodos, epikalypsi_m=epikalypsi_m).dedomena
    f = ifcopenshell.open(str(eisodos))
    g_f = _Grafeas(f)
    grammes = [g for g in diagnosi["fotistika"] if g["katastasi"] in _PROS_DIORTHOSI]
    stoixeia = {g["global_id"]: f.by_guid(g["global_id"]) for g in grammes}
    for g in grammes:
        for kleidi in ("esoxi", "thiki"):
            if g[kleidi]:
                stoixeia[g[kleidi]] = f.by_guid(g[kleidi])
        stoixeia[g["foreas"]["global_id"]] = f.by_guid(g["foreas"]["global_id"])
    dokaria_el: list[Any] = sorted(f.by_type("IfcBeam"), key=lambda e: str(e.GlobalId))
    koutia = _koutia(f, [*stoixeia.values(), *dokaria_el])
    dokaria = [(d, koutia[d.id()]) for d in dokaria_el if d.id() in koutia]
    lista: list[dict[str, Any]] = []
    aities: dict[str, int] = defaultdict(int)
    opes = thikes = 0
    for g in grammes:
        fot, plaka = stoixeia[g["global_id"]], stoixeia[g["foreas"]["global_id"]]
        esoxi = stoixeia[g["esoxi"]] if g["esoxi"] else None
        thiki = stoixeia[g["thiki"]] if g["thiki"] else None
        kf, kp = koutia[fot.id()], koutia[plaka.id()]
        kato = float(kp[0][2])
        grammi: dict[str, Any] = {"global_id": g["global_id"], "onoma": g["onoma"], "orofos": g["orofos"]}
        grammi |= {"foreas": plaka.GlobalId, "opi": None, "thiki": None, "kouti_m": None, "aitia": None}
        grammi["dokaria"] = []
        if esoxi is not None and esoxi.id() in koutia:
            k = koutia[esoxi.id()]
            k = (np.array([k[0][0], k[0][1], max(k[0][2], kato)]), k[1])
        elif thiki is not None and thiki.id() in koutia:
            k = koutia[thiki.id()]
        else:
            d = np.array([perithorio_m, perithorio_m, 0.0])
            k = (np.array([*kf[0][:2], kato]) - d, np.array([*kf[1][:2], kato + vathos_m]) + d)
        grammi["kouti_m"] = _kouti_json(k)
        aitia = None
        if thiki is None:  # νέα θήκη: έλεγχοι πριν από κάθε αλλαγή, όποια κι αν είναι η πηγή της θέσης
            if float(k[1][2]) - kato > g["foreas"]["paxos_m"] - epikalypsi_m + ANOXI_M:
                aitia = "den_xwraei"
            elif sygkrouseis := _dokaria(k, dokaria, anoxi_sygkrousis_m):
                aitia = "sygkrousi_dokari"
                grammi["dokaria"] = [str(x.GlobalId) for x in sygkrouseis]
        if aitia is not None:
            grammi |= {"energeia": "paraleipsi", "aitia": aitia}
            aities[aitia] += 1
            lista.append(grammi)
            continue
        if esoxi is None:
            esoxi = f.create_entity(
                "IfcOpeningElement",
                GlobalId=_guid(fot.GlobalId, "xwn/opi"),
                Name=f"ΟΠΗ_{fot.Name or fot.GlobalId}",
                ObjectPlacement=g_f.topothetisi(plaka.ObjectPlacement),
                Representation=g_f.kouti((np.array([*k[0][:2], k[0][2] - _YPERVASI_M]), k[1])),
                PredefinedType="OPENING",
            )
            f.create_entity(
                "IfcRelVoidsElement",
                GlobalId=_guid(fot.GlobalId, "xwn/opi/rel"),
                RelatingBuildingElement=plaka,
                RelatedOpeningElement=esoxi,
            )
            grammi["opi"] = esoxi.GlobalId
            opes += 1
        if thiki is None:
            thiki = f.create_entity(
                "IfcJunctionBox",
                GlobalId=_guid(fot.GlobalId, "xwn/thiki"),
                Name=f"ΘΗΚΗ_{fot.Name or fot.GlobalId}",
                ObjectPlacement=g_f.topothetisi(),
                Representation=g_f.kouti(k),
                PredefinedType="POWER",
            )
            orofos = uel.get_container(fot) or uel.get_container(plaka)
            if orofos is not None:
                f.create_entity(
                    "IfcRelContainedInSpatialStructure",
                    GlobalId=_guid(fot.GlobalId, "xwn/thiki/orofos"),
                    RelatedElements=[thiki],
                    RelatingStructure=orofos,
                )
            _pset(
                f,
                fot,
                thiki,
                {"VathosM": _m(k[1][2] - kato), "PerithorioM": _m(perithorio_m), "EpikalypsiM": _m(epikalypsi_m)},
            )
            thikes += 1
            grammi["thiki"] = thiki.GlobalId
        if esoxi.is_a("IfcOpeningElement") and not any(r.RelatingOpeningElement == esoxi for r in thiki.FillsVoids):
            f.create_entity(
                "IfcRelFillsElement",
                GlobalId=_guid(fot.GlobalId, "xwn/thiki/gemisma"),
                RelatingOpeningElement=esoxi,
                RelatedBuildingElement=thiki,
            )
        grammi["energeia"] = (
            "opi_kai_thiki" if grammi["opi"] and grammi["thiki"] else ("opi" if grammi["opi"] else "thiki")
        )
        lista.append(grammi)
    exodos.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(exodos))
    lista.sort(key=lambda x: (str(x["orofos"]), str(x["onoma"]), x["global_id"]))
    anafora: dict[str, Any] = {
        "prosarmogeas": PROSARMOGEAS,
        "eisodos": {"arxeio": eisodos.name, "sha256": _sha(eisodos)},
        "exodos": {"arxeio": exodos.name, "sha256": _sha(exodos)},
        "parametroi": {
            "vathos_m": vathos_m,
            "perithorio_m": perithorio_m,
            "epikalypsi_m": epikalypsi_m,
            "anoxi_sygkrousis_m": anoxi_sygkrousis_m,
            "pigi": "vathos / perithorio: χωρίς πηγή· epikalypsi: EN 1992-1-1 §4.4.1 (XC4/S4)",
        },
        "synopsi": {
            "fotistika": len(diagnosi["fotistika"]),
            "pros_diorthosi": len(grammes),
            "opes": opes,
            "thikes": thikes,
            "paraleipsi": dict(sorted(aities.items())),
        },
        "fotistika": lista,
    }
    return Apotelesma(arxeio=exodos, anafora=anafora)
