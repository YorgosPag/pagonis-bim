"""ΚΙΝ-01-Α (#338): `operationType`, `plaisio`, `arth` στα features των GLB, από το IFC (Κ-099, ADR-0014).

Για κάθε feature με `gid` (μόνο string· οι σύνθετοι όγκοι με λίστα gid αγνοούνται) που είναι πόρτα, παράθυρο ή
IfcShadingDevice ή έχει το σύνολο `PAGONIS_Arthrosi`:
- `operationType` = τυποποιημένο πεδίο του IFC 4.3 όπως είναι (IfcDoor / IfcDoorType `OperationType`,
  IfcWindowType `PartitioningType`, IfcWindowPanelProperties `OperationType` + `PanelPosition`,
  IfcDoorPanelProperties `PanelOperation` + `PanelPosition`, IfcShadingDevice `PredefinedType`)·
  λείπει όλο ⇒ δεν γράφεται (τίποτα δεν μαντεύεται).
- `plaisio` = αρχή και άξονες x / y / z του ObjectPlacement σε συντεταγμένες κόσμου του 3D (Y πάνω: (x,y,z)→(x,z,−y)),
  μέτρα, + `platos` / `ypsos` (OverallWidth / OverallHeight) όταν υπάρχουν.
- `arth` = το `PAGONIS_Arthrosi` (JointType, AxisLocation, AxisDirection, LowerLimit, UpperLimit, DefaultValue, Mode,
  ParentGlobalId), οι AxisLocation / AxisDirection μετασχηματισμένες σε συντεταγμένες κόσμου του 3D.
Αλλάζει μόνο το JSON chunk· τα υπόλοιπα chunks μένουν ίδια. Η είσοδος δεν αλλάζει ποτέ.
Βάση: ISO 16739-1:2024 (IFC 4.3) · pagonis-elegxoi `docs/adr/0014-arthroseis-kiniton.md`.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element
import ifcopenshell.util.placement
import ifcopenshell.util.unit
import numpy as np

from ..glb_klasi import emploutismos as _k

ANAFORA = "glb_arthroseis.json"
PSET = "PAGONIS_Arthrosi"


@dataclass(frozen=True)
class Apotelesma:
    anafora: dict[str, Any]
    arxeia: list[Path]


def _y_pano(v: Any) -> list[float]:
    """Z πάνω (IFC) → Y πάνω (3D): (x, y, z) → (x, z, −y)."""
    return [round(float(v[0]), 6), round(float(v[2]), 6), round(-float(v[1]), 6)]


def _timi(x: Any) -> Any:
    if isinstance(x, (list, tuple)):
        return [_timi(i) for i in x]
    return x


def _tyupoi(e: Any) -> list[Any]:
    t = ifcopenshell.util.element.get_type(e)
    return [e] + ([t] if t is not None else [])


def _operation(e: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for o in _tyupoi(e):
        for pedio in ("OperationType", "PartitioningType"):
            if pedio in out:
                continue
            v = getattr(o, pedio, None) if o.is_a() not in ("IfcDoorPanelProperties",) else None
            if v and str(v) not in ("NOTDEFINED", "USERDEFINED"):
                out[pedio] = str(v)
    if e.is_a("IfcShadingDevice") and getattr(e, "PredefinedType", None):
        out["PredefinedType"] = str(e.PredefinedType)
    t = ifcopenshell.util.element.get_type(e)
    for ps in getattr(t, "HasPropertySets", None) or []:
        if ps.is_a("IfcWindowPanelProperties"):
            for pedio in ("OperationType", "PanelPosition"):
                v = getattr(ps, pedio, None)
                if v:
                    out["panel_" + pedio] = str(v)
        elif ps.is_a("IfcDoorPanelProperties"):
            for pedio in ("PanelOperation", "PanelPosition"):
                v = getattr(ps, pedio, None)
                if v:
                    out["panel_" + pedio] = str(v)
    return out


def _plaisio(e: Any, k: float) -> dict[str, Any] | None:
    if getattr(e, "ObjectPlacement", None) is None:
        return None
    m = np.array(ifcopenshell.util.placement.get_local_placement(e.ObjectPlacement), dtype=float)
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


def _arth(e: Any, plaisio: dict[str, Any] | None, k: float) -> dict[str, Any] | None:
    ps = ifcopenshell.util.element.get_psets(e).get(PSET)
    if not ps:
        return None
    out = {k: _timi(v) for k, v in ps.items() if k != "id"}
    if plaisio is not None:
        m = np.array(ifcopenshell.util.placement.get_local_placement(e.ObjectPlacement), dtype=float)

        def _kosmos(v: Any, thesi: bool) -> list[float]:
            a = np.array([*v, 1.0 if thesi else 0.0], dtype=float)
            return _y_pano((m @ a)[:3] * (k if thesi else 1.0))

        for kleidi, thesi in (("AxisLocation", True), ("AxisDirection", False)):
            v = out.get(kleidi)
            if isinstance(v, (list, tuple)) and v and isinstance(v[0], (list, tuple)):
                out[kleidi] = [_kosmos(i, thesi) for i in v]
            elif isinstance(v, (list, tuple)) and len(v) == 3:
                out[kleidi] = _kosmos(v, thesi)
    return out


def arthroseis_ifc(model: Any) -> dict[str, dict[str, Any]]:
    """GlobalId → {operationType?, plaisio?, arth?} για πόρτες, παράθυρα, ρολά και στοιχεία με PAGONIS_Arthrosi."""
    apo: dict[str, dict[str, Any]] = {}
    k = float(ifcopenshell.util.unit.calculate_unit_scale(model))  # μονάδα μήκους του IFC → μέτρα
    for e in model.by_type("IfcProduct"):
        eixe = ifcopenshell.util.element.get_psets(e).get(PSET) is not None
        if not (eixe or e.is_a("IfcDoor") or e.is_a("IfcWindow") or e.is_a("IfcShadingDevice")):
            continue
        d: dict[str, Any] = {}
        op = _operation(e)
        if op:
            d["operationType"] = op
        pl = _plaisio(e, k)
        if pl is not None:
            d["plaisio"] = pl
        ar = _arth(e, pl, k)
        if ar is not None:
            d["arth"] = ar
        if d:
            apo[e.GlobalId] = d
    return apo


def efarmose(eisodos: Path, ifc: Path, exodos: Path) -> Apotelesma:
    """Γράφει στα `montelo_3d_*.glb` του `eisodos` τα operationType / plaisio / arth και τα αποθηκεύει στο `exodos`."""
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
    apo = arthroseis_ifc(ifcopenshell.open(str(ifc)))
    exodos.mkdir(parents=True, exist_ok=True)
    grammena: list[Path] = []
    nea: dict[str, tuple[int, str]] = {}
    ana: list[dict[str, Any]] = []
    for p in glb:
        fk = _k._GLB.match(p.name)["fk"]  # type: ignore[index]
        palio = p.read_bytes()
        js, chunks = _k.diavase_glb(palio)
        n = {"operationType": 0, "plaisio": 0, "arth": 0}
        for ft in _k._features(js):
            gid = ft.get("gid")
            for kleidi, timi in (apo.get(gid, {}) if isinstance(gid, str) else {}).items():
                ft[kleidi] = timi
                n[kleidi] += 1
        neo = _k.grapse_glb(js, chunks)
        sha = _k._sha(neo)
        (exodos / p.name).write_bytes(neo)
        pj = exodos / f"montelo_3d_{fk}.js"
        pj.write_text(_k._perityligma(fk, sha, neo), encoding="ascii", newline="\n")
        grammena += [exodos / p.name, pj]
        nea[p.name] = (len(neo), sha)
        ana.append({"arxeio": p.name, "features_me": n, "sha256_prin": _k._sha(palio), "sha256_meta": sha})
    grammena += _k._index(eisodos, exodos, nea, _k._sha(ifc_bytes))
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
        "pedia": ["operationType", "plaisio", "arth"],
        "glb": ana,
        "stoixeia_ifc": len(apo),
    }
    pa = exodos / ANAFORA
    pa.write_text(json.dumps(anafora, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    grammena.append(pa)
    return Apotelesma(anafora, grammena)
