# mypy: disallow-untyped-calls=False
"""ΚΙΝ-02-Γ (#415): ρολά ως `IfcShadingDevice` (PredefinedType SHUTTER) με `IfcRelAggregates` προς τα μέρη τους.

Κατά IFC4 / IFC4X3 (ISO 16739-1: `IfcShadingDevice`, `IfcShadingDeviceTypeEnum.SHUTTER`, `IfcRelAggregates`): ένα
σκίαστρο ανά ρολό, που συνθέτει τα μέρη του (κουτί, κουρτίνα, οδηγοί, άξονας). Έτσι η δομή του IFC λέει τι ανήκει σε
κάθε ρολό και η ανάγνωση (`rola-arthrosi`) δεν μαντεύει ομάδες από θέση ή όνομα.

Για κάθε κούφωμα (`goneis`: `IfcDoor` / `IfcWindow`) με χύμα μέρη-ρολά (#409 β, η ίδια ομαδοποίηση με το
`rola-arthrosi`: ανά συνεκτικό κομμάτι, ανοχή `anoxi_synoxis`):
* νέο `IfcShadingDevice` με PredefinedType `typos` (προεπιλογή SHUTTER), όνομα από το `onoma`, θέση σχετική με το
  κούφωμα (χωρίς δική του γεωμετρία), μέρος του κουφώματος με `IfcRelAggregates`·
* τα μέρη του κομματιού μεταφέρονται κάτω από το νέο ρολό με `IfcRelAggregates` (η γεωμετρία τους δεν αλλάζει)·
* κάθε μέρος με ρόλο παίρνει `PredefinedType` USERDEFINED και `ObjectType` τον ρόλο του (π.χ. ΚΟΥΤΙ / ΚΟΥΡΤΙΝΑ /
  ΟΔΗΓΟΣ / ΑΞΟΝΑΣ, από τον πίνακα `objecttype`)·
* κουρτίνα από πολλά μέρη (#428): νέος κόμβος `IfcShadingDevice` USERDEFINED με `ObjectType` το κλειδί του πίνακα
  `objecttype` για τον ρόλο κουρτίνα (προεπιλογή ΚΟΥΡΤΙΝΑ), χωρίς γεωμετρία, θέση σχετική με το ρολό, ανάμεσα στο ρολό
  και στα φυλλαράκια: γονέας → ρολό → κουρτίνα → φυλλαράκια (`IfcRelAggregates`). Τα φυλλαράκια παίρνουν USERDEFINED
  με `ObjectType` `fyllo_objecttype` (προεπιλογή ΦΥΛΛΑΡΑΚΙ). Η άρθρωση ROLL γράφεται μία φορά, στον κόμβο
  (`rola-arthrosi`)· κουρτίνα που είναι ήδη ένα στοιχείο δεν αποκτά κόμβο·
* το νέο ρολό παίρνει το τυπικό `Pset_ShadingDeviceCommon` (buildingSMART, #428): `ShadingDeviceType` (προεπιλογή
  MOVABLE) και, μόνο αν δοθεί, `MechanicalOperated` (μηχανοκίνητο ή όχι: δεν φαίνεται από τη γεωμετρία).

Ρολό που είναι ήδη σκίαστρο με μέρη δεν ξαναφτιάχνεται· τα μέρη του δηλώνονται όπως στα νέα (#429). Κομμάτι ή ρολό
που δεν έχει ακριβώς ένα κουτί και κουρτίνα δεν αλλάζει καθόλου και γράφεται ο λόγος στο `paraleipseis`.

Η αναγνώριση από όνομα / θέση είναι **μόνο εφεδρική**: κάθε φορά που χρησιμοποιείται γράφεται **εύρημα** στην αναφορά
(ομαδοποίηση από θέση· ρόλος από Name· ρόλος χωρίς ObjectType του πίνακα). Μέρη χωρίς γεωμετρία μένουν όπως είναι,
με εύρημα.

Έξοδος: ποτέ το ίδιο αρχείο με την είσοδο (η είσοδος μόνο διαβάζεται), ποτέ κάτω από `public`, άρνηση αν υπάρχει ήδη
έξοδος ή αναφορά (`<όνομα>.rola_domi.json`), εκτός με `antikatastasi=True`. GlobalId ντετερμινιστικά (uuid5).
"""

from __future__ import annotations

import uuid
from dataclasses import asdict
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.geom
import ifcopenshell.util.element as uel

from ..glb_arthroseis.arthroseis import KOURTINA_OBJECTTYPE, PSET
from ..ifc_koina import guid_apo, sha256_arxeiou
from ..rola_arthrosi.rola import (
    Rythmiseis,
    bbox,
    eidi_meron,
    einai_rolo,
    kommatia,
    korifes_stoixeiou,
    omades_rolon,
    rolos_merous,
    tairiazei,
    typos_stoixeiou,
)
from ..toixoi.xorismos import Apotelesma

PROSARMOGEAS = "pagonis_bim.rola_domi 1.0"
_APAGOREYMENOS_FAKELOS = "public"
_NS = uuid.UUID("7c1e9f20-4b5a-4d3e-8f61-0415c0de0415")  # ΚΙΝ-02-Γ: χώρος ονομάτων για τα GlobalId
# IfcShadingDeviceTypeEnum (IFC4 / IFC4X3)
TYPOI = ("JALOUSIE", "SHUTTER", "AWNING", "USERDEFINED", "NOTDEFINED")
# παράμετροι (ΠΑΡ-01, «χωρίς πηγή»): όνομα του νέου ρολού ({goneas} = Name του κουφώματος, {i} = αύξων αριθμός)
ONOMA = "Ρολό {goneas} {i}"
TYPOS = "SHUTTER"
# Pset_ShadingDeviceCommon (buildingSMART IFC4 / IFC4X3, #428): ShadingDeviceType από PEnum_ShadingDeviceType.
# Το ρολό είναι κινητό σκίαστρο κατά τον ορισμό του (MOVABLE)· το MechanicalOperated δεν γράφεται χωρίς τιμή
# (ΠΑΡ-01: «χωρίς πηγή», δεν ξέρουμε αν έχει μοτέρ).
PSET_KOINO = "Pset_ShadingDeviceCommon"
TYPOI_SKIASIS = ("FIXED", "MOVABLE", "OVERHANG", "SIDEFIN", "OTHER", "NOTKNOWN", "UNSET")
TYPOS_SKIASIS = "MOVABLE"
# κόμβος κουρτίνας (#428, ΠΑΡ-01 «χωρίς πηγή»): όνομα ({rolo} = Name του ρολού) και ObjectType των φυλλαρακιών
ONOMA_KOURTINAS = "Κουρτίνα {rolo}"
FYLLO_OBJECTTYPE = "ΦΥΛΛΑΡΑΚΙ"
# ρόλος → ObjectType που γράφεται (#429, ΠΑΡ-01 «χωρίς πηγή»), όταν το μέρος δεν έχει ήδη ObjectType του ρόλου του.
# Ρητά, όχι από το πλήθος ή τη σειρά των κλειδιών του πίνακα `objecttype`. Τα ακίνητα έχουν πολλά (ΟΔΗΓΟΣ, ΑΞΟΝΑΣ …):
# εκεί γράφεται το κλειδί με το οποίο αρχίζει το Name.
# KOURTINA_OBJECTTYPE: από το glb_arthroseis (#445, μία πηγή με το `--rolos-komvou` της glb-arthroseis)
KOUTI_OBJECTTYPE = "ΚΟΥΤΙ"


def arxeio_anaforas(exodos: Path) -> Path:
    """Η αναφορά γράφεται δίπλα στο νέο IFC: `<όνομα>.rola_domi.json`."""
    return exodos.with_name(exodos.name + ".rola_domi.json")


def _elegxos(
    eisodos: Path, exodos: Path, antikatastasi: bool, r: Rythmiseis, typos: str, onoma: str, typos_skiasis: str
) -> None:
    r.elegxos()
    if typos_skiasis not in TYPOI_SKIASIS:
        raise ValueError(f"typos_skiasis: «{typos_skiasis}» δεν είναι τιμή του ShadingDeviceType {list(TYPOI_SKIASIS)}")
    if typos not in TYPOI or typos in ("USERDEFINED", "NOTDEFINED"):
        raise ValueError(f"typos: «{typos}» δεν είναι τιμή του IfcShadingDeviceTypeEnum για ρολό")
    if not any(tairiazei(typos, "", k) for k in r.predefined):
        raise ValueError(f"typos «{typos}»: δεν το αναγνωρίζει το predefined {list(r.predefined)} (rola-arthrosi)")
    try:
        onoma.format(goneas="Π", i=1)
    except (KeyError, IndexError, ValueError) as e:
        raise ValueError(f"onoma: άκυρο πρότυπο «{onoma}» (επιτρέπονται {{goneas}}, {{i}})") from e
    pliris = exodos.resolve()
    if any(m.lower() == _APAGOREYMENOS_FAKELOS for m in pliris.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {pliris}")
    if eisodos.resolve() == pliris or (exodos.exists() and eisodos.samefile(exodos)):
        raise ValueError("η έξοδος πρέπει να είναι νέο αρχείο: το IFC εισόδου μόνο διαβάζεται")
    if not antikatastasi:
        for p in (exodos, arxeio_anaforas(exodos)):
            if p.exists():
                raise ValueError(f"υπάρχει ήδη: {p} (για αντικατάσταση: --force)")


def _objecttype(m: Any, rolos: str, r: Rythmiseis, rolon: dict[str, str]) -> str | None:
    """Το ObjectType του ρόλου: το δικό του, αν είναι ήδη στον πίνακα· αλλιώς το ρητό του `rolon` (#429)·
    αλλιώς (ακίνητα) το κλειδί του πίνακα με τον ίδιο ρόλο που ξεκινά το Name (π.χ. «ΟΔΗΓΟΣ_2» → ΟΔΗΓΟΣ).
    Τίποτα δεν μαντεύεται: χωρίς τέτοιο κλειδί → None."""
    ot = str(getattr(m, "ObjectType", None) or "").strip()
    if dict(r.objecttype).get(ot) == rolos:
        return ot
    if rolos in rolon:
        return rolon[rolos]
    onoma = str(m.Name or "").strip()
    return next((k for k, v in r.objecttype if v == rolos and onoma.startswith(k)), None)


def _asafes(meri: list[Any], r: Rythmiseis) -> str | None:
    """Ο λόγος που τα μέρη δεν είναι σίγουρα ΕΝΑ ρολό (ίδιο κριτήριο με το `rola-arthrosi`)· None όταν είναι (#429)."""
    roloi = [rolos_merous(m, r)[0] for m in meri]
    koutia, kourtina = roloi.count("kouti"), roloi.count("kourtina")
    if koutia == 1 and kourtina:
        return None
    return (
        f"{koutia} κουτιά και {kourtina} μέρη κουρτίνας (θέλει ακριβώς ένα κουτί και κουρτίνα): δεν άλλαξε τίποτα·"
        f" μέρη: {eidi_meron(meri)}"
    )


def _neo_rolo(f: Any, g: Any, i: int, typos: str, onoma: str) -> Any:
    rolo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcShadingDevice", name=onoma.format(goneas=g.Name, i=i))
    rolo.GlobalId = guid_apo(_NS, g.GlobalId, f"rolo/{i}")
    rolo.PredefinedType = typos
    rolo.ObjectPlacement = f.createIfcLocalPlacement(
        getattr(g, "ObjectPlacement", None),
        f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((0.0, 0.0, 0.0))),
    )
    return rolo


def _rolon(r: Rythmiseis, kourtina: str, kouti: str) -> dict[str, str]:
    """Ρόλος → ObjectType που γράφεται· κάθε τιμή πρέπει να διαβάζεται από τον πίνακα `objecttype` με τον ίδιο ρόλο."""
    rolon = {"kourtina": kourtina, "kouti": kouti}
    for rolos, ot in rolon.items():
        if dict(r.objecttype).get(ot) != rolos:
            raise ValueError(
                f"{rolos}_objecttype: «{ot}» δεν είναι κλειδί του πίνακα objecttype με ρόλο {rolos}"
                f" (όρισε --{rolos}-objecttype)"
            )
    return rolon


def _neos_komvos(f: Any, rolo: Any, ot: str, onoma: str) -> Any:
    """Κόμβος κουρτίνας: IfcShadingDevice USERDEFINED, χωρίς γεωμετρία, θέση σχετική με το ρολό (#428)."""
    k = ifcopenshell.api.root.create_entity(f, ifc_class="IfcShadingDevice", name=onoma.format(rolo=rolo.Name))
    k.GlobalId = guid_apo(_NS, rolo.GlobalId, "kourtina")
    k.PredefinedType = "USERDEFINED"
    k.ObjectType = ot
    k.ObjectPlacement = f.createIfcLocalPlacement(
        rolo.ObjectPlacement, f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((0.0, 0.0, 0.0)))
    )
    return k


def _pset_koino(f: Any, rolo: Any, typos_skiasis: str, mixaniko: bool | None) -> None:
    """Το τυπικό Pset_ShadingDeviceCommon στο ρολό (μόνο οι τιμές που ξέρουμε), με ντετερμινιστικά GlobalId."""
    idiotites: dict[str, Any] = {"ShadingDeviceType": typos_skiasis}
    if mixaniko is not None:
        idiotites["MechanicalOperated"] = mixaniko
    pset = ifcopenshell.api.pset.add_pset(f, product=rolo, name=PSET_KOINO)
    ifcopenshell.api.pset.edit_pset(f, pset=pset, properties=idiotites)
    pset.GlobalId = guid_apo(_NS, rolo.GlobalId, "pset_koino")
    for rel in getattr(pset, "DefinesOccurrence", None) or []:
        rel.GlobalId = guid_apo(_NS, rolo.GlobalId, "pset_koino/rel")


def _syndese(f: Any, meri: list[Any], goneas: Any, kleidi: str) -> None:
    """IfcRelAggregates γονέας → μέρη· μόνο μια ΝΕΑ σχέση παίρνει ντετερμινιστικό GlobalId (οι υπάρχουσες μένουν)."""
    prin = {x.id() for x in getattr(goneas, "IsDecomposedBy", None) or []}
    rel = ifcopenshell.api.aggregate.assign_object(f, products=meri, relating_object=goneas)
    if rel is not None and rel.id() not in prin:
        rel.GlobalId = guid_apo(_NS, goneas.GlobalId, kleidi)


def efarmose(
    eisodos: Path,
    exodos: Path,
    r: Rythmiseis | None = None,
    *,
    typos: str = TYPOS,
    onoma: str = ONOMA,
    typos_skiasis: str = TYPOS_SKIASIS,
    mixaniko: bool | None = None,
    onoma_kourtinas: str = ONOMA_KOURTINAS,
    fyllo_objecttype: str = FYLLO_OBJECTTYPE,
    kourtina_objecttype: str = KOURTINA_OBJECTTYPE,
    kouti_objecttype: str = KOUTI_OBJECTTYPE,
    antikatastasi: bool = False,
) -> Apotelesma:
    """Γράφει τα ρολά ως σκίαστρα-aggregate σε νέο IFC· επιστρέφει την αναφορά."""
    r = r or Rythmiseis()
    eisodos, exodos = Path(eisodos), Path(exodos)
    _elegxos(eisodos, exodos, antikatastasi, r, typos, onoma, typos_skiasis)
    rolon = _rolon(r, kourtina_objecttype, kouti_objecttype)
    try:
        onoma_kourtinas.format(rolo="Ρ")
    except (KeyError, IndexError, ValueError) as e:
        raise ValueError(f"onoma_kourtinas: άκυρο πρότυπο «{onoma_kourtinas}» (επιτρέπεται {{rolo}})") from e
    if not fyllo_objecttype.strip() or dict(r.objecttype).get(fyllo_objecttype) == "kourtina":
        raise ValueError(f"fyllo_objecttype: «{fyllo_objecttype}» κενό ή ίδιο με τον κόμβο κουρτίνας")
    f = ifcopenshell.open(str(eisodos))
    rythm = ifcopenshell.geom.settings()
    rythm.set("use-world-coords", True)
    omades, _ = omades_rolon(f, r)

    rola: list[dict[str, Any]] = []
    evrimata: list[dict[str, Any]] = []
    paraleipseis: list[dict[str, Any]] = []
    yparxonta: list[dict[str, Any]] = []  # ρολά που υπήρχαν ήδη και άλλαξαν τα μέρη τους (#429)
    idi = 0  # ρολά που είναι ήδη σκίαστρα με μέρη: δεν ξαναφτιάχνονται
    dilothikan = 0  # μέρη που άλλαξε το PredefinedType ή το ObjectType τους

    def evrima(e: Any, eidos: str, logos: str) -> None:
        evrimata.append({"gid": e.GlobalId, "onoma": e.Name, "eidos": eidos, "logos": logos})

    def dilose(m: Any, ot: str) -> None:
        nonlocal dilothikan
        userdefined = getattr(m, "PredefinedType", "USERDEFINED") == "USERDEFINED"  # κλάση χωρίς το πεδίο: εντάξει
        if userdefined and m.ObjectType == ot:
            return
        if not userdefined:
            m.PredefinedType = "USERDEFINED"
        m.ObjectType = ot
        dilothikan += 1

    def domise(rolo: Any, meri: list[Any], kleidi: str | None) -> tuple[Any, list[Any], list[str]]:
        """Κόμβος κουρτίνας και ρόλοι των μερών ενός ρολού, νέου ή υπάρχοντος (`kleidi` None: τα μέρη είναι ήδη του)."""
        roloi = {m.id(): rolos_merous(m, r) for m in meri}
        fylla = [m for m in meri if roloi[m.id()][0] == "kourtina"]
        komvos = _neos_komvos(f, rolo, rolon["kourtina"], onoma_kourtinas) if len(fylla) > 1 else None
        if komvos is not None:
            nea = [komvos] if kleidi is None else [m for m in meri if m not in fylla] + [komvos]
            _syndese(f, nea, rolo, kleidi or "kourtina/rel")
            _syndese(f, fylla, komvos, "fylla")
        elif kleidi is not None:
            _syndese(f, meri, rolo, kleidi)
        piges: set[str] = set()
        for m in meri:
            rl, pigi = roloi[m.id()]
            if rl is None:
                evrima(m, "xoris_rolo", f"{pigi}: μένει ως έχει")
                continue
            piges.add(pigi)
            # φυλλαράκι κάτω από τον κόμβο: ο ρόλος κουρτίνα είναι του κόμβου (#428)
            fyllo = komvos is not None and rl == "kourtina"
            ot, palio = fyllo_objecttype if fyllo else _objecttype(m, rl, r, rolon), str(m.ObjectType or "")
            if not pigi.startswith("ObjectType"):
                prin = f" (πριν: ObjectType «{palio}»)" if palio and ot else ""
                evrima(m, "rolos_apo_name", f"εφεδρικά: ρόλος {rl} από {pigi}{prin}")
            if ot is None:
                evrima(m, "xoris_objecttype", f"ρόλος {rl}: κανένα ObjectType του πίνακα στο Name· δεν γράφτηκε")
                continue
            dilose(m, ot)
        return komvos, fylla, sorted(piges)

    for g in sorted(omades, key=lambda x: x.GlobalId):
        if einai_rolo(g, r):
            idi += 1
            logos = _asafes(omades[g], r)
            kourtina = [m for m in omades[g] if rolos_merous(m, r)[0] == "kourtina"]
            if logos is None and len(kourtina) > 1 and any(PSET in uel.get_psets(m) for m in kourtina):
                # κόμβος πάνω από φυλλαράκια με δική τους άρθρωση θα την έγραφε δύο φορές (ROLA.ids R04)
                logos = f"φυλλαράκια με {PSET} ήδη: δεν άλλαξε τίποτα"
            if logos is None:
                prin = dilothikan
                komvos, fylla, _ = domise(g, omades[g], None)
                if dilothikan > prin or komvos is not None:
                    yparxonta.append(
                        {
                            "gid": g.GlobalId,
                            "onoma": g.Name,
                            "kourtina": None if komvos is None else {"gid": komvos.GlobalId, "fylla": len(fylla)},
                            "meri_dilothikan": dilothikan - prin,
                        }
                    )
            else:
                paraleipseis.append({"gid": g.GlobalId, "onoma": g.Name, "logos": logos})
            continue
        kor = {m.id(): korifes_stoixeiou(rythm, m) for m in omades[g]}
        me = [m for m in omades[g] if kor[m.id()] is not None]
        for m in omades[g]:
            if kor[m.id()] is None:
                evrima(m, "xoris_geometria", f"μέρος ρολού του {g.is_a()} χωρίς γεωμετρία: μένει χύμα")
        bbs = [bbox(v) for v in (kor[m.id()] for m in me) if v is not None]
        kommatia_ = kommatia(bbs, r.anoxi_synoxis)
        for i, c in enumerate(kommatia_, 1):
            meri = sorted((me[j] for j in c), key=lambda m: (m.Name or "", m.GlobalId))
            logos = _asafes(meri, r)
            if logos is not None:
                paraleipseis.append(
                    {"gid": g.GlobalId, "onoma": g.Name, "goneas": g.is_a(), "kommati": i, "logos": logos}
                )
                continue
            rolo = _neo_rolo(f, g, i, typos, onoma)
            _pset_koino(f, rolo, typos_skiasis, mixaniko)
            komvos, fylla, pigi_rolon = domise(rolo, meri, f"meri/{i}")
            _syndese(f, [rolo], g, "rola")
            if len(kommatia_) > 1:
                evrima(rolo, "omada_apo_thesi", f"κομμάτι {i}/{len(kommatia_)} του {g.is_a()}: ομάδα από τη θέση")
            pt, _, _ = typos_stoixeiou(rolo)
            rola.append(
                {
                    "gid": rolo.GlobalId,
                    "onoma": rolo.Name,
                    "predefined": pt,
                    "goneas": {"gid": g.GlobalId, "klasi": g.is_a(), "onoma": g.Name},
                    "kommati": i,
                    "meri": [m.GlobalId for m in meri],
                    "kourtina": None if komvos is None else {"gid": komvos.GlobalId, "fylla": len(fylla)},
                    "pigi_rolon": pigi_rolon,
                }
            )

    exodos.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(exodos))
    anafora: dict[str, Any] = {
        "v": 1,
        "ergaleio": f"{PROSARMOGEAS} (ΚΙΝ-02-Γ, #415)",
        "eisodos": {"arxeio": eisodos.name, "sha256": sha256_arxeiou(eisodos)},
        "exodos": {"arxeio": exodos.name, "sha256": sha256_arxeiou(exodos)},
        "rythmiseis": {
            **asdict(r),
            "predefined": list(r.predefined),
            "goneis": list(r.goneis),
            "objecttype": dict(r.objecttype),
            "typos": typos,
            "onoma": onoma,
            "typos_skiasis": typos_skiasis,
            "mixaniko": mixaniko,
            "onoma_kourtinas": onoma_kourtinas,
            "fyllo_objecttype": fyllo_objecttype,
            "kourtina_objecttype": kourtina_objecttype,
            "kouti_objecttype": kouti_objecttype,
        },
        "synopsi": {
            "nea_rola": len(rola),
            "meri": sum(len(x["meri"]) for x in rola),
            "idi_domimena": idi,
            "kombi_kourtinas": sum(x["kourtina"] is not None for x in [*rola, *yparxonta]),
            "meri_dilothikan": dilothikan,
            "evrimata": len(evrimata),
            "plithos_paraleipseon": len(paraleipseis),
        },
        "rola": rola,
        "yparxonta": yparxonta,
        "evrimata": evrimata,
        "paraleipseis": paraleipseis,
    }
    return Apotelesma(exodos, anafora)
