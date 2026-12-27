"""ΜΕΛ-ΟΛΑ: το «σκαρίφημα θέσης» (key plan) της σελίδας μελέτης, `kleidi`, για κάθε ακίνητο.

Δύο βήματα, όπως τα έκανε ο κώδικας του Claude για το χειροποίητο A-DI-2.03 (μόνο μεταφορά, ίδιος αλγόριθμος):

1. ``diavase_thesi``: τα κύρια σχέδια ``A-FPnn_*.dxf`` (ή το έτοιμο JSON τους) → οικόπεδο, περιγράμματα κτιρίων
   και, ανά όροφο, ακίνητα / κοινόχρηστα / ημιυπαίθριοι (πηγή: ``_CLAUDE/scripts/kleidi_thesis.py``).
2. ``kleidi_akinitou``: από αυτά, το ``kleidi`` ενός ακινήτου: ο όροφός του (στο κλειδί ``orofos2`` που διαβάζει
   η σελίδα), το αξονομετρικό του κτιρίου του, οι πληροφορίες όλων των ακινήτων (εμβαδόν, όψεις) και η λίστα
   των ακινήτων που έχουν μελέτη (πηγή: ``_CLAUDE/scripts/kat_meletis.py``, μπλοκ ``_EX['kleidi']``).

Όλες οι τιμές είναι παράμετροι (ΠΑΡ-01, ``parametroi_meletis.json`` → ``kleidi_thesis``). Τα DXF μόνο διαβάζονται.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import re
from collections.abc import Iterable, Mapping, Sequence
from importlib import resources
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

LATINIKA = {"A": "Α", "B": "Β", "C": "Γ", "D": "Δ"}
SXHMA = "meleti_kleidi.schema.json"


def elegxos(kleidi: Mapping[str, Any]) -> list[str]:
    """Τα σφάλματα του ``kleidi`` απέναντι στο σχήμα της σελίδας (``sxhmata/meleti_kleidi.schema.json``)."""
    sx = json.loads(resources.files(__package__).joinpath("sxhmata", SXHMA).read_text(encoding="utf-8"))
    return [
        f"{'/'.join(str(x) for x in e.absolute_path) or '(ρίζα)'}: {e.message}"
        for e in Draft202012Validator(sx).iter_errors(kleidi)
    ]


def _r(v: float) -> float:
    return round(float(v), 2)


def _syntetagmenes(g: Any) -> list[list[float]]:
    return [[_r(c[0]), _r(c[1])] for c in g.exterior.coords]


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for kommati in iter(lambda: f.read(1 << 20), b""):
            h.update(kommati)
    return h.hexdigest()


# ------------------------------------------------------------------------------------------------ 1. θέση (DXF)


def ktirio_simeiou(x: float, kp: Mapping[str, Any]) -> str:
    """Το κτίριο στο οποίο πέφτει ένα σημείο: ``ktiria[0]`` αριστερά από το ``orio_ktirion_x``, αλλιώς ``ktiria[1]``."""
    kt: Sequence[str] = kp["ktiria"]
    return str(kt[0] if x < float(kp["orio_ktirion_x"]) else kt[1])


def perigrammata_ktirion(orofoi: Sequence[Mapping[str, Any]], kp: Mapping[str, Any]) -> dict[str, list[list[float]]]:
    """Περίγραμμα κάθε κτιρίου: ένωση ακινήτων + κοινοχρήστων + ημιυπαιθρίων του ορόφου με τα περισσότερα ακίνητα."""
    if not orofoi:
        return {}
    ref = max(orofoi, key=lambda F: len(F["akinita"]))
    b = float(kp["enosi_ktiriou_m"])
    out: dict[str, list[list[float]]] = {}
    for onoma in kp["ktiria"]:
        polys = [Polygon(u["poly"]) for u in ref["akinita"]]
        polys += [Polygon(p) for p in list(ref["koinoxrista"]) + list(ref["imiypaithrioi"])]
        dika = [p for p in polys if ktirio_simeiou(p.centroid.x, kp) == onoma]
        if not dika:
            continue
        g = unary_union([p.buffer(b, join_style=2) for p in dika]).buffer(-b, join_style=2)
        if g.geom_type != "Polygon":
            g = max(g.geoms, key=lambda q: q.area)
        out[str(onoma)] = _syntetagmenes(g.simplify(float(kp["aplopoiisi_ktiriou_m"])))
    return out


def _orofos_dxf(p: Path, fp: int, kp: Mapping[str, Any]) -> tuple[dict[str, Any], list[list[list[float]]]]:
    from ezdxf.entities.lwpolyline import LWPolyline
    from ezdxf.filemanagement import readfile
    from ezdxf.lldxf.const import DXFError

    ep: Mapping[str, str] = kp["epipeda"]
    try:
        msp = readfile(str(p)).modelspace()
    except (OSError, DXFError) as exc:
        raise ValueError(f"το {p.name} δεν διαβάζεται ως DXF: {exc}") from exc
    units: list[Any] = []
    comn: list[Any] = []
    semi: list[Any] = []
    for e in msp.query("LWPOLYLINE"):
        assert isinstance(e, LWPolyline)
        pts = [(round(q[0], 3), round(q[1], 3)) for q in e.get_points("xy")]
        if len(pts) < 3:
            continue
        g = Polygon(pts).buffer(0)
        if g.is_empty or g.area < float(kp["elaxisto_embadon_m2"]):
            continue
        lista = {ep["akinita"]: units, ep["koinoxrista"]: comn, ep["imiypaithrioi"]: semi}.get(e.dxf.layer)
        if lista is not None:
            lista.append(g)
    motivo = re.compile(str(kp["motivo_kodikou"]))
    ids = [
        (e.dxf.text.strip(), (e.dxf.insert[0], e.dxf.insert[1]))
        for e in msp.query("TEXT")
        if e.dxf.layer == ep["kodikoi"] and motivo.match(e.dxf.text.strip())
    ]
    an = float(kp["anoxi_kodikou_m"])
    apl = float(kp["aplopoiisi_m"])
    akinita = []
    for g in units:
        kwd = next((t for t, (x, y) in ids if g.buffer(an).contains(Point(x, y))), "")
        akinita.append({"kwd": kwd, "poly": _syntetagmenes(g.simplify(apl))})
    orofos = {
        "fp": fp,
        "arxeio": p.name,
        "akinita": akinita,
        "koinoxrista": [_syntetagmenes(g.simplify(apl)) for g in comn],
        "imiypaithrioi": [_syntetagmenes(g.simplify(apl)) for g in semi],
    }
    grammes = [
        [[_r(e.dxf.start[0]), _r(e.dxf.start[1])], [_r(e.dxf.end[0]), _r(e.dxf.end[1])]]
        for e in msp.query("LINE")
        if e.dxf.layer == ep["oikopedo"]
    ]
    return orofos, grammes


def diavase_dxf(fakelos: Path, kp: Mapping[str, Any]) -> dict[str, Any]:
    """Τα κύρια σχέδια ``A-FPnn_*.dxf`` του φακέλου → θέση (οικόπεδο, κτίρια, όροφοι)· μόνο ανάγνωση."""
    motivo = re.compile(str(kp["motivo_arxeiou"]))
    arxeia = sorted((p for p in fakelos.iterdir() if motivo.fullmatch(p.name)), key=lambda p: p.name)
    if not arxeia:
        raise ValueError(f"δεν βρέθηκαν κύρια σχέδια ({kp['motivo_arxeiou']}) στο {fakelos}")
    orofoi: list[dict[str, Any]] = []
    oikopedo: dict[str, Any] | None = None
    for p in arxeia:
        m = motivo.fullmatch(p.name)
        assert m is not None
        fp = int(m.group(1))
        orofos, grammes = _orofos_dxf(p, fp, kp)
        orofoi.append(orofos)
        if (fp == int(kp["orofos_oikopedou"]) or oikopedo is None) and grammes:
            xs = [q[0] for g in grammes for q in g]
            ys = [q[1] for g in grammes for q in g]
            oikopedo = {"grammes_C-PROP-SBCK": grammes, "oria": [min(xs), min(ys), max(xs), max(ys)]}
    if oikopedo is None:
        raise ValueError(f"κανένα σχέδιο δεν έχει γραμμές οικοπέδου ({kp['epipeda']['oikopedo']})")
    return {
        "pigi": "A-FPnn (DXF) — κύρια σχέδια",
        "arxeia": {p.name: _sha256(p) for p in arxeia},
        "oikopedo": oikopedo,
        "ktiria": perigrammata_ktirion(orofoi, kp),
        "orofoi": orofoi,
    }


def diavase_thesi(pigi: Path, kp: Mapping[str, Any]) -> dict[str, Any]:
    """Φάκελος με τα DXF → ``diavase_dxf``· αρχείο JSON (έξοδος του ``kleidi_thesis.py``) → όπως είναι."""
    if pigi.is_dir():
        return diavase_dxf(pigi, kp)
    d = json.loads(pigi.read_text(encoding="utf-8"))
    if not isinstance(d, dict) or not {"oikopedo", "ktiria", "orofoi"} <= set(d):
        raise ValueError(f"το {pigi} δεν είναι JSON θέσης (oikopedo, ktiria, orofoi)")
    return d


# ------------------------------------------------------------------------------------- 2. kleidi ανά ακίνητο


def _opseis(
    u: Mapping[str, Any], alla: Sequence[Any], oikopedo: Any, vorras_deg: float, op: Mapping[str, Any]
) -> dict[str, float]:
    """Μήκος όψεων ανά προσανατολισμό: πλευρά προς τα έξω, χωρίς άλλο ακίνητο μπροστά, όχι πάνω στο όριο."""
    P = Polygon(u["poly"])
    pp = u["poly"][:-1] if u["poly"][0] == u["poly"][-1] else u["poly"]
    tomeis: Sequence[str] = op["tomeis"]
    vima = 360.0 / len(tomeis)
    n_vim = round(float(op["vathos_m"]) / float(op["vima_m"]))
    apostaseis = [float(op["vima_m"]) * (i + 1) for i in range(n_vim)]
    out: dict[str, float] = {}
    for i in range(len(pp)):
        a, b = pp[i], pp[(i + 1) % len(pp)]
        mikos = math.hypot(b[0] - a[0], b[1] - a[1])
        if mikos < float(op["elaxisti_akmi_m"]):
            continue
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        nx, ny = (b[1] - a[1]) / mikos, -(b[0] - a[0]) / mikos
        mesa = float(op["mesa_m"])
        if P.contains(Point(mx + nx * mesa, my + ny * mesa)):
            nx, ny = -nx, -ny
        esoteriki = False
        for t in op["theseis"]:
            px, py = mx + (b[0] - a[0]) * float(t), my + (b[1] - a[1]) * float(t)
            if any(o.contains(Point(px + nx * d, py + ny * d)) for o in alla for d in apostaseis):
                esoteriki = True
                break
        ox = float(op["elegxos_oikopedou_m"])
        if esoteriki or not oikopedo.contains(Point(mx + nx * ox, my + ny * ox)):
            continue
        az = (math.degrees(math.atan2(nx, ny)) + vorras_deg) % 360
        k = str(tomeis[int(((az + vima / 2) % 360) // vima)])
        out[k] = out.get(k, 0) + mikos
    return out


def plirofories(
    thesi: Mapping[str, Any], kp: Mapping[str, Any], typoi: Mapping[str, str], vorras_deg: float | None
) -> dict[str, dict[str, Any]]:
    """Ανά ακίνητο: όνομα, τύπος, κτίριο, όροφοι, εμβαδόν περιγράμματος και όψεις (για το hover του σκαριφήματος).

    ``vorras_deg`` None = ο βορράς δεν είναι γνωστός: οι όψεις μένουν κενές, όχι υπολογισμένες με βορρά 0."""
    op = kp["opseis"]
    onomata: Mapping[str, str] = kp["onomata_orofon"]
    o = thesi["oikopedo"]["oria"]
    oikopedo = box(o[0], o[1], o[2], o[3])
    info: dict[str, dict[str, Any]] = {}
    pros: dict[str, dict[str, float]] = {}
    for F in thesi["orofoi"]:
        for u in F["akinita"]:
            kw = str(u["kwd"])
            if not kw:
                continue
            alla = [Polygon(v["poly"]) for v in F["akinita"] if v is not u]
            meri = kw.split("-")
            kt = LATINIKA.get(meri[0], meri[0])
            ar = meri[-1].split(".")
            inf = info.setdefault(
                kw,
                {
                    "onoma": f"{kt}{ar[0]}.{int(ar[1])}",
                    "typos": typoi.get(meri[1], meri[1]),
                    "ktirio": kt,
                    "orofoi": [],
                    "emb": 0,
                    "pros": [],
                },
            )
            inf["orofoi"].append(onomata.get(str(F["fp"]), str(F["fp"])))
            inf["emb"] = round(inf["emb"] + Polygon(u["poly"]).area, 1)
            sp = pros.setdefault(kw, {})
            if vorras_deg is None:
                continue
            for k, v in _opseis(u, alla, oikopedo, vorras_deg, op).items():
                sp[k] = round(sp.get(k, 0) + v, 1)
    for kw, inf in info.items():
        inf["pros"] = [
            k for k, v in sorted(pros[kw].items(), key=lambda t: -t[1]) if v >= float(op["elaxisto_mikos_m"])
        ]
    return info


def plirofories_ktirion(thesi: Mapping[str, Any], info: Mapping[str, Mapping[str, Any]]) -> dict[str, dict[str, int]]:
    kti: dict[str, dict[str, int]] = {}
    for inf in info.values():
        kti.setdefault(str(inf["ktirio"]), {"akinita": 0})["akinita"] += 1
    antistrofa = {v: k for k, v in LATINIKA.items()}
    for b, d in kti.items():
        pr = antistrofa.get(b, b)
        d["orofoi"] = len({F["fp"] for F in thesi["orofoi"] if any(u["kwd"].startswith(pr) for u in F["akinita"])})
    return kti


def orofoi_akinitou(thesi: Mapping[str, Any], kodikos: str) -> list[int]:
    """Οι όροφοι (fp) όπου υπάρχει το ακίνητο, από κάτω προς τα πάνω (μεζονέτα: δύο)."""
    return sorted({int(F["fp"]) for F in thesi["orofoi"] if any(u["kwd"] == kodikos for u in F["akinita"])})


def kleidi_akinitou(
    thesi: Mapping[str, Any],
    kodikos: str,
    *,
    kp: Mapping[str, Any],
    ypsos_orofou_m: float,
    info: Mapping[str, Any],
    ktiria_info: Mapping[str, Any],
    meletes: Iterable[str],
    orofos: str | None = None,
) -> dict[str, Any] | None:
    """Το ``kleidi`` της σελίδας για ένα ακίνητο· ``None`` αν το ακίνητο δεν υπάρχει στα σχέδια.

    Η σελίδα σχεδιάζει την κάτοψη ορόφου από το κλειδί ``orofos2`` (όνομα από το 2.03): εδώ μπαίνει ο όροφος
    του ακινήτου, για μεζονέτα ο ``orofos`` του επιπέδου (χωρίς όρισμα ο κάτω).
    Τα ``axon.levels`` κρατούν μόνο τα ακίνητα του κτιρίου του.
    """
    fps = orofoi_akinitou(thesi, kodikos)
    if not fps:
        return None
    meri = kodikos.split("-")
    kt = LATINIKA.get(meri[0], meri[0])
    fp = next((n for n in fps if orofos is not None and orofos.isdecimal() and int(orofos) == n), fps[0])
    sxedio = next(F for F in thesi["orofoi"] if int(F["fp"]) == fp)
    levels = [
        {
            "fp": F["fp"],
            "akinita": [
                {"kwd": u["kwd"], "poly": u["poly"]}
                for u in F["akinita"]
                if ktirio_simeiou(Polygon(u["poly"]).centroid.x, kp) == kt
            ],
        }
        for F in sorted(thesi["orofoi"], key=lambda F: int(F["fp"]))
    ]
    axon: dict[str, Any] = {
        "ktirio": kt,
        "outline": copy.deepcopy(thesi["ktiria"].get(kt)),
        "orofos_fp": fp,
        "akinito": kodikos,
        "ypsos_orofou_m": ypsos_orofou_m,
        "levels": copy.deepcopy(levels),
    }
    if len(fps) > 1:
        axon["orofoi_fp"] = fps
    return {
        "oikopedo": copy.deepcopy(thesi["oikopedo"]),
        "ktiria": copy.deepcopy(thesi["ktiria"]),
        "orofos2": copy.deepcopy(sxedio),
        "axon": axon,
        "info": copy.deepcopy(dict(info)),
        "ktiria_info": copy.deepcopy(dict(ktiria_info)),
        "meletes": list(meletes),
    }
