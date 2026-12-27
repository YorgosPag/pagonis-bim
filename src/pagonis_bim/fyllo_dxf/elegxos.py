"""Έλεγχος του DWG (ΣΧΕΔ-02, ADR-0016): το DXF που ξαναβγάζει το CAD από το DWG απέναντι στο ημερολόγιο του φύλλου
και στο DXF που του δόθηκε. Κάθε διαφορά είναι ένα μήνυμα· καμία διαφορά = άδεια λίστα."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from collections.abc import Callable, Iterator
from itertools import pairwise
from typing import Any

from ezdxf.document import Drawing
from ezdxf.entities.dxfentity import DXFEntity
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from .imerologio import elegxos_sximatos, keimeno

ANOXI_MM = 0.01  # σε κάθε μήκος: πάνω από αυτό η γεωμετρία άλλαξε
Simeio = tuple[float, float]
Kleidi = tuple[str, str, str]  # χώρος, είδος, layer


def _onomata_xoron(d: Drawing) -> list[tuple[str, Any]]:
    return [(lay.name, lay) for lay in d.layouts if len(lay)]


def _keimeno(e: DXFEntity) -> str:
    t = e.plain_text() if e.dxftype() == "MTEXT" else e.dxf.text  # type: ignore[attr-defined]
    return re.sub(r"\s+", " ", keimeno(str(t))).strip()


def _embado(h: Any) -> float:
    s = 0.0
    for p in h.paths:
        if hasattr(p, "vertices"):
            v = [(x, y) for x, y, *_ in p.vertices]
            s += Polygon(v).area if len(v) > 2 else 0.0
        else:
            s += sum(math.pi * e.radius**2 for e in p.edges if hasattr(e, "radius"))
    return s


def _metro(e: DXFEntity) -> float:
    """Ένας αριθμός για το μέγεθος του στοιχείου: μήκος, ακτίνα, ρίζα εμβαδού, ύψος γραμμάτων."""
    t = e.dxftype()
    if t == "LINE":
        return float(e.dxf.start.distance(e.dxf.end))
    if t == "LWPOLYLINE":
        v = [(p[0], p[1]) for p in e.get_points("xy")]  # type: ignore[attr-defined]
        v = [*v, v[0]] if e.closed else v  # type: ignore[attr-defined]
        return sum(math.dist(a, b) for a, b in pairwise(v))
    if t == "CIRCLE":
        return float(e.dxf.radius)
    if t == "HATCH":
        return math.sqrt(_embado(e))
    if t == "TEXT":
        return float(e.dxf.height)
    if t == "MTEXT":
        return float(e.dxf.char_height)
    if t == "LEADER":
        v = [(p[0], p[1]) for p in e.vertices]  # type: ignore[attr-defined]
        return sum(math.dist(a, b) for a, b in pairwise(v))
    return 0.0


def apografi(d: Drawing) -> tuple[Counter[Kleidi], dict[Kleidi, float]]:
    """Πλήθος και άθροισμα μεγεθών ανά χώρο, είδος και layer. Το κύριο viewport του χαρτιού δεν μετρά."""
    plithos: Counter[Kleidi] = Counter()
    megethos: dict[Kleidi, float] = defaultdict(float)
    for onoma, lay in _onomata_xoron(d):
        for e in lay:
            if e.dxftype() == "VIEWPORT" and e.dxf.get("id", 0) == 1:
                continue
            k = (onoma, e.dxftype(), e.dxf.layer)
            plithos[k] += 1
            megethos[k] += _metro(e)
    return plithos, megethos


def _keimena(d: Drawing) -> Counter[str]:
    return Counter(_keimeno(e) for _, lay in _onomata_xoron(d) for e in lay if e.dxftype() in ("TEXT", "MTEXT"))


def _keimena_imerologiou(j: dict[str, Any]) -> Counter[str]:
    """Ό,τι γράφει το φύλλο: τα κείμενα μόνα τους και οι ετικέτες, που στο DWG είναι ένα MTEXT η καθεμία."""
    c = Counter(
        re.sub(r"\s+", " ", keimeno(q["t"])).strip() for q in j["stoixeia"] if q["e"] == "text" and q["s"] is None
    )
    c.update(re.sub(r"\s+", " ", keimeno(" ".join(m["grammes"]))).strip() for m in j["simasies"] if m["e"] == "etiketa")
    return c


def _diafora(a: Counter[str], b: Counter[str]) -> str:
    leipoun, perissevoun = a - b, b - a
    return (
        "; ".join(
            f"{t}: {', '.join(f'«{k}»' + (f' ×{n}' if n > 1 else '') for k, n in sorted(c.items())[:5])}"
            for t, c in (("λείπουν", leipoun), ("περισσεύουν", perissevoun))
            if c
        )
        or "ίδια"
    )


def arithmoi(m: dict[str, Any]) -> str:
    """Ο αριθμός που τυπώνει το φύλλο σε μια διάσταση (η πρώτη γραμμή)."""
    return keimeno(m["arithmoi"][0]["t"]) if m["arithmoi"] else ""


def _diastaseis(j: dict[str, Any], d: Drawing) -> Iterator[str]:
    """Κάθε διάσταση του φύλλου απέναντι σε ό,τι μετρά η DIMENSION του DWG πάνω στα δικά της σημεία."""
    dwg = [e for _, lay in _onomata_xoron(d) for e in lay if e.dxftype() == "DIMENSION"]
    fyllo = [m for m in j["simasies"] if m["e"] == "diastasi"]
    if len(dwg) != len(fyllo):
        yield f"διαστάσεις: {len(fyllo)} στο φύλλο, {len(dwg)} στο DWG"
        return
    metriseis: Counter[str] = Counter()
    for e in dwg:
        simeia = float(e.get_measurement())
        t = re.sub(r"\s+", " ", str(e.dxf.get("text", "") or "<>").split("\\X")[0])
        t = t.replace("<>", str(round(simeia))).strip()
        metriseis[t] += 1
        grammeni = e.dxf.get("actual_measurement")
        if grammeni is None or abs(grammeni - simeia) > ANOXI_MM:
            yield f"διάσταση: γράφει μέτρηση {grammeni}, τα σημεία της απέχουν {simeia:.3f}"
        # ό,τι φαίνεται στην οθόνη είναι το block της διάστασης, όχι η μέτρηση
        block = e.get_geometry_block()
        fainetai = next((_keimeno(q) for q in block or () if q.dxftype() in ("TEXT", "MTEXT")), "")
        if fainetai != t:
            yield f"διάσταση: μετρά {simeia:.3f}, στην οθόνη δείχνει «{fainetai}»"
    fylla = Counter(arithmoi(m) for m in fyllo)
    if metriseis != fylla:
        yield f"διαστάσεις: {_diafora(fylla, metriseis)}"


def _oikogeneies(d: Drawing) -> dict[str, list[tuple[Any, list[Any]]]]:
    """layer → (περίγραμμα, οικογένειες γραμμών) κάθε διαγράμμισης με μοτίβο."""
    ola: dict[str, list[tuple[Any, list[Any]]]] = defaultdict(list)
    for h in d.modelspace().query("HATCH"):
        if h.pattern is None or not h.pattern.lines:  # type: ignore[attr-defined]
            continue
        P = [Polygon([(x, y) for x, y, *_ in b.vertices]) for b in h.paths if len(b.vertices) > 2]  # type: ignore[attr-defined]
        ola[h.dxf.layer].append((unary_union([q.buffer(ANOXI_MM) for q in P]), h.pattern.lines))  # type: ignore[attr-defined]
    return ola


def _pano_se_grammi(p: Simeio, gonia: float, f: Any) -> bool:
    """Περνά από το σημείο γραμμή της οικογένειας, με αυτή τη γωνία;"""
    if min(abs(gonia - f.angle) % 180, 180 - abs(gonia - f.angle) % 180) > 0.01:
        return False
    a = math.radians(f.angle)
    n = (-math.sin(a), math.cos(a))
    vima = abs(f.offset.x * n[0] + f.offset.y * n[1])
    apostasi = (p[0] - f.base_point.x) * n[0] + (p[1] - f.base_point.y) * n[1]
    return bool(vima > 0 and abs(apostasi - round(apostasi / vima) * vima) <= ANOXI_MM * 5)


def _gemismata(j: dict[str, Any]) -> Iterator[tuple[int, dict[str, Any], dict[str, Any] | None]]:
    """Ό,τι σκεπάζει όσα ζωγραφίστηκαν πριν: τα υλικά (στο πρώτο τους στοιχείο) και τα γεμάτα σχήματα."""
    eides: set[int] = set()
    for i, q in enumerate(j["stoixeia"]):
        m = j["simasies"][q["s"]] if q["s"] is not None else None
        if m is not None and m["e"] == "yliko":
            if q["s"] not in eides:
                eides.add(q["s"])
                yield i, q, m
        elif m is None and q["p"] is not None and q["e"] == "poly" and q["fill"] != "none" and len(q["R"][0]) > 2:
            yield i, q, None


def _diagrammiseis(
    j: dict[str, Any], d: Drawing, thesi: Callable[[int, Simeio], Simeio]
) -> tuple[Counter[str], list[str]]:
    """Κάθε γραμμή διαγράμμισης του φύλλου απέναντι στο μοτίβο του DWG: ίδια θέση, γωνία και παύλες."""
    ola, xamenes, plithos = _oikogeneies(d), Counter[str](), Counter[str]()
    gemismata = [  # με τη σειρά που ζωγραφίστηκαν, σε mm φύλλου
        (i, q["p"], Polygon(m["R"][0], m["R"][1:]) if m else Polygon(q["R"][0])) for i, q, m in _gemismata(j)
    ]
    for i, q in enumerate(j["stoixeia"]):
        m = j["simasies"][q["s"]] if q["s"] is not None else None
        if m is None or m["e"] != "yliko" or q["e"] != "poly" or q["kleisto"] or q.get("kyma"):
            continue
        for r in q["R"]:
            kentro = Point((r[0][0] + r[-1][0]) / 2, (r[0][1] + r[-1][1]) / 2)
            if any(k > i and p == q["p"] and g.contains(kentro) for k, p, g in gemismata):
                plithos["skepasmenes"] += 1  # τη σκεπάζει επόμενο υλικό: στο DWG δεν μένει κρυμμένη γραμμή
                continue
            a, b = thesi(q["p"], r[0]), thesi(q["p"], r[-1])
            meso = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            edo = [f for g, F in ola[q["l"]] if g.intersects(Point(meso)) for f in F]
            plithos["idies"] += 1
            gonia = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180
            if not any(_pano_se_grammi(meso, gonia, f) and bool(f.dash_length_items) == bool(q["dash"]) for f in edo):
                xamenes[m["onoma"]] += 1
                plithos["idies"] -= 1
    return plithos, [
        f"διαγράμμιση «{k}»: {n} γραμμές του φύλλου δεν υπάρχουν στο DWG" for k, n in sorted(xamenes.items())
    ]


def _parathyra(j: dict[str, Any], d: Drawing) -> Iterator[str]:
    klimakes = Counter(f"1:{float(w['klimaka']):g}" for w in j["parathyra"])
    dwg: Counter[str] = Counter()
    for onoma, lay in _onomata_xoron(d):
        for e in lay:
            if e.dxftype() == "VIEWPORT" and e.dxf.get("id", 0) != 1:
                k = e.dxf.view_height / e.dxf.height
                dwg[f"1:{round(k, 4):g}"] += 1
                if not e.dxf.get("flags", 0) & 16384:
                    yield f"{onoma}: ξεκλείδωτο viewport 1:{k:g}"
    if klimakes != dwg:
        yield f"κλίμακες: {_diafora(klimakes, dwg)}"


def thesi_sto_montelo(j: dict[str, Any], d: Drawing) -> Callable[[int, Simeio], Simeio]:
    """mm φύλλου → model space, μέσα από τα viewports του ίδιου του DWG: ελέγχεται και το πού κοιτά το καθένα."""
    V: list[tuple[Any, float]] = []
    for _, lay in _onomata_xoron(d):
        V += [
            (e, e.dxf.view_height / e.dxf.height) for e in lay if e.dxftype() == "VIEWPORT" and e.dxf.get("id", 0) != 1
        ]
    h = float(j["h"])

    def thesi(p: int, s: Simeio) -> Simeio:
        w = j["parathyra"][p]
        kx, ky = w["x"] + w["w"] / 2, h - w["y"] - w["h"] / 2
        e, k = next(
            (e, k)
            for e, k in V
            if abs(e.dxf.center.x - kx) <= e.dxf.width / 2 and abs(e.dxf.center.y - ky) <= e.dxf.height / 2
        )
        v = e.dxf.view_center_point
        return v.x + (s[0] - e.dxf.center.x) * k, v.y + (h - s[1] - e.dxf.center.y) * k

    return thesi


def elegxos(j: dict[str, Any], dothike: Drawing, dwg: Drawing) -> list[str]:
    """Οι διαφορές του DWG (όπως το ξαναέγραψε το CAD σε DXF) από το φύλλο και από το DXF που δόθηκε."""
    elegxos_sximatos(j)
    lathi: list[str] = []
    if dwg.units != 4:
        lathi.append(f"μονάδες: {dwg.units}, θέλει 4 (mm)")
    p0, m0 = apografi(dothike)
    p1, m1 = apografi(dwg)
    for k in sorted(p0.keys() | p1.keys()):
        if p0[k] != p1[k]:
            lathi.append(f"{' / '.join(k)}: {p0[k]} δόθηκαν, {p1[k]} στο DWG")
        elif abs(m0[k] - m1[k]) > ANOXI_MM * max(1, p0[k]):
            lathi.append(f"{' / '.join(k)}: άλλαξε μέγεθος, {m0[k]:.3f} → {m1[k]:.3f} mm")
    keimena, dika = _keimena_imerologiou(j), _keimena(dwg)
    if keimena != dika:
        lathi.append(f"κείμενα: {_diafora(keimena, dika)}")
    lathi += _diastaseis(j, dwg)
    parathyra = list(_parathyra(j, dwg))
    lathi += parathyra
    if not parathyra:
        lathi += _diagrammiseis(j, dwg, thesi_sto_montelo(j, dwg))[1]
    a, b = dict(dothike.header.custom_vars.properties), dict(dwg.header.custom_vars.properties)
    if a != b:
        lathi.append(f"ιδιότητες αρχείου: {sorted(set(a.items()) ^ set(b.items()))[:4]}")
    return lathi


def synopsi(j: dict[str, Any], d: Drawing) -> dict[str, Any]:
    """Τα νούμερα του ελέγχου για την αναφορά."""
    plithos, _ = apografi(d)
    ana: dict[str, Counter[str]] = defaultdict(Counter)
    for (xoros, eidos, _l), n in plithos.items():
        ana[xoros][eidos] += n
    return {
        "stoixeia_fyllou": len(j["stoixeia"]),
        "ontotites": {x: dict(sorted(c.items())) for x, c in sorted(ana.items())},
        "keimena": sum(_keimena(d).values()),
        "diastaseis": sorted(arithmoi(m) for m in j["simasies"] if m["e"] == "diastasi"),
        "grammes_diagrammisis": dict(_diagrammiseis(j, d, thesi_sto_montelo(j, d))[0]),
        "layers": sorted({k[2] for k in plithos}),
    }
