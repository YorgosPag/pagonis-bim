"""Ημερολόγιο σχεδίασης → DXF R2018 (ΣΧΕΔ-02, ADR-0016).

Model space: κάθε λεπτομέρεια σε πραγματικό μέγεθος, 1:1 σε mm, η μία δίπλα στην άλλη, με τις διαστάσεις και τις
ετικέτες της. Layout: το φύλλο σε mm χαρτιού, με ένα κλειδωμένο viewport ανά λεπτομέρεια στην κλίμακά της,
πινακίδα και πίνακες.
"""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ezdxf import const
from ezdxf.colors import RGB, rgb2int
from ezdxf.document import Drawing
from ezdxf.enums import TextEntityAlignment
from ezdxf.filemanagement import new as neo_dxf
from ezdxf.fonts import fonts
from ezdxf.render.arrows import ARROWS
from shapely.geometry import LineString, MultiPolygon, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import linemerge, unary_union

from .imerologio import einai_lefko, einai_svistra, elegxos_sximatos, keimeno

Simeio = tuple[float, float]


@dataclass(frozen=True)
class Parametroi:
    """Σχεδιαστικές επιλογές του DXF, όχι του έργου."""

    grammata: str = "arial.ttf"
    grammata_entona: str = "arialbd.ttf"
    # Το φύλλο γράφεται με στενά γράμματα (Arial Narrow = 0,82 του πλάτους της Arial). Η Arial υπάρχει σε κάθε Windows,
    # η στενή μόνο με το Office: με την Arial στο 0,82 το κείμενο πιάνει το ίδιο μήκος σε κάθε υπολογιστή.
    platos_grammaton: float = 0.82
    stroma_parathyron: str = "A-ANNO-NPLT"  # AIA/NCS: δεν τυπώνεται
    perithorio_parathyrou: float = 2.0  # mm χαρτιού γύρω από ό,τι δείχνει το viewport
    diakeno: float = 400.0  # mm ανάμεσα στις λεπτομέρειες στο model space
    platos_seiras: float = 16000.0  # mm: από εκεί και πέρα αρχίζει νέα σειρά
    anoxi: float = 0.05  # mm: μικρότερη επικάλυψη είναι στρογγύλεμα, όχι κρυμμένη γραμμή
    simadi_diastasis: float = 1.8  # mm χαρτιού
    prooptiki: float = 1.2


PROEPILOGI = Parametroi()
STYL, STYL_ENTONO = "GR-ARIAL-N", "GR-ARIAL-N-B"
DIASTIXO_MTEXT = 5 / 3  # διάστιχο 1,0 του MTEXT = 5/3 του ύψους των γραμμάτων
_STOIXISI = {"start": 1, "middle": 2, "end": 3}  # MTEXT: πάνω αριστερά, μέση, δεξιά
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
    eikones_pou_leipoun: list[str] = field(default_factory=list)


class _Xoros:
    """mm φύλλου → συντεταγμένες DXF: το χαρτί (κλίμακα 1) ή η λεπτομέρεια στο model space (mm του έργου)."""

    def __init__(self, layout: Any, klimaka: float, x: float, y: float, ox: float = 0.0, oy: float = 0.0) -> None:
        self.layout, self.k, self.x, self.y, self.ox, self.oy = layout, klimaka, x, y, ox, oy

    def __call__(self, p: Sequence[float]) -> Simeio:
        return self.ox + (p[0] - self.x) * self.k, self.oy + (self.y - p[1]) * self.k

    def ola(self, r: Iterable[Sequence[float]]) -> list[Simeio]:
        return [self(p) for p in r]


def _aci_rgb(xroma: str) -> tuple[int, int | None]:
    """(χρώμα ACI, true color): το μαύρο γίνεται 7, που φαίνεται και σε μαύρο και σε άσπρο φόντο."""
    x = xroma.lstrip("#")
    x = "".join(c * 2 for c in x) if len(x) == 3 else x
    if x == "000000":
        return 7, None
    return 7, rgb2int(RGB(int(x[:2], 16), int(x[2:4], 16), int(x[4:], 16)))


def _pachos(mm: float) -> int:
    return min(const.VALID_DXF_LINEWEIGHTS, key=lambda v: abs(v - mm * 100))


def _platos_keimenou(t: str, h: float, bold: bool, p: Parametroi) -> float:
    f = fonts.make_font(p.grammata_entona if bold else p.grammata, h, p.platos_grammaton)
    return f.text_width(t)


def _polygona(g: BaseGeometry) -> list[Polygon]:
    return [q for q in getattr(g, "geoms", [g]) if isinstance(q, Polygon) and not q.is_empty]


def _grammes(g: BaseGeometry) -> list[LineString]:
    g = linemerge(g) if g.geom_type == "MultiLineString" else g
    return [q for q in getattr(g, "geoms", [g]) if isinstance(q, LineString) and not q.is_empty]


class _Ktistis:
    def __init__(self, j: dict[str, Any], symvola: dict[str, Any], p: Parametroi) -> None:
        self.j, self.p, self.symvola = j, p, symvola
        self.anafora = Anafora()
        self.d: Drawing = neo_dxf("R2018")
        h = self.d.header
        h["$INSUNITS"], h["$MEASUREMENT"], h["$LTSCALE"], h["$LWDISPLAY"] = 4, 1, 1.0, 1  # mm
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
        self.d.layers.add(self.p.stroma_parathyron, color=8, lineweight=13).dxf.plot = 0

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

    def _typos_grammis(self, pavles: str | None) -> dict[str, str]:
        if not pavles:
            return {}
        v = [float(x) for x in re.split(r"[ ,]+", pavles.strip())]
        v = v if len(v) % 2 == 0 else v * 2
        onoma = "PAVLA_" + "_".join(f"{x:g}".replace(".", "-") for x in v)
        if onoma not in self.d.linetypes:
            motivo = [sum(v), *(x if i % 2 == 0 else -x for i, x in enumerate(v))]
            self.d.linetypes.add(onoma, pattern=motivo, description="mm χαρτιού")
        return {"linetype": onoma}

    # ---- χώροι ------------------------------------------------------------------------------------------------------
    def _oria(self) -> dict[int, tuple[float, float, float, float]]:
        """Σε mm χαρτιού, ό,τι πιάνει κάθε λεπτομέρεια μαζί με τον τίτλο, τις διαστάσεις και τις ετικέτες της."""
        s: dict[int, list[Simeio]] = defaultdict(list)
        for i, w in enumerate(self.j["parathyra"]):
            s[i] += [(w["x"], w["y"]), (w["x"] + w["w"], w["y"] + w["h"])]
        for q in self.j["stoixeia"]:
            if q["p"] is None:
                continue
            if q["e"] == "poly":
                s[q["p"]] += [(x, y) for r in q["R"] for x, y in r]
            elif q["e"] == "kyklos":
                s[q["p"]] += [(q["x"] - q["r"], q["y"] - q["r"]), (q["x"] + q["r"], q["y"] + q["r"])]
            elif q["e"] == "text":
                pl = _platos_keimenou(q["t"], q["h"], q["bold"], self.p)
                a = {"start": 0.0, "middle": -pl / 2, "end": -pl}[q["anchor"]]
                c, z = math.cos(math.radians(q["rot"])), math.sin(math.radians(q["rot"]))
                for u, v in ((a, 0.35 * q["h"]), (a + pl, 0.35 * q["h"]), (a + pl, -1.2 * q["h"]), (a, -1.2 * q["h"])):
                    s[q["p"]].append((q["x"] + c * u - z * v, q["y"] + z * u + c * v))
        m = self.p.perithorio_parathyrou
        return {
            i: (min(x for x, _ in v) - m, min(y for _, y in v) - m, max(x for x, _ in v) + m, max(y for _, y in v) + m)
            for i, v in s.items()
        }

    def _xoroi(self) -> None:
        kod = self.j.get("kodikos") or self.j["titlos"].split(" ")[0]
        self.d.layouts.rename("Layout1", kod)
        fyllo = self.d.paperspace(kod)
        w, h = float(self.j["w"]), float(self.j["h"])
        fyllo.page_setup(size=(w, h), margins=(0, 0, 0, 0), units="mm")
        fyllo.dxf_layout.dxf.plot_layout_flags |= 128  # PSLTSCALE στην τυπωμένη κλίμακα: οι παύλες μετρούν σε χαρτί
        self.d.layouts.set_active_layout(kod)
        self.d.header["$TILEMODE"] = 0  # ανοίγει στο φύλλο, με την πινακίδα του, όχι στο model space
        self.xarti = _Xoros(fyllo, 1.0, 0.0, h)
        msp, oria = self.d.modelspace(), self._oria()
        self.xoroi: list[_Xoros] = []
        x = y = seira = 0.0
        for i, q in enumerate(self.j["parathyra"]):
            k = float(q["klimaka"])
            a, b, c, d = oria[i]
            pl, yp = (c - a) * k, (d - b) * k
            if x and x + pl > self.p.platos_seiras:
                x, y, seira = 0.0, y - seira - self.p.diakeno, 0.0
            # η κάτω αριστερή γωνία της τομής πέφτει σε στρογγυλά 100 mm
            ox = math.ceil((x + (q["x"] - a) * k) / 100) * 100.0
            oy = math.floor((y - (q["y"] + q["h"] - b) * k) / 100) * 100.0
            xo = _Xoros(msp, k, q["x"], q["y"] + q["h"], ox, oy)
            self.xoroi.append(xo)
            x, seira = xo((c, d))[0] + self.p.diakeno, max(seira, yp + 100)
            (x0, y0), (x1, y1) = xo((a, d)), xo((c, b))
            vp = fyllo.add_viewport(
                center=self.xarti(((a + c) / 2, (b + d) / 2)),
                size=(c - a, d - b),
                view_center_point=((x0 + x1) / 2, (y0 + y1) / 2),
                view_height=y1 - y0,
                status=i + 2,
                dxfattribs={"layer": self.p.stroma_parathyron},
            )
            vp.dxf.flags = vp.dxf.get("flags", 0) | 16384  # κλειδωμένη κλίμακα
        msp.reset_extents()

    def _xoros(self, p: int | None) -> _Xoros:
        return self.xarti if p is None else self.xoroi[p]

    # ---- τι κρύβεται από κάτω ---------------------------------------------------------------------------------------
    def _kalymmata(self) -> None:
        """Στο SVG κάθε γέμισμα σκεπάζει ό,τι ζωγραφίστηκε πριν. Στο DWG δεν μένουν κρυμμένες γραμμές, ούτε άσπρα
        μπαλώματα: από κάθε στοιχείο αφαιρείται ό,τι σκεπάζουν τα επόμενα, και από τα περιγράμματα ό,τι έσβησε λευκή
        γραμμή."""
        meta: dict[int | None, list[tuple[int, BaseGeometry, bool]]] = defaultdict(list)
        eides: set[int] = set()
        for i, q in enumerate(self.j["stoixeia"]):
            xo = self._xoros(q["p"])
            if q["s"] is not None:
                m = self.j["simasies"][q["s"]]
                if m["e"] == "yliko" and q["s"] not in eides:
                    eides.add(q["s"])
                    meta[q["p"]].append((i, self._sxima(m, xo), False))
            elif einai_svistra(q):
                meta[q["p"]] += [(i, LineString(xo.ola(r)), True) for r in q["R"]]
            elif q["p"] is not None and q["e"] == "poly" and q["fill"] != "none":
                g = unary_union([Polygon(xo.ola(r)).buffer(0) for r in q["R"] if len(r) > 2])
                meta[q["p"]].append((i, g, False))
            elif q["p"] is not None and q["e"] == "kyklos" and q["fill"] != "none":
                x, y = xo((q["x"], q["y"]))
                meta[q["p"]].append((i, Polygon(_kyklos(x, y, q["r"] * xo.k)), False))
        self.meta = meta

    @staticmethod
    def _sxima(m: dict[str, Any], xo: _Xoros) -> BaseGeometry:
        R = [xo.ola(r) for r in m["R"]]
        g = Polygon(R[0], R[1:])
        return g if g.is_valid else g.buffer(0)

    def _skepasma(self, i: int, p: int | None, g: BaseGeometry) -> BaseGeometry | None:
        """Ό,τι σκεπάζει το `g` από όσα ζωγραφίστηκαν μετά το στοιχείο i, ή None όταν δεν σκεπάζεται ουσιαστικά."""
        K = [q for j, q, svistra in self.meta[p] if j > i and not svistra and q.intersects(g)]
        if not K:
            return None
        u = unary_union(K).buffer(-self.p.anoxi, join_style="mitre")
        return None if u.is_empty or u.intersection(g).is_empty else u

    def _orati_grammi(self, i: int, p: int | None, r: LineString) -> list[LineString] | None:
        """Τα κομμάτια της γραμμής που φαίνονται, ή None όταν φαίνεται όλη."""
        g: BaseGeometry = r
        u = self._skepasma(i, p, r)
        if u is not None:
            g = g.difference(u)
        for j, s, svistra in self.meta[p]:
            if j > i and svistra:
                g = g.difference(s.buffer(self.p.anoxi * 2, cap_style="flat"))
        if abs(g.length - r.length) < self.p.anoxi:
            return None
        return [q for q in _grammes(g) if q.length > self.p.anoxi * 10]

    # ---- οντότητες --------------------------------------------------------------------------------------------------
    def _grammi(self, xo: _Xoros, simeia: Sequence[Simeio], kleisti: bool, a: dict[str, Any]) -> None:
        S = [s for j, s in enumerate(simeia) if j == 0 or math.dist(s, simeia[j - 1]) > 1e-6]
        if kleisti and len(S) > 2 and math.dist(S[0], S[-1]) <= 1e-6:
            S.pop()
        if len(S) < 2:
            return
        if len(S) == 2:
            xo.layout.add_line(S[0], S[1], dxfattribs=a)
        else:
            xo.layout.add_lwpolyline(S, close=kleisti, dxfattribs=a)

    def _periechomeno(
        self, xo: _Xoros, i: int, p: int | None, r: list[Simeio], kleisti: bool, a: dict[str, Any]
    ) -> None:
        dak = LineString([*r, r[0]] if kleisti else r)
        K = self._orati_grammi(i, p, dak)
        if K is None:
            self._grammi(xo, r, kleisti, a)
        else:
            for q in K:
                c = [(float(x), float(y)) for x, y in q.coords]
                self._grammi(xo, c, q.is_ring, a)

    def _hatch(self, xo: _Xoros, g: BaseGeometry, stroma: str, xroma: str) -> Any:
        a = self._idiotites(stroma, xroma)
        h = xo.layout.add_hatch(color=a.pop("color", 256), dxfattribs=a)
        for q in _polygona(g):
            for j, r in enumerate((q.exterior, *q.interiors)):
                c = [(float(x), float(y)) for x, y in r.coords][:-1]
                simaia = const.BOUNDARY_PATH_EXTERNAL if j == 0 else const.BOUNDARY_PATH_OUTERMOST
                h.paths.add_polyline_path(c, is_closed=True, flags=simaia)
        return h

    def _yliko(self, i: int, m: dict[str, Any], stoixeia: list[dict[str, Any]]) -> None:
        xo, p = self._xoros(m["p"]), m["p"]
        g = self._sxima(m, xo)
        u = self._skepasma(i, p, g)
        orato: BaseGeometry = g
        if u is not None and u.intersection(g).buffer(-self.p.anoxi).area > 0:
            orato = MultiPolygon([q for q in _polygona(g.difference(u)) if not q.buffer(-self.p.anoxi).is_empty])
        if not orato.is_empty:
            if m["fill"] != "none" and not einai_lefko(m["fill"]):
                self._hatch(xo, orato, m["l"], m["fill"])
            for f in m["diagrammiseis"]:
                self._diagrammisi(xo, orato, m["l"], f)
        for q in stoixeia:
            if q.get("kyma"):
                for r in q["R"]:
                    self._periechomeno(xo, i, p, xo.ola(r), False, self._idiotites(m["l"], q["col"], q["pen"]))
        if m["pen"]:
            for r in m["R"]:
                self._periechomeno(xo, i, p, xo.ola(r), True, self._idiotites(m["l"], m["col"], m["pen"]))
        self.anafora.egine["yliko"] += 1

    def _diagrammisi(self, xo: _Xoros, g: BaseGeometry, stroma: str, f: dict[str, Any]) -> None:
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

    def _diastasi(self, m: dict[str, Any]) -> None:
        xo = self._xoros(m["p"])
        a, b = m["a"], m["b"]
        le = math.dist(a, b)
        v = ((b[1] - a[1]) / le, -(b[0] - a[0]) / le)
        A, B, T = xo(a), xo(b), xo((a[0] + v[0] * m["off"], a[1] + v[1] * m["off"]))
        metro = math.dist(A, B)
        grammes = [keimeno(q["t"]) for q in m["arithmoi"]]
        akeraio = str(round(metro))
        t, kato = "<>", ""
        if not grammes:
            t = " "
        elif re.match(rf"{akeraio}(?!\d)", grammes[0]):
            t = "<>" + grammes[0][len(akeraio) :]
        else:
            t = grammes[0]
            self.anafora.diastaseis_xoris_metrisi.append(f"{grammes[0]} (απόσταση {metro:.1f} mm)")
        if len(grammes) > 1:
            kato = " ".join(grammes[1:])
        styl = self._styl_diastasis(xo.k, m["h"])
        alla = {} if m["prooptikes"] else {"dimse1": 1, "dimse2": 1}
        pros = (B[0] - A[0]) * (T[1] - A[1]) - (B[1] - A[1]) * (T[0] - A[0])
        apostasi = math.dist(A, T) * (1 if pros >= 0 else -1)
        dim = xo.layout.add_aligned_dim(
            p1=A, p2=B, distance=apostasi, text=t, dimstyle=styl, override=alla, dxfattribs={"layer": m["l"]}
        )
        if grammes:
            q = m["arithmoi"][0]
            r = math.radians(q["rot"])
            kentro = xo((q["x"] + math.sin(r) * q["h"] / 2, q["y"] - math.cos(r) * q["h"] / 2))
            dim.dimension.dxf.text_rotation = -float(q["rot"]) % 360
            dim.set_location(kentro, leader=False, relative=False)
        dim.render()
        dim.dimension.dxf.actual_measurement = metro  # το AutoCAD το ξαναβγάζει μόνο όταν αλλάξει η διάσταση
        if kato:  # δεύτερη γραμμή κάτω από τη γραμμή διάστασης: \X του AutoCAD
            q = m["arithmoi"][1]
            r = math.radians(q["rot"])
            block = dim.dimension.get_geometry_block()
            assert block is not None
            kentro = xo((q["x"] + math.sin(r) * q["h"] / 2, q["y"] - math.cos(r) * q["h"] / 2))
            mt = block.add_mtext(kato, dxfattribs={"style": STYL, "char_height": q["h"] * xo.k, "attachment_point": 5})
            mt.dxf.insert, mt.dxf.rotation = kentro, -float(q["rot"]) % 360
            dim.dimension.dxf.text = f"{t}\\X{kato}"
        self.anafora.egine["diastasi"] += 1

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
                ("dimgap", 0.8),
                ("dimtad", 1),
                ("dimtih", 0),
                ("dimtoh", 0),
                ("dimtix", 1),
                ("dimtmove", 2),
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

    def _etiketa(self, m: dict[str, Any]) -> None:
        xo = self._xoros(m["p"])
        a = self._idiotites(m["l"], m["col"])
        h = m["h"] * xo.k
        x, y = xo((m["x"], m["y"]))
        mt = xo.layout.add_mtext(
            "\\P".join(_mtext(t) for t in m["grammes"]),
            dxfattribs={**a, "style": STYL, "char_height": h, "attachment_point": _STOIXISI[m["anchor"]]},
        )
        mt.dxf.insert = (x, y + h)
        if m["vima"]:
            mt.dxf.line_spacing_style = 2  # ακριβώς
            mt.dxf.line_spacing_factor = round(m["vima"] / m["h"] / DIASTIXO_MTEXT, 4)
        # ο οδηγός αρχίζει από τη μύτη, που είναι κουκκίδα
        K = [p for j, p in enumerate(reversed(m["odigos"])) if j == 0 or math.dist(p, m["odigos"][-j]) > 1e-6]
        xo.layout.add_leader(
            xo.ola(K),
            dimstyle=self._styl_diastasis(xo.k, m["h"]),
            override={"dimldrblk": ARROWS.dot, "dimasz": 2 * m["akro"], "dimlwd": _pachos(m["pen"])},
            dxfattribs=a,
        )
        self.anafora.egine["etiketa"] += 1

    def _text(self, q: dict[str, Any]) -> None:
        xo = self._xoros(q["p"])
        a = {**self._idiotites(q["l"], q["col"]), "style": STYL_ENTONO if q["bold"] else STYL}
        t, h, rot = keimeno(q["t"]), q["h"] * xo.k, -float(q["rot"]) % 360
        if q["maska"]:
            mt = xo.layout.add_mtext(_mtext(t), dxfattribs={**a, "char_height": h, "rotation": rot})
            mt.dxf.attachment_point = _STOIXISI[q["anchor"]] + 6  # κάτω
            mt.dxf.insert = xo((q["x"], q["y"]))
            mt.set_bg_color("canvas", scale=1.2)
        else:
            # το TEXT δεν παίρνει μόνο του το πλάτος του στυλ, το γράφει πάνω του
            tx = xo.layout.add_text(t, height=h, rotation=rot, dxfattribs={**a, "width": self.p.platos_grammaton})
            tx.set_placement(xo((q["x"], q["y"])), align=_THESI[q["anchor"]])
        self.anafora.egine["text"] += 1

    def _poly(self, i: int, q: dict[str, Any]) -> None:
        xo = self._xoros(q["p"])
        if q["fill"] != "none" and not einai_lefko(q["fill"]):
            g = unary_union([Polygon(xo.ola(r)).buffer(0) for r in q["R"] if len(r) > 2])
            if not g.is_empty:
                self._hatch(xo, g, q["l"], q["fill"])
        if q["pen"]:
            a = {**self._idiotites(q["l"], q["col"], q["pen"]), **self._typos_grammis(q["dash"])}
            for r in q["R"]:
                self._periechomeno(xo, i, q["p"], xo.ola(r), q["kleisto"], a)
        self.anafora.egine["poly"] += 1

    def _kyklos(self, q: dict[str, Any]) -> None:
        xo = self._xoros(q["p"])
        x, y = xo((q["x"], q["y"]))
        r = q["r"] * xo.k
        if q["fill"] != "none" and not einai_lefko(q["fill"]):
            a = self._idiotites(q["l"], q["fill"])
            h = xo.layout.add_hatch(color=a.pop("color", 256), dxfattribs=a)
            h.paths.add_edge_path().add_arc((x, y), r)
        if q["pen"]:
            xo.layout.add_circle((x, y), r, dxfattribs=self._idiotites(q["l"], q["col"], q["pen"]))
        self.anafora.egine["kyklos"] += 1

    def _eikona(self, q: dict[str, Any]) -> None:
        """Το DWG δεν ενσωματώνει εικόνες: μπαίνει ως διανυσματικό block, στο ίδιο κουτί και με την αναλογία της."""
        s = self.symvola.get(q["arxeio"])
        if s is None:
            self.anafora.eikones_pou_leipoun.append(q["arxeio"])
            self.anafora.egine["eikona_leipei"] += 1
            return
        onoma = "SYMVOLO_" + re.sub(r"[^A-Za-z0-9_]", "_", Path(q["arxeio"]).stem).upper()
        xo = self._xoros(q["p"])
        if onoma not in self.d.blocks:
            b = _Xoros(self.d.blocks.new(onoma), 1.0, 0.0, 0.0)
            for o in s["omades"]:
                a = self._idiotites(q["l"], o["fill"])
                h = b.layout.add_hatch(color=a.pop("color", 256), dxfattribs=a)
                for r in o["R"]:
                    h.paths.add_polyline_path([(x * s["w"], -y * s["h"]) for x, y in r], is_closed=True, flags=0)
        k = min(q["w"] / s["w"], q["h"] / s["h"])
        # δεξιά και στη μέση του κουτιού, όπως στο φύλλο
        p = xo((q["x"] + q["w"] - s["w"] * k, q["y"] + (q["h"] - s["h"] * k) / 2))
        xo.layout.add_blockref(onoma, p, dxfattribs={"layer": q["l"], "xscale": k * xo.k, "yscale": k * xo.k})
        self.anafora.egine["eikona"] += 1

    # ---- όλα μαζί ---------------------------------------------------------------------------------------------------
    def ftiaxe(self) -> tuple[Drawing, Anafora]:
        S, M = self.j["stoixeia"], self.j["simasies"]
        D = [m["h"] for m in M if m["e"] == "diastasi"]
        self.h_diastasis = Counter(D).most_common(1)[0][0] if D else 2.5
        self._xoroi()
        self._kalymmata()
        maskes = {q["maska_tou"]: i for i, q in enumerate(S) if q.get("maska_tou") is not None}
        ana: dict[int, list[int]] = defaultdict(list)
        for i, q in enumerate(S):
            if q["s"] is not None:
                ana[q["s"]].append(i)
        adeies = [i for i in range(len(M)) if i not in ana]
        if adeies:
            raise ValueError(f"σημασίες χωρίς στοιχεία στο φύλλο: {adeies[:10]}")
        diastaseis: list[dict[str, Any]] = []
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
                    diastaseis.append(m)  # τελευταίες, πάνω από όλα, όπως στο φύλλο
            elif i in maskes.values():
                self.anafora.egine["fonto_keimenou"] += 1
            elif einai_svistra(q):
                self.anafora.egine["svistra"] += 1
            elif q["e"] == "poly":
                self._poly(i, q)
            elif q["e"] == "text":
                self._text(q)
            elif q["e"] == "kyklos":
                self._kyklos(q)
            else:
                self._eikona(q)
        for m in diastaseis:
            self._diastasi(m)
        return self.d, self.anafora


def _kyklos(x: float, y: float, r: float, n: int = 48) -> list[Simeio]:
    return [(x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def _mtext(t: str) -> str:
    return re.sub(r"([\\{}])", r"\\\1", keimeno(t))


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
