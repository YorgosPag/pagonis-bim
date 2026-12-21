"""3D-ΕΠΙΚ-01 (#107): αναφορά ανά όροφο από το IFC (μόνο ανάγνωση, Κ-099).

Για κάθε όροφο:
- **συμπτωματικές όψεις** (βήμα 3): ζεύγη στοιχείων με όψεις ίδιας φοράς στο ίδιο επίπεδο (≤ 0,5 χιλ.), με m²·
  ελέγχονται μόνο ζεύγη με επικαλυπτόμενα κουτιά·
- **πάχος στρώσης** (βήμα 1): για κάθε στοιχείο, το πραγματικό πάχος (`paxos`), το όριο απλοποίησης που
  προκύπτει (`orio_aplopoiisis`, ≤ πάχος / 4, κανένα κάτω από 1 εκ.) και, για σύγκριση, η μικρότερη διάσταση του
  κουτιού (το σημερινό `thin` του `montelo_3d_glb.py`). Στο MD μπαίνουν τα στοιχεία όπου το κουτί δίνει ≥ 2 ×
  το πραγματικό πάχος (εκεί η σημερινή απλοποίηση είναι πολύ χαλαρή).

Ίδιο IFC ⇒ ίδια bytes. Το IFC δεν αλλάζει· η έξοδος δεν γράφεται κάτω από «public».
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ifcopenshell
import numpy as np

from ..dedomena3d.stathmes import orofos_tou
from ..kagkela.elegxos import _plegmata
from ..keluphos.elegxos import _kathetoi, deigmata
from .geometria import ANOXI_EPIPEDOU_M, ELAXISTO_EMVADO_M2, ELAXISTO_PAXOS_M, VIMA_M, _sto_epipedo, paxos

ARXEIO = "opseis.json"
EKDOSI = 1
ORIO_GLB_M = 0.005  # SIMPL_ERR_CM = 0,5 εκ. του montelo_3d_glb.py
_APAGOREYMENOS_FAKELOS = "public"
_XORIS_OROFO = "—"


@dataclass(frozen=True)
class Apotelesma:
    dedomena: dict[str, Any]
    periexomeno: bytes

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.periexomeno).hexdigest()


def _r(x: float | None, d: int = 4) -> float | None:
    return None if x is None else round(float(x), d)


def _stoixeia(f: Any) -> list[Any]:
    """Τα φυσικά στοιχεία με γεωμετρία (όχι ανοίγματα / εικονικά), κατά GlobalId."""
    ap = [
        e
        for e in f.by_type("IfcElement")
        if e.Representation is not None and not e.is_a("IfcFeatureElement") and not e.is_a("IfcVirtualElement")
    ]
    return sorted(ap, key=lambda e: str(e.GlobalId))


def _orofos(e: Any) -> str:
    o = orofos_tou(e)
    return _XORIS_OROFO if o is None else str(o.Name or o.GlobalId)


def _zevgi(koutia: dict[str, Any], anoxi: float) -> list[tuple[str, str]]:
    """Ζεύγη (α < β) με κουτιά που επικαλύπτονται (με ανοχή)."""
    kleidia = sorted(koutia)
    if not kleidia:
        return []
    k = np.asarray([koutia[x] for x in kleidia])
    kato, pano = k[:, :3] - anoxi, k[:, 3:] + anoxi
    ap: list[tuple[str, str]] = []
    for i in range(len(kleidia) - 1):
        m = np.all((kato[i + 1 :] <= pano[i]) & (pano[i + 1 :] >= kato[i]), axis=1)
        ap.extend((kleidia[i], kleidia[i + 1 + j]) for j in np.flatnonzero(m))
    return ap


MEGISTA_DEIGMATA = 20_000  # ανά στοιχείο: πάνω από αυτά το βήμα μεγαλώνει (μεγάλα / λεπτόστενα πλέγματα)


def _plithos_deigmaton(tri: Any, vima: float) -> int:
    akmes = np.linalg.norm(tri - np.roll(tri, 1, axis=1), axis=2).max(axis=1)
    k = np.clip(np.ceil(akmes / vima), 1, 200)
    return int((k * k).sum())


def _vima_stoixeiou(tri: Any, vima: float) -> float:
    """Το βήμα δειγμάτων του στοιχείου: `vima`, ή μεγαλύτερο ώστε τα δείγματα ≤ MEGISTA_DEIGMATA."""
    while _plithos_deigmaton(tri, vima) > MEGISTA_DEIGMATA and vima < 10.0:
        vima *= 1.5
    return vima


def _sympiptouses(
    tri: dict[str, Any], kouti: dict[str, Any], anoxi: float, vima: float
) -> list[tuple[str, str, float]]:
    """Ίδιο κριτήριο με το `geometria.sympiptouses`, για πολλά στοιχεία: δείγματα κάθε στοιχείου μία φορά,
    μόνο ζεύγη με επικαλυπτόμενα κουτιά και μόνο τα τρίγωνα του β μέσα στο κουτί του α."""
    geitones: dict[str, list[str]] = {}
    for a, b in _zevgi(kouti, anoxi):
        geitones.setdefault(a, []).append(b)
    ap: list[tuple[str, str, float]] = []
    for a in sorted(geitones):
        ta = tri[a]
        n, _ = _kathetoi(ta)
        p, w, ti = deigmata(ta, _vima_stoixeiou(ta, vima))
        if not len(p):
            continue
        na = n[ti]
        ka, pa = kouti[a][:3] - anoxi, kouti[a][3:] + anoxi
        for b in geitones[a]:
            mesa = np.all((p >= kouti[b][:3] - anoxi) & (p <= kouti[b][3:] + anoxi), axis=1)
            if not mesa.any():
                continue
            tb = tri[b]
            tb = tb[np.all((tb.max(axis=1) >= ka) & (tb.min(axis=1) <= pa), axis=1)]
            with np.errstate(divide="ignore", invalid="ignore"):  # εκφυλισμένα τρίγωνα: NaN ⇒ όχι μέσα
                emv = float(w[mesa][_sto_epipedo(p[mesa], na[mesa], tb, anoxi)].sum())
            if emv > ELAXISTO_EMVADO_M2:
                ap.append((a, b, round(emv, 3)))
    return ap


def anafora(
    ifc: Path,
    anatheorisi: str | None = None,
    orofos: str | None = None,
    *,
    me_paxos: bool = False,
    vima: float = VIMA_M,
) -> Apotelesma:
    """Διαβάζει το IFC και βγάζει την αναφορά· `orofos` = μόνο αυτός ο όροφος (όνομα).

    `me_paxos`: και πάχος στρώσης ανά στοιχείο (αργό σε μεγάλα πλέγματα)· `vima`: πυκνότητα δειγμάτων (μ.).
    """
    ifc = Path(ifc)
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    f = ifcopenshell.open(str(ifc))
    stoixeia = [e for e in _stoixeia(f) if orofos is None or _orofos(e) == orofos]
    plegmata = _plegmata(f, stoixeia)
    ana_orofo: dict[str, dict[str, Any]] = {}
    for e in stoixeia:
        if e.id() not in plegmata:
            continue
        v, t = plegmata[e.id()]
        tri = v[t]
        o = ana_orofo.setdefault(_orofos(e), {"stoixeia": [], "_tri": {}, "_kouti": {}, "_onoma": {}})
        megethos = v.max(axis=0) - v.min(axis=0)
        pax = paxos(tri, vima) if me_paxos else None
        # ίδιο με το orio_aplopoiisis, χωρίς δεύτερο υπολογισμό πάχους
        orio = None if pax is None or pax < ELAXISTO_PAXOS_M else min(ORIO_GLB_M, pax / 4)
        o["stoixeia"].append(
            {
                "global_id": e.GlobalId,
                "onoma": e.Name,
                "klasi": e.is_a(),
                "trigona": len(t),
                "paxos_m": _r(pax),
                "orio_aplopoiisis_m": _r(orio, 5),
                "kouti_min_m": _r(float(megethos.min())),
            }
        )
        o["_tri"][e.GlobalId] = tri
        o["_kouti"][e.GlobalId] = np.concatenate([v.min(axis=0), v.max(axis=0)])
        o["_onoma"][e.GlobalId] = e.Name
    orofoi: dict[str, Any] = {}
    for onoma_orofou, o in sorted(ana_orofo.items()):
        zevgi: list[dict[str, Any]] = [
            {"global_id": [a, b], "onomata": [o["_onoma"][a], o["_onoma"][b]], "emvado_m2": emv}
            for a, b, emv in _sympiptouses(o["_tri"], o["_kouti"], ANOXI_EPIPEDOU_M, vima)
        ]
        zevgi.sort(key=lambda z: (-z["emvado_m2"], z["global_id"]))
        orofoi[onoma_orofou] = {
            "stoixeia": len(o["stoixeia"]),
            "sympiptouses": zevgi,
            "sympiptouses_m2": round(sum(z["emvado_m2"] for z in zevgi), 3),
            "lepta": sorted(o["stoixeia"], key=lambda s: s["global_id"]) if me_paxos else [],
        }
    dedomena: dict[str, Any] = {
        "ekdosi": EKDOSI,
        "pigi_ifc": {
            "arxeio": ifc.name,
            "sha256": hashlib.sha256(ifc.read_bytes()).hexdigest(),
            "anatheorisi": anatheorisi,
            "orofos": orofos,
        },
        "oria": {
            "anoxi_epipedou_m": ANOXI_EPIPEDOU_M,
            "orio_glb_m": ORIO_GLB_M,
            "vima_m": vima,
            "megista_deigmata": MEGISTA_DEIGMATA,
            "me_paxos": me_paxos,
        },
        "orofoi": orofoi,
        "synopsi": {
            "stoixeia": sum(o["stoixeia"] for o in orofoi.values()),
            "zevgi": sum(len(o["sympiptouses"]) for o in orofoi.values()),
            "emvado_m2": round(sum(o["sympiptouses_m2"] for o in orofoi.values()), 3),
        },
    }
    periexomeno = (json.dumps(dedomena, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8")
    return Apotelesma(dedomena, periexomeno)


def _xalaro(s: dict[str, Any]) -> bool:
    """Το κουτί δίνει ≥ 2 × το πραγματικό πάχος (σημερινό `thin` πολύ χαλαρό)."""
    p, k = s["paxos_m"], s["kouti_min_m"]
    return p is not None and k is not None and k >= 2 * p


def md_bytes(a: Apotelesma) -> bytes:
    d = a.dedomena
    s = d["synopsi"]
    g = [
        "# Συμπτωματικές όψεις και πάχος στρώσης ανά όροφο (3D-ΕΠΙΚ-01, #107)",
        "",
        f"IFC `{d['pigi_ifc']['arxeio']}` · sha256 `{d['pigi_ifc']['sha256']}` · αναθεώρηση "
        f"{d['pigi_ifc']['anatheorisi'] or '—'} · στοιχεία {s['stoixeia']} · ζεύγη {s['zevgi']} · "
        f"{s['emvado_m2']:g} m²",
        "",
        *([] if d["oria"]["me_paxos"] else ["Πάχος στρώσης: δεν υπολογίστηκε (`--paxos`).", ""]),
        "| Όροφος | Στοιχεία | Ζεύγη συμπτωματικών όψεων | m² | Λεπτά με χαλαρό `thin` |",
        "|---|---|---|---|---|",
    ]
    for onoma, o in d["orofoi"].items():
        g.append(
            f"| {onoma} | {o['stoixeia']} | {len(o['sympiptouses'])} | {o['sympiptouses_m2']:g} | "
            f"{sum(1 for x in o['lepta'] if _xalaro(x))} |"
        )
    for onoma, o in d["orofoi"].items():
        if o["sympiptouses"]:
            g += [
                "",
                f"## Όροφος {onoma}: συμπτωματικές όψεις",
                "",
                "| Στοιχείο α | Στοιχείο β | m² |",
                "|---|---|---|",
            ]
            g += [f"| {z['onomata'][0]} | {z['onomata'][1]} | {z['emvado_m2']:g} |" for z in o["sympiptouses"]]
        xalara = [x for x in o["lepta"] if _xalaro(x)]
        if xalara:
            g += [
                "",
                f"## Όροφος {onoma}: λεπτές στρώσεις (κουτί ≥ 2 × πάχος)",
                "",
                "| Στοιχείο | Κλάση | Πάχος (χιλ.) | Κουτί min (χιλ.) | Όριο απλοποίησης (χιλ.) |",
                "|---|---|---|---|---|",
            ]
            for x in xalara:
                orio = "καμία απλοποίηση" if x["orio_aplopoiisis_m"] is None else f"{x['orio_aplopoiisis_m'] * 1000:g}"
                g.append(
                    f"| {x['onoma'] or x['global_id']} | {x['klasi']} | {x['paxos_m'] * 1000:g} | "
                    f"{x['kouti_min_m'] * 1000:g} | {orio} |"
                )
    return ("\n".join(g) + "\n").encode("utf-8")


def grapse(a: Apotelesma, fakelos: Path) -> list[Path]:
    """JSON, MD και .sha256 του JSON (τελευταίο). Αρνείται φάκελο «public»."""
    fakelos = Path(fakelos).resolve()
    if any(m.lower() == _APAGOREYMENOS_FAKELOS for m in fakelos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {fakelos}")
    fakelos.mkdir(parents=True, exist_ok=True)
    p = fakelos / ARXEIO
    p.write_bytes(a.periexomeno)
    md = fakelos / "opseis.md"
    md.write_bytes(md_bytes(a))
    athroisma = fakelos / f"{ARXEIO}.sha256"
    athroisma.write_bytes(f"{a.sha256}  {ARXEIO}\n".encode("ascii"))
    return [p, md, athroisma]
