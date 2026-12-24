# mypy: disallow-untyped-calls=False
"""ΚΙΝ-02-Α (#406): άρθρωση τυλίγματος (`PAGONIS_Arthrosi`, JointType `ROLL`) στην κουρτίνα των ρολών, σε ΝΕΟ IFC.

Πηγή κίνησης για το pagonis-elegxoi #528 (ρολά 0 / 50 / 100 % στο 3D): το `glb-arthroseis` τη μεταφέρει στο πεδίο
`arth` των features και το `public/v3/skiastra_ifc.js` κινεί μόνο ό,τι έχει άρθρωση (Κ-099).

Για κάθε ρολό (`IfcShadingDevice` με PredefinedType στη λίστα των ρυθμίσεων) που είναι aggregate από μέρη:
* κουτί = το μέρος με όνομα που ταιριάζει στο `kouti` (ακριβώς ένα)· κουρτίνα = τα μέρη με όνομα στο `kourtina`·
  τα υπόλοιπα (οδηγοί κ.λπ.) δεν παίρνουν τίποτα και μένουν ακίνητα·
* κάθε μέρος της κουρτίνας παίρνει `PAGONIS_Arthrosi`: `JointType` ROLL, `AxisDirection` το +Z του κόσμου,
  `AxisLocation` ένα σημείο της γραμμής τυλίγματος (κέντρο της κάτω έδρας του κουτιού, από τη γεωμετρία),
  `LowerLimit` 0, `UpperLimit` η απόσταση από το κάτω άκρο της κουρτίνας ως τη γραμμή (IfcLengthMeasure, μονάδα
  του αρχείου), `DefaultValue` και `Mode` από τις ρυθμίσεις, `ParentGlobalId` το κουτί.
  Άξονας και σημείο στο τοπικό σύστημα του μέρους, όπως ορίζει το `docs/psets/PAGONIS_Arthrosi.md`.
* κόμβος κουρτίνας (#428, από το `rola-domi`): μέρος-κουρτίνα με δικά του μέρη (τα φυλλαράκια) παίρνει την
  άρθρωση **μία φορά**, στον κόμβο· η γεωμετρία (κάτω άκρο) βγαίνει από τα φυλλαράκια, που δεν παίρνουν τίποτα· το
  `glb-arthroseis` δίνει σε κάθε φυλλαράκι το `arth` του πλησιέστερου προγόνου. Σύμβαση: γονέας → ρολό → κουρτίνα
  → φυλλαράκια· μέρος με πρόγονο-ρολό σε οποιοδήποτε βάθος δεν μετριέται ως χωριστό ρολό.
#409 (β): όταν τα μέρη του ρολού είναι χύμα μέρη ενός κουφώματος (`IfcDoor` / `IfcWindow` με IfcRelAggregates προς
στοιχεία-ρολά χωρίς δικά τους μέρη), ομαδοποιούνται ανά γονέα και, μέσα σε κάθε γονέα, ανά συνεκτικό κομμάτι
(κουτιά που αγγίζονται, ανοχή `anoxi_synoxis`): ένα κομμάτι = ένα ρολό. Ο ρόλος κάθε μέρους βγαίνει από ΕΝΑΝ πίνακα
(`rolos_merous`): πρώτα `ObjectType` → ρόλος (`objecttype`), αλλιώς `Name` → ρόλος (κανονικές εκφράσεις, «χωρίς πηγή
(Name)»). Μέρος χωρίς ρόλο δεν αλλάζει και γράφεται στο `mi_efarmosimo` με τον λόγο (IDS 1.0: not applicable).

Ό,τι δεν ταιριάζει (ένα σώμα χωρίς χωριστή κουρτίνα, κανένα ή πολλά κουτιά, κουρτίνα πάνω από το κουτί, μέρος που
έχει ήδη άρθρωση, χωρίς γεωμετρία) δεν αλλάζει και γράφεται στην αναφορά με τον λόγο: τίποτα δεν μαντεύεται.

Κάθε κριτήριο και τιμή είναι παράμετρος (ΠΑΡ-01, «χωρίς πηγή»: δεν υπάρχει κανονισμός για τα ονόματα των μερών ή
για την αρχική θέση του ρολού). Έξοδος: ποτέ το ίδιο αρχείο με την είσοδο, ποτέ κάτω από `public`, άρνηση αν
υπάρχει ήδη έξοδος ή αναφορά (`<όνομα>.rola_arthrosi.json`), εκτός με `antikatastasi=True`. Η είσοδος μόνο διαβάζεται.
GlobalId ντετερμινιστικά (uuid5 από το GlobalId του μέρους): ίδια είσοδος → ίδιο αποτέλεσμα.
"""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import ifcopenshell.util.unit as uun
import numpy as np

from ..glb_arthroseis.arthroseis import PSET
from ..ifc_koina import guid_apo, sha256_arxeiou
from ..toixoi.xorismos import Apotelesma

_geom: Any = ifcopenshell.geom  # τα stubs δεν ξέρουν το .geometry.verts (όπως στο koufomata.prosthiki)

PROSARMOGEAS = "pagonis_bim.rola_arthrosi 1.0"
_APAGOREYMENOS_FAKELOS = "public"
_ANOXI_M = 1e-6  # ανοχή γεωμετρίας (όχι σχεδιαστική τιμή)
_NS = uuid.UUID("5d2b7a4e-3c61-4f0e-9a8b-0406c0de0406")  # ΚΙΝ-02-Α: χώρος ονομάτων για τα GlobalId
_AKINITO = "χωρίς πηγή κίνησης: μένει ακίνητο"
_PIGI_NAME = "χωρίς πηγή (Name)"


ROLOI = ("kouti", "kourtina", "akinito")


@dataclass(frozen=True)
class Rythmiseis:
    """Παράμετροι (ΠΑΡ-01), όλες «χωρίς πηγή»· αλλάζουν από το αρχείο ρυθμίσεων του έργου (JSON) ή το CLI."""

    # PredefinedType του IfcShadingDevice που είναι ρολό (IfcShadingDeviceTypeEnum)
    predefined: tuple[str, ...] = ("SHUTTER",)
    # κανονική έκφραση στο Name: μέρη της κουρτίνας (φυλλαράκια και τελευταίο φυλλαράκι)
    kourtina: str = r"^(ΤΕΛΕΥΤΑΙΟ_)?ΦΥΛΛΑΡΑΚΙ"
    # κανονική έκφραση στο Name: το κουτί του ρολού (η γραμμή τυλίγματος είναι η κάτω έδρα του)
    kouti: str = r"^ΚΟΥΤΙ"
    # κανονική έκφραση στο Name: μέρη που μένουν ακίνητα (οδηγοί, άξονας, τυλιγμένο ρολό μέσα στο κουτί)
    akinito: str = r"^(ΟΔΗΓΟΣ|ΑΞΟΝΑΣ|ΡΟΛΟ)"
    # ObjectType → ρόλος (προηγείται του Name)· ρόλοι: kouti, kourtina, akinito
    objecttype: tuple[tuple[str, str], ...] = (
        ("ΚΟΥΤΙ", "kouti"),
        ("ΚΟΥΡΤΙΝΑ", "kourtina"),
        ("ΟΔΗΓΟΣ", "akinito"),
        ("ΑΞΟΝΑΣ", "akinito"),
        ("ΡΟΛΟ", "akinito"),
    )
    # κλάσεις κουφώματος των οποίων τα χύμα μέρη-ρολά ομαδοποιούνται σε ρολά (#409 β)
    goneis: tuple[str, ...] = ("IfcDoor", "IfcWindow")
    # ανοχή (μ.) για να θεωρηθούν δύο μέρη συνεχόμενα (κουτιά που αγγίζονται)
    anoxi_synoxis: float = 0.005
    # αποθηκευμένη κατάσταση (DefaultValue, 0..1): 0 = όπως είναι σχεδιασμένη η κουρτίνα, 1 = όλη τυλιγμένη
    proepilogi: float = 0.0
    # Mode του PAGONIS_Arthrosi
    leitourgia: str = "TYLIGMA"
    pigi: str = field(default="χωρίς πηγή")

    def elegxos(self) -> None:
        if not 0.0 <= self.proepilogi <= 1.0:
            raise ValueError(f"proepilogi εκτός [0, 1]: {self.proepilogi}")
        if not 0.0 <= self.anoxi_synoxis <= 0.5:
            raise ValueError(f"anoxi_synoxis εκτός [0, 0,5] μ.: {self.anoxi_synoxis}")
        agnostoi = {v for _, v in self.objecttype} - set(ROLOI)
        if agnostoi:
            raise ValueError(f"objecttype: άγνωστοι ρόλοι {sorted(agnostoi)} (επιτρέπονται {list(ROLOI)})")
        if not self.predefined or not self.leitourgia:
            raise ValueError("predefined και leitourgia δεν μπορεί να είναι κενά")
        for x in self.predefined:
            k_pt, anw_katw, k_ot = x.partition(":")
            if anw_katw and (k_pt != "USERDEFINED" or not k_ot.strip()):
                raise ValueError(f"predefined: «{x}» δεν ισχύει (ObjectType μόνο ως USERDEFINED:<ObjectType>)")
        for onoma in ("kourtina", "kouti", "akinito"):
            try:
                re.compile(getattr(self, onoma))
            except re.error as e:
                raise ValueError(f"{onoma}: άκυρη κανονική έκφραση ({e})") from e


def fortose_rythmiseis(p: Path | None, **allages: Any) -> Rythmiseis:
    """Προεπιλογές ← αρχείο ρυθμίσεων (JSON, προαιρετικό) ← ορίσματα CLI (όσα δεν είναι None)."""
    d: dict[str, Any] = {}
    if p is not None:
        d = dict(json.loads(Path(p).read_text(encoding="utf-8")))
        agnosta = set(d) - {f.name for f in fields(Rythmiseis)} - {"pigi"}
        if agnosta:
            raise ValueError(f"άγνωστα κλειδιά στις ρυθμίσεις: {sorted(agnosta)}")
    d.update({k: v for k, v in allages.items() if v is not None})
    for k in ("predefined", "goneis"):
        if k in d:
            d[k] = tuple(str(x) for x in d[k])
    if "objecttype" in d:
        ot = d["objecttype"]
        d["objecttype"] = tuple((str(k), str(v)) for k, v in (ot.items() if isinstance(ot, dict) else ot))
    r = Rythmiseis(**d)
    r.elegxos()
    return r


def arxeio_anaforas(exodos: Path) -> Path:
    """Η αναφορά γράφεται δίπλα στο νέο IFC: `<όνομα>.rola_arthrosi.json`."""
    return exodos.with_name(exodos.name + ".rola_arthrosi.json")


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


def _korifes(rythm: Any, e: Any) -> np.ndarray[Any, Any] | None:
    """Κορυφές σε μέτρα, συντεταγμένες κόσμου (Z πάνω)· None χωρίς γεωμετρία."""
    if getattr(e, "Representation", None) is None:
        return None
    try:
        v = _geom.create_shape(rythm, e).geometry.verts
    except RuntimeError:
        return None
    return np.asarray(v, dtype=np.float64).reshape(-1, 3) if v else None


def _guid(vasi: str, kleidi: str) -> str:
    return guid_apo(_NS, vasi, kleidi)


def typos_stoixeiou(e: Any) -> tuple[str, str, str]:
    """(PredefinedType, ObjectType, πηγή του PredefinedType). Κενό / NOTDEFINED στο στοιχείο → από τον τύπο του
    (IfcShadingDeviceType), όπως ορίζει το IFC4 για το PredefinedType του στοιχείου (#414).

    Το ObjectType έχει τιμή μόνο με USERDEFINED: του στοιχείου ή, αν λείπει, το ElementType του USERDEFINED τύπου
    του (#419)."""
    pt, pigi = str(getattr(e, "PredefinedType", None) or ""), "στοιχείο"
    t = uel.get_type(e)
    tpt = str(getattr(t, "PredefinedType", None) or "")
    if pt in ("", "NOTDEFINED") and tpt not in ("", "NOTDEFINED"):
        pt, pigi = tpt, "τύπος"
    if pt != "USERDEFINED":
        return pt, "", pigi
    ot = str(getattr(e, "ObjectType", None) or "") if pigi == "στοιχείο" else ""
    if not ot and tpt == "USERDEFINED":
        ot = str(getattr(t, "ElementType", None) or "")
    return pt, ot, pigi


def _eidos(e: Any) -> str:
    """Ο τύπος για την αναφορά: `SHUTTER` ή `USERDEFINED:ROLLERSHUTTER`· κενό όταν δεν υπάρχει."""
    pt, ot, _ = typos_stoixeiou(e)
    return f"{pt}:{ot}" if ot else pt


def _eidos_kai_pigi(stoixeia: list[Any]) -> dict[str, str]:
    """`predefined` και `predefined_apo` της αναφοράς· όταν τα στοιχεία διαφέρουν, όλες οι τιμές με κόμμα."""
    return {
        "predefined": ", ".join(sorted({_eidos(e) for e in stoixeia})),
        "predefined_apo": ", ".join(sorted({typos_stoixeiou(e)[2] for e in stoixeia})),
    }


def _tairiazei(pt: str, ot: str, kanonas: str) -> bool:
    """`SHUTTER` → PredefinedType· `USERDEFINED:ROLLERSHUTTER` → PredefinedType και ObjectType (#414)."""
    k_pt, _, k_ot = kanonas.partition(":")
    return pt == k_pt and (not k_ot or ot == k_ot)


def _einai_rolo(e: Any, r: Rythmiseis) -> bool:
    if not e.is_a("IfcShadingDevice"):
        return False
    pt, ot, _ = typos_stoixeiou(e)
    return any(_tairiazei(pt, ot, k) for k in r.predefined)


def _real_lista(f: Any, onoma: str, v: Any) -> Any:
    return f.create_entity(
        "IfcPropertyListValue", Name=onoma, ListValues=[f.create_entity("IfcReal", float(x)) for x in v]
    )


def _mia(f: Any, onoma: str, v: Any, tp: str) -> Any:
    return f.create_entity("IfcPropertySingleValue", Name=onoma, NominalValue=f.create_entity(tp, v))


def _grapse_pset(f: Any, meros: Any, kouti: Any, simeio: Any, katefthynsi: Any, pano: float, r: Rythmiseis) -> None:
    idiotites = [
        _mia(f, "JointType", "ROLL", "IfcLabel"),
        _real_lista(f, "AxisLocation", simeio),
        _real_lista(f, "AxisDirection", katefthynsi),
        _mia(f, "LowerLimit", 0.0, "IfcLengthMeasure"),
        _mia(f, "UpperLimit", float(pano), "IfcLengthMeasure"),
        _mia(f, "DefaultValue", float(r.proepilogi), "IfcNormalisedRatioMeasure"),
        _mia(f, "Mode", r.leitourgia, "IfcLabel"),
        _mia(f, "ParentGlobalId", kouti.GlobalId, "IfcIdentifier"),
    ]
    pset = f.create_entity("IfcPropertySet", GlobalId=_guid(meros.GlobalId, "pset"), Name=PSET, HasProperties=idiotites)
    f.create_entity(
        "IfcRelDefinesByProperties",
        GlobalId=_guid(meros.GlobalId, "rel"),
        RelatedObjects=[meros],
        RelatingPropertyDefinition=pset,
    )


def rolos_merous(m: Any, r: Rythmiseis) -> tuple[str | None, str]:
    """Ο ΕΝΑΣ πίνακας ρόλων: (ρόλος ή None, πηγή / λόγος). Πρώτα `ObjectType` → ρόλος, αλλιώς `Name` → ρόλος."""
    ot = str(getattr(m, "ObjectType", None) or "").strip()
    for k, v in r.objecttype:
        if ot == k:
            return v, f"ObjectType «{ot}»"
    onoma = m.Name or ""
    for v, rx in (("kouti", r.kouti), ("kourtina", r.kourtina), ("akinito", r.akinito)):
        if re.search(rx, onoma):
            return v, _PIGI_NAME
    return None, f"κανένας ρόλος (ObjectType «{ot}», Name «{onoma}»)"


def _bb(v: np.ndarray[Any, Any]) -> np.ndarray[Any, Any]:
    return np.concatenate([v.min(0), v.max(0)])


def kommatia(bbs: list[np.ndarray[Any, Any]], anoxi: float) -> list[list[int]]:
    """Συνεκτικά κομμάτια (δείκτες) από κουτιά [x0,y0,z0,x1,y1,z1] που αγγίζονται με ανοχή· σταθερή σειρά."""
    gon = list(range(len(bbs)))

    def riza(i: int) -> int:
        while gon[i] != i:
            gon[i] = gon[gon[i]]
            i = gon[i]
        return i

    for i in range(len(bbs)):
        for j in range(i + 1, len(bbs)):
            a, b = bbs[i], bbs[j]
            if np.all(a[:3] <= b[3:] + anoxi) and np.all(b[:3] <= a[3:] + anoxi):
                gon[riza(i)] = riza(j)
    om: dict[int, list[int]] = {}
    for i in range(len(bbs)):
        om.setdefault(riza(i), []).append(i)
    return sorted(om.values(), key=lambda c: tuple(np.min([bbs[i][:3] for i in c], axis=0)))


def _progonos_rolo(e: Any, r: Rythmiseis) -> bool:
    """Κάποιος πρόγονος (IfcRelAggregates προς τα πάνω) είναι ρολό."""
    x = uel.get_aggregate(e)
    while x is not None:
        if _einai_rolo(x, r):
            return True
        x = uel.get_aggregate(x)
    return False


def _omades(f: Any, r: Rythmiseis) -> tuple[dict[Any, list[Any]], list[Any]]:
    """Ρολά-aggregate (ρολό → άμεσα μέρη, κάθε κλάσης, σε σταθερή σειρά) και ρολά ενός σώματος (χωρίς μέρη).

    Ρολό είναι κάθε στοιχείο-ρολό (`_einai_rolo`) που δεν είναι το ίδιο μέρος άλλου ρολού· ο γονέας του μπορεί να
    είναι οτιδήποτε άλλο (όροφος, IfcElementAssembly κ.λπ.). Έτσι κάθε ρολό μετριέται μία φορά και ποτέ δεν χάνεται.
    """
    omades: dict[Any, list[Any]] = {}
    ena: list[Any] = []
    for e in f.by_type("IfcShadingDevice"):
        if not _einai_rolo(e, r):
            continue
        g = uel.get_aggregate(e)
        if _progonos_rolo(e, r):
            continue  # μέρος άλλου ρολού (και μέσα σε κόμβο κουρτίνας, #428): μετριέται μέσα σε εκείνο
        meri = sorted(uel.get_parts(e) or [], key=lambda m: (m.Name or "", m.GlobalId))
        if meri:
            omades[e] = meri
        elif g is not None and any(g.is_a(k) for k in r.goneis):
            omades.setdefault(g, []).append(e)  # χύμα μέρος ρολού κουφώματος (#409 β): ομάδα ανά γονέα
        else:
            ena.append(e)
    for meri in omades.values():
        meri.sort(key=lambda m: (m.Name or "", m.GlobalId))
    return omades, ena


def _eidi(meri: list[Any]) -> str:
    """Κλάση/τύπος των μερών για τον λόγο της παράλειψης, π.χ. «IfcBuildingElementProxy ×2, IfcShadingDevice»."""
    plithos: dict[str, int] = {}
    for m in meri:
        t = _eidos(m)
        k = m.is_a() + (f"/{t}" if t else "")
        plithos[k] = plithos.get(k, 0) + 1
    return ", ".join(k + (f" ×{n}" if n > 1 else "") for k, n in sorted(plithos.items()))


def efarmose(eisodos: Path, exodos: Path, r: Rythmiseis | None = None, *, antikatastasi: bool = False) -> Apotelesma:
    """Γράφει `PAGONIS_Arthrosi` ROLL στις κουρτίνες των ρολών, σε νέο IFC· επιστρέφει την αναφορά."""
    r = r or Rythmiseis()
    r.elegxos()
    eisodos, exodos = Path(eisodos), Path(exodos)
    _elegxos_exodou(eisodos, exodos, antikatastasi)
    f = ifcopenshell.open(str(eisodos))
    k = float(uun.calculate_unit_scale(f))  # μονάδα μήκους του αρχείου → μέτρα
    rythm = _geom.settings()
    rythm.set("use-world-coords", True)
    omades, ena = _omades(f, r)
    kor: dict[int, np.ndarray[Any, Any] | None] = {}

    def korifes(e: Any) -> np.ndarray[Any, Any] | None:
        if e.id() not in kor:
            kor[e.id()] = _korifes(rythm, e)
        return kor[e.id()]

    paraleipseis: list[dict[str, Any]] = [
        {"gid": e.GlobalId, "onoma": e.Name, "logos": "ρολό ενός σώματος, χωρίς χωριστή κουρτίνα"} for e in ena
    ]
    rola: list[dict[str, Any]] = []
    mi_efarmosimo: list[dict[str, Any]] = []

    def para(kl: dict[str, Any], logos: str) -> None:
        paraleipseis.append({**kl, "logos": logos})

    # κάθε ομάδα → ένα ή περισσότερα ρολά: (κλειδί αναφοράς, μέρη)
    ergasies: list[tuple[dict[str, Any], list[Any]]] = []
    xoris_kommati = 0  # γονείς που όλα τα μέρη-ρολά τους είναι χωρίς γεωμετρία (μετρούν ως ένα ρολό σε παράλειψη)
    for g in sorted(omades, key=lambda x: x.GlobalId):
        kl: dict[str, Any] = {"gid": g.GlobalId, "onoma": g.Name}
        if _einai_rolo(g, r):
            ergasies.append(({**kl, **_eidos_kai_pigi([g])}, omades[g]))
            continue
        # #409 (β): χύμα μέρη κουφώματος → ένα ρολό ανά συνεκτικό κομμάτι
        me = [m for m in omades[g] if korifes(m) is not None]
        xoris = [m for m in omades[g] if korifes(m) is None]
        if xoris:
            para(
                {**kl, "goneas": g.is_a()},
                f"μέρη ρολού χωρίς γεωμετρία: {', '.join(sorted(m.Name or '' for m in xoris))}",
            )
        if not me:
            xoris_kommati += 1
            continue
        bbs = [_bb(v) for v in (korifes(m) for m in me) if v is not None]
        for i, c in enumerate(kommatia(bbs, r.anoxi_synoxis), 1):
            meri_k = sorted((me[j] for j in c), key=lambda m: (m.Name or "", m.GlobalId))
            ergasies.append(({**kl, "goneas": g.is_a(), "kommati": i, **_eidos_kai_pigi(meri_k)}, meri_k))

    for kl, meri in ergasies:
        roloi = {m.id(): rolos_merous(m, r) for m in meri}
        for m in meri:
            rl, logos = roloi[m.id()]
            if rl is None:
                mi_efarmosimo.append(
                    {
                        "gid": m.GlobalId,
                        "onoma": m.Name,
                        "rolo": kl["gid"],
                        **({"kommati": kl["kommati"]} if "kommati" in kl else {}),
                        "logos": logos,
                    }
                )
        koutia = [m for m in meri if roloi[m.id()][0] == "kouti"]
        kourtina = [m for m in meri if roloi[m.id()][0] == "kourtina"]
        if len(koutia) != 1:
            para(kl, f"{len(koutia)} κουτιά (θέλει ακριβώς ένα· κριτήριο «{r.kouti}»)· μέρη: {_eidi(meri)}")
            continue
        if not kourtina:
            para(kl, f"χωρίς μέρη κουρτίνας (κριτήριο «{r.kourtina}»)· μέρη: {_eidi(meri)}")
            continue
        # κόμβος κουρτίνας (#428): η άρθρωση μία φορά στον κόμβο, η γεωμετρία από τα φυλλαράκια του
        fylla = {m.id(): sorted(uel.get_parts(m) or [], key=lambda x: (x.Name or "", x.GlobalId)) for m in kourtina}
        exoun = [x.Name for m in kourtina for x in [m, *fylla[m.id()]] if PSET in uel.get_psets(x)]
        if exoun:
            para(kl, f"μέρη με {PSET} ήδη: {', '.join(sorted(set(exoun)))} (δεν αντικαθίστανται)")
            continue
        kouti = koutia[0]
        vk = korifes(kouti)
        vs = [korifes(x) for m in kourtina for x in (fylla[m.id()] or [m])]
        if vk is None or any(v is None for v in vs):
            para(kl, "κουτί ή μέρος της κουρτίνας χωρίς γεωμετρία")
            continue
        z_grammi = float(vk[:, 2].min())
        z_kato = float(min(float(v[:, 2].min()) for v in vs if v is not None))
        diadromi_m = z_grammi - z_kato
        if diadromi_m <= _ANOXI_M:
            para(kl, "η κουρτίνα δεν είναι κάτω από το κουτί")
            continue
        grammi_m = np.array([*((vk[:, :2].min(0) + vk[:, :2].max(0)) / 2.0), z_grammi])
        for m in kourtina:
            M = np.array(upl.get_local_placement(m.ObjectPlacement), dtype=float)  # μονάδα του αρχείου
            inv = np.linalg.inv(M)
            simeio = (inv @ np.array([*(grammi_m / k), 1.0]))[:3]
            kat = inv[:3, :3] @ np.array([0.0, 0.0, 1.0])
            kat = kat / np.linalg.norm(kat)
            _grapse_pset(
                f,
                m,
                kouti,
                [round(float(x), 6) for x in simeio],
                [round(float(x), 9) for x in kat],
                round(diadromi_m / k, 6),
                r,
            )
        rola.append(
            {
                **kl,
                "kouti": kouti.GlobalId,
                "kourtina": [m.GlobalId for m in kourtina],
                **(
                    {"fyllarakia": {m.GlobalId: [x.GlobalId for x in fylla[m.id()]] for m in kourtina if fylla[m.id()]}}
                    if any(fylla.values())
                    else {}
                ),
                "akinita": [
                    {"gid": m.GlobalId, "onoma": m.Name, "logos": f"{_AKINITO}· ρόλος από {roloi[m.id()][1]}"}
                    for m in meri
                    if roloi[m.id()][0] == "akinito"
                ],
                "pigi_rolon": sorted({roloi[m.id()][1] for m in meri if roloi[m.id()][0] is not None}),
                "diadromi_m": round(diadromi_m, 6),
            }
        )

    exodos.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(exodos))
    anafora: dict[str, Any] = {
        "v": 1,
        "ergaleio": f"{PROSARMOGEAS} (ΚΙΝ-02-Α, #406)",
        "eisodos": {"arxeio": eisodos.name, "sha256": sha256_arxeiou(eisodos)},
        "exodos": {"arxeio": exodos.name, "sha256": sha256_arxeiou(exodos)},
        "rythmiseis": {
            **asdict(r),
            "predefined": list(r.predefined),
            "goneis": list(r.goneis),
            "objecttype": dict(r.objecttype),
        },
        "synopsi": {
            "rola": len(ergasies) + len(ena) + xoris_kommati,
            "me_arthrosi": len(rola),
            "meri_kourtinas": sum(len(x["kourtina"]) for x in rola),
            "paraleipsi": len(paraleipseis),
            "mi_efarmosimo": len(mi_efarmosimo),
        },
        "rola": rola,
        "paraleipseis": paraleipseis,
        "mi_efarmosimo": mi_efarmosimo,
    }
    return Apotelesma(exodos, anafora)
