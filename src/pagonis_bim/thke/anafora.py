"""Συνέχεια μόνωσης (πετροβάμβακα) γύρω από δοκάρια, κολόνες και φέροντα τοιχία (ΘΚΕ-02, #188) — μόνο ανάγνωση.

Κομμάτια μόνωσης = προϊόντα (``IfcCovering`` κ.ά.) με το ``lexi`` στο όνομα (προεπιλογή «ΠΕΤΡΟΒΑΜΒΑΚ»).
Όλες οι μετρήσεις γίνονται στα περιβάλλοντα κουτιά (AABB) σε συντεταγμένες κόσμου, σε μέτρα· είναι προσεγγιστικές
για πλάγια στοιχεία και γι' αυτό η αναφορά τις ονομάζει «aabb».

Ανά δοκάρι: ποια κομμάτια το ντύνουν (GlobalId, πάχος), επικαλύψεις όγκου μεταξύ τους (διπλή στρώση), πιθανή αιτία
(διπλό δοκάρι στην ίδια θέση, ίδιο κομμάτι δύο φορές, πολλαπλές αναπαραστάσεις) και ασυνέχειες κατά μήκος του
(διάστημα χωρίς κομμάτι, μήκος). Ανά κολόνα και φέρον τοιχίο: «γυμνό» όταν δεν το αγγίζει κανένα κομμάτι, με πρόταση
περιμετρικής μόνωσης. Το IFC δεν αλλάζει (Κ-099)· η έξοδος έχει sha256 της πηγής και αρνείται φάκελο «public».
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import ifcopenshell
import ifcopenshell.util.element as uel
import numpy as np

from ..dedomena3d.stathmes import orofos_tou

ARXEIO = "thke.json"
LEXI_MONOSIS = "ΠΕΤΡΟΒΑΜΒΑΚ"
ANOCHI_M = 0.01  # κενό έως 1 cm μετράει ως επαφή
MIN_TOMI_M3 = 1e-6  # επικάλυψη κάτω από 1 cm³ αγνοείται
MIN_KENO_M = 0.01  # διακοπή μικρότερη από 1 cm αγνοείται
PROTASI_MIKOS_M = 0.60  # προτεινόμενο ύψος περιμετρικής μόνωσης κολόνας από την πλάκα
Kouti = tuple[np.ndarray[Any, Any], np.ndarray[Any, Any]]


@dataclass(frozen=True)
class Apotelesma:
    anafora: dict[str, Any]

    @property
    def periexomeno(self) -> bytes:
        return (json.dumps(self.anafora, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8")


def _kouti(p: Any) -> Kouti | None:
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
    return (k.min(axis=0), k.max(axis=0)) if len(k) else None


def _tomi(a: Kouti, b: Kouti) -> float:
    d = np.minimum(a[1], b[1]) - np.maximum(a[0], b[0])
    return float(np.prod(d)) if bool(np.all(d > 0)) else 0.0


def _arpazei(a: Kouti, b: Kouti) -> bool:
    return bool(np.all(a[0] - ANOCHI_M <= b[1]) and np.all(b[0] - ANOCHI_M <= a[1]))


def _paxos(k: Kouti) -> float:
    return float((k[1] - k[0]).min())


def _onoma_orofou(el: Any) -> str | None:
    o = orofos_tou(el)
    return None if o is None else str(o.Name or "")


def _fereon_toixio(w: Any) -> bool:
    for ps in uel.get_psets(w).values():
        v = ps.get("LoadBearing")
        if isinstance(v, bool) and v:
            return True
    return "ΦΕΡΩΝ" in str(w.Name or "").upper()


def _diastima_xoris(mikos: tuple[float, float], diastimata: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Τα υποδιαστήματα του ``mikos`` που δεν καλύπτονται από ``diastimata`` (μήκος ≥ MIN_KENO_M)."""
    keno: list[tuple[float, float]] = []
    thesi = mikos[0]
    for a, b in sorted(diastimata):
        if a - thesi >= MIN_KENO_M:
            keno.append((thesi, min(a, mikos[1])))
        thesi = max(thesi, b)
    if mikos[1] - thesi >= MIN_KENO_M:
        keno.append((thesi, mikos[1]))
    return keno


def _doukari(d: Any, kd: Kouti, kommatia: list[tuple[Any, Kouti]], doukaria: list[tuple[Any, Kouti]]) -> dict[str, Any]:
    gyro = [(c, k) for c, k in kommatia if _arpazei(kd, k)]
    axonas = int(np.argmax(kd[1] - kd[0]))
    diastimata = [(float(k[0][axonas]), float(k[1][axonas])) for _, k in gyro]
    keno = _diastima_xoris((float(kd[0][axonas]), float(kd[1][axonas])), diastimata)
    epikalupseis = []
    for i, (ca, ka) in enumerate(gyro):
        for cb, kb in gyro[i + 1 :]:
            t = _tomi(ka, kb)
            if t > MIN_TOMI_M3:
                epikalupseis.append(
                    {"a": ca.GlobalId, "b": cb.GlobalId, "tomi_m3": round(t, 6), "tautisi": bool(_tautisi(ka, kb))}
                )
    aities = []
    if any(e["tautisi"] for e in epikalupseis):
        aities.append("idio_kommati_dyo_fores")
    if any(o is not d and _tomi(kd, ko) > 0.9 * float(np.prod(kd[1] - kd[0])) for o, ko in doukaria):
        aities.append("diplo_doukari_idia_thesi")
    anaparastaseis = len(d.Representation.Representations) if d.Representation is not None else 0
    if anaparastaseis > 1:
        aities.append("pollaples_anaparastaseis")
    return {
        "global_id": d.GlobalId,
        "onoma": d.Name or "",
        "orofos": _onoma_orofou(d),
        "mikos_m": round(float(kd[1][axonas] - kd[0][axonas]), 3),
        "kommatia": [{"global_id": c.GlobalId, "onoma": c.Name or "", "paxos_m": round(_paxos(k), 3)} for c, k in gyro],
        "epikalupseis": epikalupseis,
        "pithanes_aities": aities,
        "asyneches": [{"apo_m": round(a, 3), "mikos_m": round(b - a, 3)} for a, b in keno],
        "metro": "aabb",
    }


def _tautisi(a: Kouti, b: Kouti) -> bool:
    return bool(np.allclose(a[0], b[0], atol=ANOCHI_M) and np.allclose(a[1], b[1], atol=ANOCHI_M))


def anichnefse(ifc: Path, lexi: str = LEXI_MONOSIS) -> Apotelesma:
    """Αναφορά συνέχειας μόνωσης για το ``ifc`` (μόνο ανάγνωση)."""
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    f = ifcopenshell.open(str(ifc))
    lexi_kefalaia = lexi.upper()
    kommatia: list[tuple[Any, Kouti]] = []
    for p in sorted(f.by_type("IfcProduct"), key=lambda x: str(x.GlobalId)):
        if lexi_kefalaia in str(getattr(p, "Name", None) or "").upper():
            k = _kouti(p)
            if k is not None:
                kommatia.append((p, k))
    doukaria = [(d, k) for d in sorted(f.by_type("IfcBeam"), key=lambda x: str(x.GlobalId)) if (k := _kouti(d))]
    stoixeia: list[tuple[Any, Kouti | None]] = [
        (d, _kouti(d)) for d in sorted(f.by_type("IfcColumn"), key=lambda x: str(x.GlobalId))
    ]
    stoixeia += [
        (w, _kouti(w)) for w in sorted(f.by_type("IfcWall"), key=lambda x: str(x.GlobalId)) if _fereon_toixio(w)
    ]
    gymna = []
    for el, k in stoixeia:
        el = cast(Any, el)
        if k is None or any(_arpazei(k, kk) for _, kk in kommatia):
            continue
        gymna.append(
            {
                "global_id": el.GlobalId,
                "onoma": el.Name or "",
                "klasi": str(el.is_a()),
                "orofos": _onoma_orofou(el),
                "protasi": f"περιμετρική μόνωση ≥ {PROTASI_MIKOS_M:.2f} m από την πλάκα, ίδιο πάχος με τα γειτονικά",
            }
        )
    lista = [_doukari(d, k, kommatia, doukaria) for d, k in doukaria]
    anafora = {
        "pigi": {"arxeio": ifc.name, "sha256": hashlib.sha256(ifc.read_bytes()).hexdigest()},
        "lexi_monosis": lexi,
        "synopsi": {
            "kommatia_monosis": len(kommatia),
            "doukaria": len(lista),
            "doukaria_me_epikalupsi": sum(1 for d in lista if d["epikalupseis"]),
            "doukaria_me_asynecheia": sum(1 for d in lista if d["asyneches"]),
            "gymna_fereonta": len(gymna),
        },
        "doukaria": lista,
        "gymna_fereonta": gymna,
    }
    return Apotelesma(anafora)


def grapse(apotelesma: Apotelesma, fakelos: Path) -> Path:
    """Γράφει ``thke.json`` και ``.sha256``· αρνείται φάκελο «public»."""
    if "public" in {p.lower() for p in fakelos.resolve().parts}:
        raise ValueError("ο φάκελος εξόδου δεν μπορεί να είναι μέσα σε «public»")
    fakelos.mkdir(parents=True, exist_ok=True)
    p = fakelos / ARXEIO
    p.write_bytes(apotelesma.periexomeno)
    (fakelos / f"{ARXEIO}.sha256").write_text(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {ARXEIO}\n", "utf-8")
    return p
