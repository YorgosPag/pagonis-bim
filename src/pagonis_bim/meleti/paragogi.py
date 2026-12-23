# mypy: disallow-untyped-calls=False
"""ΜΕΛ-ΟΛΑ (pagonis-elegxoi#454), φάση 1: το JSON «Κάτοψη μελέτης» για κάθε ακίνητο, από το IFC (Κ-099).

Μόνο ανάγνωση του IFC. Το σχήμα είναι αυτό που διαβάζει η σελίδα `meleti.html` (ίδια κλειδιά με το χειροποίητο
A-DI-2.03.json). Χωρίς έπιπλα και Η/Μ: οι πίνακές τους μένουν κενοί, με σημείωση «χωρίς επίπλωση ακόμη».
Δεν επινοείται τίποτα: ό,τι δεν υπάρχει στο IFC καταγράφεται ανά ακίνητο στο `elleipsi`.

Από το IFC, ανά ακίνητο (IfcSpace χωρίς ObjectType) και τον όροφο του (κατώτερου) επιπέδου του:

- **rooms**: τα IfcSpace «ΔΩΜΑΤΙΟ» με τον ίδιο `Κωδικός_ακινήτου` (αποτύπωμα, NetFloorArea, Height, Category).
- **walls / walls3d**: τομή τοίχων / κολονών στο ύψος τομής, κομμένη στο ακίνητο (+ περιθώριο). Υλικό σελίδας από
  το υλικό IFC, το πάχος και το τι υπάρχει από την άλλη πλευρά (άλλο ακίνητο, κοινόχρηστο, έξω).
- **etics, beams, lintels, balc, parapets**: επενδύσεις ETICS, δοκοί, πρέκια, πλάκα εξώστη, κιγκλιδώματα.
- **anoigmata / koufwmata**: τα κουφώματα (IfcDoor / IfcWindow ή τα μέρη τους) που ακουμπούν το ακίνητο.

Τα στατικά στοιχεία του έργου (εταιρεία, θέση, ΕΡΓΟ, υλικά) δεν μπαίνουν στο repository: έρχονται από ένα
«πρότυπο» (π.χ. το χειροποίητο JSON) με το `protypo`.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Any

import ifcopenshell.util.element as uel
from shapely.geometry import MultiPoint, Polygon
from shapely.ops import unary_union

from ..domatia.anagnosi import KLASEIS_TOIXON, Orofos, _orofos_tou, monades_koufomaton, orofoi_ifc
from ..plegma import plegmata
from ..symfiliosi.geometria import Plegma, apotyposa, enosi, kommatia, orthogonio, tomi

ARXEIO_PARAMETRON = "parametroi_meletis.json"
ARXEIO_ANAFORAS = "anafora_meletis.json"
ARXEIO_BCF = "elegxoi_epiplosis.bcf"
EKTOS_SXEDIOU = -100000.0  # οικοδομική γραμμή που δεν υπάρχει στο IFC: εκτός σχεδίου
PINAKES_EPIPLOSIS = (
    "epipla",
    "zwnes",
    "diadromh",
    "portes_syskeywn",
    "fylla_ntoulapas",
    "ragues",
    "symvola",
    "krisimes",
    "metopes",
    "metopes_elegxos",
    "themata",
)
LATINIKA_KTIRIA = {"A": "Α", "B": "Β", "C": "Γ", "D": "Δ"}


# --------------------------------------------------------------------------------------------------------- παράμετροι


def parametroi(allages: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Οι τιμές των παραμέτρων (ΠΑΡ-01): προεπιλογές του πακέτου, με τις `allages` από πάνω (ίδια κλειδιά)."""
    keimeno = resources.files(__package__).joinpath(ARXEIO_PARAMETRON).read_text(encoding="utf-8")
    pl: dict[str, Any] = json.loads(keimeno)
    timi = {k: v["timi"] for k, v in pl.items() if not k.startswith("_")}
    for k, v in (allages or {}).items():
        if k.startswith("_"):
            continue
        if k not in timi:
            raise ValueError(f"άγνωστη παράμετρος μελέτης: {k}")
        timi[k] = v["timi"] if isinstance(v, dict) and "timi" in v else v
    return timi


def piges_parametron() -> dict[str, str]:
    keimeno = resources.files(__package__).joinpath(ARXEIO_PARAMETRON).read_text(encoding="utf-8")
    pl: dict[str, Any] = json.loads(keimeno)
    return {k: str(v["pigi"]) for k, v in pl.items() if not k.startswith("_")}


# ------------------------------------------------------------------------------------------------------ ανάγνωση IFC


@dataclass
class Xoros:
    e: Any
    kodikos: str | None  # το ακίνητο στο οποίο ανήκει (None = κοινόχρηστο)
    orofos: str | None
    kato: Any


@dataclass
class Stoixeio:
    e: Any
    zmin: float
    zmax: float
    plegma: Plegma


@dataclass
class Montelo:
    orofoi: list[Orofos]
    akinita: list[Xoros]
    domatia: list[Xoros]
    alloi_xoroi: list[Xoros]  # ημιυπαίθριοι, σκάλες, κοινόχρηστοι τοίχοι κλιμακοστασίου
    toixoi: list[Stoixeio]
    etics: list[Stoixeio]
    dokoi: list[Stoixeio]
    plakes: list[Stoixeio]
    kagkela: list[Stoixeio]
    koufomata: list[tuple[Any, list[Stoixeio]]]
    f: Any = None  # κρατά ζωντανό το αρχείο όσο ζουν οι οντότητές του


def _ylika(e: Any) -> list[str]:
    return [str(m.Name or "") for m in uel.get_materials(e)]


def _exei(keimeno: str, motiva: Iterable[str]) -> bool:
    return any(m and m in keimeno for m in motiva)


def _kodikos_akinitou(e: Any) -> str | None:
    ps = uel.get_psets(e)
    for onoma in ("PGH_Δωμάτιο", "PGH_Χώρος_ακινήτου"):
        k = ps.get(onoma, {}).get("Κωδικός_ακινήτου")
        if k:
            return str(k)
    return None


def diavase(f: Any, par: Mapping[str, Any], *, nimata: int | None = None) -> Montelo:
    """Ό,τι χρειάζεται η γεννήτρια, σε μέτρα κόσμου. Δεν αλλάζει το αρχείο."""
    on = par["onomata"]
    xoroi = [s for s in f.by_type("IfcSpace") if s.Representation is not None]
    toixoi = [e for k in KLASEIS_TOIXON for e in f.by_type(k)]
    etics = [e for e in f.by_type("IfcCovering") if any(_exei(y, on["etics_ylika"]) for y in _ylika(e))]
    dokoi = list(f.by_type("IfcBeam"))
    plakes = [e for e in f.by_type("IfcSlab") if _exei(str(e.Name or ""), on["exostis"])]
    kagkela = list(f.by_type("IfcRailing"))
    monades = monades_koufomaton(f)
    mere = [m for _, ms in monades for m in ms]
    pl = plegmata(f, xoroi + toixoi + etics + dokoi + plakes + kagkela + mere, nimata=nimata)

    def st(es: list[Any]) -> list[Stoixeio]:
        ap = []
        for e in es:
            if e.id() in pl:
                p = pl[e.id()]
                ap.append(Stoixeio(e, float(p[0][:, 2].min()), float(p[0][:, 2].max()), p))
        return ap

    akinita, domatia, alloi = [], [], []
    for s in xoroi:
        if s.id() not in pl:
            continue
        kato = apotyposa(pl[s.id()])
        if kato.is_empty:
            continue
        x = Xoros(s, _kodikos_akinitou(s), _orofos_tou(s), kato)
        if s.ObjectType is None:
            x.kodikos = x.kodikos or str(s.Name)
            akinita.append(x)
        elif s.ObjectType == on["domatio_objecttype"]:
            domatia.append(x)
        else:
            alloi.append(x)
    koufomata = [(e, st(ms)) for e, ms in monades]
    return Montelo(
        orofoi_ifc(f),
        akinita,
        domatia,
        alloi,
        st(toixoi),
        st(etics),
        st(dokoi),
        st(plakes),
        st(kagkela),
        [(e, s) for e, s in koufomata if s],
        f,
    )


# -------------------------------------------------------------------------------------------------------- γεωμετρία


class Plaisio:
    """Κόσμος (m) → σελίδα (εκ.): x = (X − x0)·k, z = (Y − y0)·k."""

    def __init__(self, timi: Mapping[str, float]) -> None:
        self.x0, self.y0, self.k = float(timi["x0"]), float(timi["y0"]), float(timi["ana_metro"])

    def simeio(self, x: float, y: float) -> list[float]:
        return [round((x - self.x0) * self.k, 1), round((y - self.y0) * self.k, 1)]

    def polygono(self, q: Any) -> list[list[float]]:
        c = list(q.exterior.coords)[:-1]
        ap: list[list[float]] = []
        for x, y in c:
            s = self.simeio(x, y)
            if not ap or s != ap[-1]:
                ap.append(s)
        if len(ap) > 1 and ap[0] == ap[-1]:
            ap.pop()
        return ap

    def orthogonio(self, g: Any) -> list[float]:
        x0, y0, x1, y1 = g.bounds
        return self.simeio(x0, y0) + self.simeio(x1, y1)


def _grammi_axona(q: Any) -> tuple[tuple[float, float], tuple[float, float]]:
    """Ο μακρύς άξονας του ορθογωνίου ελάχιστου εμβαδού (μέσα των κοντών πλευρών)."""
    r = q.minimum_rotated_rectangle
    if r.geom_type != "Polygon":
        x0, y0, x1, y1 = q.bounds
        return (x0, y0), (x1, y1)
    c = list(r.exterior.coords)[:4]
    a, b = math.dist(c[0], c[1]), math.dist(c[1], c[2])
    if a >= b:
        p0 = ((c[1][0] + c[2][0]) / 2, (c[1][1] + c[2][1]) / 2)
        p1 = ((c[3][0] + c[0][0]) / 2, (c[3][1] + c[0][1]) / 2)
    else:
        p0 = ((c[0][0] + c[1][0]) / 2, (c[0][1] + c[1][1]) / 2)
        p1 = ((c[2][0] + c[3][0]) / 2, (c[2][1] + c[3][1]) / 2)
    return (p0, p1) if (p0[0], p0[1]) <= (p1[0], p1[1]) else (p1, p0)


def _dekadiko(x: float, d: int = 2) -> str:
    return f"{x:.{d}f}".replace(".", ",")


# ----------------------------------------------------------------------------------------------------------- γεννήτρια


@dataclass
class Meleti:
    kodikos: str
    dedomena: dict[str, Any]
    elleipsi: list[str]
    leipoun_id: list[str]


def _orofos_info(orofoi: list[Orofos], onoma: str | None, ypsos_default: float) -> tuple[float, float]:
    for i, o in enumerate(orofoi):
        if o.onoma == onoma:
            epomenos = orofoi[i + 1].z if i + 1 < len(orofoi) else o.z + ypsos_default
            return o.z, epomenos
    raise ValueError(f"ο όροφος {onoma} δεν υπάρχει στο IFC")


def _onoma_orofou(onoma: str, z: float) -> str:
    try:
        n = int(onoma)
    except ValueError:
        return f"{onoma} · στάθμη IFC {z:+.2f}".replace(".", ",")
    lex = "Ισόγειο" if n == 0 else f"{n}ος"
    return f"{lex} · στάθμη IFC {z:+.2f}".replace(".", ",")


def _syntomo(longname: str | None, kodikos: str) -> str:
    m = re.search(r"[Α-ΩA-Z]\d+\.\d+", longname or "")
    return m.group(0) if m else kodikos


def _typos(kodikos: str, par: Mapping[str, Any]) -> str:
    meri = kodikos.split("-")
    typoi: dict[str, str] = par["typoi_akiniton"]
    return typoi.get(meri[1], meri[1]) if len(meri) > 2 else "Ακίνητο"


def _ktirio(kodikos: str) -> str:
    k = kodikos.split("-")[0]
    return LATINIKA_KTIRIA.get(k, k)


def _domatia_selidas(
    domatia: list[Xoros], par: Mapping[str, Any], pl: Plaisio
) -> tuple[list[dict[str, Any]], list[str]]:
    kat: dict[str, Any] = par["katigories"]
    eggrafes = []
    for d in domatia:
        ps = uel.get_psets(d.e)
        katig = str(ps.get("Pset_SpaceCommon", {}).get("Category") or "ΛΟΙΠΑ")
        qto = ps.get("Qto_SpaceBaseQuantities", {})
        emb = qto.get("NetFloorArea") or qto.get("GrossFloorArea") or d.kato.area
        ypsos = qto.get("Height")
        eggrafes.append((d, katig, round(float(emb), 2), ypsos))
    # το μεγαλύτερο δωμάτιο κάθε κατηγορίας παίρνει το id της σελίδας
    dothike: dict[str, str] = {}
    for d, katig, _emb, _ in sorted(eggrafes, key=lambda t: (-t[2], str(t[0].e.Name))):
        idd = (kat.get(katig) or {}).get("id")
        if idd and idd not in dothike.values():
            dothike[str(d.e.GlobalId)] = idd
    ap = []
    for d, katig, emb, ypsos in sorted(eggrafes, key=lambda t: str(t[0].e.Name)):
        k = kat.get(katig) or kat["ΛΟΙΠΑ"]
        q = max(kommatia(d.kato.simplify(0.002)), key=lambda x: x.area)
        lab = q.representative_point()
        hk = _dekadiko(float(ypsos) * (0.001 if float(ypsos) > 20 else 1.0)) if ypsos else ""
        ap.append(
            {
                "id": dothike.get(str(d.e.GlobalId), str(d.e.Name)),
                "name": str(d.e.LongName or d.e.Name),
                "p": pl.polygono(q),
                "area": emb,
                "lab": [round(v) for v in pl.simeio(lab.x, lab.y)],
                "zwnh": k["zwnh"],
                "hk": hk,
                "hn": "",
                "fill": k["fill"],
                "kodikos": str(d.e.Name),
                "global_id": str(d.e.GlobalId),
                "katigoria": katig,
            }
        )
    leipoun = [i for i in par["apaitoumena_id"] if i not in {r["id"] for r in ap}]
    return ap, leipoun


def _yliko_toixou(
    t: Stoixeio,
    q: Any,
    kato: Any,
    alla_akinita: Any,
    koinoxrista: Any,
    ola: Any,
    par: Mapping[str, Any],
) -> str:
    on = par["onomata"]
    if t.e.is_a("IfcColumn") or any(_exei(y, on["skyrodema_ylika"]) for y in _ylika(t.e)):
        return "ΣΚΥΡΟΔΕΜΑ"
    if orthogonio(q)[1] <= par["orio_toixou_10_m"]:
        return "ΤΟΥΒΛΟ_10"
    elegxos = q.buffer(par["geitonia_m"])
    elaxisto = 0.01
    if elegxos.intersection(alla_akinita).area > elaxisto:
        return "ΜΕΣΟΤΟΙΧΙΑ"
    if elegxos.intersection(koinoxrista).area > elaxisto:
        return "ΚΟΙΝΟΧΡΗΣΤΟ"
    if elegxos.difference(ola).area > elaxisto:
        return "ΟΡΘΟBLOCK"
    return "ΕΣΩΤ_25"


def meleti_akinitou(
    m: Montelo,
    kodikos: str,
    par: Mapping[str, Any],
    *,
    protypo: Mapping[str, Any] | None = None,
    pigi: Mapping[str, str] | None = None,
    hmeromhnia: str = "",
) -> Meleti:
    """Το JSON της σελίδας για ένα ακίνητο (το κατώτερο επίπεδό του)."""
    pl = Plaisio(par["plaisio"])
    on = par["onomata"]
    kim = par["keimena"]
    pr = protypo or {}
    elleipsi: list[str] = []

    epipeda = sorted(
        (a for a in m.akinita if a.kodikos == kodikos),
        key=lambda a: _orofos_info(m.orofoi, a.orofos, par["ypsos_orofou_m"])[0],
    )
    if not epipeda:
        raise ValueError(f"το ακίνητο {kodikos} δεν υπάρχει στο IFC")
    orofos = epipeda[0].orofos
    z, z_epomenou = _orofos_info(m.orofoi, orofos, par["ypsos_orofou_m"])
    kato = enosi([a.kato for a in epipeda if a.orofos == orofos])
    if len({a.orofos for a in epipeda}) > 1:
        alloi = sorted({str(a.orofos) for a in epipeda if a.orofos != orofos})
        elleipsi.append(f"επίπεδο σε όροφο {', '.join(alloi)}: δεν σχεδιάζεται ακόμη (η σελίδα δείχνει έναν όροφο)")
    zona = kato.buffer(par["perithorio_akinitou_m"], join_style=2)
    h = z + par["ypsos_tomis_m"]

    # ---- δωμάτια
    dom = [d for d in m.domatia if d.kodikos == kodikos and d.orofos == orofos]
    rooms, leipoun_id = _domatia_selidas(dom, par, pl)
    if not rooms:
        elleipsi.append("κανένα δωμάτιο (IfcSpace «ΔΩΜΑΤΙΟ») στο IFC")
    for idd in leipoun_id:
        elleipsi.append(f"δωμάτιο {idd}: δεν υπάρχει στο IFC (η σελίδα το ζητά)")

    # ---- τοίχοι
    alla = enosi([a.kato for a in m.akinita if a.orofos == orofos and a.kodikos != kodikos])
    koin = enosi(
        [d.kato for d in m.domatia if d.orofos == orofos and d.kodikos is None]
        + [
            x.kato
            for x in m.alloi_xoroi
            if x.orofos == orofos and str(x.e.ObjectType or "") in on["koinoxrista_objecttype"]
        ]
    )
    tomes = [(t, tomi(t.plegma, h)) for t in m.toixoi if t.zmin < h < t.zmax]
    ola = enosi(
        [a.kato for a in m.akinita if a.orofos == orofos]
        + [d.kato for d in m.domatia if d.orofos == orofos]
        + [x.kato for x in m.alloi_xoroi if x.orofos == orofos and str(x.e.ObjectType or "") != "ΗΜΙΥΠΑΙΘΡΙΟΣ"]
        + [g for _, g in tomes]
    )
    walls = []
    for t, g in tomes:
        if g.is_empty or not g.intersects(zona):
            continue
        for q in kommatia(g.intersection(zona)):
            if q.area < par["elaxisto_kommati_m2"]:
                continue
            q = q.simplify(0.002)
            walls.append(
                {
                    "m": _yliko_toixou(t, q, kato, alla, koin, ola, par),
                    "p": pl.polygono(q),
                    "global_id": str(t.e.GlobalId),
                }
            )
    if not walls:
        elleipsi.append("κανένας τοίχος στην τομή του ορόφου")
    walls3d = [{"m": w["m"], "p": w["p"], "y1": par["ypsos_toixon_3d_cm"]} for w in walls]

    # ---- ETICS
    etics = []
    for t in m.etics:
        if t.zmin < h < t.zmax:
            for q in kommatia(tomi(t.plegma, h).intersection(zona)):
                if q.area >= par["elaxisto_kommati_m2"]:
                    etics.append(pl.orthogonio(q))

    # ---- δοκοί και πρέκια (κάτω από την πλάκα του επόμενου ορόφου)
    beams, prekia = [], []
    for t in m.dokoi:
        if not (h < t.zmin < z_epomenou):
            continue
        onoma = str(t.e.Name or "")
        g = apotyposa(t.plegma).intersection(zona)
        if g.is_empty or g.area < par["elaxisto_kommati_m2"]:
            continue
        if _exei(onoma, on["prekia"]):
            prekia.append((t, g))
        elif not _exei(onoma, on["dokoi_ektos"]):
            beams.append(pl.orthogonio(g))

    # ---- εξώστης και κιγκλιδώματα
    balc_g = None
    ypopsifies = []
    for t in m.plakes:
        if z - 0.6 <= t.zmax <= z + 0.3:
            g = apotyposa(t.plegma)
            if g.intersects(zona):
                ypopsifies.append(g)
    if ypopsifies:
        balc_g = max(ypopsifies, key=lambda g: g.area)
        balc = pl.orthogonio(balc_g)
    else:
        balc = [0.0, 0.0, 0.0, 0.0]
        elleipsi.append("εξώστης: καμία πλάκα εξώστη δίπλα στο ακίνητο")
    parapets = []
    if balc_g is not None:
        gyro = balc_g.buffer(par["perithorio_akinitou_m"])
        for t in m.kagkela:
            if z - 0.3 <= t.zmin <= z + 1.5:
                g = apotyposa(t.plegma)
                if g.intersects(gyro):
                    parapets.append(pl.orthogonio(g))
        if not parapets:
            elleipsi.append("κιγκλίδωμα εξώστη: δεν βρέθηκε IfcRailing")

    # ---- κουφώματα
    anoigmata: list[dict[str, Any]] = []
    koufwmata: list[list[str]] = []
    for e, mere in m.koufomata:
        mesa = [s for s in mere if s.zmin < z_epomenou and s.zmax > z]
        if not mesa:
            continue
        perivl = [MultiPoint([tuple(v) for v in s.plegma[0][:, :2]]).convex_hull for s in mesa]
        omades = kommatia(unary_union([p.buffer(0.05) for p in perivl]))
        for i, om in enumerate(sorted(omades, key=lambda q: (q.centroid.x, q.centroid.y))):
            if not om.intersects(zona):
                continue
            dika = [s for s, p in zip(mesa, perivl, strict=True) if p.intersects(om)]
            q = unary_union([p for p in perivl if p.intersects(om)]).convex_hull
            if not isinstance(q, Polygon):
                continue
            zmin, zmax = min(s.zmin for s in dika), max(s.zmax for s in dika)
            kod = str(e.Name or e.GlobalId) + (f"·{i + 1}" if len(omades) > 1 else "")
            (x0, y0), (x1, y1) = _grammi_axona(q)
            platos = round(orthogonio(q)[0] * 100)
            ypsos = round((zmax - zmin) * 100)
            domatio = min(rooms, key=lambda r: Polygon(_pisw(r["p"], pl)).distance(q), default=None)
            eidos = "Πόρτα" if e.is_a("IfcDoor") else "Παράθυρο"
            anoigmata.append(
                {
                    "n": kod,
                    "typos": eidos.upper(),
                    "sec": [],
                    "line": pl.simeio(x0, y0) + pl.simeio(x1, y1),
                    "code": kod,
                    "hl": ypsos,
                    "platos": platos,
                    "global_id": str(e.GlobalId),
                }
            )
            koufwmata.append(
                [kod, domatio["name"] if domatio else "", f"{eidos} {e.Name or ''}".strip(), f"{platos} × {ypsos}", ""]
            )
    if not anoigmata:
        elleipsi.append("κανένα κούφωμα στο ακίνητο")
    lintels = []
    for t, g in prekia:
        ypsos_an = round((t.zmin - z) * 100) or par["ypsos_dokou_lintel_cm"]
        kontino = min(
            anoigmata,
            key=lambda a: Polygon(_pisw_grammi(a["line"], pl)).distance(g) if a["line"] else math.inf,
            default=None,
        )
        lintels.append([*pl.orthogonio(g), ypsos_an, kontino["code"] if kontino else str(t.e.Name)])

    # ---- κείμενα
    synolo = round(sum(r["area"] for r in rooms), 2)
    balc_emb = round((balc_g.area if balc_g is not None else 0.0), 2)
    akinito = epipeda[0]
    syntomo = _syntomo(akinito.e.LongName, kodikos)
    ok_x: dict[str, float] = par["oikodomikh_x_cm"]
    if kodikos in ok_x:
        oikodomikh = float(ok_x[kodikos])
    else:
        oikodomikh = EKTOS_SXEDIOU
        elleipsi.append("οικοδομική γραμμή: δεν υπάρχει στο IFC (εκτός σχεδίου)")
    hier_pr = {k: v for k, v in pr.get("hier", [])}
    hier = [
        ["ΕΡΓΟ", hier_pr.get("ΕΡΓΟ", "—")],
        ["ΚΤΙΡΙΟ", _ktirio(kodikos)],
        ["ΟΡΟΦΟΣ", _onoma_orofou(str(orofos), z)],
        ["ΑΚΙΝΗΤΟ", f"{kodikos} ({syntomo}) — {_typos(kodikos, par)}"],
        ["ΕΜΒΑΔΟΝ", f"{_dekadiko(synolo)} τ.μ. καθαρό · εξώστης {_dekadiko(balc_emb)} τ.μ."],
    ]
    pigi = pigi or {}
    fields = [
        ["Αρ. σχεδίου", f"{kodikos}-ΚΜ-01 (προσωρινός)", "Έκδοση", f"{par['ekdosh']} · {hmeromhnia}".strip(" ·")],
        ["Κλίμακα", "γραφική (βλ. 1 μ.)", "Γλώσσα", "el"],
        ["Συνέταξε", kim["syntaxe"], "Έλεγξε / ενέκρινε", kim["elegxe"]],
        ["Πηγές", f"IFC {pigi.get('arxeio', '')} · sha256 {pigi.get('sha256', '')[:12]}", "", ""],
    ]
    res: list[list[str]] = [["INFO", f"{r['id']} {_dekadiko(r['area'])} τ.μ."] for r in rooms]
    res.append(["INFO", kim["xoris_epiplosi"]])
    res += [["ΠΡΟΣΟΧΗ", f"από το IFC: {x}"] for x in elleipsi]
    mat = copy.deepcopy(par["mat"])
    mat.update(copy.deepcopy(pr.get("mat", {})))
    for k, v in par["mat"].items():
        mat.setdefault(k, copy.deepcopy(v))

    d: dict[str, Any] = {
        "ekdosh": par["ekdosh"],
        "arithmos": f"{kodikos}-ΚΜ-01",
        "hmeromhnia": hmeromhnia,
    }
    if "etaireia" in pr:
        d["etaireia"] = copy.deepcopy(pr["etaireia"])
    d |= {
        "parallagh": kim["parallagh"],
        "summary": {"SYGKROUSEIS": 0, "PROSOXH": len(elleipsi)},
        "res": res,
        "hier": hier,
        "fields": fields,
        "L": round(max((r["p"][i][0] for r in rooms for i in range(len(r["p"]))), default=0.0), 1),
        "walls": walls,
        "etics": etics,
        "beams": beams,
        "balc": balc,
        "parapets": parapets,
        "oikodomikh_x": oikodomikh,
        "mat": mat,
        "rooms": rooms,
    }
    for k in PINAKES_EPIPLOSIS:
        d[k] = []
    d |= {
        "anoigmata": anoigmata,
        "lintels": lintels,
        "koufwmata": koufwmata,
        "apofash": [
            f"Παράγεται από το IFC ({pigi.get('arxeio', '')}, sha256 {pigi.get('sha256', '')}):"
            " καμία αλλαγή με το χέρι.",
            kim["xoris_epiplosi"],
            *[f"Λείπει: {x}" for x in elleipsi],
        ],
        "walls3d": walls3d,
    }
    if "geo" in pr:
        d["geo"] = copy.deepcopy(pr["geo"])
    d["paragogi"] = {
        "apo": "pagonis_bim.meleti.paragogi",
        "ifc": pigi.get("arxeio", ""),
        "sha256_ifc": pigi.get("sha256", ""),
        "orofos": orofos,
        "global_id": str(akinito.e.GlobalId),
        "elleipsi": elleipsi,
    }
    return Meleti(kodikos, d, elleipsi, leipoun_id)


def _pisw(p: list[list[float]], pl: Plaisio) -> list[tuple[float, float]]:
    return [(x / pl.k + pl.x0, y / pl.k + pl.y0) for x, y in p]


def _pisw_grammi(line: list[float], pl: Plaisio) -> list[tuple[float, float]]:
    (a, b), (c, e) = _pisw([line[:2], line[2:]], pl)
    return [(a, b), (c, e), (c + 1e-6, e + 1e-6)]


def kodikoi_akiniton(m: Montelo) -> list[str]:
    return sorted({a.kodikos for a in m.akinita if a.kodikos})


def sha256_arxeiou(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as r:
        for kom in iter(lambda: r.read(1 << 20), b""):
            h.update(kom)
    return h.hexdigest()


def se_bytes(dedomena: object) -> bytes:
    return (json.dumps(dedomena, ensure_ascii=False, indent=1, allow_nan=False) + "\n").encode("utf-8")


# ------------------------------------------------------------------------------------------------------- εκτέλεση


@dataclass
class Apotelesma:
    meletes: list[Meleti]
    anafora: dict[str, Any]
    arxeia: list[Path]


def _synopsi_sygkrisis(xeir: Mapping[str, Any], parag: Mapping[str, Any]) -> dict[str, Any]:
    def domatia(d: Mapping[str, Any]) -> dict[str, float]:
        return {str(r.get("id")): float(r.get("area", 0)) for r in d.get("rooms", [])}

    return {
        "domatia_xeiropoiito": domatia(xeir),
        "domatia_ifc": domatia(parag),
        "plithi": {
            k: [len(xeir.get(k, [])), len(parag.get(k, []))]
            for k in ("rooms", "walls", "anoigmata", "koufwmata", "lintels", "etics", "beams", "parapets", "epipla")
        },
        "balc": [xeir.get("balc"), parag.get("balc")],
    }


def _md(anafora: Mapping[str, Any]) -> str:
    gr = [
        "# Κατόψεις μελέτης από το IFC — αναφορά (ΜΕΛ-ΟΛΑ, φάση 1)",
        "",
        f"- IFC: `{anafora['ifc']}` · sha256 `{anafora['sha256_ifc']}`",
        f"- Ακίνητα στο IFC: **{anafora['plithos']}** · αρχεία JSON: {len(anafora['akinita'])}",
        f"- {anafora['simeiosi_epiplosis']}",
        "",
        "| Ακίνητο | Όροφος | Δωμάτια | Τοίχοι | Ανοίγματα | Λείπει |",
        "|---|---|---|---|---|---|",
    ]
    for a in anafora["akinita"]:
        leipei = "<br>".join(a["elleipsi"]) or "—"
        gr.append(f"| {a['kodikos']} | {a['orofos']} | {a['domatia']} | {a['toixoi']} | {a['anoigmata']} | {leipei} |")
    s = anafora.get("sygkrisi")
    if s:
        gr += ["", f"## Σύγκριση με το χειροποίητο ({s['kodikos']})", ""]
        gr.append(f"- Ίδια φύλλα: {s['idia_fylla']} · διαφορές: {s['diafores']}")
        gr.append("- Δωμάτια (τ.μ.), χειροποίητο → IFC:")
        x, i = s["synopsi"]["domatia_xeiropoiito"], s["synopsi"]["domatia_ifc"]
        for k in sorted(set(x) | set(i)):
            gr.append(f"  - {k}: {x.get(k, '—')} → {i.get(k, '—')}")
        gr.append("- Πλήθη (χειροποίητο / IFC):")
        for k, (a, b) in s["synopsi"]["plithi"].items():
            gr.append(f"  - {k}: {a} / {b}")
        gr.append(f"- Εξώστης: {s['synopsi']['balc'][0]} → {s['synopsi']['balc'][1]}")
    if anafora["ekkremotites_selidas"]:
        gr += ["", "## Εκκρεμότητες της σελίδας `meleti.html`", ""]
        gr += [f"- {x}" for x in anafora["ekkremotites_selidas"]]
    return "\n".join(gr) + "\n"


def ektelese(
    ifc: Path,
    fakelos: Path,
    *,
    par: Mapping[str, Any],
    protypo: Mapping[str, Any] | None = None,
    sygkrisi: Path | None = None,
    akinita: Iterable[str] | None = None,
    hmeromhnia: str = "",
    nimata: int | None = None,
    kanones: Mapping[str, Any] | None = None,
    thesi: Mapping[str, Any] | None = None,
) -> Apotelesma:
    """Διαβάζει το IFC (μόνο ανάγνωση) και γράφει ένα JSON ανά ακίνητο + `anafora_meletis.json` + `ANAFORA.md`.

    Με ``kanones`` (``kanones.diavase()``) προστίθεται η αυτόματη επίπλωση (φάση 2β, ``topothetisi``)
    και τα σύμβολα Η/Μ, υδραυλικών και κλιματισμού (φάση 2γ, ``symvola``) και τους κοινούς
    ελέγχους με δομημένα ευρήματα (φάση 2δ, ``elegxoi``).
    Με ``thesi`` (``kleidi.diavase_thesi()``) κάθε JSON παίρνει το ``kleidi`` (σκαρίφημα θέσης) του ακινήτου.
    """
    import ifcopenshell

    sha = sha256_arxeiou(ifc)
    f = ifcopenshell.open(str(ifc))
    m = diavase(f, par, nimata=nimata)
    kodikoi = kodikoi_akiniton(m)
    if akinita:
        zitoumena = list(akinita)
        agnosta = [k for k in zitoumena if k not in kodikoi]
        if agnosta:
            raise ValueError(f"δεν υπάρχουν στο IFC: {', '.join(agnosta)}")
        kodikoi = zitoumena
    pigi = {"arxeio": ifc.name, "sha256": sha}
    meletes = [meleti_akinitou(m, k, par, protypo=protypo, pigi=pigi, hmeromhnia=hmeromhnia) for k in kodikoi]
    if kanones is not None:
        from . import anaptygmata, elegxoi, metopa, symvola
        from .topothetisi import efarmose

        xoris = par["keimena"]["xoris_epiplosi"]
        for ml in meletes:
            d = ml.dedomena
            d["res"] = [r for r in d["res"] if r[1] != xoris]
            d["apofash"] = [a for a in d["apofash"] if a != xoris]
            efarmose(d, kanones, float(par["plaisio"]["ana_metro"]))
            symvola.efarmose(d, kanones, float(par["plaisio"]["ana_metro"]))
            elegxoi.efarmose(d, kanones, float(par["plaisio"]["ana_metro"]))
            metopa.efarmose(d, kanones, float(par["plaisio"]["ana_metro"]))
            anaptygmata.efarmose(d, kanones, float(par["plaisio"]["ana_metro"]))
    xoris_kleidi: list[str] = []
    if thesi is not None:
        from . import kleidi as kl

        kp = par["kleidi_thesis"]
        vorras = float(((protypo or {}).get("geo") or {}).get("vorras_deg") or 0.0)
        info = kl.plirofories(thesi, kp, par["typoi_akiniton"], vorras)
        kti = kl.plirofories_ktirion(thesi, info)
        lista = [ml.kodikos for ml in meletes]
        for ml in meletes:
            k = kl.kleidi_akinitou(
                thesi,
                ml.kodikos,
                kp=kp,
                ypsos_orofou_m=float(par["ypsos_orofou_m"]),
                info=info,
                ktiria_info=kti,
                meletes=lista,
            )
            if k is None:
                xoris_kleidi.append(ml.kodikos)
                continue
            if sfalmata := kl.elegxos(k):
                raise ValueError(f"kleidi του {ml.kodikos} εκτός σχήματος: {'; '.join(sfalmata[:3])}")
            ml.dedomena["kleidi"] = k
    fakelos.mkdir(parents=True, exist_ok=True)
    arxeia = []
    for ml in meletes:
        p = fakelos / f"{ml.kodikos}.json"
        p.write_bytes(se_bytes(ml.dedomena))
        arxeia.append(p)
    leipoun = sorted({i for ml in meletes for i in ml.leipoun_id})
    anafora: dict[str, Any] = {
        "ifc": ifc.name,
        "sha256_ifc": sha,
        "plithos": len(meletes),
        "simeiosi_epiplosis": (
            str(kanones["genika"]["endeixi"]["timi"]) if kanones is not None else par["keimena"]["xoris_epiplosi"]
        ),
        "akinita": [
            {
                "kodikos": ml.kodikos,
                "orofos": ml.dedomena["paragogi"]["orofos"],
                "domatia": len(ml.dedomena["rooms"]),
                "toixoi": len(ml.dedomena["walls"]),
                "anoigmata": len(ml.dedomena["anoigmata"]),
                "epipla": len(ml.dedomena["epipla"]),
                "symvola": len(ml.dedomena.get("symvola", [])),
                "sygkrouseis": sum(1 for e in ml.dedomena.get("evrimata", []) if e["k"] == "ΣΥΓΚΡΟΥΣΗ"),
                "prosoxi": sum(1 for e in ml.dedomena.get("evrimata", []) if e["k"] == "ΠΡΟΣΟΧΗ"),
                "elleipsi": ml.elleipsi,
            }
            for ml in meletes
        ],
        "ekkremotites_selidas": (
            [
                "η σελίδα ζητά δωμάτια με id "
                + ", ".join(leipoun)
                + " (RM στο ανώτερο επίπεδο του script): χωρίς αυτά σταματά· χρειάζεται `?.` στη σελίδα,"
                " όχι επινόηση δωματίου"
            ]
            if leipoun
            else []
        ),
    }
    if thesi is not None:
        anafora["kleidi"] = {
            "pigi": thesi.get("pigi", ""),
            "arxeia": thesi.get("arxeia", {}),
            "me_kleidi": len(meletes) - len(xoris_kleidi),
            "xoris_kleidi": xoris_kleidi,
        }
    if sygkrisi is not None:
        xeir = json.loads(sygkrisi.read_text(encoding="utf-8"))
        kod = sygkrisi.stem
        parag = next((ml.dedomena for ml in meletes if ml.kodikos == kod), None)
        if parag is None:
            raise ValueError(f"το χειροποίητο {sygkrisi.name} δεν αντιστοιχεί σε ακίνητο που παράχθηκε")
        from .sygkrisi import sygkrise

        an = sygkrise(xeir, parag)
        anafora["sygkrisi"] = {
            "kodikos": kod,
            "idia_fylla": an.dedomena["idia_fylla"],
            "diafores": len(an.dedomena["diafores"]),
            "ana_pedio": an.dedomena["ana_pedio"],
            "synopsi": _synopsi_sygkrisis(xeir, parag),
        }
        p = fakelos / f"sygkrisi_{kod}.json"
        p.write_bytes(an.periexomeno)
        arxeia.append(p)
    if kanones is not None:
        from . import elegxoi

        themata = [th for ml in meletes for th in elegxoi.themata_bcf(ml.dedomena)]
        p = fakelos / ARXEIO_BCF
        p.unlink(missing_ok=True)
        elegxoi.grapse_bcf(themata, p)
        anafora["bcf"] = {"arxeio": p.name, "themata": len(themata)}
        arxeia.append(p)
    p = fakelos / ARXEIO_ANAFORAS
    p.write_bytes(se_bytes(anafora))
    arxeia.append(p)
    p = fakelos / "ANAFORA.md"
    p.write_text(_md(anafora), encoding="utf-8", newline="\n")
    arxeia.append(p)
    return Apotelesma(meletes, anafora, arxeia)
