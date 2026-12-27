"""Έλεγχος του DWG (ΣΧΕΔ-02, ADR-0017): το DXF που ξαναβγάζει το CAD από το DWG απέναντι στο ημερολόγιο του φύλλου
και στο DXF που του δόθηκε, και αν ό,τι έχει μέσα αλλάζει όπως το περιμένει μηχανικός. Κάθε διαφορά είναι ένα μήνυμα·
καμία διαφορά = άδεια λίστα."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from collections.abc import Callable, Iterator
from itertools import pairwise
from typing import Any

from ezdxf import const
from ezdxf.document import Drawing
from ezdxf.entities.dxfentity import DXFEntity
from ezdxf.proxygraphic import ProxyGraphic
from ezdxf.tools.text import plain_mtext
from shapely import STRtree
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from .dxf import stroggylo
from .imerologio import elegxos_sximatos, keimeno

ANOXI_SIMEIOU = 0.06  # mm: τόσο κοντά στη γραμμή, το σημείο της διάστασης είναι πάνω της
ANOXI_MM = 0.01  # σε κάθε μήκος: πάνω από αυτό η γεωμετρία άλλαξε
Simeio = tuple[float, float]
Kleidi = tuple[str, str, str]  # χώρος, είδος, layer
Thesi = Callable[[dict[str, Any], Simeio], Simeio]
# Ό,τι άλλο βρεθεί (εικόνα, OLE, proxy, κείμενο σπασμένο σε SOLID) δεν αλλάζει όπως το περιμένει μηχανικός.
EPITREPONTAI = frozenset(
    {"LINE", "LWPOLYLINE", "CIRCLE", "HATCH", "MTEXT", "DIMENSION", "MULTILEADER", "INSERT", "VIEWPORT"}
    | {"ATTDEF", "ATTRIB"}
)


def _xoroi(d: Drawing) -> list[tuple[str, Any]]:
    """Model, layouts και τα blocks που μπαίνουν στο σχέδιο. Τα ανώνυμα και τα βέλη τα γράφει το CAD μόνο του."""
    B = [(f"block {b.name}", b) for b in d.blocks if not b.is_any_layout and b.name[0] not in "*_"]
    return [(lay.name, lay) for lay in d.layouts if len(lay)] + [q for q in B if len(q[1])]


def _ontotites(d: Drawing) -> Iterator[tuple[str, DXFEntity]]:
    for onoma, xoros in _xoroi(d):
        for e in xoros:
            if e.dxftype() == "VIEWPORT" and e.dxf.get("id", 0) == 1:
                continue  # το χαρτί το ίδιο
            yield onoma, e
            if e.dxftype() == "INSERT":
                yield from ((onoma, a) for a in e.attribs)


def _kathara(t: str) -> str:
    return re.sub(r"\s+", " ", keimeno(t)).strip()


def _keimeno(e: DXFEntity) -> str:
    if e.dxftype() == "MULTILEADER":
        t = plain_mtext(e.context.mtext.default_content) if e.context.mtext else ""  # type: ignore[attr-defined]
    else:
        t = e.plain_text() if e.dxftype() == "MTEXT" else e.dxf.text  # type: ignore[attr-defined]
    return _kathara(str(t))


def _koryfes(p: Any) -> list[Simeio]:
    """Οι κορυφές ενός ορίου διαγράμμισης. Το AutoCAD γράφει ως ακμές όσα όρια είναι δεμένα με γραμμή."""
    if hasattr(p, "vertices"):
        return [(x, y) for x, y, *_ in p.vertices]
    return [(e.start.x, e.start.y) for e in p.edges if hasattr(e, "start")]


def _embado(h: Any) -> float:
    s = 0.0
    for p in h.paths:
        v = _koryfes(p)
        s += Polygon(v).area if len(v) > 2 else 0.0
        s += sum(math.pi * e.radius**2 for e in getattr(p, "edges", ()) if hasattr(e, "radius"))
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
    if t == "MTEXT":
        return float(e.dxf.char_height)
    if t == "MULTILEADER":  # από τη μύτη του οδηγού ως το κείμενο
        c = e.context  # type: ignore[attr-defined]
        return float(sum(p.distance(c.mtext.insert) for m in c.leaders for g in m.lines for p in g.vertices))
    if t in ("ATTRIB", "ATTDEF"):
        return float(e.dxf.height)
    if t == "INSERT":
        return float(e.dxf.xscale)
    return 0.0


def apografi(d: Drawing) -> tuple[Counter[Kleidi], dict[Kleidi, float]]:
    """Πλήθος και άθροισμα μεγεθών ανά χώρο, είδος και layer. Το κύριο viewport του χαρτιού δεν μετρά."""
    plithos: Counter[Kleidi] = Counter()
    megethos: dict[Kleidi, float] = defaultdict(float)
    for onoma, e in _ontotites(d):
        k = (onoma, e.dxftype(), e.dxf.layer)
        plithos[k] += 1
        megethos[k] += _metro(e)
    return plithos, megethos


def _keimena(d: Drawing) -> list[str]:
    K = [_keimeno(e) for _, e in _ontotites(d) if e.dxftype() in ("TEXT", "MTEXT", "MULTILEADER", "ATTRIB")]
    return [t for t in K if t]


def _lathi_keimenon(j: dict[str, Any], d: Drawing) -> Iterator[str]:
    """Κάθε σειρά του φύλλου υπάρχει αυτούσια στο DWG, και οι λέξεις είναι οι ίδιες, ούτε μία παραπάνω."""
    E = [m["s"] for m in j["stoixeia"] if m["e"] == "text" and m["s"] is not None]
    etiketes = {i for i in E if j["simasies"][i]["e"] == "etiketa"}
    seires = [_kathara(q["t"]) for q in j["stoixeia"] if q["e"] == "text" and (q["s"] is None or q["s"] in etiketes)]
    dwg = _keimena(d)
    leipoun = [t for t in seires if t and not any(t in k for k in dwg)]
    if leipoun:
        yield f"κείμενα: λείπουν {', '.join(f'«{t}»' for t in leipoun[:5])}"
    a, b = (Counter(x for t in K for x in t.split()) for K in (seires, dwg))
    if a != b:
        yield f"λέξεις: {_diafora(a, b)}"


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


def _deixnei(e: Any, metro: float) -> str:
    """Ο αριθμός που γράφει το CAD για τη μέτρηση, με τα δεκαδικά και τη μονάδα της διάστασης."""
    o = e.override()
    dec = int(o.get("dimdec", 0))
    return f"{stroggylo(metro * float(o.get('dimlfac', 1.0)), dec):.{dec}f}".replace(".", ",")


def _diastaseis(j: dict[str, Any], d: Drawing) -> Iterator[str]:
    """Κάθε διάσταση του φύλλου απέναντι σε ό,τι μετρά η DIMENSION του DWG πάνω στα δικά της σημεία."""
    dwg: list[Any] = [e for _, e in _ontotites(d) if e.dxftype() == "DIMENSION"]
    fyllo = [m for m in j["simasies"] if m["e"] == "diastasi"]
    if len(dwg) != len(fyllo):
        yield f"διαστάσεις: {len(fyllo)} στο φύλλο, {len(dwg)} στο DWG"
        return
    metriseis: Counter[str] = Counter()
    for e in dwg:
        simeia = float(e.get_measurement())
        t = re.sub(r"\s+", " ", str(e.dxf.get("text", "") or "<>").split("\\X")[0])
        t = t.replace("<>", _deixnei(e, simeia)).strip()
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


def _oikogeneies(d: Drawing) -> dict[tuple[str, str], list[tuple[Any, list[Any]]]]:
    """(χώρος, layer) → (περίγραμμα, οικογένειες γραμμών) κάθε διαγράμμισης με μοτίβο."""
    ola: dict[tuple[str, str], list[tuple[Any, list[Any]]]] = defaultdict(list)
    for xoros, h in _ontotites(d):
        if h.dxftype() != "HATCH" or h.pattern is None or not h.pattern.lines:  # type: ignore[attr-defined]
            continue
        P = [Polygon(v) for v in map(_koryfes, h.paths) if len(v) > 2]  # type: ignore[attr-defined]
        g = unary_union([q.buffer(ANOXI_MM) for q in P])
        ola[xoros, h.dxf.layer].append((g, h.pattern.lines))  # type: ignore[attr-defined]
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


def _gemismata(j: dict[str, Any]) -> Iterator[tuple[int, int | None, BaseGeometry]]:
    """(σειρά, λεπτομέρεια, σχήμα σε mm φύλλου) για ό,τι σκεπάζει όσα ζωγραφίστηκαν πριν: τα υλικά (στο πρώτο τους
    στοιχείο), τα γεμάτα σχήματα και οι γεμάτοι κύκλοι."""
    eides: set[int] = set()
    for i, q in enumerate(j["stoixeia"]):
        m = j["simasies"][q["s"]] if q["s"] is not None else None
        if m is not None and m["e"] == "yliko":
            if q["s"] not in eides:
                eides.add(q["s"])
                yield i, q["p"], Polygon(m["R"][0], m["R"][1:])
        elif m is None and q["p"] is not None and q["e"] in ("poly", "kyklos") and q["fill"] != "none":
            if q["e"] == "kyklos":
                yield i, q["p"], Point(q["x"], q["y"]).buffer(q["r"])
            elif len(q["R"][0]) > 2:
                yield i, q["p"], Polygon(q["R"][0])


def _diagrammiseis(j: dict[str, Any], d: Drawing, thesi: Thesi) -> tuple[Counter[str], list[str]]:
    """Κάθε γραμμή διαγράμμισης του φύλλου απέναντι στο μοτίβο του DWG: ίδια θέση, γωνία και παύλες."""
    ola, xamenes, plithos = _oikogeneies(d), Counter[str](), Counter[str]()
    gemismata = list(_gemismata(j))
    for i, q in enumerate(j["stoixeia"]):
        m = j["simasies"][q["s"]] if q["s"] is not None else None
        if m is None or m["e"] != "yliko" or q["e"] != "poly" or q["kleisto"] or q.get("kyma"):
            continue
        for r in q["R"]:
            kentro = Point((r[0][0] + r[-1][0]) / 2, (r[0][1] + r[-1][1]) / 2)
            if any(k > i and p == q["p"] and g.contains(kentro) for k, p, g in gemismata):
                plithos["skepasmenes"] += 1  # τη σκεπάζει επόμενο υλικό: στο DWG δεν μένει κρυμμένη γραμμή
                continue
            a, b = thesi(q, r[0]), thesi(q, r[-1])
            meso = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            edo = [f for g, F in ola[_xoros_tou(q), q["l"]] if g.intersects(Point(meso)) for f in F]
            plithos["idies"] += 1
            gonia = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180
            if not any(_pano_se_grammi(meso, gonia, f) and bool(f.dash_length_items) == bool(q["dash"]) for f in edo):
                xamenes[m["onoma"]] += 1
                plithos["idies"] -= 1
    return plithos, [
        f"διαγράμμιση «{k}»: {n} γραμμές του φύλλου δεν υπάρχουν στο DWG" for k, n in sorted(xamenes.items())
    ]


def _xoros_tou(q: dict[str, Any]) -> str:
    """Σε ποιον χώρο του DWG είναι ένα στοιχείο του φύλλου: η πινακίδα και το υπόμνημα είναι blocks."""
    if q["p"] is None and q["l"].endswith("ANNO-TTLB"):
        return "block PINAKIDA"
    if q["p"] is None and q["l"].endswith("ANNO-LEGN"):
        return "block YPOMNIMA"
    return "Model"


def _viewports(d: Drawing) -> list[tuple[Any, float]]:
    """(viewport, κλίμακα) κάθε παραθύρου των layouts."""
    V = [e for x, e in _ontotites(d) if e.dxftype() == "VIEWPORT"]
    return [(e, round(e.dxf.view_height / e.dxf.height, 6)) for e in V]


def _kouti(e: Any) -> Any:
    x, y, w, h = e.dxf.center.x, e.dxf.center.y, e.dxf.width / 2, e.dxf.height / 2
    return box(x - w, y - h, x + w, y + h)


def _parathyra(j: dict[str, Any], d: Drawing) -> Iterator[str]:
    """Το layout δείχνει όλο το φύλλο, κάθε λεπτομέρεια στην κλίμακά της, και κανένα πλαίσιο παραθύρου δεν φαίνεται."""
    V = _viewports(d)
    klimakes, dwg = {float(w["klimaka"]) for w in j["parathyra"]}, {k for _, k in V}
    if klimakes - dwg:
        yield f"κλίμακες: λείπουν από το layout {sorted(klimakes - dwg)}, έχει {sorted(dwg)}"
    if len(dwg - klimakes) > (0 if klimakes else 1):
        yield f"κλίμακες: το layout έχει {sorted(dwg - klimakes)}, το φύλλο δεν τις έχει"
    akalypto = box(0, 0, j["w"], j["h"]).difference(unary_union([_kouti(e).buffer(ANOXI_MM) for e, _ in V]))
    if akalypto.area > 1:
        yield f"layout: {akalypto.area:.0f} mm² του φύλλου δεν τα δείχνει κανένα viewport"
    for e, k in V:
        if not e.dxf.get("flags", 0) & const.VSF_LOCK_ZOOM:
            yield f"ξεκλείδωτο viewport 1:{k:g}"
        lay = d.layers.get(e.dxf.layer)
        if not lay.is_off() and not lay.is_frozen():
            yield f"φαίνεται το πλαίσιο του viewport 1:{k:g} (layer {e.dxf.layer})"
    K = _klimaka_fyllou(V)
    arxes = [_sto_montelo(e, k, (0, 0)) for e, k in V if k == K]
    if any(math.dist(a, arxes[0]) > 1 for a in arxes):
        yield f"layout: τα viewports 1:{K:g} δεν δείχνουν ένα ενιαίο φύλλο"


def _klimaka_fyllou(V: list[tuple[Any, float]]) -> float:
    """Η κλίμακα στην οποία είναι γραμμένο το φύλλο: του viewport στην κάτω αριστερή γωνία του χαρτιού."""
    return min(V, key=lambda q: (_kouti(q[0]).bounds[0], _kouti(q[0]).bounds[1]))[1]


def _sto_montelo(e: Any, k: float, p: Simeio) -> Simeio:
    v = e.dxf.view_center_point
    return v.x + (p[0] - e.dxf.center.x) * k, v.y + (p[1] - e.dxf.center.y) * k


def thesi_sto_montelo(j: dict[str, Any], d: Drawing) -> Thesi:
    """mm φύλλου → σχέδιο, μέσα από τα viewports του ίδιου του DWG: ελέγχεται και το πού κοιτά το καθένα."""
    V, h = _viewports(d), float(j["h"])
    K = _klimaka_fyllou(V)

    def thesi(q: dict[str, Any], s: Simeio) -> Simeio:
        if _xoros_tou(q) != "Model":
            return s[0], h - s[1]
        if q["p"] is None:
            k, kentro = K, Point(s[0], h - s[1])
        else:
            w = j["parathyra"][q["p"]]
            k = float(w["klimaka"])
            fainetai = box(w["x"], h - w["y"] - w["h"], w["x"] + w["w"], h - w["y"]).intersection(box(0, 0, j["w"], h))
            kentro = fainetai.centroid
        e = next(e for e, x in V if abs(x - k) < 1e-6 and _kouti(e).buffer(ANOXI_MM).contains(kentro))
        return _sto_montelo(e, k, (s[0], h - s[1]))

    return thesi


# ---- οι σειρές όπως τις ζωγραφίζει το CAD ---------------------------------------------------------------------------
def _seires_odigon(j: dict[str, Any], d: Drawing, thesi: Thesi) -> Iterator[str]:
    """Κάθε σειρά κάθε ετικέτας εκεί που είναι στο φύλλο. Το CAD αποθηκεύει μαζί με τον οδηγό και πώς τον ζωγράφισε
    (proxy graphic): αυτό φαίνεται στην οθόνη, όχι τα πεδία του. Χωρίς αυτό, το αρχείο δεν πέρασε από CAD."""
    grammena: list[tuple[str, float]] = []
    for _, e in _ontotites(d):
        g: Any = e.proxy_graphic if e.dxftype() == "MULTILEADER" else None
        if g:
            T = (x for x in ProxyGraphic(g, d).virtual_entities() if x.dxftype() == "TEXT")
            grammena += [(_kathara(x.dxf.text), float(x.dxf.insert.y)) for x in T]
    if not grammena:
        return
    thesis: dict[str, list[float]] = defaultdict(list)
    for t, y in grammena:
        thesis[t].append(y)
    xalia = []
    for m in j["simasies"]:
        if m["e"] != "etiketa":
            continue
        for i, t in enumerate(m["grammes"]):
            _, y = thesi(m, (m["x"], m["y"] + i * (m["vima"] or 0)))
            anoxi = 0.15 * m["h"] * float(j["parathyra"][m["p"]]["klimaka"])
            if not any(abs(y - v) <= anoxi for v in thesis[_kathara(t)]):
                xalia.append(_kathara(t))
    if xalia:
        paradeigma = ", ".join(f"«{t}»" for t in xalia[:3])
        yield f"ετικέτες: {len(xalia)} σειρές δεν είναι στη θέση τους στην οθόνη: {paradeigma}"


# ---- αλλάζει όπως το περιμένει μηχανικός; ---------------------------------------------------------------------------
def _grammi(e: Any) -> list[BaseGeometry]:
    if e.dxftype() == "LINE":
        return [LineString([(e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)])]
    if e.dxftype() == "LWPOLYLINE":
        v = [(p[0], p[1]) for p in e.get_points("xy")]
        return [LineString([*v, v[0]] if e.closed else v)]
    if e.dxftype() == "CIRCLE":
        K = Point(e.dxf.center.x, e.dxf.center.y)
        return [K, K.buffer(e.dxf.radius, 64).exterior]
    return []


def _demeni(h: Any, d: Drawing) -> str:
    """Τι λείπει για να ακολουθεί η διαγράμμιση το όριό της, ή κενό."""
    if not h.dxf.associative:
        return "δεν είναι associative"
    for p in h.paths:
        E: list[Any] = [d.entitydb.get(x) for x in p.source_boundary_objects]
        if not E or any(e is None or e.dxf.owner != h.dxf.owner for e in E):
            return "χωρίς όριο δίπλα της"
        if any(h.dxf.handle not in e.reactors for e in E):
            return "το όριό της δεν την ξέρει"
        if len(E) == 1 and E[0].dxftype() == "LWPOLYLINE" and len(_koryfes(p)) > 2:
            a, b = Polygon(_koryfes(p)), Polygon([(v[0], v[1]) for v in E[0].get_points("xy")])
            if a.buffer(0).symmetric_difference(b.buffer(0)).area > ANOXI_MM * a.length:
                return "έχει άλλο σχήμα από το όριό της"
    return ""


def epeksergasimo(j: dict[str, Any], d: Drawing) -> Iterator[str]:
    """Ανοίγει στο Model με όλο το φύλλο, και ό,τι έχει μέσα είναι ζωντανό: όρια, διαστάσεις, οδηγοί."""
    if d.header.get("$TILEMODE", 0) != 1:
        yield "ανοίγει στο layout, όχι στο Model"
    ola = Counter((x, e.dxftype()) for x, e in _ontotites(d))
    xena = {f"{t} ({x}) ×{n}" for (x, t), n in ola.items() if t not in EPITREPONTAI}
    if xena:
        yield f"οντότητες που δεν αλλάζουν: {', '.join(sorted(xena))}"
    kleidomena = sorted(lay.dxf.name for lay in d.layers if lay.is_locked())
    if kleidomena:
        yield f"κλειδωμένα layers: {', '.join(kleidomena)}"
    othones: Any = d.viewports.get("*Active")
    v, V = othones[0].dxf, _viewports(d)
    K = _klimaka_fyllou(V)
    xartia = [e for e, k in V if k == K]
    x0, y0 = _sto_montelo(xartia[0], K, (0, 0))
    # το AutoCAD κρατά την αριστερή άκρη και το ύψος· μετρά το πιο στενό παράθυρο, 16:10
    ar = v.center.x - v.aspect_ratio * v.height / 2
    othoni = box(ar, v.center.y - v.height / 2, ar + 1.6 * v.height, v.center.y + v.height / 2)
    if not othoni.contains(box(x0, y0, x0 + j["w"] * K, y0 + j["h"] * K)):
        yield "στο άνοιγμα δεν φαίνεται όλο το φύλλο"

    xalia: Counter[str] = Counter()
    for x, e in _ontotites(d):
        if e.dxftype() == "HATCH" and not x.startswith("block SYMVOLO"):
            t = _demeni(e, d)
            if t:
                xalia[f"διαγράμμιση {t} ({x}, {e.dxf.layer})"] += 1
        elif e.dxftype() == "MULTILEADER":
            c = e.context  # type: ignore[attr-defined]
            if (
                c.mtext is None
                or not c.mtext.default_content
                or not any(g.vertices for m in c.leaders for g in m.lines)
            ):
                xalia["οδηγός χωρίς το κείμενό του"] += 1
    yield from (f"{t}: {n}" for t, n in sorted(xalia.items()))


def simeioseis(d: Drawing) -> list[str]:
    """Ό,τι είναι όπως στο φύλλο αλλά πρέπει να το δει άνθρωπος: αριθμός διάστασης που δεν είναι η απόσταση που μετρά
    (το φύλλο γράφει άλλο από αυτό που δείχνει) και διάσταση που δεν πιάνει πάνω σε γραμμή του σχεδίου."""
    G: list[BaseGeometry] = []
    for e in d.modelspace():
        if "-ANNO-" not in e.dxf.layer:
            G += _grammi(e)
    dendro = STRtree(G)
    s = []
    diastaseis: Any = d.modelspace().query("DIMENSION")
    for e in diastaseis:
        t, metro = str(e.dxf.get("text", "") or "<>"), float(e.get_measurement())
        if "<>" not in t and t.strip():
            s.append(f"η διάσταση γράφει «{t}» και μετρά {metro:.1f} mm")
        P = [Point(p.x, p.y) for p in (e.dxf.defpoint2, e.dxf.defpoint3)]
        aeras = sum(not G or G[dendro.nearest(p)].distance(p) > ANOXI_SIMEIOU for p in P)
        if aeras:
            simeia = "κανένα σημείο" if aeras == 2 else "το ένα σημείο δεν είναι"
            s.append(f"διάσταση {_deixnei(e, metro)}: {simeia} πάνω σε γραμμή του σχεδίου")
    return sorted(s)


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
    lathi += _lathi_keimenon(j, dwg)
    lathi += _diastaseis(j, dwg)
    parathyra = list(_parathyra(j, dwg))
    lathi += parathyra
    if not parathyra:
        lathi += _diagrammiseis(j, dwg, thesi_sto_montelo(j, dwg))[1]
        lathi += _seires_odigon(j, dwg, thesi_sto_montelo(j, dwg))
        lathi += epeksergasimo(j, dwg)
    a, b = dict(dothike.header.custom_vars.properties), dict(dwg.header.custom_vars.properties)
    if a != b:
        lathi.append(f"ιδιότητες αρχείου: {sorted(set(a.items()) ^ set(b.items()))[:4]}")
    xamenes = Counter(simeioseis(dwg)) - Counter(simeioseis(dothike))
    lathi += [f"μετά το DWG: {t}" for t in sorted(xamenes)]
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
        "keimena": len(_keimena(d)),
        "diastaseis": sorted(arithmoi(m) for m in j["simasies"] if m["e"] == "diastasi"),
        "grammes_diagrammisis": dict(_diagrammiseis(j, d, thesi_sto_montelo(j, d))[0]),
        "layers": sorted({k[2] for k in plithos}),
        "simeioseis": simeioseis(d),
    }
