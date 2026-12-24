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
from dataclasses import asdict, dataclass, field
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
_AKINITO = "χωρίς πηγή κίνησης: δεν ταιριάζει ούτε στο κουτί ούτε στην κουρτίνα, μένει ακίνητο"


@dataclass(frozen=True)
class Rythmiseis:
    """Παράμετροι (ΠΑΡ-01), όλες «χωρίς πηγή»· αλλάζουν από το αρχείο ρυθμίσεων του έργου (JSON) ή το CLI."""

    # PredefinedType του IfcShadingDevice που είναι ρολό (IfcShadingDeviceTypeEnum)
    predefined: tuple[str, ...] = ("SHUTTER",)
    # κανονική έκφραση στο Name: μέρη της κουρτίνας (φυλλαράκια και τελευταίο φυλλαράκι)
    kourtina: str = r"^(ΤΕΛΕΥΤΑΙΟ_)?ΦΥΛΛΑΡΑΚΙ"
    # κανονική έκφραση στο Name: το κουτί του ρολού (η γραμμή τυλίγματος είναι η κάτω έδρα του)
    kouti: str = r"^ΚΟΥΤΙ"
    # αποθηκευμένη κατάσταση (DefaultValue, 0..1): 0 = όπως είναι σχεδιασμένη η κουρτίνα, 1 = όλη τυλιγμένη
    proepilogi: float = 0.0
    # Mode του PAGONIS_Arthrosi
    leitourgia: str = "TYLIGMA"
    pigi: str = field(default="χωρίς πηγή")

    def elegxos(self) -> None:
        if not 0.0 <= self.proepilogi <= 1.0:
            raise ValueError(f"proepilogi εκτός [0, 1]: {self.proepilogi}")
        if not self.predefined or not self.leitourgia:
            raise ValueError("predefined και leitourgia δεν μπορεί να είναι κενά")
        for onoma in ("kourtina", "kouti"):
            try:
                re.compile(getattr(self, onoma))
            except re.error as e:
                raise ValueError(f"{onoma}: άκυρη κανονική έκφραση ({e})") from e


def fortose_rythmiseis(p: Path | None, **allages: Any) -> Rythmiseis:
    """Προεπιλογές ← αρχείο ρυθμίσεων (JSON, προαιρετικό) ← ορίσματα CLI (όσα δεν είναι None)."""
    d: dict[str, Any] = {}
    if p is not None:
        d = dict(json.loads(Path(p).read_text(encoding="utf-8")))
        agnosta = set(d) - {"predefined", "kourtina", "kouti", "proepilogi", "leitourgia"}
        if agnosta:
            raise ValueError(f"άγνωστα κλειδιά στις ρυθμίσεις: {sorted(agnosta)}")
    d.update({k: v for k, v in allages.items() if v is not None})
    if "predefined" in d:
        d["predefined"] = tuple(str(x) for x in d["predefined"])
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


def _einai_rolo(e: Any, r: Rythmiseis) -> bool:
    return bool(e.is_a("IfcShadingDevice") and str(getattr(e, "PredefinedType", None) or "") in r.predefined)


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
        if g is not None and _einai_rolo(g, r):
            continue  # μέρος άλλου ρολού: μετριέται μέσα σε εκείνο
        meri = sorted(uel.get_parts(e) or [], key=lambda m: (m.Name or "", m.GlobalId))
        if meri:
            omades[e] = meri
        else:
            ena.append(e)
    return omades, ena


def _eidi(meri: list[Any]) -> str:
    """Κλάση/τύπος των μερών για τον λόγο της παράλειψης, π.χ. «IfcBuildingElementProxy ×2, IfcShadingDevice»."""
    plithos: dict[str, int] = {}
    for m in meri:
        t = getattr(m, "PredefinedType", None)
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
    re_kourtina, re_kouti = re.compile(r.kourtina), re.compile(r.kouti)
    omades, ena = _omades(f, r)

    paraleipseis: list[dict[str, Any]] = [
        {"gid": e.GlobalId, "onoma": e.Name, "logos": "ρολό ενός σώματος, χωρίς χωριστή κουρτίνα"} for e in ena
    ]
    rola: list[dict[str, Any]] = []

    def para(g: Any, logos: str) -> None:
        paraleipseis.append({"gid": g.GlobalId, "onoma": g.Name, "logos": logos})

    for g in sorted(omades, key=lambda x: x.GlobalId):
        meri = omades[g]
        koutia = [m for m in meri if re_kouti.search(m.Name or "")]
        kourtina = [m for m in meri if re_kourtina.search(m.Name or "") and m not in koutia]
        if len(koutia) != 1:
            para(g, f"{len(koutia)} κουτιά (θέλει ακριβώς ένα· κριτήριο «{r.kouti}»)· μέρη: {_eidi(meri)}")
            continue
        if not kourtina:
            para(g, f"χωρίς μέρη κουρτίνας (κριτήριο «{r.kourtina}»)· μέρη: {_eidi(meri)}")
            continue
        exoun = [m.Name for m in kourtina if PSET in uel.get_psets(m)]
        if exoun:
            para(g, f"μέρη με {PSET} ήδη: {', '.join(sorted(set(exoun)))} (δεν αντικαθίστανται)")
            continue
        kouti = koutia[0]
        vk = _korifes(rythm, kouti)
        vs = [_korifes(rythm, m) for m in kourtina]
        if vk is None or any(v is None for v in vs):
            para(g, "κουτί ή μέρος της κουρτίνας χωρίς γεωμετρία")
            continue
        z_grammi = float(vk[:, 2].min())
        z_kato = float(min(float(v[:, 2].min()) for v in vs if v is not None))
        diadromi_m = z_grammi - z_kato
        if diadromi_m <= _ANOXI_M:
            para(g, "η κουρτίνα δεν είναι κάτω από το κουτί")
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
                "gid": g.GlobalId,
                "onoma": g.Name,
                "kouti": kouti.GlobalId,
                "kourtina": [m.GlobalId for m in kourtina],
                "akinita": [
                    {"gid": m.GlobalId, "onoma": m.Name, "logos": _AKINITO}
                    for m in meri
                    if m is not kouti and m not in kourtina
                ],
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
        "rythmiseis": {**asdict(r), "predefined": list(r.predefined)},
        "synopsi": {
            "rola": len(omades) + len(ena),
            "me_arthrosi": len(rola),
            "meri_kourtinas": sum(len(x["kourtina"]) for x in rola),
            "paraleipsi": len(paraleipseis),
        },
        "rola": rola,
        "paraleipseis": paraleipseis,
    }
    return Apotelesma(exodos, anafora)
