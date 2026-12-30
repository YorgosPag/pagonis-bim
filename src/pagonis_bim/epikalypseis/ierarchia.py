"""Ποιο φέρον κόβει ποιο και τι πάει στον στατικό (ADR-0038). Μόνο κατάταξη: κανένα στερεό δεν κόβεται, το IFC μόνο
διαβάζεται.

Τα ζεύγη, ο όγκος και το βάθος έρχονται από την επίσημη αναφορά της πύλης (ADR-0029). Από το μοντέλο βγαίνουν ρόλος,
όγκος στοιχείου, κομμάτια μετά την κοπή (με οριζόντιες τομές) και δηλωμένη διατομή.
"""

from __future__ import annotations

import json
import re
import uuid
from collections import Counter
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field, fields
from itertools import pairwise
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import ifcopenshell.util.unit as uun
import numpy as np
import shapely

from ..entoles_koina import bcf
from ..katastasi.sovara import _onomata_layer, apotypoma, diavase_feronta, layers_ana_antikeimeno
from ..meleti.elegxoi import grapse_bcf
from ..plegma import etoima_trigona, plegmata
from .elegxos import _diastimata, _filtro
from .epilogi import Epilogi
from .pyli import EIDI_THESIS, Oria
from .somata import Plegma, anoixto_mikos, prosimos_ogkos, tomi

ARXEIO, ARXEIO_MD, ARXEIO_BCF = "ierarchia_feronta.json", "IERARCHIA_FERONTA.md", "pros_statiko.bcf"
EKDOSI = 2
ERGALEIO = "pagonis_bim.epikalypseis.ierarchia"
THEMELIO, PLAKA, KOLONA, TOIXIO, DOKARI = "themelio", "plaka", "kolona", "toixio", "dokari"
SEIRA = (THEMELIO, PLAKA, KOLONA, TOIXIO, DOKARI)
ONOMATA = {THEMELIO: "θεμέλιο", PLAKA: "πλάκα", KOLONA: "κολόνα", TOIXIO: "τοιχίο", DOKARI: "δοκάρι"}
# (κλάση, PredefinedType) → ρόλος. Ό,τι λείπει, και το NOTDEFINED, είναι άγνωστος ρόλος.
ROLOI: dict[tuple[str, str], str] = {
    **{("IfcFooting", t): THEMELIO for t in ("CAISSON_FOUNDATION", "FOOTING_BEAM", "PAD_FOOTING", "PILE_CAP")},
    ("IfcFooting", "STRIP_FOOTING"): THEMELIO,
    ("IfcSlab", "BASESLAB"): THEMELIO,
    **{("IfcSlab", t): PLAKA for t in ("FLOOR", "ROOF", "LANDING")},
    **{("IfcColumn", t): KOLONA for t in ("COLUMN", "PILASTER")},
    **{("IfcWall", t): TOIXIO for t in ("SHEAR", "SOLIDWALL", "STANDARD", "PARAPET", "RETAININGWALL")},
    **{("IfcBeam", t): DOKARI for t in ("BEAM", "T_BEAM", "SPANDREL", "EDGEBEAM", "LINTEL", "JOIST")},
}
POSOSTO, KOMMATIA, PLAKES, DIATOMI = "pososto", "kommatia", "plaka_se_plaka", "diatomi"
SYNOLO = "synoliko_pososto"
KRITIRIA = {
    POSOSTO: "χάνει μεγάλο μέρος του όγκου του",
    KOMMATIA: "η κοπή το εξαφανίζει ή το χωρίζει",
    PLAKES: "δύο πλάκες μπαίνουν η μία στην άλλη",
    DIATOMI: "η δηλωμένη διατομή διαφέρει από το σχήμα",
    SYNOLO: "όλες οι κοπές μαζί του παίρνουν μεγάλο μέρος του όγκου",
}
AMETRITA = ("anelegkto", "anoixto", "anapodo", "xoris_plegma", "opi_dyo_fores", *EIDI_THESIS)
DIASTASEIS = re.compile(r"\s*(\d+(?:[.,]\d+)?)\s*[×xXχΧ*]\s*(\d+(?:[.,]\d+)?)\s*")
PERITHORIO = 0.5  # m γύρω από τα στοιχεία, στο κουτί τομής του BCF
ORTHOGONIO = 0.98  # μέρος του περιγεγραμμένου ορθογωνίου που γεμίζει η τομή, αλλιώς δεν συγκρίνεται με β×h


@dataclass(frozen=True)
class PigiDiatomis:
    """Ιδιότητα με κείμενο «β×h», π.χ. «30×60», και η μονάδα της σε μέτρα."""

    pset: str
    idiotita: str
    monada_m: float


@dataclass(frozen=True)
class ParametroiIerarchias:
    seira: tuple[str, ...] = field(
        default=SEIRA, metadata={"pigi": "ADR-0038: IS 1200-2 για πλάκα, κολόνα, δοκάρι· τα άλλα χωρίς πηγή"}
    )
    max_pososto: float = field(default=0.25, metadata={"pigi": "χωρίς πηγή (ADR-0038): μέρος του όγκου που χάνεται"})
    plaka_se_plaka_m: float = field(default=0.02, metadata={"pigi": "χωρίς πηγή (ADR-0038): βάθος πλάκας σε πλάκα"})
    diatomi_m: float = field(default=0.02, metadata={"pigi": "χωρίς πηγή (ADR-0038): διαφορά δηλωμένης διατομής"})
    vima_m: float = field(default=0.02, metadata={"pigi": "χωρίς πηγή: μέγιστη απόσταση τομών για τα κομμάτια"})
    pigi_diatomis: PigiDiatomis | None = field(
        default=None, metadata={"pigi": "του έργου· χωρίς αυτήν μόνο το IfcRectangleProfileDef του υλικού"}
    )


def diavase_parametrous(p: Path | None) -> ParametroiIerarchias:
    if p is None:
        return ParametroiIerarchias()
    d = _json(p)
    gnosta = {x.name for x in fields(ParametroiIerarchias)}
    if not isinstance(d, dict) or set(d) - gnosta:
        raise ValueError(f"{p.name}: δεκτές παράμετροι {', '.join(sorted(gnosta))}")
    if "seira" in d:
        if not isinstance(d["seira"], list) or sorted(map(str, d["seira"])) != sorted(SEIRA):
            raise ValueError(f"{p.name}: η seira θέλει από μία φορά τα {', '.join(SEIRA)}")
        d["seira"] = tuple(d["seira"])
    for k in ("max_pososto", "plaka_se_plaka_m", "diatomi_m", "vima_m"):
        if k in d and (not _arithmos(d[k]) or d[k] <= 0 or (k == "max_pososto" and d[k] > 1)):
            raise ValueError(f"{p.name}: άκυρη τιμή στο {k}")
    if d.get("pigi_diatomis") is not None:
        x = d["pigi_diatomis"]
        if not isinstance(x, dict) or set(x) != {"pset", "idiotita", "monada_m"} or not _arithmos(x["monada_m"]):
            raise ValueError(f"{p.name}: pigi_diatomis = pset, idiotita, monada_m")
        d["pigi_diatomis"] = PigiDiatomis(str(x["pset"]), str(x["idiotita"]), float(x["monada_m"]))
    return ParametroiIerarchias(**d)


def _arithmos(x: Any) -> bool:
    return isinstance(x, int | float) and not isinstance(x, bool)


def _json(p: Path) -> Any:
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise ValueError(f"{p.name}: άκυρο JSON ({e})") from e


def rolos(e: Any) -> str | None:
    """Ο ρόλος από κλάση και PredefinedType, ποτέ από το όνομα. `None`: άγνωστος."""
    klasi = "IfcWall" if e.is_a("IfcWall") else str(e.is_a())
    return ROLOI.get((klasi, str(uel.get_predefined_type(e) or "")))


def prokataskevasmeno(e: Any) -> bool:
    ps = uel.get_pset(e, "Pset_ConcreteElementGeneral") or {}
    times = " ".join(str(ps.get(k) or "") for k in ("CastingMethod", "ConstructionMethod"))
    return "PRECAST" in re.sub(r"[^A-Z]", "", times.upper())


@dataclass(frozen=True)
class Meros:
    """Ένα στοιχείο ζεύγους, όπως το χρειάζεται η κατάταξη."""

    gid: str
    klasi: str
    onoma: str
    orofos: str
    rolos: str | None
    plegma: Plegma | None
    ogkos: float = 0.0
    provlima: str = ""  # γιατί δεν κρίνεται αυτόματα, όποιο κι αν είναι το ζεύγος

    def json(self) -> dict[str, Any]:
        return {"global_id": self.gid, "klasi": self.klasi, "onoma": self.onoma, "orofos": self.orofos}


def poio_kovei(a: Meros, b: Meros, par: ParametroiIerarchias) -> tuple[Meros, Meros, str]:
    """(μένει ακέραιο, κόβεται, κανόνας)."""
    if a.rolos is None or b.rolos is None:
        raise ValueError("άγνωστος ρόλος")
    if a.rolos != b.rolos:
        x, y = sorted((a, b), key=lambda m: par.seira.index(str(m.rolos)))
        return x, y, f"{ONOMATA[str(x.rolos)]} πριν από {ONOMATA[str(y.rolos)]}"
    if abs(a.ogkos - b.ogkos) > Oria().ogkos_m3:
        x, y = (a, b) if a.ogkos > b.ogkos else (b, a)
        return x, y, "ίδια κατηγορία, μεγαλύτερος όγκος"
    x, y = (a, b) if a.gid < b.gid else (b, a)
    return x, y, "ίδια κατηγορία και όγκος, μικρότερο GlobalId"


def _stathmes(*pl: Plegma, z0: float, z1: float, vima: float) -> tuple[Any, Any]:
    """Μέση στάθμη και ύψος κάθε φέτας: καμία φέτα δεν περνά από κορυφή των δύο σωμάτων."""
    z = np.concatenate([v[:, 2] for v, _ in pl])
    z = np.unique(np.r_[z0, z1, z[(z > z0) & (z < z1)]])
    z = z[np.r_[True, np.diff(z) > 1e-5]]
    oria = np.concatenate(
        [np.linspace(a, b, max(1, int(np.ceil((b - a) / vima))) + 1)[:-1] for a, b in pairwise(z.tolist())]
    )
    oria = np.r_[oria, z1]
    return (oria[1:] + oria[:-1]) / 2, np.diff(oria)


def kommatia(tomes: list[Any], ypsi: Any, oria: Oria) -> list[tuple[float, int, int]]:
    """(όγκος, πρώτη φέτα, τελευταία) κάθε συνεχόμενου κομματιού. Φλούδες κάτω από τα όρια της πύλης δεν μετρούν."""
    goneas: list[int] = []
    komvoi: list[tuple[Any, int]] = []

    def riza(i: int) -> int:
        while goneas[i] != i:
            i = goneas[i]
        return i

    prin: list[int] = []
    for n, t in enumerate(tomes):
        tora = []
        katharo = t.buffer(-oria.vathos_m / 2, join_style="mitre").buffer(oria.vathos_m / 2, join_style="mitre")
        for p in shapely.get_parts(katharo):
            if p.area <= 0:
                continue
            i = len(goneas)
            goneas.append(i)
            komvoi.append((p, n))
            tora.append(i)
            for j in prin:
                if komvoi[j][0].intersection(p).area > oria.vathos_m**2:
                    goneas[riza(j)] = riza(i)
        prin = tora
    r: dict[int, tuple[float, int, int]] = {}
    for i, (p, n) in enumerate(komvoi):
        o, a, b = r.get(riza(i), (0.0, n, n))
        r[riza(i)] = o + float(p.area) * float(ypsi[n]), min(a, n), max(b, n)
    return sorted((x for x in r.values() if x[0] > oria.ogkos_m3), reverse=True)


def _kovetai_kala(menei: Meros, kovetai: Meros, vima: float) -> str:
    """Κενό όταν μένει ένα κομμάτι, αλλιώς τι συμβαίνει. Κατακόρυφο που περνά ολόκληρη πλάκα επιτρέπεται να χωρίσει."""
    if menei.plegma is None or kovetai.plegma is None:
        raise ValueError("στοιχείο χωρίς σώμα")
    oria, v = Oria(), kovetai.plegma[0]
    zs, ypsi = _stathmes(kovetai.plegma, menei.plegma, z0=float(v[:, 2].min()), z1=float(v[:, 2].max()), vima=vima)
    prin = [tomi(kovetai.plegma, float(z)) for z in zs]
    meta = [p.difference(tomi(menei.plegma, float(z))) for p, z in zip(prin, zs, strict=True)]
    k0, k1 = kommatia(prin, ypsi, oria), kommatia(meta, ypsi, oria)
    if not k1:
        return "δεν μένει τίποτα"
    if len(k1) <= len(k0):
        return ""
    seira = sorted(k1, key=lambda x: x[1])
    pano_kato = all(a[2] < b[1] for a, b in pairwise(seira))
    if menei.rolos == PLAKA and kovetai.rolos in (KOLONA, TOIXIO) and pano_kato:
        return ""
    return f"μένουν {len(k1)} κομμάτια από {len(k0)}"


def dilomeni_diatomi(e: Any, monada: float, pigi: PigiDiatomis | None) -> tuple[float, float] | str:
    """(β, h) σε μέτρα, ή γιατί δεν υπάρχει."""
    if pigi is not None and (t := uel.get_pset(e, pigi.pset, pigi.idiotita)) is not None:
        m = DIASTASEIS.fullmatch(str(t))
        if m is None:
            return "η δηλωμένη διατομή δεν είναι β×h"
        b, h = (float(x.replace(",", ".")) * pigi.monada_m for x in m.groups())
        return b, h
    y: Any = uel.get_material(e, should_skip_usage=True)
    if y is not None and y.is_a("IfcMaterialProfileSet") and len(y.MaterialProfiles) == 1:
        p = y.MaterialProfiles[0].Profile
        if p is not None and p.is_a("IfcRectangleProfileDef"):
            return float(p.XDim) * monada, float(p.YDim) * monada
    return "δεν υπάρχει δηλωμένη διατομή"


def _plevres(p: Any) -> tuple[float, float] | None:
    """Μικρή και μεγάλη πλευρά, μόνο όταν το σχήμα είναι ορθογώνιο."""
    if p.is_empty:
        return None
    o = shapely.minimum_rotated_rectangle(p)
    if o.geom_type != "Polygon" or p.area < ORTHOGONIO * o.area:
        return None
    x = np.array(o.exterior.coords)
    a, b = sorted(np.linalg.norm(np.diff(x[:3], axis=0), axis=1).tolist())
    return float(a), float(b)


def _ypsi_me_plaka(pl: Plegma, plakes: Iterable[Plegma], anoxi: float) -> list[float]:
    """Ύψος σε σημεία του άξονα: μόνο του, με την πλάκα από πάνω, με την πλάκα από κάτω. Ποτέ και με τις δύο."""
    v, t = pl
    k = shapely.minimum_rotated_rectangle(shapely.convex_hull(shapely.MultiPoint(v[:, :2])))
    if k.geom_type != "Polygon":
        return []
    c = np.array(k.exterior.coords)[:4]
    if np.linalg.norm(c[1] - c[0]) < np.linalg.norm(c[2] - c[1]):
        c = np.roll(c, -1, axis=0)
    arxi, telos = (c[0] + c[3]) / 2, (c[1] + c[2]) / 2
    r = []
    for m in (0.2513, 0.4987, 0.7491):  # όχι ακριβώς στη μέση, εκεί πέφτουν ακμές τριγώνων
        q = arxi + (telos - arxi) * m
        dika = _akti(v[t], q)
        if not dika:
            continue
        lo, hi = dika[0][0], dika[-1][1]
        r.append(hi - lo)
        alla = sorted(x for w, s in plakes for x in _akti(w[s], q))
        pano, kato = hi, lo
        for a, b in alla:
            if a <= pano + anoxi and b >= lo - anoxi:
                pano = max(pano, b)
        for a, b in reversed(alla):
            if b >= kato - anoxi and a <= hi + anoxi:
                kato = min(kato, a)
        r += [pano - lo, hi - kato]
    return r


def _akti(tr: Any, q: Any) -> list[tuple[float, float]]:
    x, y = float(q[0]), float(q[1])
    tr = _filtro(tr, np.array([x, y, 0, x, y, 0]))
    if not len(tr):
        return []
    z, kalo = _diastimata(tr, np.array([x]), np.array([y]))
    s = z[0][np.isfinite(z[0])]
    return list(zip(s[::2].tolist(), s[1::2].tolist(), strict=True)) if kalo[0] else []


def elegxos_diatomis(m: Meros, dil: tuple[float, float] | str, plakes: Iterable[Plegma], anoxi: float) -> str | bool:
    """`True` συμφωνεί, `False` διαφέρει, κείμενο: δεν ελέγχθηκε και γιατί."""
    if isinstance(dil, str):
        return dil
    if m.plegma is None or m.rolos not in (KOLONA, TOIXIO, DOKARI):
        return "δεν συγκρίνεται διατομή σε αυτόν τον ρόλο"
    v = m.plegma[0]
    if m.rolos == DOKARI:
        pl = _plevres(shapely.convex_hull(shapely.MultiPoint(v[:, :2])))
        ypsi = _ypsi_me_plaka(m.plegma, plakes, Oria().vathos_m)
        if pl is None or not ypsi:
            return "το σχήμα δεν είναι ευθύγραμμο δοκάρι"
        return abs(pl[0] - dil[0]) <= anoxi and min(abs(y - dil[1]) for y in ypsi) <= anoxi
    z0, z1 = float(v[:, 2].min()), float(v[:, 2].max())
    pl = _plevres(tomi(m.plegma, z0 + (z1 - z0) * 0.4987))
    if pl is None:
        return "η οριζόντια τομή δεν είναι ορθογώνιο"
    b, h = sorted(dil)
    if m.rolos == KOLONA:
        return abs(pl[0] - b) <= anoxi and abs(pl[1] - h) <= anoxi
    # τοιχίο: πάχος, και μήκος ή ύψος, γιατί το τοίχωμα δηλώνεται και σαν ψηλό δοκάρι
    alla = [pl[1], *_ypsi_me_plaka(m.plegma, plakes, Oria().vathos_m)]
    return abs(pl[0] - b) <= anoxi and min(abs(y - h) for y in alla) <= anoxi


@dataclass(frozen=True)
class Zevgos:
    a: Meros
    b: Meros
    ogkos: float
    vathos: float
    thesi: list[float]
    eidos: str = "epikalypsi"
    id: str = ""


def katataxi(z: Zevgos, par: ParametroiIerarchias, diatomes: dict[str, str | bool]) -> dict[str, Any]:
    """Ένα ζεύγος: `lista` = kopes, asymfonies ή den_krithikan, με τον λόγο."""
    koino = {"id": z.id, "ogkos_m3": z.ogkos, "vathos_m": z.vathos, "thesi": z.thesi}
    logoi = [f"«{m.onoma or m.gid}»: {m.provlima}" for m in (z.a, z.b) if m.provlima]
    logoi += [f"«{m.onoma or m.gid}»: άγνωστος ρόλος" for m in (z.a, z.b) if m.rolos is None]
    if z.eidos == "diplo":
        logoi.append("το ίδιο στοιχείο δύο φορές")
    elif z.eidos in AMETRITA:
        logoi.append("η πύλη δεν μέτρησε το ζεύγος")
    elif z.ogkos <= 0:
        logoi.append("ζεύγος χωρίς κοινό όγκο")
    if logoi:
        return koino | {"lista": "den_krithikan", "a": z.a.json(), "b": z.b.json(), "logos": " · ".join(logoi)}
    menei, kovetai, kanonas = poio_kovei(z.a, z.b, par)
    pososto = z.ogkos / kovetai.ogkos
    r = koino | {"kovei": menei.json(), "kovetai": kovetai.json(), "pososto": round(pososto, 5), "kanonas": kanonas}
    kritiria: dict[str, str] = {}
    if pososto > par.max_pososto:
        kritiria[POSOSTO] = f"χάνει το {pososto:.1%} του όγκου του, όριο {par.max_pososto:.0%}"
    if ti := _kovetai_kala(menei, kovetai, par.vima_m):
        kritiria[KOMMATIA] = ti
    if menei.rolos == kovetai.rolos == PLAKA and z.vathos > par.plaka_se_plaka_m:
        kritiria[PLAKES] = f"βάθος {z.vathos * 100:.1f} εκ., όριο {par.plaka_se_plaka_m * 100:g} εκ."
    diaforetika = [m.onoma or m.gid for m in (menei, kovetai) if diatomes.get(m.gid) is False]
    if diaforetika:
        kritiria[DIATOMI] = "άλλη διατομή από τη δηλωμένη: " + ", ".join(diaforetika)
    r["diatomi"] = {
        k: "συμφωνεί" if x is True else "διαφέρει" if x is False else f"δεν ελέγχθηκε: {x}"
        for k, m in (("kovei", menei), ("kovetai", kovetai))
        for x in [diatomes.get(m.gid, "δεν υπάρχει δηλωμένη διατομή")]
    }
    return r | ({"lista": "asymfonies", "kritiria": kritiria} if kritiria else {"lista": "kopes"})


def krine_synola(listes: dict[str, list[dict[str, Any]]], par: ParametroiIerarchias) -> None:
    """Το όριο ισχύει και για όλες τις κοπές ενός στοιχείου μαζί: αν το περνά, πάνε όλες στον στατικό.

    Κομμάτι που το κόβουν δύο στοιχεία μετρά δύο φορές, άρα το σύνολο βγαίνει ίσο ή μεγαλύτερο από το πραγματικό."""
    synolika = Counter[str]()
    for x in listes["kopes"]:
        synolika[x["kovetai"]["global_id"]] += x["pososto"]
    kopes = []
    for x in listes["kopes"]:
        synolo = synolika[x["kovetai"]["global_id"]]
        x["pososto_se_oles_tis_kopes"] = round(synolo, 5)
        if synolo > par.max_pososto:
            ti = f"όλες οι κοπές του μαζί παίρνουν το {synolo:.1%} του όγκου, όριο {par.max_pososto:.0%}"
            listes["asymfonies"].append(x | {"kritiria": {SYNOLO: ti}})
        else:
            kopes.append(x)
    listes["kopes"] = kopes


def erotiseis(asymfonies: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ένα θέμα ανά ερώτηση: ίδιο πρώτο κριτήριο και ίδιο στοιχείο που κόβει. Στο σύνολο κοπών, ίδιο που κόβεται."""
    omades: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for x in asymfonies:
        kritirio = next(iter(x["kritiria"]))
        omades.setdefault((kritirio, x["kovetai" if kritirio == SYNOLO else "kovei"]["global_id"]), []).append(x)
    r = []
    for (kritirio, gid), xs in sorted(omades.items()):
        koino, alla = ("kovetai", "kovei") if kritirio == SYNOLO else ("kovei", "kovetai")
        gids = sorted({x[alla]["global_id"] for x in xs})
        r.append(
            {
                "guid": str(uuid.uuid5(uuid.NAMESPACE_URL, "/".join(("pagonis-bim/ierarchia", kritirio, gid, *gids)))),
                "titlos": f"{xs[0][koino]['onoma']}: {KRITIRIA[kritirio]} ({len(xs)})",
                "kritirio": kritirio,
                "global_ids": [gid, *gids],
                "kovontai": sorted({x["kovetai"]["global_id"] for x in xs}),
                "zevgi": [x["id"] for x in xs],
                "keimeno": _keimeno_erotisis(xs, kritirio),
            }
        )
    return r


def _keimeno_erotisis(xs: list[dict[str, Any]], kritirio: str) -> str:
    if kritirio == SYNOLO:
        g = [f"Τι βλέπουμε: στο «{xs[0]['kovetai']['onoma']}» {xs[0]['kritiria'][SYNOLO]}. Το κόβουν:"]
        grammes = [(x["kovei"]["onoma"], f"παίρνει το {x['pososto']:.1%}") for x in xs]
    else:
        g = [f"Τι βλέπουμε: τα παρακάτω στοιχεία μπαίνουν μέσα στο «{xs[0]['kovei']['onoma']}»."]
        grammes = [(x["kovetai"]["onoma"], " · ".join(x["kritiria"].values())) for x in xs]
    for x, (onoma, ti) in zip(xs, grammes, strict=True):
        g.append(f"- {onoma}: {ti}. Θέση ({', '.join(f'{c:.2f}' for c in x['thesi'])}) m.")
    g.append("Ερώτηση: είναι σωστή η στάθμη, η θέση και η διατομή; Αν όχι, ποια είναι η σωστή τιμή;")
    g.append("Δεν άλλαξε τίποτα στο μοντέλο.")
    return "\n".join(g)


def _pianei(e: Any, epiloges: list[Epilogi], layers: dict[int, list[str]]) -> bool:
    return any(x.pianei(e, _onomata_layer(e, layers)) for x in epiloges)


def ierarchia(
    ifc: Path, pyli: Path, ergo: Path, par: ParametroiIerarchias | None = None, nimata: int | None = None
) -> dict[str, Any]:
    """Κατάταξη όλων των ζευγών φέροντος με φέρον που σταματούν την επίσημη πύλη."""
    par = par or ParametroiIerarchias()
    d = _json(pyli)
    if not isinstance(d, dict) or not {"sha256_ifc", "vathmida", "evrimata"} <= set(d):
        raise ValueError(f"{pyli.name}: δεν είναι αναφορά της πύλης επικαλύψεων")
    sha = apotypoma(ifc)
    if d["sha256_ifc"] != sha:
        raise ValueError(f"η αναφορά {pyli.name} είναι για άλλο IFC")
    if d["vathmida"] != "episimi":
        raise ValueError("η πρόχειρη πύλη κοιτάζει μόνο ό,τι άλλαξε: χρειάζεται η επίσημη")
    epiloges = diavase_feronta(ergo)
    f = ifcopenshell.open(str(ifc))
    layers, monada = layers_ana_antikeimeno(f), float(uun.calculate_unit_scale(f, "LENGTHUNIT"))
    lathi = [e for e in d["evrimata"] if e["kathestos"] == "lathos"]
    zevgi = [e for e in d["evrimata"] if e["a"] and e["b"]]
    st = {g: f.by_guid(g) for g in {e[k]["global_id"] for e in zevgi for k in "ab"}}
    feron = {g for g, e in st.items() if e.Representation is not None and _pianei(e, epiloges, layers)}
    mesa = [e for e in zevgi if e["a"]["global_id"] in feron and e["b"]["global_id"] in feron]
    krinontai = [e for e in mesa if e["kathestos"] == "lathos"]
    kaka = {e["a"]["global_id"]: e["logos"] or e["eidos"] for e in lathi if not e["b"] and e["eidos"] in AMETRITA}

    xreiazontai = {e[k]["global_id"] for e in krinontai for k in "ab"}
    plakes = [
        e
        for e in f.by_type("IfcSlab")
        if e.Representation is not None and rolos(e) in (PLAKA, THEMELIO) and _pianei(e, epiloges, layers)
    ]
    ola = {e.id(): e for e in [*(st[g] for g in xreiazontai), *plakes]} if krinontai else {}
    pl = etoima_trigona(f, list(ola.values()))
    pl |= plegmata(f, [e for i, e in ola.items() if i not in pl], nimata=nimata)
    meri = {}
    for x in (e[k] for e in krinontai for k in "ab"):
        g = x["global_id"]
        e, p = st[g], pl.get(st[g].id())
        ogkos = prosimos_ogkos(p) if p is not None and len(p[1]) else 0.0
        provlima = ""
        if p is None or not len(p[1]):
            provlima = "δεν έχει σώμα που να διαβάζεται"
        elif g in kaka:
            provlima = f"η πύλη το βρήκε λάθος σώμα ({kaka[g]})"
        elif ogkos <= 0 or anoixto_mikos(p, Oria().korifi_m)[0] > Oria().anoixto_m:
            provlima = "το σώμα του δεν κλείνει"
        elif prokataskevasmeno(e):
            provlima = "προκατασκευασμένο"
        meri[g] = Meros(g, e.is_a(), x["onoma"], x["orofos"], rolos(e), p, ogkos, provlima)

    somata_plakon = {e.id(): pl[e.id()] for e in plakes if e.id() in pl}
    diatomes: dict[str, str | bool] = {}
    for g, m in meri.items():
        if not m.provlima and m.rolos is not None:
            geitones = _geitonikes(m, somata_plakon, st[g].id())
            dil = dilomeni_diatomi(st[g], monada, par.pigi_diatomis)
            diatomes[g] = elegxos_diatomis(m, dil, geitones, par.diatomi_m)
    listes: dict[str, list[dict[str, Any]]] = {"kopes": [], "asymfonies": [], "den_krithikan": []}
    for e in krinontai:
        a, b = meri[e["a"]["global_id"]], meri[e["b"]["global_id"]]
        z = Zevgos(a, b, float(e["ogkos_m3"]), float(e["vathos_m"]), e["thesi"], e["eidos"], str(e.get("id", "")))
        x = katataxi(z, par, diatomes)
        listes[x.pop("lista")].append(x)
    krine_synola(listes, par)
    er = erotiseis(listes["asymfonies"])
    for x in er:
        v = np.concatenate([meri[g].plegma[0] for g in x["kovontai"]])  # type: ignore[index]
        x["kouti"] = [round(float(c), 3) for c in (*(v.min(0) - PERITHORIO), *(v.max(0) + PERITHORIO))]
    prok = asdict(ParametroiIerarchias())
    return {
        "ekdosi": EKDOSI,
        "ergaleio": ERGALEIO,
        "ifc": ifc.name,
        "ifc_sha256": sha,
        "pyli": {"arxeio": pyli.name, "sha256": apotypoma(pyli)},
        "ergo": {"arxeio": ergo.name, "sha256": apotypoma(ergo)},
        "parametroi": {
            x.name: {
                "timi": (t := asdict(par)[x.name]),
                "pigi": x.metadata["pigi"],
                **({"prokathorismeni": prok[x.name]} if t != prok[x.name] else {}),
            }
            for x in fields(par)
        },
        "synolo": {
            "zevgi": len(krinontai),
            **{k: len(v) for k, v in listes.items()},
            "dilomena_ekso": len(mesa) - len(krinontai),
            "erotiseis": len(er),
        },
        **listes,
        "erotiseis": er,
    }


def _geitonikes(m: Meros, plakes: dict[int, Plegma], idio: int) -> list[Plegma]:
    if m.plegma is None:
        return []
    lo, hi = m.plegma[0].min(0) - 0.01, m.plegma[0].max(0) + 0.01
    return [p for i, p in plakes.items() if i != idio and (p[0].min(0) <= hi).all() and (p[0].max(0) >= lo).all()]


def _md(d: dict[str, Any]) -> str:
    s = d["synolo"]
    g = [f"# Ιεραρχία φέροντα · {d['ifc']}", "", f"sha256 `{d['ifc_sha256']}`", ""]
    g += ["Μόνο κατάταξη (ADR-0038). Κανένα στερεό δεν κόπηκε και το IFC δεν άλλαξε.", ""]
    g += ["| Ζεύγη φέροντος με φέρον | Πλήθος |", "|---|---:|", f"| σύνολο | {s['zevgi']} |"]
    g += [f"| λύνονται με ιεραρχία | {s['kopes']} |", f"| ασυμφωνίες για τον στατικό | {s['asymfonies']} |"]
    g += [f"| δεν λύνονται αυτόματα | {s['den_krithikan']} |", ""]
    if s["dilomena_ekso"]:
        g += [f"Άλλα {s['dilomena_ekso']} ζεύγη τα δικαιολογεί ήδη το IFC ή κανόνας της πύλης και δεν κρίθηκαν.", ""]

    def p(x: dict[str, Any]) -> str:
        return f"{x['onoma']} `{x['global_id']}`".replace("|", "/")

    def metra(x: dict[str, Any]) -> str:
        return f"{x['ogkos_m3'] * 1e6:.0f} | {x['vathos_m'] * 100:.2f}"

    if d["kopes"]:
        g += [
            "## Κοπές",
            "",
            "| id | Μένει ακέραιο | Κόβεται | κ.εκ. | βάθος εκ. | % | Κανόνας | Διατομή αυτού που κόβεται |",
        ]
        g += ["|---|---|---|---:|---:|---:|---|---|"]
        g += [
            f"| {x['id']} | {p(x['kovei'])} | {p(x['kovetai'])} | {metra(x)} "
            f"| {x['pososto'] * 100:.2f} | {x['kanonas']} | {x['diatomi']['kovetai']} |"
            for x in d["kopes"]
        ] + [""]
    if d["asymfonies"]:
        g += ["## Ασυμφωνίες για τον στατικό", "", "| id | Μένει ακέραιο | Κόβεται | κ.εκ. | βάθος εκ. | Γιατί |"]
        g += ["|---|---|---|---:|---:|---|"]
        g += [
            f"| {x['id']} | {p(x['kovei'])} | {p(x['kovetai'])} | {metra(x)} | {' · '.join(x['kritiria'].values())} |"
            for x in d["asymfonies"]
        ] + [""]
    if d["den_krithikan"]:
        g += ["## Δεν λύνονται αυτόματα", "", "| id | A | B | Γιατί |", "|---|---|---|---|"]
        g += [f"| {x['id']} | {p(x['a'])} | {p(x['b'])} | {x['logos']} |" for x in d["den_krithikan"]] + [""]
    g += ["## Παράμετροι", "", "| Παράμετρος | Τιμή | Πηγή |", "|---|---|---|"]
    for k, x in d["parametroi"].items():
        allagi = f" (**άλλαξε**, προεπιλογή {x['prokathorismeni']})" if "prokathorismeni" in x else ""
        g.append(f"| `{k}` | {x['timi']}{allagi} | {x['pigi']} |")
    return "\n".join(g) + "\n"


def grapse(d: dict[str, Any], fakelos: Path) -> list[Path]:
    fakelos.mkdir(parents=True, exist_ok=True)
    pj, pm, pb = (fakelos / n for n in (ARXEIO, ARXEIO_MD, ARXEIO_BCF))
    pj.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    pm.write_text(_md(d), encoding="utf-8", newline="\n")
    pb.unlink(missing_ok=True)
    if not d["erotiseis"]:
        return [pj, pm]
    themata = [
        bcf.NeoThema(
            guid=x["guid"],
            titlos=x["titlos"][:255],
            tipos="Request",
            katastasi="Open",
            perigrafi=x["keimeno"],
            guids_stoixeion=x["global_ids"],
            kouti=tuple(x["kouti"]),
        )
        for x in d["erotiseis"]
    ]
    grapse_bcf(themata, pb, syggrafeas=ERGALEIO)
    return [pj, pm, pb]
