"""Έλεγχος ενός IFC απέναντι στις αποφάσεις: τηρείται, παραβιάζεται, δεν ελέγχεται αυτόματα.

Κανόνας: «τηρείται» γράφεται μόνο για ό,τι μετρήθηκε. Κάθε αμφιβολία (στοιχείο χωρίς γεωμετρία ή όροφο, IDS που δεν
βρήκε τίποτα να ελέγξει, κτίριο χωρίς IFC) βγαίνει «δεν ελέγχεται» με τον λόγο.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

import ifcopenshell.util.element as uel
import numpy as np
import shapely
from shapely.geometry.base import BaseGeometry

from ..dxf3d.montelo import DIKO_LAYER, XORIS_LAYER, Montelo, diavase
from ..ids import elegxos as elegxos_ids
from ..katopseis.ifc import sha256
from .arxeio import Arxeio

TIREITAI, PARAVIAZETAI, DEN_ELEGXETAI = "τηρείται", "παραβιάζεται", "δεν ελέγχεται αυτόματα"
ANAMENETAI = "αναμένεται"  # μπαίνει σε επόμενη έκδοση: ούτε παραβίαση ούτε τηρείται
SEIRA = (PARAVIAZETAI, ANAMENETAI, DEN_ELEGXETAI, TIREITAI)  # η απόφαση παίρνει το πρώτο που βρεθεί στα μέρη της
MAX_GRAMMES = 12  # στοιχεία ανά έλεγχο στο κείμενο· το JSON τα έχει όλα
TITLOI = ("ΠΑΡΑΒΙΑΖΟΝΤΑΙ", "ΑΝΑΜΕΝΟΝΤΑΙ", "ΔΕΝ ΕΛΕΓΧΟΝΤΑΙ ΑΥΤΟΜΑΤΑ", "ΤΗΡΟΥΝΤΑΙ")
METRA = {
    "platos_x": "πλάτος κατά x",
    "platos_y": "πλάτος κατά y",
    "ypsos": "ύψος",
    "paxos": "πάχος",
    "embado": "εμβαδό",
    **{f"{a}_{m}": f"{a} {'από' if m == 'min' else 'ως'}" for a in "xyz" for m in ("min", "max")},
}


@dataclass(frozen=True)
class _S:
    gid: str
    klasi: str
    onoma: str
    orofos: str | None
    layer: str
    layer_pigi: str
    psets: Mapping[str, Mapping[str, Any]]
    v: Any  # κορυφές στο τοπικό σύστημα του κτιρίου, None χωρίς γεωμετρία
    t: Any

    def __str__(self) -> str:
        return f"{self.klasi} «{self.onoma}» {self.gid}"


@dataclass(frozen=True)
class _Ktirio:
    ifc: Path
    sha256: str
    stoixeia: list[_S]
    stathmes: dict[str, list[float]]
    axonas: tuple[int, float] | None


def _topiko(v: Any, rythmisi: Mapping[str, Any]) -> Any:
    g = math.radians(float(rythmisi.get("strofi_moires", 0.0)))
    d = v - np.array([*rythmisi.get("arxi", (0.0, 0.0)), 0.0])
    s, c = math.sin(g), math.cos(g)
    return d @ np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


def _ktirio(ifc: Path, rythmisi: Mapping[str, Any], nimata: int | None) -> _Ktirio:
    m: Montelo = diavase(ifc, nimata, psets_dxf=("*",))
    r = [
        _S(
            s.gid,
            s.klasi,
            s.onoma or "",
            s.orofos,
            s.layer,
            s.layer_pigi,
            s.psets,
            _topiko(s.plegma[0], rythmisi),
            s.plegma[1],
        )
        for s in m.stoixeia
    ]
    for ti in m.evrimata["χωρίς γεωμετρία"]:
        e = m.f.by_guid(ti.rsplit(" ", 1)[1])
        r.append(_S(e.GlobalId, e.is_a(), e.Name or "", None, "", "", uel.get_psets(e), None, None))
    st: dict[str, list[float]] = {}
    for o in m.orofoi:
        st.setdefault(o.onoma, []).append(o.z)
    ax = rythmisi.get("axonas_symmetrias")
    axonas = next(((("x", "y").index(k), float(v)) for k, v in ax.items()), None) if ax else None
    return _Ktirio(ifc, sha256(ifc), r, st, axonas)


def _ar(x: float) -> str:
    return f"{x:.3f}".rstrip("0").rstrip(".").replace(".", ",") if abs(x) >= 5e-4 else "0"


def _orio(o: Any) -> str:
    if not isinstance(o, dict):
        return _ar(o)
    return " ".join(f"{t} {_ar(o[k])}" for k, t in (("min", "από"), ("max", "ως")) if k in o)


def _mesa(x: float, o: Any, anoxi: float) -> bool:
    lo, hi = (o.get("min", -math.inf), o.get("max", math.inf)) if isinstance(o, dict) else (o, o)
    return bool(lo - anoxi - 1e-9 <= x <= hi + anoxi + 1e-9)


def _tairiazei(s: _S, ep: Mapping[str, Any]) -> bool:
    return (
        ("klaseis" not in ep or s.klasi in ep["klaseis"])
        and fnmatchcase(s.onoma, ep.get("onoma", "*"))
        and all(
            fnmatchcase(str(s.psets.get(p, {}).get(k, "")), timi)
            for p, d in ep.get("idiotites", {}).items()
            for k, timi in d.items()
        )
    )


def _temnei(s: _S, per: Mapping[str, Any], anoxi: float) -> bool:
    a, b = s.v.min(0), s.v.max(0)
    if not all(a[i] < per[k][1] - anoxi and b[i] > per[k][0] + anoxi for i, k in enumerate("xyz") if k in per):
        return False
    if not {"x", "y"} & per.keys():
        return True
    # το κουτί δεν αρκεί: πλάκα σχήματος Γ έχει στο κουτί της και τη γωνία που λείπει
    x, y = ([per[k][0] + anoxi, per[k][1] - anoxi] if k in per else [-1e9, 1e9] for k in "xy")
    return bool(shapely.intersects(_provoles(s), shapely.box(x[0], y[0], x[1], y[1])).any())


def _provoles(s: _S) -> Any:
    """Τα τρίγωνα σε οριζόντια προβολή. Οι κατακόρυφες όψεις δεν έχουν."""
    tr = s.v[s.t][:, :, :2]
    d1, d2 = tr[:, 1] - tr[:, 0], tr[:, 2] - tr[:, 0]
    return shapely.polygons(tr[np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) > 1e-9])


def _embado(ss: list[_S]) -> float:
    enosi: BaseGeometry = shapely.union_all(np.concatenate([_provoles(s) for s in ss]), grid_size=1e-5)
    return float(enosi.area)


def _kathreftis_dict(d: Mapping[str, Any], axonas: tuple[int, float]) -> dict[str, Any]:
    """Περιοχή ή μέτρα στην άλλη πλευρά του άξονα: το «από» γίνεται «ως» και αντίστροφα."""
    k, c = "xy"[axonas[0]], axonas[1]

    def ana(o: Any) -> Any:
        if isinstance(o, dict):
            return {{"min": "max", "max": "min"}[x]: 2 * c - v for x, v in o.items()}
        return 2 * c - o

    r = dict(d)
    if k in d:
        r[k] = [2 * c - d[k][1], 2 * c - d[k][0]]
    for a, b in (("min", "max"), ("max", "min")):
        r.pop(f"{k}_{a}", None)
        if f"{k}_{b}" in d:
            r[f"{k}_{a}"] = ana(d[f"{k}_{b}"])
    return r


def _metrise(ss: list[_S], z0: float) -> dict[str, float]:
    a = np.min([s.v.min(0) for s in ss], axis=0)
    b = np.max([s.v.max(0) for s in ss], axis=0)
    a, b = a - (0, 0, z0), b - (0, 0, z0)
    r = {f"{k}_min": float(a[i]) for i, k in enumerate("xyz")} | {f"{k}_max": float(b[i]) for i, k in enumerate("xyz")}
    r |= dict(zip(("platos_x", "platos_y", "ypsos"), map(float, b - a), strict=True))
    return r | {"paxos": min(r["platos_x"], r["platos_y"])}


def _grammi(katastasi: str, ti: str, logoi: list[str], stoixeia: list[_S] | None = None) -> dict[str, Any]:
    return {"katastasi": katastasi, "ti": ti, "logoi": logoi, "stoixeia": [s.gid for s in stoixeia or []]}


def _geometria(e: Mapping[str, Any], kt: _Ktirio, a: Arxeio) -> list[dict[str, Any]]:
    r = []
    for orofos in e.get("orofoi", [None]):
        for kathreftis in (False, True) if e.get("kai_symmetriko") else (False,):
            ti = " · ".join(
                x
                for x in (
                    e.get("titlos"),
                    f"όροφος {orofos}" if orofos is not None else None,
                    "συμμετρικό" if kathreftis else None,
                )
                if x
            )
            r.append(_geometria_mia(e, kt, a, orofos, kathreftis, ti or "γεωμετρία"))
    return r


def _geometria_mia(
    e: Mapping[str, Any], kt: _Ktirio, a: Arxeio, orofos: str | None, kathreftis: bool, ti: str
) -> dict[str, Any]:
    z0 = 0.0
    if orofos is not None:
        st = kt.stathmes.get(orofos, [])
        if len(st) != 1:
            pos = "δεν έχει όροφο" if not st else "έχει δύο ορόφους με όνομα"
            return _grammi(PARAVIAZETAI if not st else DEN_ELEGXETAI, ti, [f"το μοντέλο {pos} «{orofos}»"])
        z0 = st[0]
    ep, metra = e["epilogi"], e.get("metra", {})
    per = ep.get("perioxi", {})
    if kathreftis and kt.axonas:
        per, metra = _kathreftis_dict(per, kt.axonas), _kathreftis_dict(metra, kt.axonas)
    if "z" in per:
        per = {**per, "z": [z + z0 for z in per["z"]]}
    ypopsifia = [s for s in kt.stoixeia if _tairiazei(s, ep) and (s.v is None or _temnei(s, per, a.anoxi))]
    asafi = [s for s in ypopsifia if s.v is None or (orofos is not None and s.orofos is None)]
    if asafi:
        return _grammi(
            DEN_ELEGXETAI, ti, [f"χωρίς γεωμετρία ή χωρίς όροφο στο IFC, άρα άγνωστο: {s}" for s in asafi], asafi
        )
    ss = [s for s in ypopsifia if orofos is None or s.orofos == orofos]
    pl = e.get("plithos", {"min": 1})
    if not _mesa(len(ss), pl, 0.0):
        if not ss:
            return _grammi(PARAVIAZETAI, ti, ["δεν βρέθηκε στοιχείο εκεί που λέει η απόφαση"])
        return _grammi(
            PARAVIAZETAI, ti, [f"βρέθηκαν {len(ss)} στοιχεία, η απόφαση λέει {_orio(pl)}", *map(str, ss)], ss
        )
    logoi: list[str] = []
    kaka: list[_S] = []
    for omada in ([ss] if e.get("mazi") and ss else [[s] for s in ss]) if metra else []:
        m = _metrise(omada, z0)
        if "embado" in metra:
            m["embado"] = _embado(omada)
        diafora = [
            f"{METRA[k]} {_ar(m[k])}, η απόφαση λέει {_orio(o)}"
            for k, o in metra.items()
            if not _mesa(m[k], o, a.anoxi_m2 if k == "embado" else a.anoxi)
        ]
        if diafora:
            pos = str(omada[0]) if len(omada) == 1 else f"{len(omada)} στοιχεία μαζί"
            logoi.append(f"{pos}: {' · '.join(diafora)}")
            kaka += omada
    if logoi:
        return _grammi(PARAVIAZETAI, ti, logoi, kaka)
    return _grammi(TIREITAI, ti, [f"μετρήθηκαν {len(ss)} στοιχεία" if ss else "δεν υπάρχει τέτοιο στοιχείο"], ss)


def _layers(e: Mapping[str, Any], kt: _Ktirio, a: Arxeio) -> list[dict[str, Any]]:
    ep = e.get("epilogi", {})
    ss = [
        s
        for s in kt.stoixeia
        if s.layer_pigi != DIKO_LAYER
        and _tairiazei(s, ep)
        and (s.v is None or _temnei(s, ep.get("perioxi", {}), a.anoxi))
    ]
    ti = e.get("titlos", "layers")
    agnosta = [s for s in ss if s.v is None]
    xoris = [s for s in ss if s.v is not None and s.layer_pigi == XORIS_LAYER]
    ektos = [s for s in ss if s.v is not None and s.layer_pigi != XORIS_LAYER and s.layer not in e["epitrepta"]]
    if xoris or ektos:
        ana = sorted({s.layer for s in ektos})
        logoi = [f"{len(xoris)} στοιχεία χωρίς layer"] if xoris else []
        logoi += [f"layer εκτός πίνακα: «{k}», {sum(s.layer == k for s in ektos)} στοιχεία" for k in ana]
        return [_grammi(PARAVIAZETAI, ti, logoi, xoris + ektos)]
    if agnosta or not ss:
        logos = f"{len(agnosta)} στοιχεία χωρίς γεωμετρία" if agnosta else "κανένα στοιχείο δεν ταιριάζει στην επιλογή"
        return [_grammi(DEN_ELEGXETAI, ti, [logos], agnosta)]
    return [_grammi(TIREITAI, ti, [f"{len(ss)} στοιχεία, όλα σε layer του πίνακα"])]


def _ids(e: Mapping[str, Any], kt: _Ktirio, a: Arxeio) -> list[dict[str, Any]]:
    r = []
    for p in elegxos_ids(kt.ifc, a.diadromi.parent / e["arxeio"]).dedomena["prodiagrafes"]:
        ti = " · ".join(x for x in (e.get("titlos"), p["onoma"]) if x)
        if p["katastasi"] == "apotyxia":
            logos = (
                f"{p['apotyxies']} από {p['efarmosima']} στοιχεία δεν έχουν ό,τι ζητά το IDS"
                if p["apotyxies"]
                else f"το IDS θέλει άλλο πλήθος στοιχείων ({p['plithikotita']}), βρέθηκαν {p['efarmosima']}"
            )
            r.append(_grammi(PARAVIAZETAI, ti, [logos]))
        elif p["katastasi"] == "epityxia" and (p["efarmosima"] or p["plithikotita"] == "prohibited"):
            r.append(_grammi(TIREITAI, ti, [f"{p['efarmosima']} στοιχεία"]))
        else:
            r.append(_grammi(DEN_ELEGXETAI, ti, ["η απαίτηση του IDS δεν βρήκε στοιχείο ή αφορά άλλη έκδοση IFC"]))
    return r or [_grammi(DEN_ELEGXETAI, e.get("titlos", "IDS"), ["το IDS δεν έχει καμία απαίτηση"])]


ELEGXOI = {"geometria": _geometria, "layers": _layers, "ids": _ids}


def _anamenetai(a: Arxeio, ekdosi: str | None) -> set[str]:
    """Οι αποφάσεις που μπαίνουν σε έκδοση μετά από αυτή που ελέγχεται."""
    seira: list[str] = a.dedomena.get("ekdoseis", [])
    if ekdosi is None:
        return set()
    if ekdosi not in seira:
        raise ValueError(f"άγνωστη έκδοση «{ekdosi}», το αρχείο αποφάσεων έχει: {', '.join(seira) or 'καμία'}")
    argotera = seira[seira.index(ekdosi) + 1 :]
    return {x["kodikos"] for x in a.apofaseis if x.get("mpainei_se") in argotera}


def elegxe(a: Arxeio, ifc: Mapping[str, Path], nimata: int | None = None, ekdosi: str | None = None) -> dict[str, Any]:
    """Κάθε απόφαση που ισχύει, απέναντι στο IFC του κτιρίου της. Τα IFC μόνο διαβάζονται.

    `ekdosi`: ποια έκδοση είναι τα IFC. Χωρίς αυτήν ισχύουν όλες, και όσες μπαίνουν αργότερα βγαίνουν παραβίαση."""
    anamenontai = _anamenetai(a, ekdosi)
    agnosta = sorted(ifc.keys() - a.dedomena["ktiria"].keys())
    if agnosta:
        raise ValueError(f"το αρχείο αποφάσεων δεν έχει κτίριο «{', '.join(agnosta)}»")
    kt = {k: _ktirio(Path(p), a.dedomena["ktiria"][k], nimata) for k, p in ifc.items()}
    apot = []
    for ap in a.apofaseis:
        if ap["kodikos"] in a.antikatastathikan:
            continue
        meri = []
        for k in ap["ktiria"]:
            for e in ap.get("elegxoi", []):
                grammes = (
                    ELEGXOI[e["eidos"]](e, kt[k], a)
                    if k in kt
                    else [_grammi(DEN_ELEGXETAI, e.get("titlos", e["eidos"]), ["δεν δόθηκε IFC για το κτίριο"])]
                )
                meri += [{"ktirio": k, **g} for g in grammes]
        if "den_elegxetai" in ap:
            meri.append({"ktirio": None, **_grammi(DEN_ELEGXETAI, "χωρίς έλεγχο", [ap["den_elegxetai"]])})
        katastasi = next(s for s in SEIRA if any(m["katastasi"] == s for m in meri))
        if ap["kodikos"] in anamenontai and katastasi != DEN_ELEGXETAI:
            katastasi = ANAMENETAI
            for m in meri:
                if m["katastasi"] == PARAVIAZETAI:
                    m["katastasi"] = ANAMENETAI
        apot.append(
            {
                "kodikos": ap["kodikos"],
                "titlos": ap["titlos"],
                "pigi": ap["pigi"],
                "mpainei_se": ap.get("mpainei_se"),
                "katastasi": katastasi,
                "meri": meri,
            }
        )
    return {
        "ekdosi_sxhmatos": "1.1",
        "ekdosi": ekdosi,
        "apofaseis_arxeio": {"onoma": a.diadromi.name, "sha256": a.sha256},
        "ifc": {k: {"onoma": x.ifc.name, "sha256": x.sha256} for k, x in kt.items()},
        "anoxi_m": a.anoxi,
        "anoxi_m2": a.anoxi_m2,
        "synopsi": {s: sum(x["katastasi"] == s for x in apot) for s in SEIRA},
        "apofaseis": apot,
        "antikatastathikan": a.antikatastathikan,
    }


def keimeno(d: Mapping[str, Any]) -> str:
    """Το ίδιο αποτέλεσμα για άνθρωπο: πρώτα όσα παραβιάζονται."""
    g = [f"Αποφάσεις: {d['apofaseis_arxeio']['onoma']} ({d['apofaseis_arxeio']['sha256'][:12]})"]
    g += [f"Κτίριο {k}: {x['onoma']} ({x['sha256'][:12]})" for k, x in d["ifc"].items()]
    if d["ekdosi"]:
        g.append(f"Έκδοση που ελέγχεται: {d['ekdosi']}")
    g.append(f"Ανοχή {_ar(d['anoxi_m'])} m, {_ar(d['anoxi_m2'])} τ.μ.")
    for s, titlos in zip(SEIRA, TITLOI, strict=True):
        ap = [x for x in d["apofaseis"] if x["katastasi"] == s]
        g += ["", f"{titlos}: {len(ap)}"]
        for x in ap:
            ok = sum(m["katastasi"] == TIREITAI for m in x["meri"])
            g.append(f"- {x['kodikos']} {x['titlos']} ({x['pigi']['apo']}, {x['pigi']['pote'].replace('T', ' ')})")
            if s == ANAMENETAI:
                g.append(f"    μπαίνει στην έκδοση: {x['mpainei_se']}")
            if s != TIREITAI and ok:
                g.append(f"    τηρούνται {ok} από {len(x['meri'])} μέρη")
            for m in x["meri"]:
                if m["katastasi"] == TIREITAI:
                    continue
                pou = f"{m['ktirio']} · {m['ti']}" if m["ktirio"] else m["ti"]
                g.append(f"    {m['katastasi']} · {pou}")
                g += [f"      {x}" for x in m["logoi"][:MAX_GRAMMES]]
                if len(m["logoi"]) > MAX_GRAMMES:
                    g.append(f"      και άλλα {len(m['logoi']) - MAX_GRAMMES}, στο JSON")
    if d["antikatastathikan"]:
        g += ["", "ΑΝΤΙΚΑΤΑΣΤΑΘΗΚΑΝ, δεν ελέγχονται:"]
        g += [f"- {p} από την {n}" for p, n in d["antikatastathikan"].items()]
    return "\n".join(g) + "\n"
