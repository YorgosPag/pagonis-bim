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
import shapely

from ..dedomena3d.stathmes import orofos_tou
from ..keluphos.elegxos import _kathetoi, deigmata
from ..plegma import plegmata as plegmata_ifc
from .geometria import _IDIA_FORA, ANOXI_EPIPEDOU_M, ELAXISTO_EMVADO_M2, ELAXISTO_PAXOS_M, VIMA_M, paxos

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


MEGISTA_DEIGMATA = 200_000  # ανά ζεύγος: πάνω από αυτά το βήμα μεγαλώνει και το ζεύγος σημειώνεται `periorismeno`


def _plithos_deigmaton(tri: Any, vima: float) -> int:
    akmes = np.linalg.norm(tri - np.roll(tri, 1, axis=1), axis=2).max(axis=1)
    k = np.clip(np.ceil(akmes / vima), 1, 200)
    return int((k * k).sum())


def _vima_zevgous(tri: Any, vima: float) -> float:
    """Το βήμα δειγμάτων του ζεύγους: `vima`, ή μεγαλύτερο ώστε τα δείγματα ≤ MEGISTA_DEIGMATA."""
    while _plithos_deigmaton(tri, vima) > MEGISTA_DEIGMATA and vima < 10.0:
        vima *= 1.5
    return vima


def _mesa_sto_kouti(t: Any, kato: Any, pano: Any) -> Any:
    return t[np.all((t.max(axis=1) >= kato) & (t.min(axis=1) <= pano), axis=1)]


def _emvado(t: Any) -> float:
    return float(np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1).sum() / 2)


def _zevgi_simeion_trigonon(ps: Any, ii: Any, uu: Any, tri: Any, nu: Any, seira: Any, arxi: Any) -> tuple[Any, Any]:
    """(σημείο, τρίγωνο) υποψήφια: για κάθε επίπεδο τα σημεία του με τα τρίγωνα του επιπέδου· σε επίπεδο με πολλά
    τρίγωνα μόνο όσα περιέχουν το σημείο στην προβολή (STRtree, με περιθώριο)."""
    out_i: list[Any] = [np.zeros(0, dtype=np.int64)]
    out_j: list[Any] = [np.zeros(0, dtype=np.int64)]
    for u in np.unique(uu):
        simeia = ii[uu == u]
        trigona = seira[arxi[u] : arxi[u + 1]]
        if len(trigona) * len(simeia) <= 50_000:
            out_i.append(np.repeat(simeia, len(trigona)))
            out_j.append(np.tile(trigona, len(simeia)))
            continue
        axones = [k for k in range(3) if k != int(np.argmax(np.abs(nu[u])))]
        poly = shapely.polygons(tri[trigona][:, :, axones])
        dentro = shapely.STRtree(poly)
        qi, qt = dentro.query(shapely.points(ps[simeia][:, axones]), predicate="dwithin", distance=1e-6)
        out_i.append(simeia[qi])
        out_j.append(trigona[qt])
    return np.concatenate(out_i), np.concatenate(out_j)


def _sto_epipedo_araio(p: Any, n: Any, tri: Any, anoxi: float) -> Any:
    """Ίδιο με το `geometria._sto_epipedo`, χωρίς τον πλήρη πίνακα σημεία × τρίγωνα: τα τρίγωνα ομαδοποιούνται
    ανά επίπεδο (κάθετη / απόσταση), τα σημεία ταιριάζουν πρώτα με τα επίπεδα (με περιθώριο) και ο ακριβής
    έλεγχος (φορά, απόσταση, βαρυκεντρικά) γίνεται μόνο για τα τρίγωνα των επιπέδων που ταιριάζουν."""
    nt, emv = _kathetoi(tri)
    tri, nt = tri[emv > 1e-12], nt[emv > 1e-12]
    ap = np.zeros(len(p), dtype=bool)
    if not len(tri) or not len(p):
        return ap
    a, v0, v1 = tri[:, 0], tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    d00, d01, d11 = (v0 * v0).sum(1), (v0 * v1).sum(1), (v1 * v1).sum(1)
    den = d00 * d11 - d01 * d01
    ofs = (a * nt).sum(1)
    kleidi = np.round(np.column_stack([nt * 1e3, ofs * 1e3])).astype(np.int64)
    _, proto, omada = np.unique(kleidi, axis=0, return_index=True, return_inverse=True)
    omada = omada.reshape(-1)
    seira = np.argsort(omada, kind="stable")
    arxi = np.searchsorted(omada[seira], np.arange(len(proto) + 1))
    nu, ou = nt[proto], ofs[proto]
    perithorio = anoxi + 2e-3  # στρογγύλευση κλειδιού: απόσταση ≤ 0,5 χιλ. + κάθετη ≤ 1e-3 σε κτίριο ±1 χλμ.
    vima = max(1, 4_000_000 // len(proto))
    for i0 in range(0, len(p), vima):
        ps, ns = p[i0 : i0 + vima], n[i0 : i0 + vima]
        ii, uu = np.nonzero((ns @ nu.T > _IDIA_FORA - 2e-3) & (np.abs(ps @ nu.T - ou) <= perithorio))
        if not len(ii):
            continue
        ii, jj = _zevgi_simeion_trigonon(ps, ii, uu, tri, nu, seira, arxi)
        if not len(ii):
            continue
        v2 = ps[ii] - a[jj]
        ok = ((ns[ii] * nt[jj]).sum(1) > _IDIA_FORA) & (np.abs((v2 * nt[jj]).sum(1)) <= anoxi)
        d20, d21 = (v2 * v0[jj]).sum(1), (v2 * v1[jj]).sum(1)
        bv = (d11[jj] * d20 - d01[jj] * d21) / den[jj]
        bw = (d00[jj] * d21 - d01[jj] * d20) / den[jj]
        ok &= (bv >= -1e-9) & (bw >= -1e-9) & (bv + bw <= 1 + 1e-9)
        ap[i0 + ii[ok]] = True
    return ap


def _sympiptouses(
    tri: dict[str, Any], kouti: dict[str, Any], anoxi: float, vima: float
) -> list[tuple[str, str, float, float, bool]]:
    """Ίδιο κριτήριο με το `geometria.sympiptouses` (όψεις ίδιας φοράς στο ίδιο επίπεδο), ανά ζεύγος:
    μόνο ζεύγη με επικαλυπτόμενα κουτιά· δείγματα μόνο από τα τρίγωνα μέσα στην κοινή ζώνη των κουτιών και
    από το στοιχείο με το μικρότερο εμβαδό εκεί (λεπτή λωρίδα πάνω σε μεγάλη πλάκα: δείγματα από τη λωρίδα).
    Επιστρέφει (α, β, m², βήμα, περιορισμένο)."""
    ap: list[tuple[str, str, float, float, bool]] = []
    for a, b in _zevgi(kouti, anoxi):
        kato = np.maximum(kouti[a][:3], kouti[b][:3]) - anoxi
        pano = np.minimum(kouti[a][3:], kouti[b][3:]) + anoxi
        ta, tb = _mesa_sto_kouti(tri[a], kato, pano), _mesa_sto_kouti(tri[b], kato, pano)
        if not len(ta) or not len(tb):
            continue
        if _emvado(tb) < _emvado(ta):
            ta, tb = tb, ta
        v = _vima_zevgous(ta, vima)
        n, _ = _kathetoi(ta)
        p, w, ti = deigmata(ta, v)
        mesa = np.all((p >= kato) & (p <= pano), axis=1)
        if not mesa.any():
            continue
        with np.errstate(divide="ignore", invalid="ignore"):  # εκφυλισμένα τρίγωνα: NaN ⇒ όχι μέσα
            emv = float(w[mesa][_sto_epipedo_araio(p[mesa], n[ti][mesa], tb, anoxi)].sum())
        if emv > ELAXISTO_EMVADO_M2:
            ap.append((a, b, round(emv, 3), round(v, 4), v > vima))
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
    plegmata = plegmata_ifc(f, stoixeia)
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
            {
                "global_id": [a, b],
                "onomata": [o["_onoma"][a], o["_onoma"][b]],
                "emvado_m2": emv,
                "vima_m": v,
                "periorismeno": per,
            }
            for a, b, emv, v, per in _sympiptouses(o["_tri"], o["_kouti"], ANOXI_EPIPEDOU_M, vima)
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
            "periorismena": sum(z["periorismeno"] for o in orofoi.values() for z in o["sympiptouses"]),
            "emvado_m2": round(sum(o["sympiptouses_m2"] for o in orofoi.values()), 3),
        },
    }
    periexomeno = (json.dumps(dedomena, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8")
    return Apotelesma(dedomena, periexomeno)


def _xalaro(s: dict[str, Any]) -> bool:
    """Το κουτί δίνει ≥ 2 × το πραγματικό πάχος (σημερινό `thin` πολύ χαλαρό)."""
    p, k = s["paxos_m"], s["kouti_min_m"]
    return p is not None and k is not None and k >= 2 * p


def _md(onoma: Any) -> str:
    return str(onoma or "—").replace("|", "\\|").replace("\n", " ")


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
        "Μόνο ζεύγη του ίδιου ορόφου. Τα m² είναι κατά προσέγγιση (δείγματα ανά "
        f"{d['oria']['vima_m']:g} μ.)· `*` = ζεύγος με αραιότερα δείγματα (όριο {d['oria']['megista_deigmata']} "
        f"δείγματα ανά ζεύγος): {s['periorismena']}.",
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
            g += [
                f"| {_md(z['onomata'][0])} | {_md(z['onomata'][1])} | "
                f"{z['emvado_m2']:g}{' *' if z['periorismeno'] else ''} |"
                for z in o["sympiptouses"]
            ]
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
                    f"| {_md(x['onoma'] or x['global_id'])} | {x['klasi']} | {x['paxos_m'] * 1000:g} | "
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
