"""Έλεγχος του DWG (ΣΧΕΔ-02, ADR-0017): το DXF που ξαναβγάζει το CAD από το DWG απέναντι στο ημερολόγιο του φύλλου
και στο DXF που του δόθηκε, και αν ό,τι έχει μέσα αλλάζει όπως το περιμένει μηχανικός. Κάθε διαφορά είναι ένα μήνυμα·
καμία διαφορά = άδεια λίστα."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from collections.abc import Iterator
from typing import Any

from ezdxf import const
from ezdxf.document import Drawing
from ezdxf.tools.text import plain_mtext
from shapely import STRtree
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from .dwg import (
    ANOXI_MM,
    Simeio,
    Thesi,
    kathara,
    keimeno_tou,
    klimaka_fyllou,
    koryfes,
    kouti,
    ontotites,
    perioxi,
    sto_montelo,
    viewports,
    xoros_tou,
)
from .dxf import stroggylo
from .imerologio import elegxos_sximatos, keimeno
from .sygkrisi import ana_ontotita, gemismata, sygkrisi
from .xarti import elegxos_xartiou

ANOXI_SIMEIOU = 0.06  # mm: τόσο κοντά στη γραμμή, το σημείο της διάστασης είναι πάνω της
Kleidi = tuple[str, str, str]  # χώρος, είδος, layer
# Ό,τι άλλο βρεθεί (εικόνα, OLE, proxy, κείμενο σπασμένο σε SOLID) δεν αλλάζει όπως το περιμένει μηχανικός.
EPITREPONTAI = frozenset(
    {"LINE", "LWPOLYLINE", "CIRCLE", "HATCH", "MTEXT", "DIMENSION", "MULTILEADER", "INSERT", "VIEWPORT"}
    | {"ATTDEF", "ATTRIB"}
)


def apografi(d: Drawing) -> Counter[Kleidi]:
    """Πλήθος ανά χώρο, είδος και layer. Το κύριο viewport του χαρτιού δεν μετρά."""
    return Counter((onoma, e.dxftype(), e.dxf.layer) for onoma, e in ontotites(d))


def _keimena(d: Drawing) -> list[str]:
    K = [keimeno_tou(e) for _, e in ontotites(d) if e.dxftype() in ("TEXT", "MTEXT", "MULTILEADER", "ATTRIB")]
    return [t for t in K if t]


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
    dwg: list[Any] = [e for _, e in ontotites(d) if e.dxftype() == "DIMENSION"]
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
        K = [keimeno_tou(q) for q in e.get_geometry_block() or () if q.dxftype() in ("TEXT", "MTEXT")]
        fainetai = K[0] if K else ""
        if fainetai != t:
            yield f"διάσταση: μετρά {simeia:.3f}, στην οθόνη δείχνει «{fainetai}»"
        # και οι σειρές κάτω από τον αριθμό: ό,τι γράφει το πεδίο της, αυτό και στην οθόνη
        kato = kathara(str(plain_mtext(str(e.dxf.get("text", "")).partition("\\X")[2])))
        if kato != " ".join(q for q in K[1:] if q):
            yield f"διάσταση «{t}»: κάτω από τον αριθμό γράφει «{kato}», στην οθόνη δείχνει «{' '.join(K[1:])}»"
    fylla = Counter(arithmoi(m) for m in fyllo)
    if metriseis != fylla:
        yield f"διαστάσεις: {_diafora(fylla, metriseis)}"


def _pano_se_grammi(p: Simeio, gonia: float, f: Any) -> bool:
    """Περνά από το σημείο γραμμή της οικογένειας, με αυτή τη γωνία;"""
    if min(abs(gonia - f.angle) % 180, 180 - abs(gonia - f.angle) % 180) > 0.01:
        return False
    a = math.radians(f.angle)
    n = (-math.sin(a), math.cos(a))
    vima = abs(f.offset.x * n[0] + f.offset.y * n[1])
    apostasi = (p[0] - f.base_point.x) * n[0] + (p[1] - f.base_point.y) * n[1]
    return bool(vima > 0 and abs(apostasi - round(apostasi / vima) * vima) <= ANOXI_MM * 5)


def _diagrammiseis(j: dict[str, Any], d: Drawing, thesi: Thesi) -> tuple[Counter[str], list[str]]:
    """Κάθε γραμμή διαγράμμισης του φύλλου απέναντι στο μοτίβο του DWG: ίδια θέση και γωνία. Το βήμα και οι παύλες
    ελέγχονται μαζί με το σχήμα της διαγράμμισης (sygkrisi)."""
    ola: dict[tuple[str, str], list[tuple[BaseGeometry, list[Any]]]] = defaultdict(list)
    for xoros, h in ontotites(d):
        if h.dxftype() == "HATCH" and h.pattern is not None and h.pattern.lines:  # type: ignore[attr-defined]
            ola[xoros, h.dxf.layer].append((perioxi(h).buffer(ANOXI_MM), h.pattern.lines))  # type: ignore[attr-defined]
    xamenes, plithos, G = Counter[str](), Counter[str](), gemismata(j)
    for i, q in enumerate(j["stoixeia"]):
        m = j["simasies"][q["s"]] if q["s"] is not None else None
        if m is None or m["e"] != "yliko" or q["e"] != "poly" or q["kleisto"] or q.get("kyma"):
            continue
        for r in q["R"]:
            kentro = Point((r[0][0] + r[-1][0]) / 2, (r[0][1] + r[-1][1]) / 2)
            if any(k > i and g.contains(kentro) for k, g in G):
                plithos["skepasmenes"] += 1  # τη σκεπάζει επόμενο υλικό: στο DWG δεν μένει κρυμμένη γραμμή
                continue
            a, b = thesi(q, r[0]), thesi(q, r[-1])
            meso = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            edo = [f for g, F in ola[xoros_tou(q), q["l"]] if g.intersects(Point(meso)) for f in F]
            gonia = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180
            if any(_pano_se_grammi(meso, gonia, f) for f in edo):
                plithos["idies"] += 1
            else:
                xamenes[m["onoma"]] += 1
    return plithos, [
        f"διαγράμμιση «{k}»: {n} γραμμές του φύλλου δεν υπάρχουν στο DWG" for k, n in sorted(xamenes.items())
    ]


def _parathyra(j: dict[str, Any], d: Drawing) -> Iterator[str]:
    """Το layout δείχνει όλο το φύλλο, κάθε λεπτομέρεια στην κλίμακά της, και κανένα πλαίσιο παραθύρου δεν φαίνεται."""
    V = viewports(d)
    klimakes, dwg = {float(w["klimaka"]) for w in j["parathyra"]}, {k for _, k in V}
    if klimakes - dwg:
        yield f"κλίμακες: λείπουν από το layout {sorted(klimakes - dwg)}, έχει {sorted(dwg)}"
    if len(dwg - klimakes) > (0 if klimakes else 1):
        yield f"κλίμακες: το layout έχει {sorted(dwg - klimakes)}, το φύλλο δεν τις έχει"
    akalypto = box(0, 0, j["w"], j["h"]).difference(unary_union([kouti(e).buffer(ANOXI_MM) for e, _ in V]))
    if akalypto.area > 1:
        yield f"layout: {akalypto.area:.0f} mm² του φύλλου δεν τα δείχνει κανένα viewport"
    for e, k in V:
        if not e.dxf.get("flags", 0) & const.VSF_LOCK_ZOOM:
            yield f"ξεκλείδωτο viewport 1:{k:g}"
        lay = d.layers.get(e.dxf.layer)
        if not lay.is_off() and not lay.is_frozen():
            yield f"φαίνεται το πλαίσιο του viewport 1:{k:g} (layer {e.dxf.layer})"
    K = klimaka_fyllou(V)
    arxes = [sto_montelo(e, k, (0, 0)) for e, k in V if k == K]
    if any(math.dist(a, arxes[0]) > 1 for a in arxes):
        yield f"layout: τα viewports 1:{K:g} δεν δείχνουν ένα ενιαίο φύλλο"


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
        if len(E) == 1 and E[0].dxftype() == "LWPOLYLINE" and len(koryfes(p)) > 2:
            a, b = Polygon(koryfes(p)), Polygon([(v[0], v[1]) for v in E[0].get_points("xy")])
            if a.buffer(0).symmetric_difference(b.buffer(0)).area > ANOXI_MM * a.length:
                return "έχει άλλο σχήμα από το όριό της"
    return ""


def _den_fainontai(d: Drawing) -> Iterator[str]:
    """Ό,τι έχει σχέδιο φαίνεται και τυπώνεται. Μόνο το layer των παραθύρων είναι σβηστό."""
    layers = {e.dxf.layer for _, e in ontotites(d) if e.dxftype() != "VIEWPORT"}
    L = [lay for lay in d.layers if lay.dxf.name in layers]
    for ti, onomata in (
        ("σβηστά", [x.dxf.name for x in L if x.is_off()]),
        ("παγωμένα", [x.dxf.name for x in L if x.is_frozen()]),
        ("που δεν τυπώνονται", [x.dxf.name for x in L if not x.dxf.get("plot", 1)]),
        ("παγωμένα σε viewport", sorted(layers & {n for v, _ in viewports(d) for n in v.frozen_layers})),
    ):
        if onomata:
            yield f"layers {ti}: {', '.join(sorted(onomata)[:5])}"
    aorates = sum(bool(e.dxf.get("invisible", 0)) for _, e in ontotites(d))
    if aorates:
        yield f"αόρατες οντότητες: {aorates}"


def epeksergasimo(j: dict[str, Any], d: Drawing) -> Iterator[str]:
    """Ανοίγει στο Model με όλο το φύλλο, και ό,τι έχει μέσα είναι ζωντανό: όρια, διαστάσεις, οδηγοί."""
    if d.header.get("$TILEMODE", 0) != 1:
        yield "ανοίγει στο layout, όχι στο Model"
    ola = Counter((x, e.dxftype()) for x, e in ontotites(d))
    xena = {f"{t} ({x}) ×{n}" for (x, t), n in ola.items() if t not in EPITREPONTAI}
    if xena:
        yield f"οντότητες που δεν αλλάζουν: {', '.join(sorted(xena))}"
    kleidomena = sorted(lay.dxf.name for lay in d.layers if lay.is_locked())
    if kleidomena:
        yield f"κλειδωμένα layers: {', '.join(kleidomena)}"
    yield from _den_fainontai(d)
    othones: Any = d.viewports.get("*Active")
    v, V = othones[0].dxf, viewports(d)
    K = klimaka_fyllou(V)
    xartia = [e for e, k in V if k == K]
    x0, y0 = sto_montelo(xartia[0], K, (0, 0))
    # το AutoCAD κρατά την αριστερή άκρη και το ύψος· μετρά το πιο στενό παράθυρο, 16:10
    ar = v.center.x - v.aspect_ratio * v.height / 2
    othoni = box(ar, v.center.y - v.height / 2, ar + 1.6 * v.height, v.center.y + v.height / 2)
    if not othoni.contains(box(x0, y0, x0 + j["w"] * K, y0 + j["h"] * K)):
        yield "στο άνοιγμα δεν φαίνεται όλο το φύλλο"

    xalia: Counter[str] = Counter()
    for x, e in ontotites(d):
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


def elegxos(j: dict[str, Any], dothike: Drawing, dwg: Drawing, apo_cad: bool = False) -> list[str]:
    """Οι διαφορές του DWG (όπως το ξαναέγραψε το CAD σε DXF) από το φύλλο και από το DXF που δόθηκε. `apo_cad`: δεν
    περνά αρχείο που δεν το έχει γράψει CAD. Για το δικό μας DXF, πριν από τη μετατροπή, δίνεται δύο φορές το ίδιο."""
    j = elegxos_sximatos(j)
    lathi: list[str] = []
    if dwg.units != 4:
        lathi.append(f"μονάδες: {dwg.units}, θέλει 4 (mm)")
    p0, p1 = apografi(dothike), apografi(dwg)
    for k in sorted(p0.keys() | p1.keys()):
        if p0[k] != p1[k]:
            lathi.append(f"{' / '.join(k)}: {p0[k]} δόθηκαν, {p1[k]} στο DWG")
    if dothike is not dwg:
        lathi += ana_ontotita(dothike, dwg)
    lathi += _diastaseis(j, dwg)
    parathyra = list(_parathyra(j, dwg))
    lathi += parathyra
    lathi += elegxos_xartiou(j, dwg)
    if not parathyra:
        thesi = Thesi(j, dwg)
        lathi += sygkrisi(j, dwg, thesi, apo_cad)
        lathi += _diagrammiseis(j, dwg, thesi)[1]
        lathi += epeksergasimo(j, dwg)
    a, b = dict(dothike.header.custom_vars.properties), dict(dwg.header.custom_vars.properties)
    if a != b:
        lathi.append(f"ιδιότητες αρχείου: {sorted(set(a.items()) ^ set(b.items()))[:4]}")
    xamenes = Counter(simeioseis(dwg)) - Counter(simeioseis(dothike))
    lathi += [f"μετά το DWG: {t}" for t in sorted(xamenes)]
    return lathi


def synopsi(j: dict[str, Any], d: Drawing) -> dict[str, Any]:
    """Τα νούμερα του ελέγχου για την αναφορά."""
    plithos = apografi(d)
    ana: dict[str, Counter[str]] = defaultdict(Counter)
    for (xoros, eidos, _l), n in plithos.items():
        ana[xoros][eidos] += n
    return {
        "stoixeia_fyllou": len(j["stoixeia"]),
        "ontotites": {x: dict(sorted(c.items())) for x, c in sorted(ana.items())},
        "keimena": len(_keimena(d)),
        "diastaseis": sorted(arithmoi(m) for m in j["simasies"] if m["e"] == "diastasi"),
        "grammes_diagrammisis": dict(_diagrammiseis(j, d, Thesi(j, d))[0]),
        "layers": sorted({k[2] for k in plithos}),
        "simeioseis": simeioseis(d),
    }
