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

from ..dedomena3d.exagogi import geoanafora_ifc, voras
from ..dedomena3d.stathmes import orofos_tou
from ..plegma import plegmata as plegmata_ifc

ORIO_EMBADOU = 0.01
ARXEIO = "meri.json"
KLASEIS = ("IfcCovering", "IfcBuildingElementPart")
OPSEIS = ("voreia", "anatoliki", "notia", "dytiki")
KATHETOS = 0.7  # |nz| από εδώ και πάνω = οριζόντιο στοιχείο


@dataclass(frozen=True)
class Apotelesma:
    anafora: dict[str, Any]
    eisodos: Path | None = None  # το IFC εισόδου (για τον έλεγχο «ίδιο αρχείο» στο grapse)

    @property
    def periexomeno(self) -> bytes:
        return (json.dumps(self.anafora, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8")


Plegma = tuple[np.ndarray[Any, Any], np.ndarray[Any, Any]]


def _plegmata(f: Any) -> dict[int, Plegma]:
    """Πλέγματα κόσμου (κοινός τριγωνισμός `pagonis_bim.plegma`) για χώρους και μέρη, μία φορά ανά IFC."""
    stoixeia = [e for k in ("IfcSpace", *KLASEIS) for e in f.by_type(k)]
    return {k: (v.astype(float), t) for k, (v, t) in plegmata_ifc(f, stoixeia).items()}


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


def _kentro(f: Any, pl: dict[int, Plegma]) -> np.ndarray[Any, Any]:
    """Μέσο κέντρο των IfcSpace (ή της αρχής των αξόνων αν δεν υπάρχει γεωμετρία χώρων)."""
    kentra = []
    for sp in f.by_type("IfcSpace"):
        if sp.id() in pl:
            kentra.append(pl[sp.id()][0].mean(axis=0))
    return np.mean(kentra, axis=0) if kentra else np.zeros(3)


def _qto(el: Any, onomata: tuple[str, ...]) -> float | None:
    for ps in uel.get_psets(el, qtos_only=True).values():
        for o in onomata:
            v = ps.get(o)
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                return float(v)
    return None


def _kalyma(pl: dict[int, Plegma], c: Any) -> float | None:
    q = _qto(c, ("NetArea", "GrossArea"))
    if q is not None:
        return q
    return _embado_pano(*pl[c.id()], pano=True) if c.id() in pl else None


def _xoros(pl: dict[int, Plegma], s: Any) -> float | None:
    q = _qto(s, ("NetFloorArea", "GrossFloorArea"))
    if q is not None:
        return q
    return _embado_pano(*pl[s.id()], pano=False) if s.id() in pl else None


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
    plegmata = _plegmata(f)
    kentro = _kentro(f, plegmata)
    vor = voras(f, geoanafora_ifc(f))
    dianysma = (float(vor["dianysma_ifc"][0]), float(vor["dianysma_ifc"][1]))
    stoixeia: list[dict[str, Any]] = []
    for klasi in KLASEIS:
        for p in f.by_type(klasi):
            pl = plegmata.get(p.id())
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
        emv_xorou = _xoros(plegmata, s)
        emv_dap = sum(e for e in (_kalyma(plegmata, c) for c in kalymmata) if e is not None)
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
        "voras": {"pigi": vor["pigi"], "dianysma_ifc": vor["dianysma_ifc"]},
        "synopsi": {"stoixeia": len(stoixeia), "xoroi": len(xoroi), "katastaseis": katastaseis},
        "stoixeia": stoixeia,
        "xoroi": xoroi,
    }
    return Apotelesma(anafora, ifc)


def _idio(a: Path, b: Path) -> bool:
    """Ίδιο αρχείο: ίδια διαδρομή ή ίδιο αρχείο στον δίσκο (hardlink / symlink: `Path.samefile`)."""
    if a.resolve() == b.resolve():
        return True
    return a.exists() and b.exists() and a.samefile(b)


def grapse(apotelesma: Apotelesma, fakelos: Path, *, force: bool = False) -> Path:
    """Γράφει ``meri.json`` και ``.sha256``. Πριν από κάθε εγγραφή αρνείται: φάκελο «public», έξοδο που είναι το
    ίδιο αρχείο με το IFC εισόδου (ούτε με `force`) και αρχεία που υπάρχουν χωρίς `force`."""
    if "public" in {p.lower() for p in fakelos.resolve().parts}:
        raise ValueError("ο φάκελος εξόδου δεν μπορεί να είναι μέσα σε «public»")
    exodoi = [fakelos / ARXEIO, fakelos / f"{ARXEIO}.sha256"]
    eisodos = apotelesma.eisodos
    if eisodos is not None and any(_idio(e, eisodos) for e in exodoi):
        raise ValueError(f"η έξοδος θα έγραφε πάνω στο IFC εισόδου: {eisodos} (ούτε με --force)")
    yparxoun = [e for e in exodoi if e.exists()]
    if yparxoun and not force:
        raise ValueError(f"υπάρχει ήδη {yparxoun[0]} (--force για αντικατάσταση)")
    fakelos.mkdir(parents=True, exist_ok=True)
    p = fakelos / ARXEIO
    p.write_bytes(apotelesma.periexomeno)
    (fakelos / f"{ARXEIO}.sha256").write_text(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {ARXEIO}\n", "utf-8")
    return p
