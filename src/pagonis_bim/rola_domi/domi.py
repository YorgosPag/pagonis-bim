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
  ΟΔΗΓΟΣ / ΑΞΟΝΑΣ, από τον πίνακα `objecttype`).

Η αναγνώριση από όνομα / θέση είναι **μόνο εφεδρική**: κάθε φορά που χρησιμοποιείται γράφεται **εύρημα** στην αναφορά
(ομαδοποίηση από θέση· ρόλος από Name· ρόλος χωρίς ObjectType του πίνακα). Μέρη χωρίς γεωμετρία μένουν όπως είναι,
με εύρημα. Ρολό που είναι ήδη σκίαστρο με μέρη δεν ξαναφτιάχνεται· δηλώνονται μόνο οι ρόλοι των μερών του (#429).
Ασαφές ρολό (όχι ακριβώς ένα κουτί, ή χωρίς κουρτίνα· π.χ. δύο ρολά που ακουμπούν) δεν αλλάζει: παράλειψη με λόγο.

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
import ifcopenshell.api.root
import ifcopenshell.geom

from ..ifc_koina import guid_apo, sha256_arxeiou
from ..rola_arthrosi.rola import (
    Rythmiseis,
    _eidi,
    bbox,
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


def arxeio_anaforas(exodos: Path) -> Path:
    """Η αναφορά γράφεται δίπλα στο νέο IFC: `<όνομα>.rola_domi.json`."""
    return exodos.with_name(exodos.name + ".rola_domi.json")


def _elegxos(eisodos: Path, exodos: Path, antikatastasi: bool, r: Rythmiseis, typos: str, onoma: str) -> None:
    r.elegxos()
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


def _objecttype(m: Any, rolos: str, r: Rythmiseis) -> str | None:
    """Το ObjectType του ρόλου: το δικό του, αν είναι ήδη στον πίνακα· αλλιώς το μοναδικό κλειδί του ρόλου (κουρτίνα →
    ΚΟΥΡΤΙΝΑ, #429)· αν ο ρόλος έχει πολλά, εκείνο που ξεκινά το Name (π.χ. «ΟΔΗΓΟΣ_2» → ΟΔΗΓΟΣ). Αλλιώς None."""
    pinakas = dict(r.objecttype)
    ot = str(getattr(m, "ObjectType", None) or "").strip()
    if pinakas.get(ot) == rolos:
        return ot
    kleidia = [k for k, v in r.objecttype if v == rolos]
    if len(kleidia) == 1:
        return kleidia[0]
    onoma = str(m.Name or "").strip()
    return next((k for k in kleidia if onoma.startswith(k)), None)


def _asafes(meri: list[Any], r: Rythmiseis) -> str | None:
    """Ο λόγος που τα μέρη δεν είναι σίγουρα ΕΝΑ ρολό (όπως στο `rola-arthrosi`)· None όταν είναι."""
    roloi = [rolos_merous(m, r)[0] for m in meri]
    koutia, kourtina = roloi.count("kouti"), roloi.count("kourtina")
    if koutia == 1 and kourtina:
        return None
    return (
        f"{koutia} κουτιά και {kourtina} μέρη κουρτίνας (θέλει ακριβώς ένα κουτί και κουρτίνα): δεν άλλαξε τίποτα·"
        f" μέρη: {_eidi(meri)}"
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
    antikatastasi: bool = False,
) -> Apotelesma:
    """Γράφει τα ρολά ως σκίαστρα-aggregate σε νέο IFC· επιστρέφει την αναφορά."""
    r = r or Rythmiseis()
    eisodos, exodos = Path(eisodos), Path(exodos)
    _elegxos(eisodos, exodos, antikatastasi, r, typos, onoma)
    f = ifcopenshell.open(str(eisodos))
    rythm = ifcopenshell.geom.settings()
    rythm.set("use-world-coords", True)
    omades, _ = omades_rolon(f, r)

    rola: list[dict[str, Any]] = []
    evrimata: list[dict[str, Any]] = []
    paraleipseis: list[dict[str, Any]] = []
    idi = 0  # ρολά που είναι ήδη σκίαστρα με μέρη: δηλώνονται μόνο οι ρόλοι των μερών
    dilothikan = 0  # μέρη που άλλαξε το PredefinedType ή το ObjectType τους

    def evrima(e: Any, eidos: str, logos: str) -> None:
        evrimata.append({"gid": e.GlobalId, "onoma": e.Name, "eidos": eidos, "logos": logos})

    def dilose_rolous(meri: list[Any]) -> list[str]:
        """Γράφει PredefinedType USERDEFINED και ObjectType σε κάθε μέρος με ρόλο· επιστρέφει τις πηγές των ρόλων."""
        nonlocal dilothikan
        piges: set[str] = set()
        for m in meri:
            rl, pigi = rolos_merous(m, r)
            if rl is None:
                evrima(m, "xoris_rolo", f"{pigi}: μένει ως έχει")
                continue
            piges.add(pigi)
            ot, palio = _objecttype(m, rl, r), str(m.ObjectType or "")
            if not pigi.startswith("ObjectType"):
                prin = f" (πριν: ObjectType «{palio}»)" if palio and ot else ""
                evrima(m, "rolos_apo_name", f"εφεδρικά: ρόλος {rl} από {pigi}{prin}")
            if ot is None:
                evrima(m, "xoris_objecttype", f"ρόλος {rl}: κανένα ObjectType του πίνακα στο Name· δεν γράφτηκε")
                continue
            userdefined = getattr(m, "PredefinedType", "USERDEFINED") == "USERDEFINED"  # κλάση χωρίς το πεδίο: εντάξει
            if userdefined and m.ObjectType == ot:
                continue
            if not userdefined:
                m.PredefinedType = "USERDEFINED"
            m.ObjectType = ot
            dilothikan += 1
        return sorted(piges)

    for g in sorted(omades, key=lambda x: x.GlobalId):
        if einai_rolo(g, r):
            idi += 1
            logos = _asafes(omades[g], r)
            if logos is None:
                dilose_rolous(omades[g])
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
            _syndese(f, meri, rolo, f"meri/{i}")
            _syndese(f, [rolo], g, "rola")
            if len(kommatia_) > 1:
                evrima(rolo, "omada_apo_thesi", f"κομμάτι {i}/{len(kommatia_)} του {g.is_a()}: ομάδα από τη θέση")
            pigi_rolon = dilose_rolous(meri)
            pt, _, _ = typos_stoixeiou(rolo)
            rola.append(
                {
                    "gid": rolo.GlobalId,
                    "onoma": rolo.Name,
                    "predefined": pt,
                    "goneas": {"gid": g.GlobalId, "klasi": g.is_a(), "onoma": g.Name},
                    "kommati": i,
                    "meri": [m.GlobalId for m in meri],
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
        },
        "synopsi": {
            "nea_rola": len(rola),
            "meri": sum(len(x["meri"]) for x in rola),
            "idi_domimena": idi,
            "meri_dilothikan": dilothikan,
            "evrimata": len(evrimata),
            "paraleipsi": len(paraleipseis),
        },
        "rola": rola,
        "evrimata": evrimata,
        "paraleipseis": paraleipseis,
    }
    return Apotelesma(exodos, anafora)
