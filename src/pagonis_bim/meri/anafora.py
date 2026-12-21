"""Μέρη του κτιρίου από το IFC (ΜΕΡΗ-01, #190) — μόνο ανάγνωση.

* Ανά ``IfcCovering`` / ``IfcBuildingElementPart``: όροφος και **όψη** (βόρεια, ανατολική, νότια, δυτική,
  οριζόντια) από τη μέση κάθετο των επιφανειών του, σε συντεταγμένες κόσμου. Ο βορράς όπως στο ``dedomena3d``:
  TrueNorth → IfcMapConversion → άξονας +Y· η πηγή του γράφεται στο ``voras`` της αναφοράς.
* Ανά ``IfcSpace``: τα δάπεδα (``IfcCovering`` τύπου FLOORING, στο στοιχείο ή στο ``IfcCoveringType`` του) που
  συνδέονται με ``IfcRelCoversSpaces``,
  διασταύρωση του εμβαδού τους με το εμβαδόν του χώρου (όριο 1 %) και πρόταση όπου λείπει σύνδεση ή δάπεδο.

Το IFC δεν αλλάζει (Κ-099)· η αναφορά έχει sha256 της πηγής και αρνείται φάκελο «public». Ό,τι διορθωθεί
γράφεται από άλλη εντολή σε νέο IFC, με έγκριση.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import numpy as np

from ..dedomena3d.exagogi import _geoanafora, _voras
from ..dedomena3d.stathmes import orofos_tou

ORIO_EMBADOU = 0.01
ARXEIO = "meri.json"
KLASEIS = ("IfcCovering", "IfcBuildingElementPart")
OPSEIS = ("voreia", "anatoliki", "notia", "dytiki")
KATHETOS = 0.7  # |nz| από εδώ και πάνω = οριζόντιο στοιχείο


@dataclass(frozen=True)
class Apotelesma:
    anafora: dict[str, Any]

    @property
    def periexomeno(self) -> bytes:
        return (json.dumps(self.anafora, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8")


def _plegma(f: Any, p: Any) -> tuple[np.ndarray[Any, Any], np.ndarray[Any, Any]] | None:
    import ifcopenshell.geom as geom  # untyped

    g: Any = geom
    if getattr(p, "Representation", None) is None:
        return None
    s = g.settings()
    s.set("use-world-coords", True)
    try:
        sh = g.create_shape(s, p)
    except Exception:  # αδύνατη τριγωνοποίηση: το στοιχείο μετριέται ως «χωρίς γεωμετρία»
        return None
    k = np.asarray(sh.geometry.verts, dtype=float).reshape(-1, 3)
    t = np.asarray(sh.geometry.faces, dtype=np.int64).reshape(-1, 3)
    return (k, t) if len(t) else None


def _normales(k: np.ndarray[Any, Any], t: np.ndarray[Any, Any]) -> tuple[np.ndarray[Any, Any], np.ndarray[Any, Any]]:
    """Διανύσματα κάθετα επί εμβαδόν (ήδη βαρυμένα) και μήκος τους = εμβαδόν τριγώνου · 2."""
    a, b, c = k[t[:, 0]], k[t[:, 1]], k[t[:, 2]]
    n = np.cross(b - a, c - a)
    return n, np.linalg.norm(n, axis=1)


def _opsi(
    k: np.ndarray[Any, Any],
    t: np.ndarray[Any, Any],
    kentro: np.ndarray[Any, Any],
    voras: tuple[float, float] = (0.0, 1.0),
) -> str:
    """Όψη του στοιχείου: η κατεύθυνση (Β/Α/Ν/Δ) με το μεγαλύτερο εμβαδόν επιφανειών· σε ισοπαλία (κλειστός όγκος,
    δύο πλευρές) κερδίζει η πλευρά που απέχει περισσότερο από το κέντρο του κτιρίου, δηλαδή η εξωτερική.
    Αν κυριαρχούν οι οριζόντιες επιφάνειες → «orizontia». `voras`: μοναδιαίο (x, y) του βορρά στο IFC."""
    n, m = _normales(k, t)
    synolo = float(m.sum())
    if synolo == 0.0:
        return "agnosti"
    nz = np.abs(n[:, 2]) / np.where(m > 0, m, 1.0)
    orizontia = float(m[nz >= KATHETOS].sum())
    vx, vy = voras
    # γωνία από τον βορρά, δεξιόστροφα: προβολή στην ανατολή (vy, −vx) και στον βορρά (vx, vy)
    ang = np.degrees(np.arctan2(n[:, 0] * vy - n[:, 1] * vx, n[:, 0] * vx + n[:, 1] * vy)) % 360.0
    kouvas = (((ang + 45.0) % 360.0) // 90.0).astype(int)
    kentra = (k[t[:, 0]] + k[t[:, 1]] + k[t[:, 2]]) / 3.0
    apostasi = np.linalg.norm((kentra - kentro)[:, :2], axis=1)
    kalyteri = (orizontia, -1.0, "orizontia")
    for i, onoma in enumerate(OPSEIS):
        epil = (kouvas == i) & (nz < KATHETOS)
        emv = float(m[epil].sum())
        if emv > 0.0:
            kalyteri = max(kalyteri, (emv, float(apostasi[epil].max()), onoma), key=lambda x: (round(x[0], 6), x[1]))
    return kalyteri[2]


def _embado_pano(k: np.ndarray[Any, Any], t: np.ndarray[Any, Any], pano: bool) -> float:
    n, m = _normales(k, t)
    nz = n[:, 2] / np.where(m > 0, m, 1.0)
    maska = nz > 0.5 if pano else nz < -0.5
    return float(m[maska].sum() / 2.0)


def _kentro(f: Any) -> np.ndarray[Any, Any]:
    """Μέσο κέντρο των IfcSpace (ή της αρχής των αξόνων αν δεν υπάρχει γεωμετρία χώρων)."""
    kentra = []
    for sp in f.by_type("IfcSpace"):
        pl = _plegma(f, sp)
        if pl is not None:
            kentra.append(pl[0].mean(axis=0))
    return np.mean(kentra, axis=0) if kentra else np.zeros(3)


def _qto(el: Any, onomata: tuple[str, ...]) -> float | None:
    for ps in uel.get_psets(el, qtos_only=True).values():
        for o in onomata:
            v = ps.get(o)
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                return float(v)
    return None


def _kalyma(f: Any, c: Any) -> float | None:
    q = _qto(c, ("NetArea", "GrossArea"))
    if q is not None:
        return q
    pl = _plegma(f, c)
    return None if pl is None else _embado_pano(*pl, pano=True)


def _xoros(f: Any, s: Any) -> float | None:
    q = _qto(s, ("NetFloorArea", "GrossFloorArea"))
    if q is not None:
        return q
    pl = _plegma(f, s)
    return None if pl is None else _embado_pano(*pl, pano=False)


def _onoma_orofou(el: Any) -> str | None:
    o = orofos_tou(el)
    return None if o is None else str(o.Name or "")


def _dapeda(f: Any) -> dict[int, list[Any]]:
    ap: dict[int, list[Any]] = {}
    for rel in f.by_type("IfcRelCoversSpaces"):
        for c in rel.RelatedCoverings:
            ap.setdefault(rel.RelatingSpace.id(), []).append(c)
    return ap


def anichnefse(ifc: Path) -> Apotelesma:
    """Αναφορά μερών για το ``ifc`` (μόνο ανάγνωση)."""
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    f = ifcopenshell.open(str(ifc))
    kentro = _kentro(f)
    voras = _voras(f, _geoanafora(f))
    dianysma = (float(voras["dianysma_ifc"][0]), float(voras["dianysma_ifc"][1]))
    stoixeia: list[dict[str, Any]] = []
    for klasi in KLASEIS:
        for p in f.by_type(klasi):
            pl = _plegma(f, p)
            stoixeia.append(
                {
                    "global_id": p.GlobalId,
                    "onoma": p.Name or "",
                    "klasi": klasi,
                    "typos": str(getattr(p, "PredefinedType", None) or ""),
                    "orofos": _onoma_orofou(p),
                    "opsi": "xoris_geometria" if pl is None else _opsi(*pl, kentro, dianysma),
                }
            )
    stoixeia.sort(key=lambda e: (e["klasi"], e["global_id"]))
    dapeda = _dapeda(f)
    xoroi: list[dict[str, Any]] = []
    spaces: list[Any] = sorted(f.by_type("IfcSpace"), key=lambda x: str(x.GlobalId))
    for s in spaces:
        kalymmata = [c for c in dapeda.get(s.id(), []) if uel.get_predefined_type(c) == "FLOORING"]
        emv_xorou = _xoros(f, s)
        emv_dap = sum(e for e in (_kalyma(f, c) for c in kalymmata) if e is not None)
        if not kalymmata:
            katastasi, protasi = "xoris_dapedo", "σύνδεση δαπέδου (IfcCovering FLOORING) με IfcRelCoversSpaces"
        elif emv_xorou is None or emv_xorou <= 0:
            katastasi, protasi = "xoris_embado_xorou", "έλεγχος γεωμετρίας ή Qto του IfcSpace"
        elif abs(emv_dap - emv_xorou) / emv_xorou > ORIO_EMBADOU:
            katastasi, protasi = "diafora_embadou", "έλεγχος των δαπέδων: διαφορά πάνω από 1 % από τον χώρο"
        else:
            katastasi, protasi = "entaxei", ""
        xoroi.append(
            {
                "global_id": s.GlobalId,
                "onoma": s.Name or "",
                "orofos": _onoma_orofou(s),
                "embado_xorou_m2": None if emv_xorou is None else round(emv_xorou, 3),
                "embado_dapedon_m2": round(emv_dap, 3),
                "dapeda": len(kalymmata),
                "katastasi": katastasi,
                "protasi": protasi,
            }
        )
    katastaseis: dict[str, int] = {}
    for x in xoroi:
        katastaseis[x["katastasi"]] = katastaseis.get(x["katastasi"], 0) + 1
    anafora = {
        "pigi": {"arxeio": ifc.name, "sha256": hashlib.sha256(ifc.read_bytes()).hexdigest()},
        "orio_embadou": ORIO_EMBADOU,
        "voras": {"pigi": voras["pigi"], "dianysma_ifc": voras["dianysma_ifc"]},
        "synopsi": {"stoixeia": len(stoixeia), "xoroi": len(xoroi), "katastaseis": katastaseis},
        "stoixeia": stoixeia,
        "xoroi": xoroi,
    }
    return Apotelesma(anafora)


def grapse(apotelesma: Apotelesma, fakelos: Path) -> Path:
    """Γράφει ``meri.json`` και ``.sha256``· αρνείται φάκελο «public»."""
    if "public" in {p.lower() for p in fakelos.resolve().parts}:
        raise ValueError("ο φάκελος εξόδου δεν μπορεί να είναι μέσα σε «public»")
    fakelos.mkdir(parents=True, exist_ok=True)
    p = fakelos / ARXEIO
    p.write_bytes(apotelesma.periexomeno)
    (fakelos / f"{ARXEIO}.sha256").write_text(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {ARXEIO}\n", "utf-8")
    return p
