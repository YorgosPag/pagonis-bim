"""ΚΙΝ-01-Α (#338): `operationType`, `plaisio`, `arth` στα features των GLB, από το IFC (Κ-099, ADR-0014).

Για κάθε feature με `gid` (μόνο string· οι σύνθετοι όγκοι με λίστα gid αγνοούνται) που είναι πόρτα, παράθυρο ή
IfcShadingDevice ή έχει το σύνολο `PAGONIS_Arthrosi`:
- `operationType` = ΚΕΙΜΕΝΟ: IfcDoor / IfcDoorType `OperationType` ή, για παράθυρο, το `OperationType` του πρώτου
  IfcWindowPanelProperties του τύπου· λείπει ⇒ δεν γράφεται (τίποτα δεν μαντεύεται).
- `plaisio` = αρχή και άξονες x / y / z του ObjectPlacement σε συντεταγμένες κόσμου του 3D (Y πάνω: (x,y,z)→(x,z,−y)),
  μέτρα, + `platos` / `ypsos` (OverallWidth / OverallHeight) όταν υπάρχουν.
- `fora` = [x, y, z] (ΚΙΝ-03, #413): στα ανοιγόμενα φύλλα (IfcMember «ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ…»), το +Y του ObjectPlacement του
  γονέα-κουφώματος, οριζόντιο και μοναδιαίο, σε κόσμο του 3D (Y πάνω). Μόνο όταν ο γονέας έχει τρόπο λειτουργίας με
  άνοιγμα γύρω από άξονα (`ANOIGMA_PORTAS` / `ANOIGMA_PARATHYROU`)· αλλιώς λείπει. Το IFC το γράφει η `koufomata-fora`.
- `arth` = λίστα αρθρώσεων από το `PAGONIS_Arthrosi`, μία εγγραφή ανά άρθρωση· άξονες σε κόσμο του 3D (μέτρα), όρια
  IfcLengthMeasure σε μέτρα. Ασυνεπές σύνολο ⇒ δεν γράφεται και μπαίνει στα `provlimata` της αναφοράς.
  `Stops` (ΚΙΝ-06, #435: στάσεις ανελκυστήρα) = λίστα σταθμών Z του κόσμου του IFC ⇒ στάθμες Y του 3D σε μέτρα· δεν
  μοιράζεται ανά άρθρωση: όλη η λίστα πάει σε κάθε άρθρωση (όπως τη διαβάζει το `staseisApoArth` του `anelkystiras.js`).
  Κληρονομιά (#428): στοιχείο χωρίς δικό του `PAGONIS_Arthrosi` παίρνει το `arth` του πλησιέστερου προγόνου
  (IfcRelAggregates προς τα πάνω) που το έχει, μόνο αν ο πρόγονος είναι κλάσης `klironomia` (προεπιλογή
  IfcShadingDevice) **και** είναι κόμβος: PredefinedType USERDEFINED με ObjectType μέσα στο `rolos_komvou`
  (#439· προεπιλογή ΚΟΥΡΤΙΝΑ: τα φυλλαράκια κάτω από τον κόμβο κουρτίνας του ρολού). Έτσι π.χ. το κουτί και οι
  οδηγοί δεν κληρονομούν ποτέ από το ίδιο το ρολό, ακόμη κι αν κάποιος γράψει άρθρωση εκεί. Η αναζήτηση σταματά σε
  κούφωμα
  (IfcDoor / IfcWindow) και σε πρόγονο άλλης κλάσης με άρθρωση· έτσι π.χ. τα μέρη του θαλάμου ανελκυστήρα δεν γίνονται
  χωριστοί θάλαμοι (pagonis-elegxoi `anelkystiras.js`). Οι άξονες είναι ήδη σε κόσμο: το `arth` αντιγράφεται ως έχει.
- `rolo` (ΡΟΛΟ-ΠΑΡ-04, #505) = οι παράμετροι του παραμετρικού ρολού από το `PAGONIS_Rolo` του τύπου
  (IfcShadingDeviceType) του ρολού, όπως τις διαβάζει το `rolo_parametriko.js` της σελίδας: μήκη σε μέτρα, διατομές ως
  ζεύγη [βάθος, ύψος] σε μέτρα, `DepthDirection` από το τοπικό σύστημα του ρολού σε κόσμο του 3D (Y πάνω). Γράφεται
  στο ρολό και σε κάθε IfcShadingDevice κάτω από αυτό (κόμβος κουρτίνας, φυλλαράκια), ως το κούφωμα. Τα
  FirstSlat* / BottomBar* περνούν και τα τέσσερα ή κανένα· ελλιπές σύνολο ⇒ `provlimata`.
Αλλάζει μόνο το JSON chunk. Εξαίρεση: όροφος με παραμετρικά ρολά, όπου κάθε κουρτίνα μένει με ένα φυλλαράκι
(`fyllarakia.py`, ADR-0037). Η είσοδος δεν αλλάζει ποτέ.
Βάση: ISO 16739-1:2024 (IFC 4.3) · pagonis-elegxoi `docs/adr/0014-arthroseis-kiniton.md`.
"""

from __future__ import annotations

import json
import math
import re
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element
import ifcopenshell.util.placement
import ifcopenshell.util.unit
import numpy as np

from ..glb_klasi import emploutismos as _k
from ..glb_klasi.proelefsi import ypologise as _ypologise
from . import fyllarakia as _f

ANAFORA = "glb_arthroseis.json"
PSET = "PAGONIS_Arthrosi"
STOPS = "Stops"  # στάσεις ανελκυστήρα (ΚΙΝ-06, #435)
PEDIA = ["operationType", "plaisio", "arth", "fora", "rolo"]  # από το IFC· το `fyllarakia` το προσθέτει η ένωση
# Παραμετρικό ρολό (ΡΟΛΟ-ΠΑΡ-04, #505): Pset του IfcShadingDeviceType, όπως το γράφει η `rola-parametriko`.
PSET_ROLO = "PAGONIS_Rolo"
ROLO_MIKI = ("SlatHeight", "SlatThickness", "SlatPitch", "GuideWidth")
ROLO_AKRA = ("FirstSlatHeight", "FirstSlatProfile", "BottomBarHeight", "BottomBarProfile")
# Ανοιγόμενο φύλλο (ίδιος κανόνας με το `einaiFyllo` του fylla_ifc.js του pagonis-elegxoi)· παράμετρος `fyllo`.
FYLLO = r"^ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ(_|\.|$)"
# Τρόποι λειτουργίας με άνοιγμα γύρω από άξονα, όπου μετράει η φορά (+Y). Πηγή: IFC 4.3, IfcDoorTypeOperationEnum
# (όλα τα *SWING*) και IfcWindowPanelOperationEnum (SIDEHUNG*, TILTANDTURN*, TOPHUNG, BOTTOMHUNG, PIVOT*).
ANOIGMA_PORTAS = re.compile(r"SWING")
ANOIGMA_PARATHYROU = re.compile(r"^(SIDEHUNG|TILTANDTURN|TOPHUNG|BOTTOMHUNG|PIVOT)")
# Κλάσεις προγόνου από τις οποίες κληρονομείται το `arth` (#428, ΠΑΡ-01 «χωρίς πηγή»)· παράμετρος `klironomia`.
KLIRONOMIA = ("IfcShadingDevice",)
# ObjectType (ρόλος) του προγόνου από τον οποίο κληρονομείται το `arth` (#439, ΠΑΡ-01 «χωρίς πηγή»· ίδιο με το
# `ids/ROLA.ids` R02 / R04)· παράμετρος `rolos_komvou`. Μία πηγή (#445): το ίδιο ObjectType γράφει η `rola-domi`
# (`--kourtina-objecttype`) στον κόμβο κουρτίνας· αν αλλάξει μόνο η μία παράμετρος, το `provlimata` το λέει.
KOURTINA_OBJECTTYPE = "ΚΟΥΡΤΙΝΑ"
ROLOS_KOMVOU = (KOURTINA_OBJECTTYPE,)


# Πίνακας 4×4 στον κόσμο μιας τοποθέτησης. Προεπιλογή το ifcopenshell· όποιος μόνο διαβάζει δίνει δικό του με μνήμη.
Thesi = Callable[[Any], Any]
_THESI: Thesi = ifcopenshell.util.placement.get_local_placement


@dataclass(frozen=True)
class Apotelesma:
    anafora: dict[str, Any]
    arxeia: list[Path]


def _y_pano(v: Any) -> list[float]:
    """Z πάνω (IFC) → Y πάνω (3D): (x, y, z) → (x, z, −y)."""
    return [round(float(v[0]), 6), round(float(v[2]), 6), round(-float(v[1]), 6)]


def _tyupoi(e: Any) -> list[Any]:
    t = ifcopenshell.util.element.get_type(e)
    return [e] + ([t] if t is not None else [])


def _kanoniko(v: Any) -> str | None:
    return str(v) if v and str(v) not in ("NOTDEFINED", "USERDEFINED") else None


def _leitourgies(e: Any) -> list[str]:
    """Όλοι οι τρόποι λειτουργίας του κουφώματος ως ΚΕΙΜΕΝΑ, με τη σειρά που τους διαβάζει το `_operation`:
    πόρτα → `OperationType` του IfcDoor, μετά του τύπου του (IfcDoorTypeOperationEnum)·
    παράθυρο → `OperationType` των IfcWindowPanelProperties του τύπου, μετά του `Pset_WindowPanelProperties` του
    στοιχείου, του τύπου και των μερών του (ανά φύλλο, όπως το γράφει η `koufomata-fora`, #413)."""
    v: list[str] = []
    if e.is_a("IfcDoor"):
        v += [x for o in _tyupoi(e) if (x := _kanoniko(getattr(o, "OperationType", None)))]
    elif e.is_a("IfcWindow"):
        for o in _tyupoi(e):
            for ps in getattr(o, "HasPropertySets", None) or []:
                if ps.is_a("IfcWindowPanelProperties") and (x := _kanoniko(getattr(ps, "OperationType", None))):
                    v.append(x)
        meri = sorted(ifcopenshell.util.element.get_decomposition(e), key=lambda m: str(m.GlobalId))
        for o in [*_tyupoi(e), *meri]:
            ps_ = ifcopenshell.util.element.get_psets(o).get("Pset_WindowPanelProperties") or {}
            op = ps_.get("OperationType")
            # P_ENUMERATEDVALUE (IfcPropertyEnumeratedValue) ⇒ το get_psets δίνει λίστα· IfcLabel ⇒ κείμενο
            if x := _kanoniko(op[0] if isinstance(op, list | tuple) and op else op):
                v.append(x)
    return v


def _operation(e: Any) -> str | None:
    """Ο τρόπος λειτουργίας ως ΚΕΙΜΕΝΟ, όπως το διαβάζει το `arthroseis.js` (`PROTYPA_POREIAS`): ο πρώτος του
    `_leitourgies` με άνοιγμα γύρω από άξονα (σε πολύφυλλο παράθυρο ένα σταθερό τζάμι δεν κρύβει το ανοιγόμενο),
    αλλιώς ο πρώτος. Το `PartitioningType` του παραθύρου και το `PredefinedType` του ρολού δεν είναι τρόπος
    λειτουργίας: δεν γράφονται. Λείπει ⇒ None (τίποτα δεν μαντεύεται)."""
    v = _leitourgies(e)
    ta = _anoigma(e)
    return next((x for x in v if ta.search(x)), v[0] if v else None)


def _anoigma(e: Any) -> re.Pattern[str]:
    return ANOIGMA_PORTAS if e.is_a("IfcDoor") else ANOIGMA_PARATHYROU


def _anoigei(e: Any) -> bool:
    """Ο γονέας έχει τρόπο λειτουργίας με άνοιγμα γύρω από άξονα (εκεί μετράει η φορά). Αρκεί ΕΝΑ μέρος του με
    άνοιγμα: το `fora` γράφεται τότε σε όλα τα ανοιγόμενα φύλλα του γονέα (το GLB δεν ξέρει ποιο τζάμι ανήκει σε
    ποιο φύλλο)."""
    ta = _anoigma(e)
    return any(ta.search(x) for x in _leitourgies(e))


def _goneas_koufoma(e: Any) -> Any:
    """Το IfcDoor / IfcWindow που περιέχει το μέρος (IfcRelAggregates / IfcRelNests προς τα πάνω), ή None."""
    x: Any = ifcopenshell.util.element.get_aggregate(e) or ifcopenshell.util.element.get_nest(e)
    while x is not None:
        if x.is_a("IfcDoor") or x.is_a("IfcWindow"):
            return x
        x = ifcopenshell.util.element.get_aggregate(x) or ifcopenshell.util.element.get_nest(x)
    return None


def _fora(goneas: Any, thesi: Thesi) -> list[float] | None:
    """+Y του ObjectPlacement του γονέα, οριζόντιο και μοναδιαίο, σε κόσμο του 3D (Y πάνω)· None χωρίς πλαίσιο."""
    if getattr(goneas, "ObjectPlacement", None) is None:
        return None
    m = np.array(thesi(goneas.ObjectPlacement), dtype=float)
    y = m[:3, 1].copy()
    y[2] = 0.0
    n = float(np.linalg.norm(y))
    if n < 1e-9:
        return None
    return [x + 0.0 for x in _y_pano(y / n)]


def _plaisio(e: Any, k: float, thesi: Thesi) -> dict[str, Any] | None:
    if getattr(e, "ObjectPlacement", None) is None:
        return None
    m = np.array(thesi(e.ObjectPlacement), dtype=float)
    p: dict[str, Any] = {
        "arxi": _y_pano(m[:3, 3] * k),
        "x": _y_pano(m[:3, 0]),
        "y": _y_pano(m[:3, 1]),
        "z": _y_pano(m[:3, 2]),
    }
    for kleidi, pedio in (("platos", "OverallWidth"), ("ypsos", "OverallHeight")):
        v = getattr(e, pedio, None)
        if v:
            p[kleidi] = round(float(v) * k, 6)
    return p


def moires_ana_monada(model: Any) -> float:
    """Μοίρες ανά μονάδα γωνίας του έργου (#365): RADIAN → 57,29…, DEGREE → 1. Χωρίς PLANEANGLEUNIT στο
    IfcUnitAssignment: 1, γιατί το `PAGONIS_Arthrosi` ορίζει τις γωνίες σε μοίρες (docs/psets/PAGONIS_Arthrosi.md)."""
    if ifcopenshell.util.unit.get_project_unit(model, "PLANEANGLEUNIT") is None:
        return 1.0
    return float(ifcopenshell.util.unit.calculate_unit_scale(model, "PLANEANGLEUNIT")) * 180.0 / math.pi


def _times(prop: Any, k: float, g: float = 1.0) -> list[Any]:
    """Οι τιμές μιας ιδιότητας ως λίστα· IfcLengthMeasure (μονάδα του αρχείου) → μέτρα (×k)· IfcPlaneAngleMeasure
    (μονάδα γωνίας του έργου) → μοίρες (×g)."""
    if prop.is_a("IfcPropertySingleValue"):
        vals = [prop.NominalValue] if prop.NominalValue is not None else []
    elif prop.is_a("IfcPropertyListValue"):
        vals = list(prop.ListValues or [])
    else:
        return []
    return [
        float(v.wrappedValue) * k
        if v.is_a("IfcLengthMeasure")
        else float(v.wrappedValue) * g
        if v.is_a("IfcPlaneAngleMeasure")
        else v.wrappedValue
        for v in vals
    ]


def _arth(e: Any, k: float, g: float = 1.0, thesi: Thesi = _THESI) -> tuple[list[dict[str, Any]] | None, str | None]:
    """Το `PAGONIS_Arthrosi` ως λίστα αρθρώσεων (μία εγγραφή ανά άρθρωση), όπως το διαβάζει το `arthroseis.js`:
    [{JointType, AxisLocation:[x,y,z], AxisDirection:[x,y,z], LowerLimit, UpperLimit, DefaultValue, Mode,
    ParentGlobalId?}]. Πολλές αρθρώσεις: κάθε ιδιότητα λίστα μήκους n (AxisLocation / AxisDirection: 3·n αριθμοί, ανά
    τριάδα)· τιμή μήκους 1 ισχύει για όλες. AxisLocation / AxisDirection: από το τοπικό σύστημα του στοιχείου σε
    κόσμο του 3D (Y πάνω, μέτρα).
    Όρια IfcLengthMeasure → μέτρα· IfcPlaneAngleMeasure → μοίρες με τη μονάδα γωνίας του έργου (g, #365).
    Επιστρέφει (αρθρώσεις, πρόβλημα)."""
    pset = ifcopenshell.util.element.get_psets(e).get(PSET)
    if not pset:
        return None, None
    # οι άξονες μετατρέπονται μία φορά, με τον πίνακα της τοποθέτησης (μονάδα του αρχείου → μέτρα)
    idiotites = {
        p.Name: _times(p, 1.0, 1.0) if p.Name in ("AxisLocation", "AxisDirection") else _times(p, k, g)
        for p in e.file.by_id(pset["id"]).HasProperties
    }
    n = len(idiotites.get("JointType") or [])
    if n == 0:
        return None, "λείπει το JointType"
    m = (
        np.array(thesi(e.ObjectPlacement), dtype=float)
        if getattr(e, "ObjectPlacement", None) is not None
        else np.eye(4)  # χωρίς τοποθέτηση το τοπικό σύστημα είναι ο κόσμος
    )

    def _kosmos(v: list[Any], thesi: bool) -> list[float]:
        a = np.array([*map(float, v), 1.0 if thesi else 0.0])
        return _y_pano((m @ a)[:3] * (k if thesi else 1.0))

    lista: list[dict[str, Any]] = [{} for _ in range(n)]
    for onoma, times in idiotites.items():
        if onoma == STOPS:  # ολόκληρη η λίστα σε κάθε άρθρωση· Z κόσμου (ήδη σε μέτρα) = Y του 3D
            for d in lista:
                d[onoma] = [round(float(x), 6) for x in times]
            continue
        dianysma = onoma in ("AxisLocation", "AxisDirection")
        bima = 3 if dianysma else 1
        if len(times) == bima:
            ana = [times] * n
        elif len(times) == bima * n:
            ana = [times[i * bima : (i + 1) * bima] for i in range(n)]
        else:
            return None, f"{onoma}: {len(times)} τιμές για {n} αρθρώσεις"
        for d, t in zip(lista, ana, strict=True):
            d[onoma] = _kosmos(t, onoma == "AxisLocation") if dianysma else t[0]
    return lista, None


def _komvos_ektos_rolou(e: Any, rolos_komvou: tuple[str, ...]) -> str | None:
    """#445: κόμβος χωρίς γεωμετρία (IfcShadingDevice USERDEFINED με `PAGONIS_Arthrosi` και μέρη) που το ObjectType
    του δεν είναι στο `rolos_komvou` ⇒ τα μέρη του δεν κληρονομούν το `arth` (πρόβλημα στην αναφορά)."""
    if not e.is_a("IfcShadingDevice") or getattr(e, "PredefinedType", None) != "USERDEFINED":
        return None
    if e.Representation is not None or not ifcopenshell.util.element.get_parts(e):
        return None
    if (e.ObjectType or "") in rolos_komvou:
        return None
    return (
        f"κόμβος με ObjectType «{e.ObjectType or ''}» εκτός rolos_komvou ({', '.join(rolos_komvou)}): "
        "τα μέρη του δεν παίρνουν arth"
    )


def _klironomia(
    model: Any, apo: dict[str, dict[str, Any]], klaseis: tuple[str, ...], roloi: tuple[str, ...] = ROLOS_KOMVOU
) -> None:
    """Το `arth` του πλησιέστερου προγόνου (κλάσης `klaseis`, ObjectType μέσα στο `roloi`) σε στοιχεία χωρίς δικό
    τους (#428, #439)."""
    for e in model.by_type("IfcProduct"):
        if "arth" in apo.get(e.GlobalId, {}):
            continue
        x: Any = ifcopenshell.util.element.get_aggregate(e)
        while x is not None and not (x.is_a("IfcDoor") or x.is_a("IfcWindow")):
            arth = apo.get(x.GlobalId, {}).get("arth")
            if arth is not None:
                komvos = getattr(x, "PredefinedType", None) == "USERDEFINED" and (x.ObjectType or "") in roloi
                if komvos and any(x.is_a(k) for k in klaseis):
                    apo.setdefault(e.GlobalId, {})["arth"] = arth
                break
            x = ifcopenshell.util.element.get_aggregate(x)


def _rolo_typou(e: Any, k: float, thesi: Thesi) -> tuple[dict[str, Any] | None, str | None]:
    """Το `PAGONIS_Rolo` του τύπου του `e` ως πεδίο `rolo` (μέτρα, κόσμος 3D) ή (None, πρόβλημα / None)."""
    t = ifcopenshell.util.element.get_type(e)
    if t is None:
        return None, None
    pset = next((p for p in t.HasPropertySets or [] if p.Name == PSET_ROLO), None)
    if pset is None:
        return None, None
    ido = {p.Name: _times(p, k, 1.0) for p in pset.HasProperties}
    lathos = [n for n in ROLO_MIKI if len(ido.get(n) or []) != 1]
    if lathos:
        return None, f"{PSET_ROLO}: λείπει ή δεν είναι μία τιμή: {', '.join(lathos)}"
    d: dict[str, Any] = {n: round(float(ido[n][0]), 6) for n in ROLO_MIKI}

    def diatomi(n: str) -> list[list[float]] | None:
        v = ido.get(n) or []
        if len(v) < 6 or len(v) % 2:
            return None
        return [[round(float(v[i]), 6), round(float(v[i + 1]), 6)] for i in range(0, len(v), 2)]

    if (sp := diatomi("SlatProfile")) is None:
        return None, f"{PSET_ROLO}: το SlatProfile δεν είναι λίστα ζευγών [βάθος, ύψος] (≥ 3)"
    d["SlatProfile"] = sp
    dd = ido.get("DepthDirection") or []
    if len(dd) != 3:
        return None, f"{PSET_ROLO}: το DepthDirection δεν είναι 3 αριθμοί"
    m = (
        np.array(thesi(e.ObjectPlacement), dtype=float)
        if getattr(e, "ObjectPlacement", None) is not None
        else np.eye(4)
    )
    v = m[:3, :3] @ np.array([float(x) for x in dd])
    d["DepthDirection"] = _y_pano(v / (np.linalg.norm(v) or 1.0))
    akra = {n: ido.get(n) for n in ROLO_AKRA if ido.get(n)}
    if akra and len(akra) != len(ROLO_AKRA):
        return d, f"{PSET_ROLO}: τα {', '.join(ROLO_AKRA)} θέλουν και τα τέσσερα ή κανένα (βρέθηκαν {', '.join(akra)})"
    for n in ROLO_AKRA if akra else ():
        if n.endswith("Profile"):
            if (dt := diatomi(n)) is None:
                return {kk: vv for kk, vv in d.items() if kk not in ROLO_AKRA}, f"{PSET_ROLO}: άκυρο {n}"
            d[n] = dt
        else:
            d[n] = round(float(akra[n][0]), 6)  # type: ignore[index]
    return d, None


def _rolo(model: Any, apo: dict[str, dict[str, Any]], k: float, provlimata: list[dict[str, Any]], thesi: Thesi) -> None:
    """Το `rolo` του ρολού (τύπος με `PAGONIS_Rolo`) στο ρολό και σε κάθε IfcShadingDevice κάτω από αυτό (#505)."""
    rola: dict[int, dict[str, Any] | None] = {}
    for e in model.by_type("IfcShadingDevice"):
        r, provlima = _rolo_typou(e, k, thesi)
        if provlima is not None:
            provlimata.append({"gid": e.GlobalId, "onoma": e.Name, "provlima": provlima})
        rola[e.id()] = r
    for e in model.by_type("IfcShadingDevice"):
        x: Any = e
        while x is not None and not (x.is_a("IfcDoor") or x.is_a("IfcWindow")):
            r = rola.get(x.id())
            if r is not None:
                apo.setdefault(e.GlobalId, {})["rolo"] = r
                break
            x = ifcopenshell.util.element.get_aggregate(x)


def arthroseis_ifc(
    model: Any,
    provlimata: list[dict[str, Any]] | None = None,
    fyllo: str = FYLLO,
    klironomia: tuple[str, ...] = KLIRONOMIA,
    rolos_komvou: tuple[str, ...] = ROLOS_KOMVOU,
    thesi: Thesi = _THESI,
) -> dict[str, dict[str, Any]]:
    """GlobalId → {operationType?, plaisio?, arth?, fora?, rolo?} για πόρτες, παράθυρα, ρολά, στοιχεία με
    PAGONIS_Arthrosi και ανοιγόμενα φύλλα (`fyllo`: κανονική έκφραση στο Name των IfcMember)."""
    apo: dict[str, dict[str, Any]] = {}
    provlimata = [] if provlimata is None else provlimata
    k = float(ifcopenshell.util.unit.calculate_unit_scale(model))  # μονάδα μήκους του IFC → μέτρα
    g = moires_ana_monada(model)  # μονάδα γωνίας του IFC → μοίρες
    for e in model.by_type("IfcProduct"):
        eixe = ifcopenshell.util.element.get_psets(e).get(PSET) is not None
        if not (eixe or e.is_a("IfcDoor") or e.is_a("IfcWindow") or e.is_a("IfcShadingDevice")):
            continue
        d: dict[str, Any] = {}
        op = _operation(e)
        if op:
            d["operationType"] = op
        pl = _plaisio(e, k, thesi)
        if pl is not None:
            d["plaisio"] = pl
        ar, provlima = _arth(e, k, g, thesi)
        if ar is not None:
            d["arth"] = ar
        if provlima is not None:
            provlimata.append({"gid": e.GlobalId, "onoma": e.Name, "provlima": provlima})
        if eixe and (provlima := _komvos_ektos_rolou(e, rolos_komvou)) is not None:
            provlimata.append({"gid": e.GlobalId, "onoma": e.Name, "provlima": provlima})
        if d:
            apo[e.GlobalId] = d
    re_fyllo = re.compile(fyllo)
    for e in model.by_type("IfcMember"):
        if not re_fyllo.search(str(e.Name or "")):
            continue
        gon = _goneas_koufoma(e)
        if gon is not None and _anoigei(gon) and (fo := _fora(gon, thesi)) is not None:
            apo.setdefault(e.GlobalId, {})["fora"] = fo
    _klironomia(model, apo, klironomia, rolos_komvou)
    _rolo(model, apo, k, provlimata, thesi)
    return apo


def _agnosta(model: Any, gids: set[str]) -> int:
    """Πόσα GlobalId των GLB δεν υπάρχουν στο IFC."""
    return len(gids - {e.GlobalId for e in model.by_type("IfcRoot")})


def efarmose(
    eisodos: Path,
    ifc: Path,
    exodos: Path,
    *,
    fyllo: str = FYLLO,
    klironomia: tuple[str, ...] = KLIRONOMIA,
    rolos_komvou: tuple[str, ...] = ROLOS_KOMVOU,
    ola_ta_fyllarakia: bool = False,
) -> Apotelesma:
    """Γράφει στα `montelo_3d_*.glb` του `eisodos` τα operationType / plaisio / arth / fora / rolo και τα αποθηκεύει στο
    `exodos`. Κάθε παραμετρική κουρτίνα μένει με ένα φυλλαράκι (`fyllarakia.py`), εκτός με `ola_ta_fyllarakia`."""
    eisodos, exodos = Path(eisodos).resolve(), Path(exodos).resolve()
    if not eisodos.is_dir():
        raise ValueError(f"δεν υπάρχει ο φάκελος GLB: {eisodos}")
    if exodos == eisodos or eisodos in exodos.parents:
        raise ValueError("η έξοδος πρέπει να είναι άλλος φάκελος, έξω από την είσοδο (η είσοδος δεν αλλάζει ποτέ)")
    if any(m.lower() == _k._APAGOREYMENOS_FAKELOS for m in exodos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_k._APAGOREYMENOS_FAKELOS}»: {exodos}")
    glb = sorted(p for p in eisodos.iterdir() if p.is_file() and _k._GLB.match(p.name))
    if not glb:
        raise ValueError(f"κανένα montelo_3d_*.glb στο {eisodos}")
    ifc_bytes = Path(ifc).read_bytes()
    provlimata: list[dict[str, Any]] = []
    idx = _k.diavase_index(eisodos) or {}
    proelefsi = _ypologise(idx, Path(ifc).name, _k._sha(ifc_bytes), symplirosi=True)
    model = ifcopenshell.open(str(ifc))
    gids: set[str] = set()
    apo = arthroseis_ifc(model, provlimata, fyllo, klironomia, rolos_komvou)
    kourtines = {} if ola_ta_fyllarakia else _f.kourtines(model)
    enoseis: list[_f.Apotelesma] = []
    metra: dict[str, dict[str, int]] = {}
    exodos.mkdir(parents=True, exist_ok=True)
    grammena: list[Path] = []
    nea: dict[str, tuple[int, str]] = {}
    ana: list[dict[str, Any]] = []
    for p in glb:
        fk = _k._GLB.match(p.name)["fk"]  # type: ignore[index]
        palio = p.read_bytes()
        js, chunks = _k.diavase_glb(palio)
        n = dict.fromkeys(PEDIA, 0)
        for ft in _k._features(js):
            gid = ft.get("gid")
            gids |= {x for x in (gid if isinstance(gid, list) else [gid]) if isinstance(x, str) and x}
            for kleidi, timi in (apo.get(gid, {}) if isinstance(gid, str) else {}).items():
                ft[kleidi] = timi
                n[kleidi] += 1
        js, chunks, enosi = _f.symptyxe(js, chunks, kourtines)
        enoseis.append(enosi)
        if enosi.omades:
            metra[p.name] = _f.metra(js)
        neo = _k.grapse_glb(js, chunks)
        sha = _k._sha(neo)
        (exodos / p.name).write_bytes(neo)
        pj = exodos / f"montelo_3d_{fk}.js"
        pj.write_text(_k._perityligma(fk, sha, neo), encoding="ascii", newline="\n")
        grammena += [exodos / p.name, pj]
        nea[p.name] = (len(neo), sha)
        ana.append({"arxeio": p.name, "features_me": n, "sha256_prin": _k._sha(palio), "sha256_meta": sha})
    # το βήμα τρέχει πάνω στην έξοδο του glb-klasi: γονείς και κουφώματα του index μένουν όπως είναι
    grammena += _k._index(
        eisodos,
        exodos,
        nea,
        proelefsi,
        list(idx.get("goneis") or []),
        list(idx.get("koufomata") or []),
        pedia=[*PEDIA, _f.PLITHOS],
        metra=metra,
    )
    skip = {p.name for p in glb} | {f"montelo_3d_{_k._GLB.match(p.name)['fk']}.js" for p in glb}  # type: ignore[index]
    skip |= {_k.INDEX_JSON, _k.INDEX_JS, ANAFORA}
    for p in sorted(eisodos.iterdir()):
        if p.is_file() and p.name not in skip and not p.name.startswith("_raw_"):
            shutil.copyfile(p, exodos / p.name)
            grammena.append(exodos / p.name)
    anafora: dict[str, Any] = {
        "v": 1,
        "ergaleio": "pagonis_bim glb-arthroseis (ΚΙΝ-01-Α, #338)",
        "pigi_ifc": {"arxeio": Path(ifc).name, "sha256": _k._sha(ifc_bytes)},
        **proelefsi.anafora(Path(ifc).name, _agnosta(model, gids)),
        "pedia": PEDIA,
        "glb": ana,
        "stoixeia_ifc": len(apo),
        "provlimata": provlimata,
        "rola": _f.sygkentrotika(enoseis),
    }
    pa = exodos / ANAFORA
    pa.write_text(json.dumps(anafora, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    grammena.append(pa)
    return Apotelesma(anafora, grammena)
