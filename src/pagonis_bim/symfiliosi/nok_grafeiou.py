"""Ο αλγόριθμος ΝΟΚ του γραφείου (`nok_fylla.py`) για τη συμφιλίωση (ΣΥΜΦ-02, #256): πιστή μεταφορά, ίδια κατώφλια.

Ό,τι υπολογίζει το `nok_fylla.py` για τα έρκερ, τους εξώστες, τους ημιυπαίθριους (ποσοστό ανοιχτής πλευράς 35 %:
ν. 4067/2012, ΦΕΚ Α' 79/2012, άρθρο 2 ορισμός 6 και άρθρο 11 παρ. 5β· εγγραφή `mitroo/piges/FEK-A-79-2012.json`)
και το κοινόχρηστο κλιμακοστάσιο, το υπολογίζει και αυτό το module, με τις ίδιες
συναρτήσεις γραμμή προς γραμμή· άλλαξαν μόνο οι είσοδοι (DXF από διαδρομή, μοντέλο από κείμενο στη μνήμη) και
οι τύποι (`Any`, για mypy). Οι αριθμοί και τα κατώφλια ΔΕΝ αλλάζουν εδώ: αλλάζουν μόνο στην πηγή του γραφείου και
μεταφέρονται μετά. Μόνη απόκλιση (#366): όπου το `nok_fylla.py` γράφει το κτίριο «Α», εδώ ισχύει η παράμετρος
`MODEL_BLD` (τα ονόματα των κτιρίων μόνο από το `KTIRIA`). Τα καφασωτά και τα χαμηλά τοιχάκια: `petasma.py`, ADR-0018.

Δύο εκδοχές, όπως στο γραφείο:
- **DWG**: όλα από τις κατόψεις DXF (`SRC = {'Α': 'dxf', 'Β': 'dxf'}`)·
- **μοντέλο**: το κτίριο `MODEL_BLD` από το IFC (αποτυπώματα και ακτίνες στέγασης του
  `vendor/claude_bim/ifc_se_nok_eisodoi.py`), οι σκάλες / ανελκυστήρες από το DXF (`SRC = {'Α': 'model', 'Β': 'none'}`).

Οι παράμετροι του έργου (π.χ. αρμός κτιρίων, στηθαία ανά όροφο, μετατόπιση μοντέλου) δίνονται κατά την εκτέλεση
(`--nok-parametroi`)· χωρίς αυτές ισχύουν οι ουδέτερες προεπιλογές του `nok_fylla.py`.
"""

from __future__ import annotations

import collections
import contextlib
import importlib.util
import itertools
import math
import re
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from ezdxf.filemanagement import readfile
from shapely.errors import GEOSException
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import nearest_points, polygonize, unary_union
from shapely.validation import make_valid

from . import petasma

# ουδέτερες προεπιλογές του nok_fylla.py (S): ένα κτίριο, χωρίς μοντέλο, χωρίς στηθαία
PROEPILOGES: dict[str, Any] = {
    "ARMOS_X": 1e9,
    "KTIRIA": ["Α"],
    "AHX_STHQAIA": {},
    "MODEL_BLD": "Α",
    "MODEL_TX": (0.0, 0.0),
    "ERKER_GWNIAKA": True,
    "STAIR_WALL_W": 0.20,
    "STAIR_METRA": "TO2012",
    "STAIR_SHAFT_W": 0.26,
    "MODEL_WALL_MIN_H": 160,
    # Ύψη πάνω από το ΤΕΛΙΚΟ δάπεδο (μ.), ερμηνεία μηχανικού (ADR-0018). Το 1,10 είναι παλιά τιμή γραφείου, όχι νόμος:
    # Κτιριοδομικός Κανονισμός (ΦΕΚ Β' 3985/2023) άρθρο 13 παρ. 2-4: στηθαίο τουλάχιστον 1,00, συμπαγές ως 1,20.
    "YPSOS_STITHAIOU_M": 1.10,
    "YPSOS_XORISMATOS_M": 1.20,
    "PAXOS_XORISMATOS_M": 0.26,  # χωρίς πηγή
    "STROSEIS_DAPEDOU_M": 0.10,  # τελικό δάπεδο πάνω από τη στάθμη ορόφου· χωρίς πηγή
    "ANOXI_YPSOUS_M": 0.02,  # χωρίς πηγή
    "EPAFI_DAPEDOU_M": 0.05,  # ποδιά ως τόσο μακριά από εσωτερικό δάπεδο το ακουμπά (επίχρισμα, αρμός)· χωρίς πηγή
    "AKRI_XORISMATOS_M": petasma.AKRI,  # ως τόσο κοντά το χαμηλό χώρισμα αγγίζει τον ημιυπαίθριο· χωρίς πηγή
    "ELAX_EPAFI_M": petasma.ELAX_EPAFI,  # ελάχιστο κοινό μήκος χαμηλού χωρίσματος για να ενωθούν δύο· χωρίς πηγή
    "ZONI_KAFASOTOU_M": petasma.ZONI,  # ζώνη δίπλα στην ανοιχτή γραμμή όπου μετριέται το καφασωτό· χωρίς πηγή
    "AHX_STHQ_REACH": 0.30,
    "MODEL_LOW_H": 50,
    "MODEL_BEAM_STUB": 0.20,
    "MODEL_WALL_REACH": 0.30,
    "MODEL_COVER_MIN_H": 200,
    "AHX_ANOIGMA_MIN": 0.35,  # ν. 4067/2012 (ΦΕΚ Α' 79) άρθρο 2 ορ. 6, άρθρο 11 παρ. 5β (FEK-A-79-2012)
    "AHX_NOTCH_MAX": 1.0,
    "AHX_NOTCH_GU": 0.6,
    "AHX_EL_MAX_DIM": 0.70,
    "AHX_ORIAKO": 0.01,
    "MODEL_HOLE_MAX": 2.0,
    "AHX_SOLID_OFS": 0.04,
    "MODEL_MAXHITS": 4,
    "MODEL_MIN_W": 0.30,
    "L_GROSS": (160, 60, 41),
    "L_CLOSE": (81, 39, 68, 60),
    "L_GREEN": (81,),
    "L_STAIR": (23,),
    "L_LIFT": (39, 68, 23),
}
S: dict[str, Any] = dict(PROEPILOGES)

# layer DXF -> κωδικός χρώματος του Tekton (KATOPSI_LAYERS + KATOPSI_MODEL_CODE του nok_fylla.py)
KAT_CODE: dict[str, int] = {
    "A-WALL": 160,
    "S-COLS": 60,
    "A-WALL-PATT": 52,
    "A-DOOR": 41,
    "A-FLOR-BALC": 81,
    "A-FLOR-STRS": 23,
    "A-FLOR-STRS-OTLN": 68,
    "A-EQPM": 39,
    "C-PROP-SBCK": 120,
    "A-AREA": 64,
    "A-AREA-IDEN": 230,
    "A-FLOR-STRS-IDEN": 18,
    "A-FLOR-STRS-NUMB": 180,
    "A-AREA-NUMB": 219,
    "A-FLOR-MEZZ": 250,
    "A-AREA-STRS": 251,
    "A-WALL-EXTR": 160,
    "A-WALL-PRTY": 160,
    "A-WALL-INTR": 160,
    "S-WALL": 60,
    "A-GLAZ-SILL": 41,
    "S-COLS-JNT": 61,
    "A-GLAZ": 41,
    "A-FLOR-MEZZ-IDEN": 230,
}
UNIT_LAYER = "A-AREA-UNIT-IDEN"
ORIA_LAYERS = ("A-AREA-UNIT", "A-AREA-COMN", "A-AREA-SEMI", "A-AREA-STRS-SPCE")
ANNO_RE = re.compile(r"^A-ANNO-UNKN-(\d+)$")
VENDOR_NOK = Path(__file__).resolve().parents[3] / "vendor" / "claude_bim" / "ifc_se_nok_eisodoi.py"


@contextlib.contextmanager
def parametroi(p: dict[str, Any] | None) -> Iterator[None]:
    """Προσωρινά οι παράμετροι του έργου πάνω στις προεπιλογές (όπως το αρχείο έργου του nok_fylla.py)."""
    palio = dict(S)
    S.clear()
    S.update(PROEPILOGES)
    for k, v in (p or {}).items():
        S[k] = {int(f): [tuple(tuple(x) for x in t) for t in v_] for f, v_ in v.items()} if k == "AHX_STHQAIA" else v
    try:
        yield
    finally:
        S.clear()
        S.update(palio)


def load_dwg(path: Path) -> tuple[dict[int, list[Any]], list[Any]]:
    """Γραμμές ανά κωδικό και κείμενα της κάτοψης DXF (load_dwg του nok_fylla.py, χωρίς όρια ακινήτων)."""
    d = readfile(str(path))
    L: dict[int, list[Any]] = collections.defaultdict(list)
    T: list[Any] = []

    def code(ly: str) -> int | None:
        if ly in KAT_CODE:
            return KAT_CODE[ly]
        m = ANNO_RE.match(ly)
        return int(m.group(1)) if m else None

    def add(c: int, e: Any) -> None:
        t = e.dxftype()
        if t == "LINE":
            a = (e.dxf.start.x, e.dxf.start.y)
            b = (e.dxf.end.x, e.dxf.end.y)
            if a != b:
                L[c].append(LineString([a, b]))
        elif t == "ARC":
            pts = [(p.x, p.y) for p in e.flattening(0.02)]
            if len(pts) > 1:
                L[c].append(LineString(pts))

    e: Any
    for e in d.modelspace():
        if e.dxf.layer in ORIA_LAYERS and e.dxftype() == "LWPOLYLINE":
            continue
        if e.dxf.layer == UNIT_LAYER and e.dxftype() == "TEXT":
            continue
        c = code(e.dxf.layer)
        if c is None:
            continue
        t = e.dxftype()
        if t in ("LINE", "ARC"):
            add(c, e)
        elif t in ("LWPOLYLINE", "POLYLINE"):
            for v in e.virtual_entities():
                add(c, v)
        elif t == "TEXT":
            T.append((c, e.dxf.insert.x, e.dxf.insert.y, e.dxf.height, fixt(e.dxf.text)))
        elif t == "MTEXT":
            T.append((c, e.dxf.insert.x, e.dxf.insert.y, e.dxf.char_height, e.plain_text().replace("\n", " ")))
    return L, T


def fixt(t: Any) -> Any:
    try:
        return t.encode("latin-1").decode("cp1253")
    except UnicodeError:  # ήδη σωστό κείμενο (όχι cp1253 διαβασμένο ως latin-1)
        return t


def polys(g: Any) -> Any:
    if g is None or g.is_empty:
        return []
    if isinstance(g, Polygon):
        return [g]
    return [p for p in getattr(g, "geoms", []) if isinstance(p, Polygon)]


def axis(s: Any, tol: Any = 0.01) -> Any:
    cs = list(s.coords)
    if len(cs) != 2:
        return False
    return abs(cs[1][0] - cs[0][0]) < tol or abs(cs[1][1] - cs[0][1]) < tol


def gross(L: Any, r: Any = 0.04) -> Any:
    # mono orthogwnies grammes (ta toxa kai ta anoixta fylla portwn den mpainoun sto perigramma)
    segs = [s for c in S["L_GROSS"] for s in L.get(c, []) if axis(s)]
    u = unary_union([s.buffer(r, cap_style=3, join_style=2) for s in segs])
    G = [Polygon(p.exterior).buffer(-r, join_style=2) for p in polys(u) if Polygon(p.exterior).area > 5]
    # oi grammes pou teleiwnoun sxedon stin pareia afinoun egkopes 3-5 ek. stis gwnies (p.x. kolones ston armo):
    # kleisimo 5 ek. ana ktirio (oxi metaxy ktiriwn) - Giorgos 16:37 «ta tetragwnakia ston armo»
    if S.get("G_KLEISIMO"):
        G = [q for g in G for q in polys(g.buffer(0.05, join_style=2).buffer(-0.05, join_style=2))]
    rooms = [Polygon(i) for p in polys(u) for i in p.interiors if Polygon(i).area > 0.3]
    return u, [g for g in G if g.area > 5], rooms


def snap_ends(gl: Any, Gu: Any, maxd_all: Any = 0.25, maxd_dangling: Any = 0.6) -> Any:
    bd = Gu.boundary
    cnt: Any = collections.Counter()
    pts = set()
    for s in gl:
        c = list(s.coords)
        for p in (c[0], c[-1]):
            pts.add(p)
            cnt[(round(p[0], 3), round(p[1], 3))] += 1
    add = []
    for p in pts:
        P = Point(p)
        if P.within(Gu):
            continue
        d = P.distance(bd)
        dang = cnt[(round(p[0], 3), round(p[1], 3))] == 1
        if 1e-4 < d <= (maxd_dangling if dang else maxd_all):
            q = nearest_points(P, bd)[1]
            add.append(LineString([p, (q.x, q.y)]))
    return gl + add


def outdoor(L: Any, Gs: Any, r: Any = 0.02, fat: Any = 0.15) -> Any:
    gl = [s for c in S["L_CLOSE"] for s in L.get(c, [])]
    Gu = unary_union(Gs)
    gl = snap_ends(gl, Gu)
    # tetragwna akra (cap_style=3): oi grammes pou synantiountai se gwnia (stithaio-stithaio, akro stithaiou) kleinoun
    # kai
    # stin ejwteriki gwnia. Me epipeda akra (2) emene ejw ena tetragwnaki r x r stin gwnia kathe ejwsti (Giorgos
    # 12/12/2026
    # 20:5x: «αφήνει εκτός ένα πολύ μικρό τετραγωνάκι, 2 εκ. επί 2 εκ.», se olous tous ejwstes)
    U = unary_union([Gu] + [s.buffer(r, cap_style=3, join_style=2) for s in gl])
    minx, miny, maxx, maxy = U.bounds
    B = box(minx - 5, miny - 5, maxx + 5, maxy + 5)
    outside = B.difference(U)
    ext = [c for c in polys(outside) if c.intersects(B.exterior)]
    F = B.difference(unary_union(ext)) if ext else B
    # oi grammes pachynontai r gia na kleisei to perigramma· o ejwstis stamata stin idia ti grammi (ejwteriki pareia
    # tou stithaiou), oxi r pio ejw (Giorgos 17:04)
    F0 = F
    F = F.buffer(-r, join_style=2)
    # sti gwnia opou to stithaio synanta tin opsi, i diavrwsi afinei egkopi r x r: kleinei pano stin opsi
    F = unary_union([F, Gu]).buffer(r, join_style=2).buffer(-r, join_style=2).intersection(F0)
    R = F.difference(Gu)
    res = []
    for p in polys(R):
        if p.area < 0.8 or p.buffer(-fat).is_empty:
            continue
        res.extend(
            [q for q in polys(xwris_kerajes(p.buffer(-0.01, join_style=2).buffer(0.01, join_style=2))) if q.area > 0.5]
        )
    # prasines grammes pou den kleinoun (perigrammata ejwstwn pou thelen elegxo)
    green = [s for c in S["L_GREEN"] for s in L.get(c, [])]
    known = unary_union([*res, Gu]).buffer(0.15) if (res or Gs) else None
    left = [s for s in green if known is None or not s.within(known)]
    return res, left


def ring_clean(coords: Any, tol: Any = 0.005) -> Any:
    pts: Any = []
    for c in coords[:-1]:
        if not pts or math.hypot(c[0] - pts[-1][0], c[1] - pts[-1][1]) > tol:
            pts.append(c)
    if len(pts) > 1 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) <= tol:
        pts.pop()
    changed = True
    while changed and len(pts) > 3:
        changed = False
        n = len(pts)
        for i in range(n):
            a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
            cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
            if (
                abs(cross) < tol * max(1e-9, math.hypot(c[0] - a[0], c[1] - a[1]))
                and ((b[0] - a[0]) * (c[0] - b[0]) + (b[1] - a[1]) * (c[1] - b[1])) >= 0
            ):
                pts.pop(i)
                changed = True
                break
    return pts


def erkers(g: Any, dmin: Any = 0.6, dmax: Any = 0.95, lmin: Any = 1.0, lmax: Any = 6.0) -> Any:
    # kleistes proexoxes se sxima U: metwpo lmin..lmax, dyo kathetes pleyres idiou vathous dmin..dmax
    pts = ring_clean(list(g.exterior.coords))
    if not Polygon(pts).exterior.is_ccw:
        pts = pts[::-1]
    n = len(pts)
    res = []

    def vec(a: Any, b: Any) -> Any:
        return (b[0] - a[0], b[1] - a[1])

    def crs(u: Any, v: Any) -> Any:
        return u[0] * v[1] - u[1] * v[0]

    for i in range(n):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        a = vec(p0, p1)
        f = vec(p1, p2)
        b = vec(p2, p3)
        la = math.hypot(*a)
        lf = math.hypot(*f)
        lb = math.hypot(*b)
        if not (lmin <= lf <= lmax) or not (dmin <= la <= dmax) or not (dmin <= lb <= dmax) or abs(la - lb) > 0.06:
            continue
        if crs(a, f) <= 0 or crs(f, b) <= 0:
            continue
        if abs(a[0] * f[0] + a[1] * f[1]) > 0.02 * la * lf or (a[0] * b[0] + a[1] * b[1]) > -0.98 * la * lb:
            continue
        res.append((Polygon([p0, p1, p2, p3]), (la + lb) / 2, lf))
    return res


def dejog(pts: Any, t: Any = 0.07) -> Any:
    # svinei mikra 'dontia' (A-B-C-D me AB, CD <= t antitheta kai A, D stin idia eytheia), p.x. kasoma 5 ek. sto montelo
    pts = list(pts)
    ch = True
    while ch and len(pts) > 4:
        ch = False
        n = len(pts)
        for i in range(n):
            A, B, C, D = pts[i], pts[(i + 1) % n], pts[(i + 2) % n], pts[(i + 3) % n]
            ab = (B[0] - A[0], B[1] - A[1])
            cd = (D[0] - C[0], D[1] - C[1])
            lab = math.hypot(*ab)
            lcd = math.hypot(*cd)
            if not (0 < lab <= t and 0 < lcd <= t) or ab[0] * cd[0] + ab[1] * cd[1] >= 0:
                continue
            ad = (D[0] - A[0], D[1] - A[1])
            along = (ad[0] * ab[0] + ad[1] * ab[1]) / lab  # metatopisi tou D kata ti diefthinsi AB (prepei ~0)
            if abs(along) < 0.005 and math.hypot(*ad) > 0.2:
                j1, j2 = (i + 1) % n, (i + 2) % n
                pts = [q for k, q in enumerate(pts) if k not in (j1, j2)]
                ch = True
                break
    return ring_clean([*pts, pts[0]]) if len(pts) > 3 else pts


def erkers_col(g: Any, cols: Any, dmin: Any = 0.6, dmax: Any = 0.95, lmin: Any = 1.0, lmax: Any = 6.0) -> Any:
    # gwniaka (kai alla) erker: lwrida tou kleistou pera apo tin ejwteriki pareia kolonas tis opsis, vathous dmin..dmax,
    # xwris kolona mesa, me mia toulaxiston pleyra panw sto ejwteriko perigramma (eleythero akro).
    # Mikra 'dontia' ws 6 ek. (p.x. kasoma koufwmatos sto montelo) svinontai prwta, gia na vgei to metwpo ena kommati.
    pts = dejog(ring_clean(list(g.exterior.coords)))
    gs = Polygon(pts) if len(pts) > 2 and Polygon(pts).is_valid else g
    if not Polygon(pts).exterior.is_ccw:
        pts = pts[::-1]
    n = len(pts)
    res = []
    bd = gs.exterior
    for i in range(n):
        a = pts[i]
        b = pts[(i + 1) % n]
        L_ = math.hypot(b[0] - a[0], b[1] - a[1])
        if not (lmin <= L_ <= lmax):
            continue
        if abs(a[0] - b[0]) < 0.01:
            vert = True
        elif abs(a[1] - b[1]) < 0.01:
            vert = False
        else:
            continue
        nx, ny = (b[1] - a[1]) / L_, -(b[0] - a[0]) / L_  # ejw kathetos (ccw)
        for c in cols:
            x0, y0, x1, y1 = c.bounds
            if vert:
                t0, t1 = min(a[1], b[1]), max(a[1], b[1])
                if min(y1, t1 + 0.7) - max(y0, t0 - 0.7) < 0.1:  # kolona dipla h mesa sto mikos (ws 0,70)
                    continue
                face = x0 if nx < 0 else x1
                d_ = (face - a[0]) * (-nx)
                if not (dmin <= d_ <= dmax):
                    continue
                strip = box(min(a[0], face), t0, max(a[0], face), t1)
                sides = [
                    LineString([(min(a[0], face), t0), (max(a[0], face), t0)]),
                    LineString([(min(a[0], face), t1), (max(a[0], face), t1)]),
                ]
            else:
                t0, t1 = min(a[0], b[0]), max(a[0], b[0])
                if min(x1, t1 + 0.7) - max(x0, t0 - 0.7) < 0.1:
                    continue
                face = y0 if ny < 0 else y1
                d_ = (face - a[1]) * (-ny)
                if not (dmin <= d_ <= dmax):
                    continue
                strip = box(t0, min(a[1], face), t1, max(a[1], face))
                sides = [
                    LineString([(t0, min(a[1], face)), (t0, max(a[1], face))]),
                    LineString([(t1, min(a[1], face)), (t1, max(a[1], face))]),
                ]
            s_ = strip.intersection(g).union(g.difference(gs).intersection(strip.buffer(0.07, join_style=2)))
            if s_.area < 0.6 * strip.area or any(s_.intersection(c2).area > 0.02 for c2 in cols):
                continue
            if not any(sd.buffer(0.02).intersection(bd).length > 0.8 * sd.length for sd in sides):
                continue
            for q in polys(s_):
                if q.area > 0.5:
                    res.append((q, d_, L_))
            break
    return res


def envelope(G: Any, r: Any = 2.0) -> Any:
    # perigramma opsewn: kleinoun oi eseoxes eyrous ws 2r (loggies), oxi oi gwnies tou G
    return unary_union([g.buffer(r, join_style=2).buffer(-r, join_style=2) for g in G])


def columns(L: Any) -> Any:
    from shapely.ops import polygonize

    segs = [s for s in L.get(60, []) + L.get(61, []) if axis(s)]  # 61 = armoi skyrodematos tou protypou AR
    return [p for p in polygonize(unary_union(segs)) if 0.02 < p.area < 1.5]


def lifts(L: Any) -> Any:
    diag = []
    for c in S["L_LIFT"]:
        for s in L.get(c, []):
            cs = list(s.coords)
            if len(cs) != 2:
                continue
            dx = cs[1][0] - cs[0][0]
            dy = cs[1][1] - cs[0][1]
            if abs(dx) > 0.8 and abs(dy) > 0.8 and 0.5 < abs(dx / dy) < 2.0:
                diag.append(s)
    boxes: Any = []
    for i in range(len(diag)):
        for j in range(i + 1, len(diag)):
            a, b = diag[i], diag[j]
            if a.crosses(b) and box(*a.bounds).buffer(0.05).contains(box(*b.bounds)):
                bb = box(*a.bounds)
                if not any(bb.equals(x) or bb.intersects(x) for x in boxes):
                    boxes.append(bb)
    return boxes


def stairs(L: Any, Gu: Any) -> Any:
    segs = [s for c in S["L_STAIR"] for s in L.get(c, [])]
    if not segs:
        return []
    blobs = polys(unary_union([s.buffer(0.12) for s in segs]))
    res = []
    for b in blobs:
        if b.area < 0.6:
            continue
        inner = [s for s in segs if s.intersects(b)]
        hull = unary_union(inner).convex_hull
        if hull.area < 0.8:
            continue
        res.append(hull)
    return res


def model_cover(path: Any) -> Any:
    # stegasi kai dapedo ana orofo apo tis aktines tou montelou C4D, se syntetagmenes DXF (m)
    if not path or not Path(path).exists():
        return {}
    tx, tz = S["MODEL_TX"]

    def d(X: Any, Z: Any) -> Any:
        return ((X - tx) / 100.0, (Z - tz) / 100.0)

    roofk: Any = set()
    roof: Any = []
    floors: Any = {}
    cur: Any = None
    for line in Path(path).read_text(encoding="utf-8").splitlines(keepends=True):
        line = line.rstrip("\n")
        if line.startswith("S "):
            _, k, pth = line.split(" ", 2)
            if pth.split("/")[-1].startswith("ΠΛΑΚΑ_ΣΤΕΓΗ_"):
                roofk.add(int(k))
        elif line.startswith("P "):
            a = line.split()
            if int(a[1]) in roofk:
                q = Polygon([d(float(t.split(",")[0]), float(t.split(",")[2])) for t in a[2:]])
                if q.area > 1e-6:
                    roof.append(q.buffer(0))
        elif line.startswith("F "):
            a = line.split()
            cur = dict(f=int(a[1]), ys=float(a[2]), st=float(a[3]), x0=float(a[4]), z0=float(a[5]), cov=[], flo=[])
            floors[cur["f"]] = cur
        elif line.startswith("R ") and cur is not None:
            a = line.split(" ")
            st = cur["st"]
            Z = cur["z0"] + int(a[1]) * st
            runs: Any = {"cov": [], "flo": []}
            for ix, tok in enumerate(a[2:]):
                dn, _, up = tok.partition("/")
                hs = up.split(",") if up else []
                fl = {
                    "cov": bool(hs)
                    and (
                        len(hs) >= S["MODEL_MAXHITS"]
                        or any(float(h.split(":")[1]) >= cur["ys"] + S["MODEL_COVER_MIN_H"] for h in hs)
                    ),
                    "flo": dn != "-",
                }
                for key in ("cov", "flo"):
                    if fl[key]:
                        r = runs[key]
                        if r and r[-1][1] == ix - 1:
                            r[-1][1] = ix
                        else:
                            r.append([ix, ix])
            for key in ("cov", "flo"):
                for i0, i1 in runs[key]:
                    xa, ya = d(cur["x0"] + (i0 - 0.5) * st, Z - 0.5 * st)
                    xb, yb = d(cur["x0"] + (i1 + 0.5) * st, Z + 0.5 * st)
                    cur[key].append(box(min(xa, xb), min(ya, yb), max(xa, xb), max(ya, yb)))
    facade = unary_union(roof) if roof else None
    out = {}
    for f, c in floors.items():
        out[f] = dict(
            cover=unary_union(c["cov"]).buffer(0.01).buffer(-0.01),
            floor=unary_union(c["flo"]).buffer(0.01).buffer(-0.01),
            facade=facade,
            st=c["st"],
        )
    return out


def model_plan(path: Any) -> Any:
    # apotypwmata tou montelou (katopsi_montelou.txt) -> ana orofo: G (kleista), O (ejwstes/hmiypaiqrioi), COL, SOLID,
    # LOW, INT, EXT
    res: Any = {}
    if not path or not Path(path).exists():
        return res
    tx, tz = S["MODEL_TX"]
    OBJ: Any = {}
    FL: Any = {}
    RG: Any = collections.defaultdict(list)
    for line in Path(path).read_text(encoding="utf-8").splitlines(keepends=True):
        if line.startswith("F "):
            _, f, L = line.split()
            FL[int(f)] = float(L)
        elif line.startswith("O "):
            _, k, f, ly, y0, y1, pth = line.rstrip("\n").split(" ", 6)
            OBJ[int(k)] = dict(f=int(f), ly=ly, y0=float(y0), y1=float(y1), p=pth)
        elif line.startswith("P "):
            a = line.split()
            RG[int(a[1])].append(
                [((float(x) - tx) / 100.0, (float(z) - tz) / 100.0) for x, z in (t.split(",") for t in a[2:])]
            )

    def kind(o: Any) -> Any:
        parts = o["p"].split("/")
        nm = parts[-1]
        if o["ly"] == "ΔΑΠΕΔΑ":
            # 16/12/2026 (Giorgos 05:20 «proxwrase ola auta»): kai ta onomata tou ypovivasmou plakas (egxeiridio 59):
            # ΣΤΡΩΣΕΙΣ_ΥΠΟΒ_*
            # (stroseis kato apo ημιυπαίθριο/εξώστη, oles kato apo exwteriko dapedo) kai ΠΛΑΚΑΚΙ_ΗΜΙΥΠΑΙΘΡΙΟΥ_* = EXT
            # (idios kanonas, egxeiridio 31)
            return (
                "EXT"
                if nm.startswith(("ΕΠΙΣΤΡΩΣΗ", "ΠΛΑΚΑΚΙ_ΕΞΩΣΤ", "ΠΛΑΚΑΚΙ_ΠΙΣΩ", "ΠΛΑΚΑΚΙ_ΗΜΙΥΠΑΙΘΡ", "ΣΤΡΩΣΕΙΣ_ΥΠΟΒ"))
                else "INT"
            )
        if "ΠΛΑΚΕΣ" in parts:
            if any(x.startswith("ΣΤΕΓΑΣΤΡΟ") for x in parts):
                return None
            return "SLAB" if (o["ly"] == "ΦΕΡΩΝ" or nm.startswith("ΚΟΡΔΟΝΙ")) else None
        if o["ly"] == "ΚΟΥΦΩΜΑΤΑ" and "ΠΟΔΙΑ" in nm:
            # 16/12/2026 (Giorgos 15:46, H-05): podia / marmaropodia koufwmatos DEN kleinei pleyra (zigk-zagk 13 ek.
            # ston
            # hmiypaiqrio tou 6ou apo ti MARMAROPODIA tou F6-14)· to perigramma paei stin pareia tis toixopoiias (egx.
            # 91 sim. 7)
            return None
        if o["ly"] == petasma.LAYER:
            return "PETASMA"  # καφασωτό: δεν κλείνει πλευρά και δεν χωρίζει ημιυπαίθριους
        if o["ly"] in ("ΤΟΙΧΟΠΟΙΙΕΣ", "ΚΟΥΦΩΜΑΤΑ", "ΕΡΚΕΡ", "ΣΕΝΑΖ_ΠΡΕΚΙΑ"):
            return "WALL"
        if o["ly"] == "ΦΕΡΩΝ":
            if "ΤΟΙΧΕΙΑ" in parts:
                # 14/12/2026 (Giorgos «Opwsdipote»): toixeia = feron organismos, metrane opws oi kolones
                # (206 par. 6ith: ektos MONO oi toixoi plirwsis· Egk. 45724/1558/2022)
                return "COL"
            if "ΚΟΛΩΝΕΣ" in parts:
                return "COL"
            if "ΔΟΚΑΡΙΑ" in parts:
                return "BEAM"
        return None

    AR = box(-200, -200, S["ARMOS_X"], 200)
    acc: Any = collections.defaultdict(lambda: collections.defaultdict(list))
    for k, o in OBJ.items():
        kd = kind(o)
        if kd is None:
            continue
        ps = []
        for r in RG[k]:
            if len(r) < 3:
                continue
            q = Polygon(r)
            if not q.is_valid:
                q = make_valid(q)
            if q.area > 1e-5:
                ps.append(q)
        if not ps:
            continue
        ft = unary_union(ps)
        L = FL.get(o["f"], 0.0)
        acc[o["f"]][kd].append(ft)
        if kd in ("WALL", "COL"):
            acc[o["f"]]["ANYW"].append(ft)
            if o["y0"] <= L + S["MODEL_LOW_H"] <= o["y1"]:
                acc[o["f"]]["LOWW"].append(ft)  # yliko kato (toixos/podia/kolona)
            dap = L + 100.0 * (S["STROSEIS_DAPEDOU_M"] + S["ANOXI_YPSOUS_M"])  # τελικό δάπεδο + ανοχή
            if o["y1"] > dap + 100.0 * S["YPSOS_XORISMATOS_M"] and o["y0"] < L + S["MODEL_WALL_MIN_H"]:
                acc[o["f"]]["PSILA"].append(ft)  # ψηλότερο από χαμηλό χώρισμα
            stithaio_psilo = o["y0"] <= L + S["MODEL_LOW_H"] and o["y1"] > dap + 100.0 * S["YPSOS_STITHAIOU_M"]
            if stithaio_psilo or o["y1"] >= L + S["MODEL_WALL_MIN_H"]:
                acc[o["f"]]["HIGHW"].append(ft)  # yliko pano (toixos, ANW pano apo parathyro, kolona)
            else:
                acc[o["f"]]["XAMILA"].append(ft)  # τοιχάκι, στηθαίο, ποδιά
            if kd == "COL" and o["y0"] <= L + S["MODEL_LOW_H"] and o["y1"] >= L + S["MODEL_WALL_MIN_H"]:
                acc[o["f"]]["COLF"].append(ft)

    def fill(g: Any, amin: Any = 0.5) -> Any:
        return unary_union([Polygon(q.exterior) for q in polys(g) if Polygon(q.exterior).area > amin])

    for f, d in acc.items():
        U = {kd: unary_union(v).intersection(AR) for kd, v in d.items()}
        II = U.get("INT")
        if II is None or II.area < 1.0:
            continue
        II = II.buffer(0.01, join_style=2).buffer(-0.01, join_style=2)
        X = U.get("EXT", Polygon())
        BM = U.get("BEAM", Polygon())
        ANY = U.get("ANYW", Polygon())
        # kleisti plevra = yliko KAI kato KAI pano: olosomos toixos h parathyro se toixo. Stithaio (mono kato) h preki/
        # toixopoiia pano apo anoigma (mono pano) = anoixti.
        SW = U.get("LOWW", Polygon()).intersection(U.get("HIGHW", Polygon()))
        SW = unary_union(
            [q for q in polys(SW.buffer(0.005, join_style=2).buffer(-0.005, join_style=2)) if q.area > 0.005]
        )
        near = II.buffer(S["MODEL_WALL_REACH"], join_style=2)
        # grammi opsis gyrw apo ta eswterika dapeda: kathe toixos/kolona/dokari mexri MODEL_WALL_REACH (ta dokaria
        # kleinoun ta anoigmata)
        # 16/12/2026 (Giorgos 15:46, H-05): dokari pou VGAINEI katheta apo to kleisto panw apo ejwteriko dapedo
        # (hmiypaiqriou / ejwsti) den kleinei tipota: to kommati tou mesa sto MODEL_WALL_REACH, me vathos >=
        # MODEL_BEAM_STUB
        # katheta stin epafi tou me to kleisto, fevgei (prin: 0,50 x 0,30 kleisto sti NA gwnia tou hmiypaiqriou 5.04 apo
        # ta
        # dokaria tis anatolikis pleyras). Ta dokaria panw apo anoigmata ston toixo (pros ti grammi tis opsis) menoun.
        ZW = unary_union([II, ANY])
        stub = []
        for p_ in polys(BM.intersection(near).difference(ZW)):
            if p_.area < 1e-4 or p_.intersection(X).area < 0.5 * p_.area:
                continue
            cl_ = p_.buffer(0.01).intersection(ZW.boundary)
            if cl_.is_empty:
                continue
            cx0, cy0, cx1, cy1 = cl_.bounds
            px0, py0, px1, py1 = p_.bounds
            dep = (py1 - py0) if (cx1 - cx0) >= (cy1 - cy0) else (px1 - px0)
            if dep >= S["MODEL_BEAM_STUB"]:
                stub.append(p_)
        BMe = BM.difference(unary_union(stub).buffer(0.002, join_style=2)) if stub else BM
        # 16/12/2026 (H-05): xamilo stoixeio (stithaio, mono kato) pou akoumpa sto kleisto MONO me to akro tou (epafi <
        # 50%
        # tou mikous tou) kai vgainei >= MODEL_BEAM_STUB, den kleinei: stithaio = anoixti pleyra (apofasi 12/12/2026,
        # egx. 30 B.4, 91).
        ZH = unary_union([II, U.get("HIGHW", Polygon())])
        lstub = []
        for p_ in polys(ANY.intersection(near).difference(ZH)):
            if p_.area < 1e-4:
                continue
            px0, py0, px1, py1 = p_.bounds
            dmax = max(px1 - px0, py1 - py0)
            if dmax < S["MODEL_BEAM_STUB"]:
                continue
            cl_ = p_.buffer(0.01).intersection(ZH.boundary)
            if cl_.is_empty:
                continue
            if cl_.length - 0.02 < 0.5 * dmax:
                lstub.append(p_)
        ANYe = ANY.difference(unary_union(lstub).buffer(0.002, join_style=2)) if lstub else ANY
        # την πλευρά την κρίνει μόνο το ύψος (ADR-0018), όχι το τι ακουμπά στα άκρα
        XA = petasma.xamila_anoixta(U.get("XAMILA", Polygon()), U.get("HIGHW", Polygon()), II, S["EPAFI_DAPEDOU_M"])
        ANYe, BMe = ANYe.difference(XA), BMe.difference(XA)
        C = unary_union([II, unary_union([ANYe, BMe]).intersection(near)])
        C = fill(C.buffer(0.005, join_style=2).buffer(-0.005, join_style=2))
        touch = [w for w in polys(SW) if w.distance(C) < 0.02]
        Gm = fill(unary_union([C, *touch]))
        # oti kleinetai olo gyrw apo kleistes plevres (p.x. skala xwris eswteriko dapedo sto montelo) einai kleisto
        U2 = unary_union([Gm, SW])
        H = [h for h in polys(fill(U2).difference(U2)) if h.area > 0.3 and h.distance(Gm) < 0.02]
        if H:
            touch = [w for w in polys(SW) if w.distance(unary_union([Gm, *H])) < 0.02]
            Gm = fill(unary_union([Gm, *H, *touch]))
        SL = U.get("SLAB", Polygon())
        # ejwstes/hmiypaiqrioi: plakes kai ejwterika dapeda ejw apo to kleisto kai tis kleistes plevres
        # (ta stithaia menoun mesa: anoixti plevra, apofasi 12/12/2026)
        OO = unary_union([SL, X]).difference(unary_union([Gm, SW]).buffer(0.005, join_style=2))
        OO = [
            q
            for q in polys(OO.buffer(-0.01, join_style=2).buffer(0.01, join_style=2))
            if q.area > 0.3 and not q.buffer(-0.15, join_style=2).is_empty
        ]
        res[f] = dict(
            G=polys(Gm),
            O=OO,
            COL=polys(U.get("COLF", Polygon())),
            SOLID=unary_union([Gm, SW]),
            SW=SW,
            INT=II,
            EXT=X,
            SLAB=SL,
            PSILA=U.get("PSILA", Polygon()),
            PETASMA=U.get("PETASMA", Polygon()),
        )
    return res


def open_ratio(p: Any, Gu: Any) -> Any:
    ring = LineString(p.exterior.coords)
    closed = ring.intersection(Gu.buffer(0.02)).length
    return max(0.0, 1.0 - closed / ring.length)


def ahx(q: Any, Gu: Any, line: Any, sthq: Any = None, cols: Any = None) -> Any:
    # Perigramma kai anoixto pososto anoiktou hmiypaiqriou kata tis Texnikes Odigies NOK YPEKA 2012 (N-010, Paradeigmata
    # A.H.X., sel. 3):
    # - pros kleistous xwrous: stin pareia tou toixou tous (o toixos anikei stous kleistous xwrous, par. 8: oi eisoxes
    # akolouthountai)
    # - elefthera stoixeia (kolona, toixio, akro toixou, 'myti' tou ferontos) PANW stin anoixti grammi: to perigramma
    # pernaei
    #    eythia apo tin ejwteriki tous pareia, xwris zigk-zagk, kai to platos tous metra KLEISTO (par. 3, 4, 5, 7)
    #  - kleistes plevres: ferwn h plirwsi, kai me koufwmata (orismos 6)
    #  - anoixto = oti menei stin anoixti grammi. Synthiki: anoixto >= 35% olou tou perigrammatos
    #    (n. 4067/2012 arthro 2 orismos 6, arthro 11 par.5b)
    els = []
    # 16/12/2026 (Η-05): οι κολόνες (φέρων οργανισμός) μετρούν κλειστές με το πλάτος τους ακόμη κι όταν στέκονται
    # ελεύθερες, χωρίς
    # τοίχο (Τεχνικές Οδηγίες ΝΟΚ 2012, άρθρο 2 παρ. 6 — Ν-010, εγχ. §91 σημ. 3)· δεν μπαίνουν στον ΣΔ (άρθρο 11 παρ.
    # 6α)
    if cols:
        Gu = unary_union([Gu] + [c for c in cols if c.distance(q) < 0.02])
    if line is not None:
        for n in polys(q.convex_hull.difference(q)):  # eisoxes tou xwrou stin anoixti grammi (kolones, akra toixwn)
            if (
                n.area <= S["AHX_NOTCH_MAX"]
                and n.distance(line) < 0.05
                and n.intersection(Gu.buffer(0.02)).area >= S["AHX_NOTCH_GU"] * n.area
            ):
                r2 = n.envelope.intersection(
                    q.envelope
                )  # olo to orthogwnio tou stoixeiou, oxi mono to trigwno tou kyrtou periblimatos
                if (
                    r2.area <= S["AHX_NOTCH_MAX"]
                    and r2.intersection(Gu.buffer(0.02)).area >= S["AHX_NOTCH_GU"] * r2.area
                    and not r2.difference(q).is_empty
                ):
                    n = r2.difference(q)
                for t in polys(n):
                    if t.area < 1e-4:
                        # thrypsala mideniko emvadou (p.x. koryfi stin akri armou tou protypou AR): den einai kolona
                        continue
                    x0, y0, x1, y1 = t.bounds
                    if max(x1 - x0, y1 - y0) <= S["AHX_EL_MAX_DIM"]:  # kolona/myti, oxi olos o plagios toixos
                        els.append(t)
    qg = unary_union([q, *els]) if els else q
    if not isinstance(qg, Polygon):
        qg = max(polys(qg), key=lambda t: t.area)
    ring = LineString(qg.exterior.coords)
    cg = unary_union([Gu, *els]).buffer(0.02) if els else Gu.buffer(0.02)
    zl = []
    if sthq:
        # stithaia: i plevra metra anoixti, ektos apo to platos twn kolonwn. I zwni piasei kai tin eswteriki pareia
        # tou toixou (montelo), alla mono gia plevres paralliles me ti grammi.
        cu = unary_union(cols).buffer(0.005) if cols else None
        for t in sthq:
            ln = LineString(t)
            z = ln.buffer(S["AHX_STHQ_REACH"], cap_style=2)
            if cu is not None:
                z = z.difference(cu)
            (x0_, y0_), (x1_, y1_) = t
            ll = math.hypot(x1_ - x0_, y1_ - y0_)
            zl.append(((x1_ - x0_) / ll, (y1_ - y0_) / ll, z))
    # kleisto einai mono oti TREXEI DIPLA se toixo/kolona (mia apo tis dyo pleyres tou einai mesa sto stereo).
    # Ta 2 ek. tis anoixtis grammis dipla se katheto toixo (anoxi tou buffer) menoun anoixta.
    solid = unary_union([Gu, *els, *list(cols or [])])
    cps, ops = [], []
    xy = list(qg.exterior.coords)
    for a, b in itertools.pairwise(xy):
        e = LineString([a, b])
        L = e.length
        if L < 1e-9:
            continue
        nx, ny = -(b[1] - a[1]) / L, (b[0] - a[0]) / L
        acc = []
        zp = [z for ux_, uy_, z in zl if abs(ux_ * (b[0] - a[0]) / L + uy_ * (b[1] - a[1]) / L) > 0.98]
        cgi = cg.difference(unary_union(zp)) if zp else cg
        for c in lines_of(e.intersection(cgi)):
            pc = LineString(c)
            if pc.length < 1e-6:
                continue
            m = pc.interpolate(0.5, normalized=True)
            if any(
                solid.contains(Point(m.x + k * S["AHX_SOLID_OFS"] * nx, m.y + k * S["AHX_SOLID_OFS"] * ny))
                for k in (1, -1)
            ):
                acc.append(pc)
        cps.extend(acc)
        rest = e.difference(unary_union(acc)) if acc else e
        ops.extend([LineString(c) for c in lines_of(rest) if LineString(c).length > 1e-4])
    closed = unary_union(cps) if cps else LineString()
    opn = unary_union(ops) if ops else LineString()
    r = max(0.0, 1.0 - closed.length / ring.length)
    return dict(
        q=q, qg=qg, els=els, ratio=r, closed=closed, open=opn, per=ring.length, olen=ring.length - closed.length
    )


def xwris_kerajes(g: Any, e: Any = 0.005) -> Any:
    # afairei 'kerajes' mideniko platous pou afinoun oi praxeis (tomes/diafores) - allios to perigramma tou
    # hmiypaiqriou metraei kai to mikos tous (π.χ. αλλοιώνει το μήκος του περιγράμματος)
    if g is None or g.is_empty:
        return g
    try:
        g2 = g.buffer(-e, join_style=2).buffer(e, join_style=2)
        return g2 if not g2.is_empty else g
    except GEOSException:  # μόνο σφάλμα γεωμετρίας του GEOS κρατά την αρχική· κάθε άλλο σφάλμα φαίνεται
        return g


def katharo(g: Any, w: Any = 0.04) -> Any:
    # ejwstis: xwris lwrides < 2w kata mikos twn toixwn kai xwris 'kerajes' mideniko platous
    # (Giorgos 16:37: «oloi oi ejwstes kanoun zigk-zagk kai vgainoun merika ek. pros ta voreia»)
    if g is None or g.is_empty:
        return g
    g2 = g.buffer(-w, join_style=2).buffer(w, join_style=2).intersection(g)
    return g2.buffer(0.001, join_style=2).buffer(-0.001, join_style=2)


def lines_of(g: Any) -> Any:
    if g is None or g.is_empty:
        return []
    if isinstance(g, LineString):
        return [list(g.coords)]
    return [list(t.coords) for t in getattr(g, "geoms", []) if isinstance(t, LineString)]


def bld(p: Any) -> Any:
    K = S["KTIRIA"]
    return K[0] if (len(K) < 2 or p.centroid.x < S["ARMOS_X"]) else K[1]


def rooms_face(D: Any) -> Any:
    # ta dwmatia tou gross() vgainoun r = 4 ek. mesa apo tis grammes· edw sti swsti pareia tou toixou (Giorgos 16:23)
    if "ROOMS_F" not in D:
        D["ROOMS_F"] = [r.buffer(0.04, join_style=2) for r in D.get("ROOMS", [])]
    return D["ROOMS_F"]


def stair_geom(D: Any) -> Any:
    # koinoxrhsta klimakostasia kata Egk. 63234/2012 (11 par.6d): enas polygwno ana pyrina, idia seira me D['cores']
    if "STAIRS" in D:
        return D["STAIRS"]
    out = []
    if S.get("STAIR_METRA") == "tekton":
        out = [c.buffer(S["STAIR_WALL_W"], join_style=2).intersection(D["Gu"]) for c in D["cores"]]
    else:
        gt = unary_union(D.get("GTEK") or D["G"])
        RF = [r for r in rooms_face(D) if not r.buffer(-0.19, join_style=2).is_empty]  # pragmatikoi xwroi
        mat = gt.difference(unary_union(RF))  # yliko: toixoi, kolones (kai oi grammoskiasmenes 'opseis' tous)
        colu = unary_union([q for c in D["COL"] for q in polys(c)]) if D["COL"] else Polygon()
        for c in D["cores"]:
            # o pyrinas: oi pragmatikoi xwroi tou (oxi oi grammoskiasmenoi toixoi pou tyxon pianei), ws tin pareia
            cr = [r for r in RF if r.intersection(c).area > 0.5 * r.area]
            parts = [unary_union(cr) if cr else c.buffer(0.04, join_style=2)]
            lb = [lb_ for lb_ in D.get("LB", []) if lb_.intersects(c.buffer(0.1))]
            if lb:
                # to freatio = to dwmatio pou periexei to X tou anelkystira (to X sxediazetai me keno apo tous toixous)·
                # ta perimetrika toixia tou = toixoi ws STAIR_SHAFT_W gyrw tou, mazi me tis gwniakes kolones (Giorgos
                # 16:37)
                sh = []
                for lb_ in lb:
                    rr_ = [r for r in RF if r.intersection(lb_).area > 0.5 * lb_.area and r.area < 2.5 * lb_.area]
                    sh.append(unary_union([lb_, *rr_]))
                parts.append(unary_union([q.buffer(S["STAIR_SHAFT_W"], join_style=2) for q in sh]).intersection(mat))
                cr = cr + [q for q in sh]
            if cr and not colu.is_empty:
                parts.append(colu.intersection(unary_union([box(*r.bounds) for r in cr])))
            g_ = unary_union(parts).intersection(D["Gu"]).buffer(0.001, join_style=2).buffer(-0.001, join_style=2)
            g_ = g_.buffer(-0.02, join_style=2).buffer(0.02, join_style=2)  # xwris lwrides < 4 ek.
            # mikres tsepes mesa sto klimakostasio (katwfllia, kena metaxy freatiou kai pyrina, < 1 t.m.) anikoun sto
            # klimakostasio
            g_ = unary_union(
                [Polygon(q.exterior, [h for h in q.interiors if Polygon(h).area >= 1.0]) for q in polys(g_)]
            )
            out.append(g_)
    D["STAIRS"] = out
    return out


def plt_polys(L: Any, Gu: Any, f: Any) -> Any:
    # ΠΛΤ: kleistes polygrammes tou layer A-AREA-STRS (kwdikos 251) -> [(kwdikos ΠΛΤ-nn h '', Polygon mesa sto Gu)].
    # O kwdikos apo to arxeio ergou (SKALES_PLT, idio perigramma), mono gia na fainetai sti selida/anafora.
    from shapely.ops import polygonize

    segs = L.get(251, [])
    if not segs:
        return []
    res = []
    for q in polygonize(unary_union(segs)):
        if q.area < 0.5:
            continue
        g = q.intersection(Gu)
        if g.area < 0.05:
            continue
        kod = [
            d_["kodikos"]
            for d_ in S.get("SKALES_PLT", [])
            if d_.get("orofos") == f and Polygon(d_["perigramma"]).intersection(q).area > 0.5 * q.area
        ]
        res.append((kod[0] if kod else "", g))
    return res


def analyse(katopseis: dict[int, tuple[Any, Any]], src: dict[str, str], MP: Any, MC: Any) -> dict[int, dict[str, Any]]:
    """Το analyse() του nok_fylla.py χωρίς ό,τι δεν χρειάζεται η συμφιλίωση (ακίνητα, πατάρια, ιδιωτικές σκάλες).

    `katopseis`: {όροφος: (L, T)}· `MP`: model_plan, `MC`: model_cover (κενά λεξικά χωρίς μοντέλο).
    `src`: το κλειδί «Α» είναι το κτίριο του μοντέλου (`MODEL_BLD`), το «Β» τα υπόλοιπα (όπως στο `nok_fylla.py`)·
    τα ονόματα των κτιρίων έρχονται μόνο από τις παραμέτρους `KTIRIA` / `MODEL_BLD` (#366)."""
    SRC = dict(src)
    mb = S["MODEL_BLD"]
    if (MP or MC) and mb not in S["KTIRIA"]:
        raise ValueError(f"MODEL_BLD {mb!r} δεν είναι στα KTIRIA {S['KTIRIA']!r}")
    if SRC.get("Α") != "model":
        MP = {}
    F: dict[int, dict[str, Any]] = {}
    REF = None
    order = sorted(katopseis, key=lambda x: (x != 1, x))  # πρώτα ο 1ος (αναφορά κοινόχρηστων σκαλών)
    for f in order:
        L, T = katopseis[f]
        _u, G, rooms = gross(L)
        GTEK = list(G)
        Gu = unary_union(G)
        OO, left = outdoor(L, G) if f > 0 else ([], [])
        if f > 0 and OO:
            CUd = unary_union(columns(L))
            if not CUd.is_empty:
                OO = [q for o in OO for q in polys(o.difference(CUd)) if q.area > 1e-4]
        srcA = "dxf"
        if f in MP:
            G = [g for g in G if bld(g) != mb] + MP[f]["G"]
            Gu = unary_union(G)
            OO = [o for o in OO if bld(o) != mb] + MP[f]["O"]
            left = [s_ for s_ in left if bld(s_) != mb]
            srcA = "model"
        COL = columns(L)
        if srcA == "model":
            COL = [c for c in COL if bld(c) != mb] + MP[f]["COL"]
        E = [e for g in G for e in erkers(g)] if f > 0 else []
        # και ό,τι κλειστό βγαίνει πέρα από την οικοδομική γραμμή (COLOR_120) είναι έρκερ
        if f > 0 and L.get(120):
            fc = [
                p
                for p in polygonize(unary_union(L[120]))
                if p.contains(Gu.centroid) or p.intersection(Gu).area > 0.5 * Gu.area
            ]
            if fc:
                bf = max(fc, key=lambda p: p.intersection(Gu).area)
                for p in polys(Gu.difference(bf)):
                    if p.area < 0.5:
                        continue
                    if any(p.intersection(e[0]).area > 0.5 * p.area for e in E):
                        continue
                    x0, y0, x1, y1 = p.bounds
                    E.append((p, min(x1 - x0, y1 - y0), max(x1 - x0, y1 - y0)))
        if f > 0 and S["ERKER_GWNIAKA"]:
            cq = [q for c in COL for q in polys(c)]
            for g in G:
                for e in erkers_col(g, cq):
                    if not any(e[0].intersection(e2[0]).area > 0.3 * e[0].area for e2 in E):
                        E.append(e)
        LB = lifts(L)
        ST = stairs(L, Gu)
        cores = []
        private = []
        for h in ST:
            hc = h.intersection(Gu)
            if hc.is_empty:
                continue
            near = [lb for lb in LB if lb.distance(h) < 2.0]
            if REF is not None and not any(h.intersects(rh.buffer(0.3)) for rh in REF):
                # κοινόχρηστη = στη θέση της κοινόχρηστης σκάλας του 1ου ορόφου
                near = []
            if near:
                rm = [
                    r
                    for r in rooms
                    if r.intersects(h.buffer(-0.05)) or any(r.intersects(lb.buffer(-0.05)) for lb in near)
                ]
                core = unary_union(rm + list(near)) if rm else unary_union([h, *near])
                cores.append(core)
            else:
                private.append(hc)
        # PLT: το όριο ΝΟΚ της εσωτερικής σκάλας όπως σχεδιάζεται στο DWG (A-AREA-STRS, κωδικός 251)
        PLT_ = plt_polys(L, Gu, f)
        for _kod, P_ in PLT_:
            hit = [i for i, p_ in enumerate(private) if p_.intersection(P_).area > 0.05]
            eks_ = unary_union([private[i] for i in hit]).difference(P_.convex_hull) if hit else Polygon()
            g_ = unary_union([P_] + [q for q in polys(eks_) if q.area > 0.01])
            private = [p_ for i, p_ in enumerate(private) if i not in hit] + [g_]
        for lb in LB:
            if not any(c.intersects(lb) for c in cores):
                rm = [r for r in rooms if r.intersects(lb.buffer(-0.05))]
                cores.append(unary_union([*rm, lb]))
        cores = polys(unary_union(cores)) if cores else []
        if f == 1:
            REF = [h for h in ST if any(lb.distance(h) < 2.0 for lb in LB)]
        if SRC.get("Β") == "none":
            # μόνο το κτίριο του μοντέλου (εκδοχή «μόνο μοντέλο»)
            G = [g for g in G if bld(g) == mb]
            Gu = unary_union(G) if G else Polygon()
            OO = [o for o in OO if bld(o) == mb]
            left = [s_ for s_ in left if bld(s_) == mb]
            E = [e for e in E if bld(e[0]) == mb]
            COL = [c for c in COL if bld(c) == mb]
            LB = [lb for lb in LB if bld(lb) == mb]
            cores = [c for c in cores if bld(c) == mb]
            private = [p_ for p_ in private if bld(p_) == mb]
        F[f] = {
            "T": T,
            "G": G,
            "Gu": Gu,
            "O": OO,
            "left": left,
            "E": E,
            "cores": cores,
            "private": private,
            "plt": PLT_,
            "COL": COL,
            "ENV": envelope(G),
            "SRC_A": srcA,
            "GTEK": GTEK,
            "ROOMS": rooms,
            "LB": LB,
            "GS": unary_union([Gu, MP[f]["SOLID"]]) if srcA == "model" else Gu,
        }
    top: dict[str, int] = {}
    for f in sorted(F):
        for g in F[f]["G"]:
            top[bld(g)] = max(top.get(bld(g), 0), f)
    for f in sorted(F, reverse=True):
        if f == 0:
            continue
        F[f]["SEMI"] = []
        F[f]["BALC"] = []
        F[f]["SEMI_TOP"] = []
        F[f]["NOFLOOR"] = []
        F[f]["MODEL"] = f in MC and MC[f]["facade"] is not None
        above = F.get(f + 1)
        below = F.get(f - 1)
        for o in F[f]["O"]:
            b = bld(o)
            if F[f]["MODEL"] and b == S["MODEL_BLD"]:
                # στέγαση από το μοντέλο: μέσα στην όψη ΚΑΙ σκεπασμένο από πλάκα / στέγη
                m = MC[f]
                covered = o.intersection(m["cover"]).intersection(m["facade"])
                covered = unary_union(
                    [
                        Polygon(q.exterior.coords)
                        if sum(Polygon(i.coords).area for i in q.interiors) < S["MODEL_HOLE_MAX"]
                        else q
                        for q in polys(covered)
                    ]
                )
                w2 = S["MODEL_MIN_W"] / 2.0
                covered = covered.buffer(-w2, join_style=2).buffer(w2, join_style=2).intersection(o)
                semi = [q for q in polys(covered) if q.area > 0.3]
                rest = o.difference(unary_union(semi)) if semi else o
                F[f]["SEMI"].extend(semi)
                F[f]["BALC"].extend([q for q in polys(katharo(rest)) if q.area > 0.3])
                F[f]["NOFLOOR"].extend([q for q in polys(o.difference(m["floor"])) if q.area > 0.3])
                continue
            # ημιυπαίθριος: μέσα στο περίγραμμα όψεων και σκεπασμένος από τον από πάνω όροφο
            env = F[f]["ENV"]
            if above is not None and any(bld(g) == b for g in above["G"]):
                cov = unary_union(
                    [env.intersection(above["ENV"]), above["Gu"]] + [env.intersection(q) for q in above.get("O", [])]
                )
            else:
                cov = env
            covered = o.intersection(cov)
            if top.get(b) == f and below is not None and f > 1:
                # τελευταίος όροφος του κτιρίου: ό,τι είναι μέσα στον από κάτω όροφο, κάτω από τη στέγη / δώμα
                extra = o.intersection(below["Gu"]).difference(covered)
                if extra.area > 0.5:
                    F[f]["SEMI_TOP"].extend([q for q in polys(extra) if q.area > 0.3])
                    covered = unary_union([covered, extra])
            covered = xwris_kerajes(covered)
            semi = [q for q in polys(covered) if q.area > 0.3]
            bal = [q for q in polys(katharo(o.difference(covered))) if q.area > 0.3]
            F[f]["SEMI"].extend(semi)
            F[f]["BALC"].extend(bal)
    # ανοιχτό ποσοστό κάθε ημιυπαίθριου (γραμμή όψεων: στέγη του μοντέλου ή περίγραμμα όψεων της κάτοψης)
    for f in F:
        if f == 0:
            continue
        D = F[f]
        res = []
        apo_montelo = bool(D.get("MODEL")) and f in MP
        eniaioi: list[Any] = []
        if apo_montelo:
            mp = MP[f]
            dikoi = [q for q in D.get("SEMI", []) if bld(q) == S["MODEL_BLD"]]
            nea = petasma.enosi_imiypaithrion(
                dikoi, mp["PSILA"], S["PAXOS_XORISMATOS_M"], S["AKRI_XORISMATOS_M"], S["ELAX_EPAFI_M"]
            )
            D["SEMI"] = [q for q in D.get("SEMI", []) if bld(q) != S["MODEL_BLD"]] + [q for q, _ in nea]
            eniaioi = [q for q, enomenos in nea if enomenos]
            if eniaioi:  # το χαμηλό τοιχάκι ανάμεσα είναι πια μέσα στον ημιυπαίθριο, όχι στα κλειστά
                D["G"] = [p for g in D["G"] for p in polys(g.difference(unary_union(eniaioi))) if p.area > 0.02]
        for q in D.get("SEMI", []):
            line = MC[f]["facade"].boundary if D.get("MODEL") and bld(q) == S["MODEL_BLD"] else D["ENV"].boundary
            gu = D.get("GS", D["Gu"]) if bld(q) == mb else D["Gu"]
            eniaios = any(q is e for e in eniaioi)
            if eniaios:
                gu = gu.difference(q)
            h = ahx(q, gu, line, S["AHX_STHQAIA"].get(f), D.get("COL"))
            dikos = apo_montelo and bld(q) == S["MODEL_BLD"]
            zoni = S["ZONI_KAFASOTOU_M"]
            h["kafasoto"] = petasma.mikos_petasmatos(h["open"], MP[f]["PETASMA"], zoni) if dikos else 0.0
            h["eniaios"] = eniaios
            res.append(h)
        D["AHX"] = res
    return F


def _vendor_nok() -> Any:
    spec = importlib.util.spec_from_file_location("_ifc_se_nok_eisodoi", VENDOR_NOK)
    if spec is None or spec.loader is None:
        raise ImportError(f"δεν φορτώνεται το {VENDOR_NOK}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def eisodoi_montelou(ifc: Path, fakelos: Path) -> tuple[Path, Path]:
    """katopsi_montelou.txt και stegasi_56.txt του IFC στον `fakelos`, με τον κώδικα του Claude (vendor/claude_bim)."""
    petasma.me_petasmata(_vendor_nok()).paragogi(str(ifc), str(fakelos))
    return fakelos / "katopsi_montelou.txt", fakelos / "stegasi_56.txt"


def ypologise(
    katopseis: dict[int, Path], ifc: Path | None = None, params: dict[str, Any] | None = None
) -> tuple[dict[int, dict[str, Any]], dict[int, dict[str, Any]]]:
    """(DWG, μοντέλο): το αποτέλεσμα του analyse() για τις δύο εκδοχές του γραφείου, ανά όροφο.

    Χωρίς IFC η δεύτερη εκδοχή βγαίνει κενή (και η πρώτη χωρίς στέγαση από το μοντέλο)."""
    with parametroi(params):
        dxf = {f: load_dwg(p) for f, p in katopseis.items()}
        mp: Any = {}
        mc: Any = {}
        if ifc is not None:
            with tempfile.TemporaryDirectory() as td:
                kp, sp = eisodoi_montelou(ifc, Path(td))
                mp = model_plan(kp)
                mc = model_cover(sp)
        # όπως στο γραφείο: η στέγαση του μοντέλου (stegasi_56) ισχύει και στην εκδοχή DWG
        dwg = analyse(dxf, {"Α": "dxf", "Β": "dxf"}, {}, mc)
        mont = analyse(dxf, {"Α": "model", "Β": "none"}, mp, mc) if ifc is not None else {}
        for F in (dwg, mont):
            for D in F.values():
                stair_geom(D)  # τα κλιμακοστάσια με τις παραμέτρους του έργου (κρατιούνται στο D["STAIRS"])
        return dwg, mont


def _se_nok(D: dict[str, Any] | None, orio: Any, ktirio: str | None) -> Any:
    """Ένας όροφος του `analyse` ως `nok.Nok`: μόνο το κτίριο `ktirio` (όλα αν None), μέσα στο πλαίσιο αποκοπής.

    Ημιυπαίθριοι, έρκερ και χώροι μένουν ακέραιοι (κρατιούνται όσοι είναι κυρίως μέσα)· τα άλλα κόβονται."""
    from . import nok
    from .geometria import apokopi, enosi, kommatia

    if D is None:
        return nok.Nok()

    def mesa(g: Any) -> bool:
        if ktirio is not None and bld(g) != ktirio:
            return False
        return orio is None or g.intersection(orio).area > 0.5 * g.area

    def kopse(gs: Any) -> Any:
        return apokopi(enosi(g for g in gs if ktirio is None or bld(g) == ktirio), orio)

    return nok.Nok(
        mikto=[g for g in kommatia(kopse(D["G"])) if g.area > 1e-6],
        xoroi=[r for r in D.get("ROOMS", []) if mesa(r)],
        exostes=kopse(D.get("BALC", [])),
        imiypaithrioi=[
            nok.Imiypaithrios(a["q"], float(a["per"]), float(a["olen"]), float(a["kafasoto"]), bool(a["eniaios"]))
            for a in D.get("AHX", [])
            if mesa(a["q"])
        ],
        erker=[e[0] for e in D.get("E", []) if mesa(e[0])],
        klimakostasio=kopse(D.get("STAIRS", [])),
    )


def nok_orofon(
    katopseis: dict[int, Path], ifc: Path | None, params: dict[str, Any] | None = None, orio: Any = None
) -> dict[int, tuple[Any, Any]]:
    """{όροφος: (ΝΟΚ DWG, ΝΟΚ μοντέλου)} ως `nok.Nok`, για τη σύγκριση της συμφιλίωσης.

    Με IFC συγκρίνεται μόνο το κτίριο του μοντέλου (`MODEL_BLD`)· η εκδοχή του μοντέλου δεν έχει τα άλλα."""
    dwg, mont = ypologise(katopseis, ifc, params)
    with parametroi(params):
        ktirio = S["MODEL_BLD"] if ifc is not None else None
        return {f: (_se_nok(dwg.get(f), orio, ktirio), _se_nok(mont.get(f), orio, ktirio)) for f in katopseis}
