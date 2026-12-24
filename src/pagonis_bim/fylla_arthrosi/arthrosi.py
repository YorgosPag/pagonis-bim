# mypy: disallow-untyped-calls=False
"""ΚΙΝ-01-Β (#427): άξονας άρθρωσης κάθε ανοιγόμενου φύλλου στο `PAGONIS_Arthrosi`, σε ΝΕΟ IFC (Κ-099).

Πηγή μόνο το IFC, όπως ορίζει το IFC 4.3 για το κούφωμα (όχι βοηθητική γεωμετρία μεντεσέδων):
* πλαίσιο = ObjectPlacement του IfcDoor / IfcWindow: x κατά το πλάτος, +Y η φορά ανοίγματος, z πάνω·
* τρόπος λειτουργίας: πόρτα → `OperationType` (IfcDoorTypeOperationEnum) του στοιχείου ή του τύπου· παράθυρο →
  `Pset_WindowPanelProperties.OperationType` του φύλλου ή των IfcPlate (τζαμιών) μέσα στην έκτασή του, αλλιώς, σε
  μονόφυλλο, ο τρόπος του παραθύρου (IfcWindowPanelProperties του τύπου κ.λπ., όπως στο `glb-arthroseis`).
Ο πίνακας τρόπων είναι ίδιος με το `PROTYPA_POREIAS` του `public/v3/arthroseis.js` του pagonis-elegxoi: `x0` = άξονας
κατακόρυφος στο αριστερό άκρο (κοιτώντας προς +Y), `x1` στο δεξί, `xm` στη μέση· `z0` / `z1` / `zm` οριζόντιος κάτω /
πάνω / στη μέση. Θετικές μοίρες = το φύλλο πάει προς +Y. Η θέση του άξονα βγαίνει από την έκταση του ΦΥΛΛΟΥ μέσα στο
πλαίσιο του κουφώματος (σε δίφυλλο, `x0` → το αριστερό φύλλο, `x1` → το δεξί).

Γράφεται στο IfcMember του φύλλου (`fyllo`: κανονική έκφραση στο Name): `JointType` REVOLUTE, `AxisLocation` /
`AxisDirection` στο τοπικό σύστημα του φύλλου (μονάδα του αρχείου), όρια σε μονάδα γωνίας του έργου, `DefaultValue`,
`Mode` και `ParentGlobalId` = το κούφωμα. Ανοιγόμενο-ανακλινόμενο: δύο αρθρώσεις (λίστες,
docs/psets/PAGONIS_Arthrosi.md).
Ό,τι δεν ταιριάζει (χωρίς τρόπο, ολίσθηση, ασυνεπής αριθμός φύλλων, ήδη `PAGONIS_Arthrosi`, χωρίς γεωμετρία) δεν
αλλάζει και γράφεται στην αναφορά με τον λόγο: τίποτα δεν μαντεύεται.

Έξοδος: ποτέ το ίδιο αρχείο με την είσοδο, ποτέ κάτω από `public`, άρνηση αν υπάρχει ήδη έξοδος ή αναφορά
(`<όνομα>.fylla_arthrosi.json`), εκτός με `antikatastasi=True`. GlobalId ντετερμινιστικά (uuid5).
"""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import ifcopenshell.util.unit as uun
import numpy as np

from ..glb_arthroseis.arthroseis import FYLLO, PSET, _goneas_koufoma, _kanoniko, _leitourgies, moires_ana_monada
from ..ifc_koina import guid_apo, sha256_arxeiou
from ..plegma import plegmata
from ..toixoi.xorismos import Apotelesma

PROSARMOGEAS = "pagonis_bim.fylla_arthrosi 1.0"
_APAGOREYMENOS_FAKELOS = "public"
_NS = uuid.UUID("2e7f4b19-8c35-4d6a-a1f0-0427c0de0427")  # ΚΙΝ-01-Β: χώρος ονομάτων για τα GlobalId

# Τρόπος λειτουργίας → [(θέση άξονα, είδος μοιρών, πρόσημο, Mode)]· ίδιος πίνακας με το PROTYPA_POREIAS
# (arthroseis.js). Είδος μοιρών → παράμετρος του Rythmiseis. Πρόσημο −1: προς −Y (δεύτερη κατεύθυνση / αντίθετο φύλλο).
_A, _K = "ANOIGMA", "ANAKLISI"
PINAKAS: dict[str, list[tuple[str, str, int, str]]] = {
    "SINGLE_SWING_LEFT": [("x0", "portas", 1, _A)],
    "SINGLE_SWING_RIGHT": [("x1", "portas", 1, _A)],
    "DOUBLE_SWING_LEFT": [("x0", "portas", 1, _A), ("x0", "portas", -1, _A)],
    "DOUBLE_SWING_RIGHT": [("x1", "portas", 1, _A), ("x1", "portas", -1, _A)],
    "DOUBLE_PANEL_SINGLE_SWING": [("x0", "portas", 1, _A), ("x1", "portas", 1, _A)],
    "DOUBLE_PANEL_DOUBLE_SWING": [("x0", "portas", 1, _A), ("x1", "portas", 1, _A)],
    "DOUBLE_PANEL_SINGLE_SWING_OPPOSITE_LEFT": [("x0", "portas", 1, _A), ("x1", "portas", -1, _A)],
    "DOUBLE_PANEL_SINGLE_SWING_OPPOSITE_RIGHT": [("x0", "portas", -1, _A), ("x1", "portas", 1, _A)],
    "DOUBLE_DOOR_SINGLE_SWING": [("x0", "portas", 1, _A), ("x1", "portas", 1, _A)],
    "DOUBLE_DOOR_DOUBLE_SWING": [("x0", "portas", 1, _A), ("x1", "portas", 1, _A)],
    "DOUBLE_DOOR_SINGLE_SWING_OPPOSITE_LEFT": [("x0", "portas", 1, _A), ("x1", "portas", -1, _A)],
    "DOUBLE_DOOR_SINGLE_SWING_OPPOSITE_RIGHT": [("x0", "portas", -1, _A), ("x1", "portas", 1, _A)],
    "SWING_FIXED_LEFT": [("x0", "portas", 1, _A)],
    "SWING_FIXED_RIGHT": [("x1", "portas", 1, _A)],
    "SIDEHUNGLEFTHAND": [("x0", "parathyrou", 1, _A)],
    "SIDEHUNGRIGHTHAND": [("x1", "parathyrou", 1, _A)],
    "TILTANDTURNLEFTHAND": [("x0", "parathyrou", 1, _A), ("z0", "anaklisis", 1, _K)],
    "TILTANDTURNRIGHTHAND": [("x1", "parathyrou", 1, _A), ("z0", "anaklisis", 1, _K)],
    "TOPHUNG": [("z1", "tophung", 1, _A)],
    "BOTTOMHUNG": [("z0", "anaklisis", 1, _K)],
    "PIVOTHORIZONTAL": [("zm", "pivot", 1, _A)],
    "PIVOTVERTICAL": [("xm", "pivot", 1, _A)],
}
# Πρόσημο ώστε θετική γωνία γύρω από τον άξονα (+z για x*, +x για z*) να φέρνει το φύλλο προς +Y:
# sign((άξονας × μοχλός) · y), μοχλός = από τον άξονα προς το φύλλο (όπως το `proshmoProsFora` του arthroseis.js).
_PROSIMO = {"x0": 1, "x1": -1, "xm": 1, "z0": -1, "z1": 1, "zm": -1}


@dataclass(frozen=True)
class Rythmiseis:
    """Παράμετροι (ΠΑΡ-01), όλες «χωρίς πηγή» (ίδιες προεπιλογές με το arthroseis.js)· αλλάζουν από το αρχείο
    ρυθμίσεων του έργου (JSON) ή το CLI. Μοίρες ανοίγματος: τα όρια κανονισμού / κατασκευαστή είναι έλεγχος."""

    # κανονική έκφραση στο Name των IfcMember που είναι ανοιγόμενα φύλλα
    fyllo: str = FYLLO
    moires_portas: float = 90.0
    moires_parathyrou: float = 90.0
    # ανάκλιση (TILTANDTURN*, BOTTOMHUNG)
    moires_anaklisis: float = 12.0
    moires_tophung: float = 30.0
    moires_pivot: float = 90.0
    # ανοχή (μ.) κατά το πλάτος για να ανήκει ένα IfcPlate (τζάμι) σε φύλλο
    anoxi_fyllou: float = 0.02
    # αποθηκευμένη κατάσταση (DefaultValue, 0..1): 0 = κλειστό
    proepilogi: float = 0.0
    pigi: str = field(default="χωρίς πηγή")

    def moires(self, eidos: str) -> float:
        return float(getattr(self, "moires_" + eidos))

    def elegxos(self) -> None:
        for eidos in ("portas", "parathyrou", "anaklisis", "tophung", "pivot"):
            v = self.moires(eidos)
            if not 0.0 < v <= 180.0:
                raise ValueError(f"moires_{eidos} εκτός (0, 180]: {v}")
        if not 0.0 <= self.anoxi_fyllou <= 0.2:
            raise ValueError(f"anoxi_fyllou εκτός [0, 0,2] μ.: {self.anoxi_fyllou}")
        if not 0.0 <= self.proepilogi <= 1.0:
            raise ValueError(f"proepilogi εκτός [0, 1]: {self.proepilogi}")
        try:
            re.compile(self.fyllo)
        except re.error as e:
            raise ValueError(f"fyllo: άκυρη κανονική έκφραση ({e})") from e


def fortose_rythmiseis(p: Path | None, **allages: Any) -> Rythmiseis:
    """Προεπιλογές ← αρχείο ρυθμίσεων (JSON, προαιρετικό) ← ορίσματα CLI (όσα δεν είναι None)."""
    d: dict[str, Any] = {}
    if p is not None:
        d = dict(json.loads(Path(p).read_text(encoding="utf-8")))
        agnosta = set(d) - {f.name for f in fields(Rythmiseis)}
        if agnosta:
            raise ValueError(f"άγνωστα κλειδιά στις ρυθμίσεις: {sorted(agnosta)}")
    d.update({k: v for k, v in allages.items() if v is not None})
    r = Rythmiseis(**d)
    r.elegxos()
    return r


def arxeio_anaforas(exodos: Path) -> Path:
    """Η αναφορά γράφεται δίπλα στο νέο IFC: `<όνομα>.fylla_arthrosi.json`."""
    return exodos.with_name(exodos.name + ".fylla_arthrosi.json")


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


def _guid(vasi: str, kleidi: str) -> str:
    return guid_apo(_NS, vasi, kleidi)


def _pinakas_si(e: Any, kl: float) -> np.ndarray[Any, Any]:
    """Πίνακας τοποθέτησης σε μέτρα (χωρίς τοποθέτηση: ο κόσμος)."""
    if getattr(e, "ObjectPlacement", None) is None:
        return np.eye(4)
    m = np.array(upl.get_local_placement(e.ObjectPlacement), dtype=float)
    m[:3, 3] *= kl
    return m


def _op_pset(o: Any) -> str | None:
    op = (uel.get_psets(o).get("Pset_WindowPanelProperties") or {}).get("OperationType")
    # P_ENUMERATEDVALUE ⇒ λίστα από το get_psets· IfcLabel ⇒ κείμενο
    return _kanoniko(op[0] if isinstance(op, list | tuple) and op else op)


@dataclass
class _Fyllo:
    e: Any
    xmin: float
    xmax: float
    ymesi: float
    zmin: float
    zmax: float


def _ektasi(e: Any, v: np.ndarray[Any, Any], inv_par: np.ndarray[Any, Any]) -> _Fyllo:
    t = (inv_par @ np.c_[v, np.ones(len(v))].T).T[:, :3]
    return _Fyllo(
        e,
        float(t[:, 0].min()),
        float(t[:, 0].max()),
        (float(t[:, 1].min()) + float(t[:, 1].max())) / 2,
        float(t[:, 2].min()),
        float(t[:, 2].max()),
    )


def _arthroseis_fyllou(
    fy: _Fyllo, eggrafes: list[tuple[str, str, int, str]], r: Rythmiseis
) -> list[tuple[np.ndarray[Any, Any], np.ndarray[Any, Any], float, float, str]]:
    """(σημείο, διεύθυνση) στο τοπικό του κουφώματος (μέτρα), κάτω / άνω όριο σε μοίρες, Mode· οι εγγραφές με ίδια
    θέση άξονα (διπλής κατεύθυνσης) γίνονται μία άρθρωση με όρια και προς τις δύο πλευρές."""
    omades: dict[str, list[tuple[float, str]]] = {}
    for mesa, eidos, pros, mode in eggrafes:
        omades.setdefault(mesa, []).append((r.moires(eidos) * pros * _PROSIMO[mesa], mode))
    res = []
    for mesa, times in omades.items():
        x = {"x0": fy.xmin, "x1": fy.xmax}.get(mesa, (fy.xmin + fy.xmax) / 2)
        z = {"z0": fy.zmin, "z1": fy.zmax}.get(mesa, (fy.zmin + fy.zmax) / 2)
        if mesa.startswith("x"):
            simeio, kat = np.array([x, fy.ymesi, fy.zmin]), np.array([0.0, 0.0, 1.0])
        else:
            simeio, kat = np.array([fy.xmin, fy.ymesi, z]), np.array([1.0, 0.0, 0.0])
        gonies = [g for g, _ in times]
        res.append((simeio, kat, min(0.0, *gonies), max(0.0, *gonies), times[0][1]))
    return res


def _mia(f: Any, onoma: str, v: Any, tp: str) -> Any:
    return f.create_entity("IfcPropertySingleValue", Name=onoma, NominalValue=f.create_entity(tp, v))


def _lista(f: Any, onoma: str, v: list[Any], tp: str) -> Any:
    if len(v) == 1:
        return _mia(f, onoma, v[0], tp)
    return f.create_entity("IfcPropertyListValue", Name=onoma, ListValues=[f.create_entity(tp, x) for x in v])


def _triades(f: Any, onoma: str, v: list[list[float]]) -> Any:
    return f.create_entity(
        "IfcPropertyListValue",
        Name=onoma,
        ListValues=[f.create_entity("IfcReal", round(float(x), 9) + 0.0) for t in v for x in t],
    )


def _grapse_pset(f: Any, fyllo: Any, goneas: Any, arth: list[dict[str, Any]], r: Rythmiseis) -> None:
    idiotites = [
        _lista(f, "JointType", ["REVOLUTE"] * len(arth), "IfcLabel"),
        _triades(f, "AxisLocation", [a["simeio"] for a in arth]),
        _triades(f, "AxisDirection", [a["kat"] for a in arth]),
        _lista(f, "LowerLimit", [a["kato"] for a in arth], "IfcPlaneAngleMeasure"),
        _lista(f, "UpperLimit", [a["pano"] for a in arth], "IfcPlaneAngleMeasure"),
        _mia(f, "DefaultValue", float(r.proepilogi), "IfcNormalisedRatioMeasure"),
        _lista(f, "Mode", [a["mode"] for a in arth], "IfcLabel"),
        _mia(f, "ParentGlobalId", goneas.GlobalId, "IfcIdentifier"),
    ]
    pset = f.create_entity("IfcPropertySet", GlobalId=_guid(fyllo.GlobalId, "pset"), Name=PSET, HasProperties=idiotites)
    f.create_entity(
        "IfcRelDefinesByProperties",
        GlobalId=_guid(fyllo.GlobalId, "rel"),
        RelatedObjects=[fyllo],
        RelatingPropertyDefinition=pset,
    )


def _ana_fyllo(
    k: Any, fylla: list[_Fyllo], plakes: list[tuple[Any, float]], r: Rythmiseis
) -> tuple[list[list[tuple[str, str, int, str]] | None], list[str | None], str | None]:
    """Οι εγγραφές του πίνακα ανά φύλλο (τα φύλλα ταξινομημένα κατά x) και ο τρόπος λειτουργίας τους· ή λόγος."""
    if k.is_a("IfcDoor"):
        ops = _leitourgies(k)
        op = ops[0] if ops else None
        if op is None:
            return [], [], "πόρτα χωρίς OperationType"
        if op not in PINAKAS:
            return [], [], f"OperationType {op}: όχι περιστροφή (π.χ. ολίσθηση) ή άγνωστο"
        eg = PINAKAS[op]
        theseis = {x[0] for x in eg}
        if len(fylla) == 1 and not {"x0", "x1"} <= theseis:
            return [eg], [op], None
        aristera = [x for x in eg if x[0] == "x0"]
        dexia = [x for x in eg if x[0] == "x1"]
        if len(fylla) == 2 and aristera and dexia and len(aristera) + len(dexia) == len(eg):
            return [aristera, dexia], [op, op], None
        return [], [], f"OperationType {op} δεν ταιριάζει με {len(fylla)} ανοιγόμενα φύλλα"
    # παράθυρο: ανά φύλλο
    res: list[list[tuple[str, str, int, str]] | None] = []
    ops_: list[str | None] = []
    for fy in fylla:
        op = _op_pset(fy.e)
        if op is None:
            mesa = {
                o
                for p, xc in plakes
                if fy.xmin - r.anoxi_fyllou <= xc <= fy.xmax + r.anoxi_fyllou and (o := _op_pset(p))
            }
            if len(mesa) > 1:
                op = "+".join(sorted(mesa))
            elif mesa:
                op = next(iter(mesa))
        if op is None and len(fylla) == 1:
            ops = _leitourgies(k)
            op = next((x for x in ops if x in PINAKAS), ops[0] if ops else None)
        ops_.append(op)
        res.append(PINAKAS.get(op) if op else None)
    return res, ops_, None


def efarmose(eisodos: Path, exodos: Path, r: Rythmiseis | None = None, *, antikatastasi: bool = False) -> Apotelesma:
    """Γράφει `PAGONIS_Arthrosi` στα ανοιγόμενα φύλλα των κουφωμάτων, σε νέο IFC· επιστρέφει την αναφορά."""
    r = r or Rythmiseis()
    r.elegxos()
    eisodos, exodos = Path(eisodos), Path(exodos)
    _elegxos_exodou(eisodos, exodos, antikatastasi)
    f = ifcopenshell.open(str(eisodos))
    kl = float(uun.calculate_unit_scale(f))  # μονάδα μήκους του αρχείου → μέτρα
    g = moires_ana_monada(f)  # μονάδα γωνίας του έργου → μοίρες
    re_fyllo = re.compile(r.fyllo)

    ana_gonea: dict[int, tuple[Any, list[Any]]] = {}
    meli_ola: list[Any] = sorted(f.by_type("IfcMember"), key=lambda e: str(e.GlobalId))
    for m in meli_ola:
        if re_fyllo.search(str(m.Name or "")) and (gon := _goneas_koufoma(m)) is not None:
            ana_gonea.setdefault(gon.id(), (gon, []))[1].append(m)
    plakes_ana = {
        gid: [p for p in uel.get_decomposition(gon) if p.is_a("IfcPlate")] for gid, (gon, _) in ana_gonea.items()
    }
    pl = plegmata(
        f, [*(m for _, ms in ana_gonea.values() for m in ms), *(p for v in plakes_ana.values() for p in v)], nimata=1
    )

    koufomata: list[dict[str, Any]] = []
    for gid in sorted(ana_gonea, key=lambda i: ana_gonea[i][0].GlobalId):
        gon, meli = ana_gonea[gid]
        gr: dict[str, Any] = {"gid": gon.GlobalId, "klasi": gon.is_a(), "onoma": gon.Name, "fylla": []}
        koufomata.append(gr)
        if getattr(gon, "ObjectPlacement", None) is None:
            gr["logos"] = "κούφωμα χωρίς ObjectPlacement (χωρίς πλαίσιο)"
            continue
        m_par = _pinakas_si(gon, kl)
        inv_par = np.linalg.inv(m_par)
        fylla = sorted(
            (_ektasi(m, pl[m.id()][0], inv_par) for m in meli if m.id() in pl), key=lambda x: (x.xmin + x.xmax) / 2
        )
        xoris = [m for m in meli if m.id() not in pl]
        for m in xoris:
            gr["fylla"].append({"gid": m.GlobalId, "onoma": m.Name, "logos": "χωρίς γεωμετρία"})
        plakes = []
        for p in plakes_ana[gid]:
            if p.id() in pl:
                t = _ektasi(p, pl[p.id()][0], inv_par)
                plakes.append((p, (t.xmin + t.xmax) / 2))
        eggrafes, ops, logos = _ana_fyllo(gon, fylla, plakes, r)
        if logos:
            gr["logos"] = logos
            for fy in fylla:
                gr["fylla"].append({"gid": fy.e.GlobalId, "onoma": fy.e.Name, "logos": logos})
            continue
        for fy, eg, op in zip(fylla, eggrafes, ops, strict=True):
            gf: dict[str, Any] = {"gid": fy.e.GlobalId, "onoma": fy.e.Name, "leitourgia": op}
            gr["fylla"].append(gf)
            if PSET in uel.get_psets(fy.e, psets_only=True):
                gf["logos"] = f"έχει ήδη {PSET}: δεν αλλάζει"
                continue
            if not eg:
                gf["logos"] = f"τρόπος λειτουργίας {op}: όχι περιστροφή ή άγνωστος" if op else "χωρίς τρόπο λειτουργίας"
                continue
            m_f = _pinakas_si(fy.e, kl)
            pros_fyllo = np.linalg.inv(m_f) @ m_par
            arth = []
            for simeio, kat, kato, pano, mode in _arthroseis_fyllou(fy, eg, r):
                s = (pros_fyllo @ np.append(simeio, 1.0))[:3] / kl
                d = pros_fyllo[:3, :3] @ kat
                arth.append(
                    {
                        "simeio": [round(float(x), 9) + 0.0 for x in s],
                        "kat": [round(float(x), 9) + 0.0 for x in d / np.linalg.norm(d)],
                        "kato": kato / g,
                        "pano": pano / g,
                        "moires": [kato, pano],
                        "mode": mode,
                    }
                )
            _grapse_pset(f, fy.e, gon, arth, r)
            gf["arthroseis"] = [{k: a[k] for k in ("simeio", "kat", "moires", "mode")} for a in arth]

    exodos.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(exodos))
    fylla_ola = [x for gr in koufomata for x in gr["fylla"]]
    anafora: dict[str, Any] = {
        "v": 1,
        "ergaleio": f"{PROSARMOGEAS} (ΚΙΝ-01-Β, #427)",
        "eisodos": {"arxeio": eisodos.name, "sha256": sha256_arxeiou(eisodos)},
        "exodos": {"arxeio": exodos.name, "sha256": sha256_arxeiou(exodos)},
        "rythmiseis": asdict(r),
        "synopsi": {
            "koufomata": len(koufomata),
            "fylla": len(fylla_ola),
            "me_arthrosi": sum(1 for x in fylla_ola if "arthroseis" in x),
            "paraleipsi": sum(1 for x in fylla_ola if "logos" in x),
        },
        "koufomata": koufomata,
    }
    return Apotelesma(exodos, anafora)
