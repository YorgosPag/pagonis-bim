"""Πώς φαίνεται το DXF όταν ανοίξει: χρώμα και ματ υλικό ανά υλικό IFC, κρυφοί χώροι και ανοίγματα, επίπεδη σκίαση.

Τι μετρήθηκε σε αρχείο που έγραψε το AutoCAD 2021 (δοκιμή 28/12/2026):
- Το στυλ `Shaded` σκιάζει ανά γωνία και το `Realistic` ανά pixel. Σε πολυγραμμή με ύψος και τα δύο στρογγυλεύουν τις
  γωνίες, και ο ίσιος τοίχος μοιάζει κύλινδρος. Το δικό μας στυλ σκιάζει ανά όψη (VSLIGHTINGQUALITY 0).
- Οι ιδιότητες του στυλ είναι μετά το 291, με σταθερή σειρά. Δεύτερη είναι η ποιότητα φωτισμού, με τις τιμές του
  ObjectARX `VSFaceLightingQuality`: 0 κανένας, 1 ανά όψη, 2 ανά γωνία, 3 ανά pixel.
- Το υλικό «Global» του ezdxf επιβάλλει λευκό. Με μέθοδο 0 κρατά το χρώμα του αντικειμένου."""

from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from ezdxf.lldxf.tags import Tags
from ezdxf.lldxf.types import dxftag
from ezdxf.tools.standards import VISUAL_STYLES_R2013, setup_visual_styles_r2013

KRYFA = ("IfcSpace", "IfcOpeningElement")  # κουτιά που γεμίζουν δωμάτια και τρύπες: δικό τους layer, παγωμένο
STYL = "PAGONIS_SKIASI"
ANA_OPSI = 1
_THESI_POIOTITAS = 1  # η δεύτερη ιδιότητα του στυλ
STYL_PROSARMOSMENO = 10  # AcGiVisualStyle::kCustom
MEGISTI_DIAFANEIA = 0.9  # τόσο δέχεται η ιδιότητα Transparency του AutoCAD (CETRANSPARENCY 0 ως 90)
OUDETERO = 0xB4B4B4  # στοιχείο χωρίς χρώμα πουθενά· επιλογή μας, γράφεται στα ευρήματα
SXIMA_XROMATON = "xromata_opseon/1"
KATEFTHINSI = (-1.0, -1.2, 0.8)  # από πού κοιτά η πρώτη όψη· επιλογή μας


@dataclass(frozen=True)
class Emfanisi:
    rgb: int
    diafaneia: float = 0.0  # 0 αδιαφανές, 1 αόρατο


def diavase_xromata(arxeio: Path, sha_ifc: str) -> dict[str, Emfanisi]:
    """GlobalId → εγκεκριμένο χρώμα όψης. Το αρχείο ισχύει μόνο για τα μοντέλα που γράφει."""
    d = json.loads(arxeio.read_text(encoding="utf-8"))
    if not isinstance(d, dict) or d.get("sxima") != SXIMA_XROMATON:
        raise ValueError(f"{arxeio.name}: δεν είναι αρχείο χρωμάτων «{SXIMA_XROMATON}»")
    if sha_ifc not in d["montelo"]:
        raise ValueError(f"{arxeio.name}: τα χρώματα είναι για άλλη έκδοση του μοντέλου")
    x = [int(str(c["xroma"]).lstrip("#"), 16) for c in d["xromata"]]
    return {str(g): Emfanisi(x[i]) for q in d["orofoi"].values() for g, i in q.items()}


def _acm(rgb: int) -> int:
    """AcCmEntityColor: 0xC2 μπροστά σημαίνει «χρώμα RGB»."""
    v = 0xC2000000 | rgb
    return v - (1 << 32)


class Ylika:
    """Ένα ματ υλικό AutoCAD ανά υλικό IFC και χρώμα."""

    def __init__(self, d: Any) -> None:
        self.d = d
        self.ola: dict[tuple[str, Emfanisi], str] = {}
        self.onomata: set[str] = set()
        for n in ("ByBlock", "ByLayer", "Global"):
            d.materials.get(n).dxf.diffuse_color_method = 0

    def handle(self, yliko: str | None, e: Emfanisi) -> str:
        # όνομα πίνακα του CAD: ό,τι δεν δέχεται γίνεται παύλα, το πλήρες όνομα είναι στα XDATA
        k = (re.sub(r'[<>/\\":;?*|=`,\x00-\x1f]', "-", yliko or "").strip()[:200] or "Χωρίς υλικό", e)
        if k not in self.ola:
            onoma = k[0] if k[0].casefold() not in self.onomata else f"{k[0]} #{e.rgb:06X}"
            while onoma.casefold() in self.onomata:
                onoma += " +"
            self.onomata.add(onoma.casefold())
            m = self.d.materials.new(onoma)
            for a, v in {
                "diffuse_color_method": 1,
                "diffuse_color_value": _acm(e.rgb),
                "ambient_color_method": 1,
                "ambient_color_value": _acm(e.rgb),
                "specular_color_method": 1,
                "specular_color_factor": 0.0,
                "specular_color_value": _acm(0),
                "specular_gloss_factor": 0.0,
                "opacity": 1.0 - min(e.diafaneia, MEGISTI_DIAFANEIA),
                "reflectivity": 0.0,
                "two_sided_material": 1,
            }.items():
                m.dxf.set(a, v)
            self.ola[k] = str(m.dxf.handle)
        return self.ola[k]

    def attribs(self, layer: str, yliko: str | None, e: Emfanisi | None) -> dict[str, Any]:
        """Οι ιδιότητες μιας οντότητας. Χωρίς εμφάνιση (χώρος, άνοιγμα) μόνο το layer."""
        g: dict[str, Any] = {"layer": layer}
        if e is not None:
            g |= {"true_color": e.rgb, "material_handle": self.handle(yliko, e)}
            if e.diafaneia:
                g["transparency"] = 0x02000000 | round(255 * (1 - min(e.diafaneia, MEGISTI_DIAFANEIA)))
        return g


def ftiaxe_layers(d: Any, stoixeia: Iterable[tuple[str, dict[str, Any]]]) -> None:
    """Layer με το συχνότερο χρώμα και υλικό των στοιχείων του. Χώροι και ανοίγματα παγωμένα."""
    ana: dict[str, Counter[tuple[int, str]]] = defaultdict(Counter)
    for layer, g in stoixeia:
        ana[layer]
        if "true_color" in g:
            ana[layer][g["true_color"], g["material_handle"]] += 1
    for onoma, n in sorted(ana.items()):
        y = d.layers.add(onoma)
        if n:
            rgb, y.dxf.material_handle = n.most_common(1)[0][0]
            y.dxf.true_color = rgb
        if onoma in KRYFA:
            y.freeze()


def ftiaxe_styl(d: Any) -> str:
    """Το `Shaded` του AutoCAD με φωτισμό ανά όψη. Επιστρέφει το handle του."""
    dic = d.rootdict.get_required_dict("ACAD_VISUALSTYLE")
    if "Shaded" not in dic:
        setup_visual_styles_r2013(d)
    v = VISUAL_STYLES_R2013["Shaded"]
    e = d.objects.add_dxf_object_with_reactor(
        "VISUALSTYLE",
        {k: x for k, x in v.items() if k != "xdata"}
        | {"description": STYL, "style_type": STYL_PROSARMOSMENO, "owner": dic.dxf.handle},
    )
    e.acad_xdata = _me_poiotita(v["xdata"], ANA_OPSI)
    dic[STYL] = e
    return str(e.dxf.handle)


def _timi_poiotitas(t: Any) -> int:
    """Θέση της ποιότητας φωτισμού: 70 = πλήθος, μετά ομάδες «τιμή, 176»."""
    if not t or t[0].code != 70:
        raise ValueError("άγνωστη μορφή VISUALSTYLE")
    n = 0
    for i, x in enumerate(t):
        if x.code == 176:
            n += 1
        elif i and n == _THESI_POIOTITAS and x.code == 90:
            return i
    raise ValueError("άγνωστη μορφή VISUALSTYLE")


def _me_poiotita(xdata: Any, poiotita: int) -> Tags:
    t = Tags(xdata)
    t[_timi_poiotitas(t)] = dxftag(90, poiotita)
    return t


def poiotita_fotismou(d: Any) -> int | None:
    """Η ποιότητα φωτισμού με την οποία ανοίγει το σχέδιο. None αν ανοίγει χωρίς σκίαση."""
    s = d.entitydb.get(d.viewports.get("*Active")[0].dxf.get("visual_style_handle"))
    if s is None or s.dxf.get("style_type") == 4 or not s.acad_xdata:
        return None
    return int(s.acad_xdata[_timi_poiotitas(s.acad_xdata)].value)


def ftiaxe_opsi(d: Any, a: Any, b: Any) -> None:
    """Το σχέδιο ανοίγει τρισδιάστατο και σκιασμένο, με όλο το κτίριο (από `a` ως `b`) μέσα."""
    kef = np.array(KATEFTHINSI) / np.linalg.norm(KATEFTHINSI)
    x = np.array([-kef[1], kef[0], 0.0]) / math.hypot(kef[0], kef[1])
    y = np.cross(kef, x)
    akres = np.array([[(a, b)[i][0], (a, b)[j][1], (a, b)[k][2]] for i in (0, 1) for j in (0, 1) for k in (0, 1)])
    kentro = (np.asarray(a) + np.asarray(b)) / 2
    w, h = (2 * float(np.abs((akres - kentro) @ q).max()) for q in (x, y))
    v = d.viewports.get("*Active")[0]
    v.dxf.center, v.dxf.target, v.dxf.direction = (0, 0), tuple(kentro), tuple(kef)
    v.dxf.aspect_ratio = 1.6
    v.dxf.height = 1.1 * max(h, w / 1.6)
    v.dxf.render_mode, v.dxf.visual_style_handle = 3, ftiaxe_styl(d)


def elegxos_oraton(ontotites: Iterable[tuple[str | None, str]], d: Any) -> None:
    """Κανένας χώρος ή άνοιγμα σε ορατό layer, και τίποτα άλλο σε παγωμένο. (κλάση IFC, layer) κάθε οντότητας."""
    orata = {y.dxf.name for y in d.layers if y.is_on() and not y.is_frozen()}
    lathi = Counter((str(k), y) for k, y in ontotites if (k in KRYFA) == (y in orata))
    if lathi:
        t = ", ".join(f"{k} στο «{y}» × {n}" for (k, y), n in sorted(lathi.items()))
        raise ValueError(f"χώροι και ανοίγματα πρέπει να είναι σε παγωμένο layer και μόνο αυτά: {t}")
