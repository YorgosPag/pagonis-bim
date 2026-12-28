"""Ημερολόγιο σχεδίασης → DXF R2018 (ΣΧΕΔ-02, ADR-0017).

Όλο το φύλλο είναι στο model space, σε οντότητες που αλλάζουν: κάθε λεπτομέρεια σε πραγματικό μέγεθος, 1:1 σε mm,
κείμενα MTEXT, διαστάσεις που μετρούν οι ίδιες, οδηγοί MULTILEADER, διαγραμμίσεις δεμένες με το όριό τους, πινακίδα και
υπόμνημα ως block με πεδία. Το layout έχει μόνο viewports, για εκτύπωση.
"""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ezdxf import const
from ezdxf.colors import RGB, rgb2int
from ezdxf.document import Drawing
from ezdxf.enums import TextEntityAlignment
from ezdxf.filemanagement import new as neo_dxf
from ezdxf.math import Vec2
from ezdxf.render.arrows import ARROWS
from ezdxf.render.mleader import ConnectionSide, HorizontalConnection, TextAlignment
from shapely import STRtree, get_parts, make_valid, union_all
from shapely.affinity import affine_transform
from shapely.geometry import LinearRing, LineString, Point, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import linemerge, nearest_points, unary_union

from .diataxi import Metatropi, Simeio, diataxi, kouti_grammaton, platos_keimenou
from .imerologio import einai_lefko, einai_svistra, elegxos_sximatos, keimeno
from .keimena import anadiplosi, mtext, paragrafoi, pedia


@dataclass(frozen=True)
class Parametroi:
    """Σχεδιαστικές επιλογές του DXF, όχι του έργου."""

    grammata: str = "arial.ttf"
    grammata_entona: str = "arialbd.ttf"
    # Το φύλλο γράφεται με στενά γράμματα (Arial Narrow = 0,82 του πλάτους της Arial). Η Arial υπάρχει σε κάθε Windows,
    # η στενή μόνο με το Office: με την Arial στο 0,82 το κείμενο πιάνει το ίδιο μήκος σε κάθε υπολογιστή.
    platos_grammaton: float = 0.82
    stroma_parathyron: str = "A-ANNO-NPLT"  # AIA/NCS: δεν τυπώνεται
    anoxi: float = 0.05  # mm: μικρότερη επικάλυψη είναι στρογγύλεμα, όχι κρυμμένη γραμμή
    simadi_diastasis: float = 1.8  # mm χαρτιού
    prooptiki: float = 1.2
    diakeno_diastasis: float = 0.8
    anoxi_simeiou: float = 1.0  # mm: τόσο μπορεί να μετακινηθεί ένα σημείο διάστασης για να πέσει πάνω στη γεωμετρία
    anoxi_arithmou: float = 5.0  # mm: τόσο, όταν το φύλλο γράφει άλλον αριθμό και σε αυτή την απόσταση τον μετρά το CAD
    megisti_prooptiki: float = 60.0  # mm χαρτιού: ως εδώ ψάχνει γεωμετρία κατά μήκος της βοηθητικής γραμμής


PROEPILOGI = Parametroi()
STYL, STYL_ENTONO = "GR-ARIAL-N", "GR-ARIAL-N-B"
PLEGMA = 1e-3  # mm: μικρότερο κενό ανάμεσα σε δύο σχήματα είναι στρογγύλευση
DIASTIXO_MTEXT = 5 / 3  # διάστιχο 1,0 του MTEXT = 5/3 του ύψους των γραμμάτων
_STOIXISI = {"start": 1, "middle": 2, "end": 3}  # MTEXT: πάνω αριστερά, μέση, δεξιά
ANALOGIA_OTHONIS, STENI_OTHONI = 1.7, 1.6
BLOCKS = {"ANNO-TTLB": "PINAKIDA", "ANNO-LEGN": "YPOMNIMA"}  # τέλος του layer → block με πεδία
_THESI = {
    "start": TextEntityAlignment.LEFT,
    "middle": TextEntityAlignment.CENTER,
    "end": TextEntityAlignment.RIGHT,
}


@dataclass
class Anafora:
    """Τι έγινε κάθε στοιχείο του ημερολογίου. Στοιχείο χωρίς λογαριασμό = σφάλμα."""

    egine: Counter[str] = field(default_factory=Counter)
    diastaseis_xoris_metrisi: list[str] = field(default_factory=list)
    diastaseis_ston_aera: list[str] = field(default_factory=list)  # σημείο που δεν είναι πάνω σε γραμμή του σχεδίου
    eikones_pou_leipoun: list[str] = field(default_factory=list)
    misokrymmena: list[str] = field(default_factory=list)  # το φύλλο δείχνει ένα μέρος, το DWG ολόκληρο
    exo_apo_to_fyllo: list[str] = field(default_factory=list)  # λεπτομέρεια που δεν χώρεσε μέσα στο πλαίσιο

    @property
    def simeioseis(self) -> list[str]:
        """Όσα δεν έγιναν όπως στο φύλλο και πρέπει να τα δει άνθρωπος."""
        return [
            *(f"διάσταση με κείμενο που δεν είναι η απόστασή της: {t}" for t in self.diastaseis_xoris_metrisi),
            *(f"διάσταση με σημείο έξω από κάθε γραμμή του σχεδίου: {t}" for t in self.diastaseis_ston_aera),
            *(f"εικόνα χωρίς διανυσματικό σύμβολο, λείπει από το DXF: {t}" for t in self.eikones_pou_leipoun),
            *self.simeioseis_diataxis,
        ]

    @property
    def simeioseis_diataxis(self) -> list[str]:
        """Όσα φαίνονται αλλιώς στο DWG και αλλιώς στο φύλλο."""
        return [
            *(f"στο φύλλο το σκεπάζει κατά ένα μέρος άλλο σχήμα, στο DWG φαίνεται όλο: {t}" for t in self.misokrymmena),
            *(f"λεπτομέρεια δεξιά, έξω από το πλαίσιο του φύλλου: {t}" for t in self.exo_apo_to_fyllo),
        ]


class _Xoros:
    """Πού γράφεται ένα στοιχείο: το model space, στη θέση της λεπτομέρειάς του, ή ένα block σε mm χαρτιού."""

    def __init__(self, layout: Any, m: Metatropi) -> None:
        self.layout, self.m, self.k = layout, m, m.k
        self.grammes: list[BaseGeometry] = []  # η γεωμετρία της λεπτομέρειας, για τα σημεία των διαστάσεων

    def __call__(self, p: Sequence[float]) -> Simeio:
        return self.m(p)

    def ola(self, r: Iterable[Sequence[float]]) -> list[Simeio]:
        return [self.m(p) for p in r]


def _aci_rgb(xroma: str) -> tuple[int, int | None]:
    """(χρώμα ACI, true color): το μαύρο γίνεται 7, που φαίνεται και σε μαύρο και σε άσπρο φόντο."""
    x = xroma.lstrip("#")
    x = "".join(c * 2 for c in x) if len(x) == 3 else x
    if x == "000000":
        return 7, None
    return 7, rgb2int(RGB(int(x[:2], 16), int(x[2:4], 16), int(x[4:], 16)))


def _pachos(mm: float) -> int:
    return min(const.VALID_DXF_LINEWEIGHTS, key=lambda v: abs(v - mm * 100))


def _polygona(g: BaseGeometry) -> list[Polygon]:
    return [q for q in get_parts(get_parts(g)) if isinstance(q, Polygon) and not q.is_empty]


def zyga_mona(R: Iterable[Sequence[Simeio]]) -> BaseGeometry:
    """Το γέμισμα πολλών δακτυλίων όπως το κάνει το SVG με evenodd: δακτύλιος μέσα σε άλλον είναι τρύπα."""
    g: BaseGeometry = Polygon()
    for r in R:
        if len(r) > 2:
            g = g.symmetric_difference(unary_union(_polygona(make_valid(Polygon(r)))))
    return g


def _grammes(g: BaseGeometry) -> list[LineString]:
    g = linemerge(g) if g.geom_type == "MultiLineString" else g
    return [q for q in getattr(g, "geoms", [g]) if isinstance(q, LineString) and not q.is_empty]


class _Ktistis:
    def __init__(self, j: dict[str, Any], symvola: dict[str, Any], p: Parametroi) -> None:
        self.j, self.p, self.symvola = j, p, symvola
        self.anafora = Anafora()
        self._dendra: dict[int, tuple[list[BaseGeometry], STRtree]] = {}
        self.d: Drawing = neo_dxf("R2018")
        h = self.d.header
        h["$INSUNITS"], h["$MEASUREMENT"], h["$LTSCALE"], h["$LWDISPLAY"] = 4, 1, 1.0, 1  # mm
        h["$DIMASSOC"] = 2  # όσες διαστάσεις μπουν στο CAD δένουν με τη γεωμετρία
        for onoma, arxeio, entono in ((STYL, p.grammata, False), (STYL_ENTONO, p.grammata_entona, True)):
            st = self.d.styles.add(onoma, font=arxeio)
            st.dxf.width = p.platos_grammaton
            st.set_extended_font_data("Arial", bold=entono)
        h["$TEXTSTYLE"] = STYL
        self._stromata()

    # ---- layers -----------------------------------------------------------------------------------------------------
    def _stromata(self) -> None:
        """Κάθε layer παίρνει χρώμα και πάχος από τις πιο πολλές γραμμές του· οι άλλες το γράφουν πάνω τους."""
        xromata: dict[str, Counter[str]] = defaultdict(Counter)
        paxi: dict[str, Counter[int]] = defaultdict(Counter)
        for q in [*self.j["stoixeia"], *self.j["simasies"]]:
            onoma = q["l"]
            xromata[onoma][q.get("col", "#000")] += 0 if einai_lefko(q.get("col", "#000")) else 1
            if q.get("pen") and not einai_lefko(q["col"]):
                paxi[onoma][_pachos(float(q["pen"]))] += 1
        self.stroma: dict[str, tuple[str, int]] = {}
        for onoma in sorted(xromata):
            xroma = max(sorted(xromata[onoma]), key=lambda c: xromata[onoma][c])
            pachos = max(sorted(paxi[onoma]), key=lambda c: paxi[onoma][c]) if paxi[onoma] else 13
            aci, rgb = _aci_rgb(xroma)
            lay = self.d.layers.add(onoma, color=aci, lineweight=pachos)
            if rgb is not None:
                lay.dxf.true_color = rgb
            self.stroma[onoma] = (xroma, pachos)
        nplt = self.d.layers.add(self.p.stroma_parathyron, color=8, lineweight=13)
        nplt.dxf.plot = 0
        nplt.off()  # τα πλαίσια των viewports δεν φαίνονται, ό,τι δείχνουν φαίνεται

    def _idiotites(self, stroma: str, xroma: str, pena: float | None = None) -> dict[str, Any]:
        a: dict[str, Any] = {"layer": stroma}
        xs, ps = self.stroma[stroma]
        if xroma != xs:
            a["color"], rgb = _aci_rgb(xroma)
            if rgb is not None:
                a["true_color"] = rgb
        if pena and _pachos(pena) != ps:
            a["lineweight"] = _pachos(pena)
        return a

    def _typos_grammis(self, pavles: str | None, k: float) -> dict[str, Any]:
        """Οι παύλες ορίζονται σε mm χαρτιού· η κλίμακα πάνω στη γραμμή τις δείχνει σωστά και στο Model."""
        if not pavles:
            return {}
        v = [float(x) for x in re.split(r"[ ,]+", pavles.strip())]
        v = v if len(v) % 2 == 0 else v * 2
        onoma = "PAVLA_" + "_".join(f"{x:g}".replace(".", "-") for x in v)
        if onoma not in self.d.linetypes:
            motivo = [sum(v), *(x if i % 2 == 0 else -x for i, x in enumerate(v))]
            self.d.linetypes.add(onoma, pattern=motivo, description="mm χαρτιού")
        return {"linetype": onoma, "ltscale": k}

    # ---- χώροι ------------------------------------------------------------------------------------------------------
    def _platos(self, h: float, bold: bool) -> Any:
        g = (self.p.grammata, self.p.grammata_entona)
        return lambda t: platos_keimenou(t, h, bold, g, self.p.platos_grammaton)

    def _xoroi(self) -> None:
        kod = self.j.get("kodikos") or self.j["titlos"].split(" ")[0]
        self.d.layouts.rename("Layout1", kod)
        fyllo, msp = self.d.paperspace(kod), self.d.modelspace()
        w, h = float(self.j["w"]), float(self.j["h"])
        fyllo.page_setup(size=(w, h), margins=(0, 0, 0, 0), units="mm")
        # PSLTSCALE 0: οι παύλες έχουν την κλίμακα πάνω τους, άρα δείχνουν ίδιες στο Model και στο layout
        fyllo.dxf_layout.dxf.layout_flags = fyllo.dxf_layout.dxf.get("layout_flags", 1) & ~1
        self.d.layouts.set_active_layout(kod)
        t = self.diataxi = diataxi(self.j, (self.p.grammata, self.p.grammata_entona), self.p.platos_grammaton)
        for i in t.exo:
            q = self.j["parathyra"][i]
            self.anafora.exo_apo_to_fyllo.append(q.get("titlos") or f"παράθυρο {i} σε 1:{q['klimaka']:g}")
        self.fyllo = _Xoros(msp, t.fyllo)
        self.leptomereies = [_Xoros(msp, m) for m in t.leptomereies]
        self.block = {
            onoma: _Xoros(self.d.blocks.new(onoma), Metatropi(1.0, 0.0, h, 0.0, 0.0))
            for telos, onoma in BLOCKS.items()
            if any(q["p"] is None and q["l"].endswith(telos) for q in self.j["stoixeia"])
        }
        for i, ((a, b, c, d), m) in enumerate(t.parathyra):
            (x0, y0), (x1, y1) = m((a, d)), m((c, b))
            vp = fyllo.add_viewport(
                center=((a + c) / 2, h - (b + d) / 2),
                size=(c - a, d - b),
                view_center_point=((x0 + x1) / 2, (y0 + y1) / 2),
                view_height=y1 - y0,
                status=i + 2,
                dxfattribs={"layer": self.p.stroma_parathyron},
            )
            vp.dxf.flags = vp.dxf.get("flags", 0) | const.VSF_LOCK_ZOOM
        x0, y0, x1, y1 = t.ektasi
        self.d.header["$TILEMODE"] = 1  # ανοίγει στο Model, με όλο το φύλλο στην οθόνη
        # Όταν το παράθυρο έχει άλλες αναλογίες, το AutoCAD κρατά την αριστερή άκρη και το ύψος: κεντραρισμένο σε 16:10
        ypsos = max(y1 - y0, (x1 - x0) / STENI_OTHONI) * 1.05
        aristera = (x0 + x1 - STENI_OTHONI * ypsos) / 2
        othoni = self.d.set_modelspace_vport(
            height=ypsos, center=(aristera + ANALOGIA_OTHONIS * ypsos / 2, (y0 + y1) / 2)
        )
        othoni.dxf.aspect_ratio = ANALOGIA_OTHONIS
        msp.reset_extents((x0, y0, 0), (x1, y1, 0))

    def _onoma_block(self, q: dict[str, Any]) -> str | None:
        if q["p"] is not None:
            return None
        return next((onoma for telos, onoma in BLOCKS.items() if q["l"].endswith(telos)), None)

    def _xoros(self, q: dict[str, Any]) -> _Xoros:
        onoma = self._onoma_block(q)
        if onoma is not None:
            return self.block[onoma]
        return self.fyllo if q["p"] is None else self.leptomereies[q["p"]]

    # ---- τι κρύβεται από κάτω ---------------------------------------------------------------------------------------
    def _kalymmata(self) -> None:
        """Στο SVG κάθε γέμισμα σκεπάζει ό,τι ζωγραφίστηκε πριν. Στο DWG δεν μένουν κρυμμένες γραμμές, ούτε άσπρα
        μπαλώματα: από κάθε στοιχείο αφαιρείται ό,τι σκεπάζουν τα επόμενα, και από τα περιγράμματα ό,τι έσβησε λευκή
        γραμμή. Τα σχήματα είναι σε mm φύλλου: εκεί σκεπάζει το ένα το άλλο, σε όποιο μέρος του DWG και αν πάνε."""
        meta: list[tuple[int, BaseGeometry, bool]] = []
        eides: set[int] = set()
        for i, q in enumerate(self.j["stoixeia"]):
            if q["s"] is not None:
                m = self.j["simasies"][q["s"]]
                if m["e"] == "yliko" and q["s"] not in eides:
                    eides.add(q["s"])
                    meta.append((i, self._sxima(m["R"]), False))
            elif einai_svistra(q):
                meta += [(i, LineString(r), True) for r in q["R"]]
            elif q["e"] == "poly" and q["fill"] != "none":
                meta.append((i, zyga_mona(q["R"]), False))
            elif q["e"] == "kyklos" and q["fill"] != "none":
                # πυκνός: με λίγες πλευρές, σε μικρή κλίμακα το κόψιμο ξεφεύγει χιλιοστά από τον κύκλο
                meta.append((i, Polygon(_kyklos(q["x"], q["y"], q["r"], 256)), False))
        self.meta = [m for m in meta if not m[1].is_empty]
        self._meta_sto: dict[Metatropi, tuple[list[BaseGeometry], STRtree]] = {}

    def _apo_pano(self, i: int, xo: _Xoros, g: BaseGeometry, svistres: bool) -> list[BaseGeometry]:
        """Όσα ζωγραφίστηκαν μετά το στοιχείο i και ακουμπούν το `g`, στις συντεταγμένες του χώρου του."""
        m = xo.m
        if m not in self._meta_sto:
            pinakas = [m.k, 0, 0, -m.k, m.ox - m.x * m.k, m.oy + m.y * m.k]
            G = [affine_transform(q, pinakas) for _, q, _ in self.meta]
            self._meta_sto[m] = G, STRtree(G)
        G, dendro = self._meta_sto[m]
        return [
            G[n]
            for n in sorted(dendro.query(g.buffer(self.p.anoxi * 2)))
            if self.meta[n][0] > i and self.meta[n][2] == svistres
        ]

    @staticmethod
    def _sxima(R: Sequence[Any]) -> BaseGeometry:
        g = Polygon(R[0], R[1:])
        return g if g.is_valid else g.buffer(0)

    def _skepasma(self, i: int, xo: _Xoros, g: BaseGeometry) -> BaseGeometry | None:
        """Ό,τι σκεπάζει το `g` από όσα ζωγραφίστηκαν μετά το στοιχείο i, ή None όταν δεν σκεπάζεται ουσιαστικά."""
        K = [q for q in self._apo_pano(i, xo, g, False) if q.distance(g) <= self.p.anoxi * 2]
        if not K:
            return None
        # σχήματα που ακουμπούν ενώνονται σε πλέγμα: μια γραμμή ακριβώς στον αρμό τους είναι σκεπασμένη και από τα δύο
        u = union_all(K, grid_size=PLEGMA).buffer(-self.p.anoxi, join_style="mitre")
        return None if u.is_empty or u.intersection(g).is_empty else u

    def _orato_gemisma(self, i: int, xo: _Xoros, g: BaseGeometry) -> tuple[list[Polygon], bool]:
        """(τα κομμάτια του γεμίσματος που φαίνονται, αν κόπηκε)."""
        u = self._skepasma(i, xo, g)
        if u is None or u.intersection(g).buffer(-self.p.anoxi).area <= 0:
            return _polygona(g), False
        return [q for q in _polygona(g.difference(u)) if not q.buffer(-self.p.anoxi).is_empty], True

    def _fainetai(self, i: int, xo: _Xoros, g: BaseGeometry, onoma: str) -> bool:
        """Κύκλος και κείμενο δεν κόβονται: όσα δεν φαίνονται καθόλου δεν γράφονται, τα μισά γίνονται σημείωση."""
        u = self._skepasma(i, xo, g)
        if u is None:
            return True
        ola = g.area or g.length
        menei = g.difference(u)
        meros = (menei.area or menei.length) / ola
        if meros < 0.01:
            self.anafora.egine["krymmeno"] += 1
            return False
        if meros < 0.95:
            self.anafora.misokrymmena.append(onoma)
        return True

    def _orati_grammi(self, i: int, xo: _Xoros, r: LineString) -> list[LineString] | None:
        """Τα κομμάτια της γραμμής που φαίνονται, ή None όταν φαίνεται όλη."""
        g: BaseGeometry = r
        u = self._skepasma(i, xo, r)
        if u is not None:
            g = g.difference(u)
        for s in self._apo_pano(i, xo, r, True):
            g = g.difference(s.buffer(self.p.anoxi * 2, cap_style="flat"))
        if abs(g.length - r.length) < self.p.anoxi:
            return None
        return [q for q in _grammes(g) if q.length > self.p.anoxi * 10]

    # ---- γραμμές και γεμίσματα --------------------------------------------------------------------------------------
    def _grammi(self, xo: _Xoros, simeia: Sequence[Simeio], kleisti: bool, a: dict[str, Any]) -> Any:
        S = [s for j, s in enumerate(simeia) if j == 0 or math.dist(s, simeia[j - 1]) > 1e-6]
        if kleisti and len(S) > 2 and math.dist(S[0], S[-1]) <= 1e-6:
            S.pop()
        if len(S) < 2:
            return None
        if "-ANNO-" not in a["layer"] and "-BRKL" not in a["layer"]:
            xo.grammes.append(LineString([*S, S[0]] if kleisti else S))
        if len(S) == 2:
            return xo.layout.add_line(S[0], S[1], dxfattribs=a)
        return xo.layout.add_lwpolyline(S, close=kleisti, dxfattribs=a)

    def _perigramma(self, xo: _Xoros, i: int, q: dict[str, Any], kleisto: bool, a: dict[str, Any]) -> list[Any] | None:
        """Τα περιγράμματα που φαίνονται. Επιστρέφει τα κλειστά, αν φαίνονται όλα ολόκληρα: τότε είναι και το όριο της
        διαγράμμισης."""
        R, olokliro = [], kleisto
        for r in (xo.ola(r) for r in q["R"]):
            K = self._orati_grammi(i, xo, LineString([*r, r[0]] if kleisto else r))
            if K is None:
                R.append(self._grammi(xo, r, kleisto, a))
                continue
            olokliro = False
            for g in K:
                self._grammi(xo, [(float(x), float(y)) for x, y in g.coords], g.is_ring, a)
        return R if olokliro and all(e is not None and e.dxftype() == "LWPOLYLINE" for e in R) else None

    def _hatch(self, xo: _Xoros, g: Polygon, stroma: str, xroma: str) -> Any:
        a = self._idiotites(stroma, xroma)
        h = xo.layout.add_hatch(color=a.pop("color", 256), dxfattribs=a)
        for j, r in enumerate((g.exterior, *g.interiors)):
            simaia = const.BOUNDARY_PATH_EXTERNAL if j == 0 else const.BOUNDARY_PATH_OUTERMOST
            h.paths.add_polyline_path(_koryfes(r), is_closed=True, flags=simaia)
        return h

    def _orio(self, xo: _Xoros, g: Polygon, stroma: str, xroma: str) -> list[Any]:
        """Το όριο μιας διαγράμμισης όπου το περίγραμμα δεν φαίνεται ολόκληρο: κλειστή γραμμή στο χρώμα του γεμίσματος,
        άρα δεν αλλάζει την όψη, αλλά πιάνεται και η διαγράμμιση την ακολουθεί."""
        a = {**self._idiotites(stroma, xroma), "lineweight": 0}
        return [xo.layout.add_lwpolyline(_koryfes(r), close=True, dxfattribs=a) for r in (g.exterior, *g.interiors)]

    @staticmethod
    def _dese(H: Iterable[Any], oria: Sequence[Any]) -> None:
        for h in H:
            for path, e in zip(h.paths, oria, strict=True):
                h.associate(path, [e])

    def _yliko(self, i: int, m: dict[str, Any], stoixeia: list[dict[str, Any]]) -> None:
        xo = self._xoros(m)
        orato, kommeno = self._orato_gemisma(i, xo, self._sxima([xo.ola(r) for r in m["R"]]))
        # το χρώμα που ζωγράφισε το φύλλο· η εγγραφή υλικού κρατά μόνο το προκαθορισμένο του πίνακα
        xroma = next((q["fill"] for q in stoixeia if q["e"] == "poly" and q["fill"] != "none"), m["fill"])
        fill = None if xroma == "none" or einai_lefko(xroma) else xroma
        D: list[tuple[Polygon, list[Any]]] = []
        for q in orato if fill or m["diagrammiseis"] else ():
            H = [self._hatch(xo, q, m["l"], fill)] if fill else []
            D.append((q, H + [h for f in m["diagrammiseis"] for h in self._diagrammisi(xo, q, m["l"], f)]))
        for q in stoixeia:
            if q.get("kyma"):
                self._perigramma(xo, i, q, False, self._idiotites(m["l"], q["col"], q["pen"]))
        grammes = self._perigramma(xo, i, m, True, self._idiotites(m["l"], m["col"], m["pen"])) if m["pen"] else None
        if grammes and not kommeno and len(D) == 1 and _idies_koryfes(D[0][0], grammes):
            self._dese(D[0][1], grammes)
        else:
            for q, H in D:
                self._dese(H, self._orio(xo, q, m["l"], fill or m["diagrammiseis"][0]["col"]))
        self.anafora.egine["yliko"] += 1

    def _diagrammisi(self, xo: _Xoros, g: Polygon, stroma: str, f: dict[str, Any]) -> Iterator[Any]:
        """Οικογένεια παράλληλων γραμμών με ορισμό μέσα στο αρχείο: δεν χρειάζεται .pat στον άλλο υπολογιστή."""
        go, b = float(f["gonia"]), float(f["vima"]) * xo.k
        x, y = xo(f["arxi"])
        n = (-math.sin(math.radians(go)), math.cos(math.radians(go)))
        # μικροί αριθμοί στην αρχή του μοτίβου: ίδιες γραμμές, η πιο κοντινή στη λεπτομέρεια
        cx, cy = g.centroid.x, g.centroid.y
        diplo = 2 if f["enal"] else 1
        t = round(((cx - x) * n[0] + (cy - y) * n[1]) / (b * diplo)) * b * diplo
        x, y = x + n[0] * t, y + n[1] * t

        def pavles(s: str | None) -> list[float]:
            v = [float(q) * xo.k for q in re.split(r"[ ,]+", s.strip())] if s else []
            return [q if k % 2 == 0 else -q for k, q in enumerate(v)]

        vima = (n[0] * b * diplo, n[1] * b * diplo)
        grammes: list[Any] = [[go, (x, y), vima, pavles(f["dash"])]]
        if f["enal"]:
            grammes.append([go, (x + n[0] * b, y + n[1] * b), vima, pavles(f["enal"])])
        h = self._hatch(xo, g, stroma, f["col"])
        h.set_pattern_fill(f"GR{go:g}", color=h.dxf.color, scale=1.0, style=0, pattern_type=2, definition=grammes)
        h.dxf.lineweight = _pachos(float(f["pen"]))
        yield h

    # ---- διαστάσεις και ετικέτες ------------------------------------------------------------------------------------
    def _arithmoi(self, s: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """(οι σειρές της διάστασης: ο αριθμός και ό,τι είναι ακριβώς από κάτω του, τα κείμενα που είναι αλλού)."""
        A = self.j["simasies"][s]["arithmoi"]
        mazi, allou = A[:1], []
        for q in A[1:]:
            if _apo_kato(A[0], q):
                mazi.append(q)
                continue
            idia = [
                t
                for t in self.j["stoixeia"]
                if t["s"] == s
                and t["e"] == "text"
                and t["t"] == q["t"]
                and math.dist((t["x"], t["y"]), (q["x"], q["y"])) < 0.01
            ]
            if not idia:
                raise ValueError(f"διάσταση «{A[0]['t']}»: το «{q['t']}» δεν είναι στα στοιχεία του φύλλου")
            allou.append(idia[0])
        return mazi, allou

    def _diastasi(self, s: int) -> None:
        arithmoi, allou = self._arithmoi(s)
        m = {**self.j["simasies"][s], "arithmoi": arithmoi}
        for q in allou:
            self._text([q])
        xo = self._xoros(m)
        a, b = m["a"], m["b"]
        le = math.dist(a, b)
        v = ((b[1] - a[1]) / le, -(b[0] - a[0]) / le)
        A, B, T = xo(a), xo(b), xo((a[0] + v[0] * m["off"], a[1] + v[1] * m["off"]))
        metro = math.dist(A, B)
        u = ((B[0] - A[0]) / metro, (B[1] - A[1]) / metro)
        grammes = [keimeno(q["t"]) for q in m["arithmoi"]]
        t, noumero = metrisi_mesa(grammes[0], metro) if grammes else (" ", None)
        if grammes and noumero is None:
            # το φύλλο έδωσε σημεία λίγο πιο έξω από αυτό που γράφει: ισχύει ο αριθμός, αν τον μετρά το ίδιο το σχέδιο
            t, noumero = metrisi_mesa(grammes[0], metro, self.p.anoxi_arithmou)
            if noumero is not None:
                zeygi = self._zeygi(xo, A, B, u, noumero, self.p.anoxi_arithmou)
                if zeygi is None:
                    t, noumero = grammes[0], None
                else:
                    A, B = zeygi
        if grammes and noumero is None:
            self.anafora.diastaseis_xoris_metrisi.append(f"{grammes[0]} (απόσταση {metro:.1f} mm)")
        styl = self._styl_diastasis(xo.k, m["h"])
        alla: dict[str, Any] = {} if m["prooptikes"] else {"dimse1": 1, "dimse2": 1}
        if noumero is not None and (noumero.dec or noumero.lfac != 1):
            alla |= {"dimdec": noumero.dec, "dimrnd": 10.0**-noumero.dec, "dimlfac": noumero.lfac, "dimzin": 0}
        A, B, makria = self._simeia_diastasis(xo, A, B, u, noumero, " ".join(grammes))
        prooptiki = abs(m["off"]) - self.p.prooptiki
        if makria and m["prooptikes"] and prooptiki > 0:
            # το σημείο είναι πάνω στο αντικείμενο, η βοηθητική γραμμή μένει όση στο φύλλο
            alla |= {"dimfxlon": 1, "dimfxl": prooptiki}
        metro = (B[0] - A[0]) * u[0] + (B[1] - A[1]) * u[1]
        kentro = _kentro_arithmou(m["arithmoi"][0]) if grammes else None
        # αριθμός στη συνηθισμένη του θέση μένει ελεύθερος: ακολουθεί τη διάσταση όταν τραβηχτεί
        metakinimenos = kentro is not None and math.dist(kentro, self._kentro_ex_orismou(m, v)) > 0.5 * m["h"]
        if metakinimenos:
            alla["dimtmove"] = 2
        # από όποια άκρη κι αν μετρήθηκε, ο αριθμός διαβάζεται όπως στο φύλλο, και στην ίδια πλευρά της γραμμής
        gonia = math.degrees(math.atan2(u[1], u[0]))
        if grammes and math.cos(math.radians(gonia + float(m["arithmoi"][0]["rot"]))) < 0:
            gonia, A, B = gonia + 180, B, A
        dim = xo.layout.add_linear_dim(
            base=T,
            p1=A,
            p2=B,
            angle=gonia,
            text=t,
            dimstyle=styl,
            override=alla,
            dxfattribs={"layer": m["l"]},
        )
        if metakinimenos:
            assert kentro is not None
            dim.dimension.dxf.text_rotation = -float(m["arithmoi"][0]["rot"]) % 360
            dim.set_location(xo(kentro), leader=False, relative=False)
        dim.render()
        dim.dimension.dxf.actual_measurement = metro  # το AutoCAD το ξαναβγάζει μόνο όταν αλλάξει η διάσταση
        for n, q in enumerate(m["arithmoi"][1:]):  # σειρές κάτω από τη γραμμή διάστασης: \X του AutoCAD
            kato = mtext(q["t"])
            block = dim.dimension.get_geometry_block()
            assert block is not None
            mt = block.add_mtext(kato, dxfattribs={"style": STYL, "char_height": q["h"] * xo.k, "attachment_point": 5})
            mt.dxf.insert, mt.dxf.rotation = xo(_kentro_arithmou(q)), -float(q["rot"]) % 360
            t += ("\\P" if n else "\\X") + kato
        dim.dimension.dxf.text = "" if t == "<>" else t  # κενό: ο αριθμός είναι η μέτρηση
        self.anafora.egine["diastasi"] += 1

    def _zeygi(
        self, xo: _Xoros, A: Simeio, B: Simeio, u: Simeio, noumero: Noumero | None, anoxi: float
    ) -> tuple[Simeio, Simeio] | None:
        """Δύο σημεία πάνω στη γεωμετρία που δίνουν τον αριθμό του φύλλου."""
        KA, KB = self._sti_geometria(xo, A, u, anoxi), self._sti_geometria(xo, B, u, anoxi)
        return next(((a, b) for a in KA for b in KB if noumero is None or noumero.idio(_kata(a, b, u))), None)

    def _simeia_diastasis(
        self, xo: _Xoros, A: Simeio, B: Simeio, u: Simeio, noumero: Noumero | None, onoma: str
    ) -> tuple[Simeio, Simeio, bool]:
        """Τα δύο σημεία πάνω στη γεωμετρία, αρκεί η διάσταση να δείχνει τον ίδιο αριθμό με το φύλλο. Το τρίτο: αν
        κάποιο βρέθηκε πιο μακριά, στην ίδια βοηθητική γραμμή."""

        def idio(a: Simeio, b: Simeio) -> bool:
            return noumero is None or noumero.idio(_kata(a, b, u))

        anoxi = self.p.anoxi_simeiou
        zeygi = self._zeygi(xo, A, B, u, noumero, anoxi)
        if zeygi is None:
            self.anafora.diastaseis_ston_aera.append(onoma or f"{_kata(A, B, u):.1f} mm")
            ena = [(a, B) for a in self._sti_geometria(xo, A, u, anoxi)]
            ena += [(A, b) for b in self._sti_geometria(xo, B, u, anoxi)]
            zeygi = next((z for z in ena if idio(*z)), (A, B))
        a, b = zeygi
        if not idio(a, b):  # στο μισό χιλιοστό: το φύλλο στρογγύλεψε αλλού από το CAD
            assert noumero is not None
            d = math.copysign(self.p.anoxi / 2, noumero.timi - _kata(a, b, u) * noumero.lfac)
            b = (b[0] + u[0] * d, b[1] + u[1] * d)
        return a, b, max(math.dist(a, A), math.dist(b, B)) > self.p.anoxi_simeiou * 2

    def _geometria(self, xo: _Xoros) -> tuple[list[BaseGeometry], STRtree]:
        """Ό,τι είναι σχεδιασμένο στην ίδια κλίμακα και στην ίδια θέση με τη λεπτομέρεια."""
        if id(xo) not in self._dendra:
            idia = [y for y in (self.fyllo, *self.leptomereies) if y is xo or (y is self.fyllo and y.k == xo.k)]
            G = [g for y in idia for g in y.grammes]
            self._dendra[id(xo)] = G, STRtree(G)
        return self._dendra[id(xo)]

    def _sti_geometria(self, xo: _Xoros, p: Simeio, u: Simeio, anoxi: float) -> list[Simeio]:
        """Πού μπορεί να πιαστεί το σημείο της διάστασης: στην πιο κοντινή γραμμή, ή σε κορυφές στην ίδια βοηθητική
        γραμμή, πρώτα όσες δεν αλλάζουν τη μέτρηση."""
        G, dendro = self._geometria(xo)
        if not G:
            return []
        P = Point(p)
        K: list[tuple[bool, float, float, Simeio]] = []
        g = G[dendro.nearest(P)]
        if g.distance(P) <= self.p.anoxi_simeiou:
            q = nearest_points(g, P)[0]
            K.append((False, g.distance(P), 0.0, (float(q.x), float(q.y))))
        orio = self.p.megisti_prooptiki * xo.k
        for i in dendro.query(P.buffer(orio)):
            for x, y in G[i].coords:
                kata, katheta = (x - p[0]) * u[0] + (y - p[1]) * u[1], (y - p[1]) * u[0] - (x - p[0]) * u[1]
                if abs(kata) <= anoxi and abs(katheta) <= orio:
                    K.append((abs(kata) > self.p.anoxi, abs(katheta), abs(kata), (float(x), float(y))))
        return [k[3] for k in sorted(K)[:40]]

    def _kentro_ex_orismou(self, m: dict[str, Any], v: Simeio) -> Simeio:
        """Πού θα έγραφε μόνο του το CAD τον αριθμό, σε mm φύλλου: στη μέση και πάνω από τη γραμμή διάστασης."""
        a, b = m["a"], m["b"]
        r = math.radians(m["arithmoi"][0]["rot"])
        d = self.p.diakeno_diastasis + m["h"] / 2
        return (
            (a[0] + b[0]) / 2 + v[0] * m["off"] + math.sin(r) * d,
            (a[1] + b[1]) / 2 + v[1] * m["off"] - math.cos(r) * d,
        )

    def _styl_diastasis(self, k: float, h: float) -> str:
        onoma = f"GR-1-{k:g}" + ("" if abs(h - self.h_diastasis) < 1e-6 else f"-H{h:.2f}".replace(".", "-"))
        if onoma not in self.d.dimstyles:
            s = self.d.dimstyles.add(onoma)
            s.set_arrows(blk=ARROWS.architectural_tick)
            for kleidi, timi in (
                ("dimtxsty", STYL),
                ("dimtxt", h),
                ("dimscale", k),
                ("dimasz", self.p.simadi_diastasis),
                ("dimexo", self.p.prooptiki),
                ("dimexe", self.p.prooptiki),
                ("dimgap", self.p.diakeno_diastasis),
                ("dimtad", 1),
                ("dimtih", 0),
                ("dimtoh", 0),
                ("dimtix", 1),
                ("dimtmove", 0),
                ("dimtfill", 1),  # φόντο κάτω από τον αριθμό, στο χρώμα της οθόνης ή του χαρτιού
                ("dimdec", 0),
                ("dimlunit", 2),
                ("dimdsep", ord(",")),
                ("dimzin", 8),
                ("dimlfac", 1.0),
                ("dimrnd", 0.0),
                ("dimlwd", 13),
                ("dimlwe", 13),
            ):
                s.dxf.set(kleidi, timi)
        return onoma

    def _styl_odigou(self, k: float, m: dict[str, Any]) -> str:
        onoma = f"GR-1-{k:g}" + ("" if m["h"] == self.h_etiketas else f"-H{m['h']:.2f}".replace(".", "-"))
        if onoma not in self.d.mleader_styles:
            s = self.d.mleader_styles.duplicate_entry("Standard", onoma)
            s.dxf.char_height = m["h"] * k
            s.dxf.text_style_handle = self.d.styles.get(STYL).dxf.handle
            s.dxf.arrow_head_handle = ARROWS.arrow_handle(self.d.blocks, ARROWS.dot)
            s.dxf.arrow_head_size = 2 * m["akro"] * k
        return onoma

    def _etiketa(self, m: dict[str, Any]) -> None:
        """Κείμενο και οδηγός είναι ένα αντικείμενο: όποιο από τα δύο τραβηχτεί, το άλλο ακολουθεί."""
        xo = self._xoros(m)
        a = self._idiotites(m["l"], m["col"])
        xroma = RGB.from_hex(f"#{a['true_color']:06x}") if "true_color" in a else a.get("color", 256)
        h, dexia = m["h"] * xo.k, m["anchor"] != "end"  # το κείμενο είναι δεξιά από ό,τι δείχνει;
        odigos = [p for j, p in enumerate(m["odigos"]) if j == 0 or math.dist(p, m["odigos"][j - 1]) > 1e-6]
        b = xo.layout.add_multileader_mtext(self._styl_odigou(xo.k, m), dxfattribs=a)
        # Οι σειρές γράφονται όπως είναι: στους οδηγούς το AutoCAD αναδιπλώνει αλλού από όσο στο MTEXT με το ίδιο πλάτος
        t = "\\P".join(mtext(g) for g in m["grammes"])
        if m["vima"]:
            # Το διάστιχο γράφεται μέσα στο κείμενο: το AutoCAD 2021 διαβάζει ανάποδα τα πεδία 45 και 170 του οδηγού
            t = f"\\psm{m['vima'] / m['h'] / DIASTIXO_MTEXT:.4g};{t}"
        b.set_content(t, xroma, h, TextAlignment.left if dexia else TextAlignment.right, STYL)
        b.set_connection_types(HorizontalConnection.middle_of_top_line, HorizontalConnection.middle_of_top_line)
        b.set_connection_properties(abs(odigos[0][0] - m["x"]) * xo.k, math.dist(odigos[0], odigos[1]) * xo.k)
        b.set_leader_properties(xroma, "BYLAYER", _pachos(m["pen"]))
        b.set_arrow_properties(ARROWS.dot, 2 * m["akro"] * xo.k)
        b.add_leader_line(ConnectionSide.left if dexia else ConnectionSide.right, [Vec2(xo(odigos[-1]))])
        mt = b.context.mtext
        assert mt is not None
        mt.width = 0.0
        x, y = xo((m["x"], m["y"]))
        b.build(Vec2(x, y + h))
        self.anafora.egine["etiketa"] += 1

    # ---- κείμενα και πεδία ------------------------------------------------------------------------------------------
    def _text(self, grammes: list[dict[str, Any]]) -> None:
        q = grammes[0]
        xo = self._xoros(q)
        h, r = q["h"] * xo.k, math.radians(q["rot"])
        a = {**self._idiotites(q["l"], q["col"]), "style": STYL_ENTONO if q["bold"] else STYL}
        t, platos = anadiplosi([g["t"] for g in grammes], q["h"], self._platos(q["h"], q["bold"]))
        mt = xo.layout.add_mtext(t, dxfattribs={**a, "char_height": h, "rotation": -float(q["rot"]) % 360})
        mt.dxf.attachment_point = _STOIXISI[q["anchor"]]
        mt.dxf.insert = xo((q["x"] + math.sin(r) * q["h"], q["y"] - math.cos(r) * q["h"]))
        if platos:
            mt.dxf.width = platos * xo.k
        if len(grammes) > 1:
            mt.dxf.line_spacing_style = 2  # ακριβώς
            mt.dxf.line_spacing_factor = round((grammes[1]["y"] - q["y"]) / q["h"] / DIASTIXO_MTEXT, 4)
        if q["maska"]:
            mt.set_bg_color("canvas", scale=1.2)
        self.anafora.egine["text"] += len(grammes)

    def _pedio(self, q: dict[str, Any], onoma: str, timi: str) -> None:
        """Πεδίο της πινακίδας (attribute): αλλάζει με διπλό κλικ, χωρίς να ανοίξει το block."""
        xo = self._xoros(q)
        a = {**self._idiotites(q["l"], q["col"]), "style": STYL_ENTONO if q["bold"] else STYL}
        x, y = xo((q["x"], q["y"]))
        e = xo.layout.add_attdef(
            onoma, (x, y), timi, height=q["h"] * xo.k, dxfattribs={**a, "width": self.p.platos_grammaton}
        )
        e.dxf.prompt = onoma.replace("_", " ")
        e.set_placement((x, y), align=_THESI[q["anchor"]])

    def _vale_blocks(self) -> None:
        for onoma, xo in self.block.items():
            stroma = next(q["l"] for q in self.j["stoixeia"] if self._onoma_block(q) == onoma)
            k = self.fyllo.k
            # η αρχή του block είναι η κάτω αριστερή γωνία του φύλλου
            i = self.fyllo.layout.add_blockref(
                onoma, (0, 0), dxfattribs={"layer": stroma, "xscale": k, "yscale": k, "zscale": k}
            )
            if any(e.dxftype() == "ATTDEF" for e in xo.layout):
                i.add_auto_attribs({})

    # ---- τα υπόλοιπα στοιχεία ---------------------------------------------------------------------------------------
    def _poly(self, i: int, q: dict[str, Any]) -> None:
        xo = self._xoros(q)
        D = []
        if q["fill"] != "none" and not einai_lefko(q["fill"]):
            orato, _ = self._orato_gemisma(i, xo, zyga_mona(xo.ola(r) for r in q["R"]))
            D = [(g, [self._hatch(xo, g, q["l"], q["fill"])]) for g in orato]
        a = {**self._idiotites(q["l"], q["col"], q["pen"]), **self._typos_grammis(q["dash"], xo.k)}
        grammes = self._perigramma(xo, i, q, q["kleisto"], a) if q["pen"] else None
        for g, H in D:
            orio = grammes if grammes and len(D) == 1 and _idies_koryfes(g, grammes) else None
            self._dese(H, orio or self._orio(xo, g, q["l"], q["fill"]))
        self.anafora.egine["poly"] += 1

    def _pinakes(self) -> dict[int, list[int]]:
        """Κελιά πίνακα (ορθογώνια που ακουμπούν) → πρώτο κελί και όλα τα κελιά: γίνονται ενιαίες γραμμές."""
        omades: dict[tuple[Any, ...], list[int]] = defaultdict(list)
        for i, q in enumerate(self.j["stoixeia"]):
            aplo = q["e"] == "poly" and q["kleisto"] and q["fill"] == "none" and q["pen"] and not q["dash"]
            if aplo and q["p"] is None and q["s"] is None and len(q["R"]) == 1 and _orthogonio(q["R"][0]):
                omades[q["l"], q["pen"], q["col"]].append(i)
        return {v[0]: v for v in omades.values() if len(v) > 1}

    def _pinakas(self, kelia: list[int]) -> None:
        q = self.j["stoixeia"][kelia[0]]
        xo = self._xoros(q)
        a = self._idiotites(q["l"], q["col"], q["pen"])
        axones: dict[tuple[int, float], list[Simeio]] = defaultdict(list)
        akrivos: dict[tuple[int, float], float] = {}  # η στρογγύλευση μόνο ομαδοποιεί, η γραμμή μένει στη θέση της
        for i in kelia:
            r = self.j["stoixeia"][i]["R"][0]
            for p, e in zip(r, [*r[1:], r[0]], strict=True):
                s = 0 if abs(p[1] - e[1]) < 1e-6 else 1  # οριζόντια, κατακόρυφη
                kleidi = s, round(p[1 - s], 3)
                akrivos.setdefault(kleidi, p[1 - s])
                axones[kleidi].append((min(p[s], e[s]), max(p[s], e[s])))
        for (s, stroggyli), D in sorted(axones.items()):
            v = akrivos[s, stroggyli]
            for x0, x1 in _enose(D):
                A, B = ((x0, v), (x1, v)) if s == 0 else ((v, x0), (v, x1))
                xo.layout.add_line(xo(A), xo(B), dxfattribs=a)
        self.anafora.egine["poly"] += len(kelia)

    def _kyklos(self, i: int, q: dict[str, Any]) -> None:
        xo = self._xoros(q)
        x, y = xo((q["x"], q["y"]))
        r = q["r"] * xo.k
        gemato = q["fill"] != "none" and not einai_lefko(q["fill"])
        sxima = Polygon(_kyklos(x, y, r)) if gemato else LinearRing(_kyklos(x, y, r))
        if not self._fainetai(i, xo, sxima, f"κύκλος στο ({q['x']:g}, {q['y']:g}) του φύλλου"):
            return
        if gemato:
            a = self._idiotites(q["l"], q["fill"])
            h = xo.layout.add_hatch(color=a.pop("color", 256), dxfattribs=a)
            h.paths.add_edge_path().add_arc((x, y), r)
        if q["pen"] or gemato:
            a = self._idiotites(q["l"], q["col"], q["pen"]) if q["pen"] else self._idiotites(q["l"], q["fill"])
            e = xo.layout.add_circle((x, y), r, dxfattribs=a)
            if gemato:
                self._dese([h], [e])
        if "-ANNO-" not in q["l"]:
            xo.grammes += [LinearRing(_kyklos(x, y, r)), Point(x, y)]
        self.anafora.egine["kyklos"] += 1

    def _eikona(self, q: dict[str, Any]) -> None:
        """Το DWG δεν ενσωματώνει εικόνες: μπαίνει ως διανυσματικό block, στο ίδιο κουτί και με την αναλογία της."""
        s = self.symvola.get(q["arxeio"])
        if s is None:
            self.anafora.eikones_pou_leipoun.append(q["arxeio"])
            self.anafora.egine["eikona_leipei"] += 1
            return
        onoma = "SYMVOLO_" + re.sub(r"[^A-Za-z0-9_]", "_", Path(q["arxeio"]).stem).upper()
        xo = self._xoros(q)
        if onoma not in self.d.blocks:
            b = self.d.blocks.new(onoma)
            for o in s["omades"]:
                a = self._idiotites(q["l"], o["fill"])
                h = b.add_hatch(color=a.pop("color", 256), dxfattribs=a)
                for r in o["R"]:
                    h.paths.add_polyline_path([(x * s["w"], -y * s["h"]) for x, y in r], is_closed=True, flags=0)
        k = min(q["w"] / s["w"], q["h"] / s["h"])
        # δεξιά και στη μέση του κουτιού, όπως στο φύλλο
        p = xo((q["x"] + q["w"] - s["w"] * k, q["y"] + (q["h"] - s["h"] * k) / 2))
        xo.layout.add_blockref(onoma, p, dxfattribs={"layer": q["l"], "xscale": k * xo.k, "yscale": k * xo.k})
        self.anafora.egine["eikona"] += 1

    # ---- όλα μαζί ---------------------------------------------------------------------------------------------------
    def _keimena(self) -> tuple[dict[int, list[int]], dict[int, tuple[str, str]]]:
        """Παράγραφοι (πρώτη σειρά → σειρές) και πεδία των blocks (κείμενο → όνομα πεδίου, τιμή)."""
        S = self.j["stoixeia"]
        pedio: dict[int, tuple[str, str]] = {}
        for onoma in self.block:
            timi, kena = pedia(S, [i for i, q in enumerate(S) if self._onoma_block(q) == onoma])
            pedio |= {i: (t, keimeno(S[i]["t"])) for i, t in timi.items()} | {i: (t, "") for i, t in kena.items()}
        krymmena = {
            i for i, q in enumerate(S) if q["e"] == "text" and q["s"] is None and not self._fainetai_keimeno(i, q)
        }
        pedio = {i: v for i, v in pedio.items() if i not in krymmena}
        xoris = [{**q, "s": -1} if i in pedio or i in krymmena else q for i, q in enumerate(S)]
        return paragrafoi(xoris), pedio

    def _fainetai_keimeno(self, i: int, q: dict[str, Any]) -> bool:
        if not q["t"].strip():
            return True
        xo = self._xoros(q)
        r = kouti_grammaton(q, (self.p.grammata, self.p.grammata_entona), self.p.platos_grammaton)
        return self._fainetai(i, xo, Polygon(xo.ola(r)), f"«{keimeno(q['t'])}»")

    def ftiaxe(self) -> tuple[Drawing, Anafora]:
        S, M = self.j["stoixeia"], self.j["simasies"]
        self.h_diastasis = _syxnotero((m["h"] for m in M if m["e"] == "diastasi"), 2.5)
        self.h_etiketas = _syxnotero((m["h"] for m in M if m["e"] == "etiketa"), 2.5)
        self._xoroi()
        self._kalymmata()
        maskes = {i for i, q in enumerate(S) if q.get("maska_tou") is not None}
        ana: dict[int, list[int]] = defaultdict(list)
        for i, q in enumerate(S):
            if q["s"] is not None:
                ana[q["s"]].append(i)
        adeies = [i for i in range(len(M)) if i not in ana]
        if adeies:
            raise ValueError(f"σημασίες χωρίς στοιχεία στο φύλλο: {adeies[:10]}")
        pinakes = self._pinakes()
        kelia = {i for v in pinakes.values() for i in v}
        par, pedio = self._keimena()
        diastaseis: list[int] = []
        for i, q in enumerate(S):
            if q["s"] is not None:
                m = M[q["s"]]
                if ana[q["s"]][0] != i:
                    continue
                if m["e"] == "yliko":
                    self._yliko(i, m, [S[k] for k in ana[q["s"]]])
                elif m["e"] == "etiketa":
                    self._etiketa(m)
                else:
                    diastaseis.append(q["s"])  # τελευταίες, πάνω από όλα, όπως στο φύλλο
            elif i in maskes:
                self.anafora.egine["fonto_keimenou"] += 1
            elif einai_svistra(q):
                self.anafora.egine["svistra"] += 1
            elif i in kelia:
                if i in pinakes:
                    self._pinakas(pinakes[i])
            elif q["e"] == "poly":
                self._poly(i, q)
            elif q["e"] == "text":
                self._keimeno(i, par, pedio)
            elif q["e"] == "kyklos":
                self._kyklos(i, q)
            else:
                self._eikona(q)
        for s in diastaseis:
            self._diastasi(s)
        self._vale_blocks()
        return self.d, self.anafora

    def _keimeno(self, i: int, par: dict[int, list[int]], pedio: dict[int, tuple[str, str]]) -> None:
        q = self.j["stoixeia"][i]
        onoma, timi = pedio.get(i, ("", ""))
        if onoma and timi:
            self._pedio(q, onoma, timi)
            self.anafora.egine["pedio"] += 1
            return
        if onoma:  # τίτλος χωρίς τιμή: άδειο πεδίο από κάτω του, για να συμπληρωθεί
            self._pedio({**q, "y": q["y"] + 5, "h": 2.0, "col": "#000", "bold": False}, onoma, "")
            par = {i: [i]}
        if i in par:
            self._text([self.j["stoixeia"][k] for k in par[i]])


def stroggylo(v: float, dec: int = 0) -> float:
    """Όπως το γράφει το AutoCAD: το μισό πάει πάντα προς τα πάνω."""
    return float(round(math.floor(v * 10**dec + 0.5 + 1e-9) / 10**dec, dec))


@dataclass(frozen=True)
class Noumero:
    """Ο αριθμός που γράφει το φύλλο σε μια διάσταση: τιμή, δεκαδικά, και επί πόσο γίνονται τα mm του μοντέλου."""

    timi: float
    dec: int = 0
    lfac: float = 1.0

    def idio(self, metro: float) -> bool:
        """Τον δείχνει το CAD για αυτή την απόσταση; Στο μισό το AutoCAD πάει πάνω, το ezdxf που γράφει τον αριθμό στον
        ζυγό: εκεί δεν είναι βέβαιο."""
        v = metro * self.lfac
        return stroggylo(v, self.dec) == round(v, self.dec) == self.timi


def _kata(a: Simeio, b: Simeio, u: Simeio) -> float:
    return (b[0] - a[0]) * u[0] + (b[1] - a[1]) * u[1]


def metrisi_mesa(t: str, metro: float, anoxi: float = 0.0) -> tuple[str, Noumero | None]:
    """(κείμενο διάστασης, ο αριθμός που πρέπει να δείχνει). Ο αριθμός του φύλλου γίνεται <>, η μέτρηση του CAD, και
    ό,τι γράφει το φύλλο γύρω του μένει. Σε mm ή, με δεκαδικά, και σε μέτρα. Αν το κείμενο δεν έχει την απόσταση, μένει
    όπως είναι: (κείμενο, None)."""
    for q in re.finditer(r"(?<![\d.,])\d+(?:,(\d+))?(?![\d]|[.,]\d)", t):
        dec = len(q[1] or "")
        for lfac in (1.0, 0.001) if dec else (1.0,):
            n = Noumero(float(q[0].replace(",", ".")), dec, lfac)
            if abs(n.timi - metro * lfac) <= max(0.51 * 10.0**-dec, anoxi * lfac):
                return t[: q.start()] + "<>" + t[q.end() :], n
    return t, None


def _syxnotero(v: Iterable[float], alliws: float) -> float:
    c = Counter(v)
    return c.most_common(1)[0][0] if c else alliws


def _koryfes(r: Any) -> list[Simeio]:
    return [(float(x), float(y)) for x, y in r.coords][:-1]


def _idies_koryfes(g: Polygon, grammes: Sequence[Any]) -> bool:
    """Οι γραμμές είναι ακριβώς τα όρια του πολυγώνου, με την ίδια σειρά;"""
    R = [_koryfes(r) for r in (g.exterior, *g.interiors)]
    L = [[(p[0], p[1]) for p in e.get_points("xy")] for e in grammes]
    return len(R) == len(L) and all(
        len(a) == len(b) and all(math.dist(p, q) < 1e-6 for p, q in zip(a, b, strict=True))
        for a, b in zip(R, L, strict=True)
    )


def _orthogonio(r: list[list[float]]) -> bool:
    return len(r) == 4 and all(
        min(abs(a[0] - b[0]), abs(a[1] - b[1])) < 1e-6 for a, b in zip(r, [*r[1:], r[0]], strict=True)
    )


def _enose(D: list[Simeio]) -> list[Simeio]:
    R: list[Simeio] = []
    for a, b in sorted(D):
        if R and a <= R[-1][1] + 1e-3:
            R[-1] = (R[-1][0], max(R[-1][1], b))
        else:
            R.append((a, b))
    return R


def _kentro_arithmou(q: dict[str, Any]) -> Simeio:
    """Από το κάτω μέρος των γραμμάτων στη μέση τους, σε mm φύλλου."""
    r = math.radians(q["rot"])
    return q["x"] + math.sin(r) * q["h"] / 2, q["y"] - math.cos(r) * q["h"] / 2


def _apo_kato(a: dict[str, Any], q: dict[str, Any]) -> bool:
    """Είναι το κείμενο δεύτερη σειρά του αριθμού; Ίδια στροφή, στην ίδια στήλη, λίγα ύψη γραμμάτων πιο κάτω."""
    if abs((a["rot"] - q["rot"] + 180) % 360 - 180) > 0.1:
        return False
    (ax, ay), (qx, qy), r = _kentro_arithmou(a), _kentro_arithmou(q), math.radians(a["rot"])
    kata = (qx - ax) * math.cos(r) + (qy - ay) * math.sin(r)
    kato = (qy - ay) * math.cos(r) - (qx - ax) * math.sin(r)
    return bool(abs(kata) <= a["h"] and 0 < kato <= 4 * a["h"])


def _kyklos(x: float, y: float, r: float, n: int = 48) -> list[Simeio]:
    return [(x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def ftiaxe(
    j: dict[str, Any],
    symvola: dict[str, Any] | None = None,
    idiotites: dict[str, str] | None = None,
    parametroi: Parametroi = PROEPILOGI,
) -> tuple[Drawing, Anafora]:
    """Το φύλλο ως DXF. `symvola`: εικόνα → διανυσματικό σύμβολο. `idiotites`: ιδιότητες του αρχείου (DWGPROPS)."""
    d, anafora = _Ktistis(elegxos_sximatos(j), symvola or {}, parametroi).ftiaxe()
    for k, v in (idiotites or {}).items():
        d.header.custom_vars.append(k, v)
    return d, anafora
