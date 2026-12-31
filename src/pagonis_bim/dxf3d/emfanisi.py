"""Πώς φαίνεται το DXF όταν ανοίξει: χρώμα και ματ υλικό ανά υλικό IFC, κρυφοί χώροι και ανοίγματα, επίπεδη σκίαση.

Τι μετρήθηκε σε αρχείο που έγραψε το AutoCAD 2021 (δοκιμή 28/12/2026):
- Το στυλ `Shaded` σκιάζει ανά γωνία και το `Realistic` ανά pixel. Σε πολυγραμμή με ύψος και τα δύο στρογγυλεύουν τις
  γωνίες, και ο ίσιος τοίχος μοιάζει κύλινδρος. Το δικό μας στυλ σκιάζει ανά όψη (VSLIGHTINGQUALITY 0).
- Οι ιδιότητες του στυλ είναι μετά το 291, με σταθερή σειρά. Δεύτερη είναι η ποιότητα φωτισμού, με τις τιμές του
  ObjectARX `VSFaceLightingQuality`: 0 κανένας, 1 ανά όψη, 2 ανά γωνία, 3 ανά pixel.
- Τα πρότυπα στυλ του ezdxf δεν είναι ίδια με του AutoCAD: έχουν ανοιχτές ακμές, και το σχέδιο γεμίζει λευκές γραμμές.
- Στο MATERIAL ο κωδικός 290 (`two_sided_material`) δεν γίνεται δεκτός από το AutoCAD 2021 και το σχέδιο δεν ανοίγει:
  δεν γράφεται. Το ezdxf 1.4.5 γράφει και το `specular_color_method` ως 73, που είναι η προβολή της εικόνας· εδώ 76.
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
from ezdxf.entities.material import acdb_material, acdb_material_group_codes
from ezdxf.lldxf.attributes import group_code_mapping
from ezdxf.lldxf.tags import Tags
from ezdxf.lldxf.types import dxftag
from ezdxf.tools.standards import VISUAL_STYLES_R2013, setup_visual_styles_r2013

KRYFA = ("IfcSpace", "IfcOpeningElement")  # κουτιά που γεμίζουν δωμάτια και τρύπες: δικό τους layer, παγωμένο
FYLLARAKIA = "ΡΟΛΑ_ΦΥΛΛΑΡΑΚΙΑ"  # μόνο στο αρχείο θέασης: κατεβασμένα κρύβουν το κούφωμα
PAGOMENA = (*KRYFA, FYLLARAKIA)
STYL = "PAGONIS_SKIASI"
ANA_OPSI = 1
# Αριθμοί ιδιοτήτων του στυλ, με τη σειρά του ObjectARX (AcGiVisualStyleProperties::Property)
_POIOTITA, _XROMA_OPSIS, _TROPOPOIITES, _AKMES, _STYL_AKMON, _XROMA_AKMIS, _EMFANISI = 2, 3, 4, 8, 9, 16, 26
# Όπου το πρότυπο του ezdxf διαφέρει από ό,τι γράφει το AutoCAD 2021 και φαίνεται στην οθόνη
TIMES_AUTOCAD: dict[str, dict[int, int]] = {
    "Shaded": {_XROMA_OPSIS: 1, _AKMES: 0, _XROMA_AKMIS: 257, _EMFANISI: 5},
    "Realistic": {_AKMES: 0, _STYL_AKMON: 0, _XROMA_AKMIS: 257, _EMFANISI: 13},
    "Conceptual": {1: 3, _TROPOPOIITES: 0, _AKMES: 2, _STYL_AKMON: 2},
}
# Το `Shaded` χωρίς τη σημαία των κρυφών ακμών. Με υλικά: χωρίς αυτά τα χρώματα ξεθώριασαν (δοκιμή AutoCAD 29/12/2026)
DIKES_MAS = {_STYL_AKMON: 0}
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


def _diorthose_kodiko_lampsis() -> None:
    """Σωστός κωδικός 76 στο ezdxf, και στο γράψιμο και στο διάβασμα. Χωρίς αποτέλεσμα αν το διορθώσει το ezdxf."""
    a = acdb_material.attribs["specular_color_method"]
    if a.code != 76:
        a.code = 76
        acdb_material_group_codes.clear()
        acdb_material_group_codes.update(group_code_mapping(acdb_material))


_diorthose_kodiko_lampsis()


class Ylika:
    """Ένα ματ υλικό AutoCAD ανά υλικό IFC και χρώμα."""

    def __init__(self, d: Any) -> None:
        self.d = d
        self.ola: dict[tuple[str, Emfanisi], str] = {}
        self.onomata: set[str] = set()
        for n in ("ByBlock", "ByLayer", "Global"):
            y = d.materials.get(n)
            y.dxf.diffuse_color_method = 0  # το χρώμα του αντικειμένου
            y.dxf.specular_color_factor = y.dxf.specular_gloss_factor = 0.0  # ματ, όπως και τα δικά μας
        self.koino = str(d.materials.get("Global").dxf.handle)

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
                "opacity": 1.0,
                "reflectivity": 0.0,
            }.items():
                m.dxf.set(a, v)
            self.ola[k] = str(m.dxf.handle)
        return self.ola[k]

    def attribs(self, layer: str, yliko: str | None, e: Emfanisi | None) -> dict[str, Any]:
        """Οι ιδιότητες μιας οντότητας. Χωρίς εμφάνιση (χώρος, άνοιγμα) μόνο το layer."""
        g: dict[str, Any] = {"layer": layer}
        if e is not None:
            g |= {"true_color": e.rgb, "material_handle": self.koino if e.diafaneia else self.handle(yliko, e)}
            if e.diafaneia:  # με δικό του υλικό βγήκε αδιαφανές στο AutoCAD 2021: μένει η διαφάνεια της οντότητας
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
        if onoma in PAGOMENA:
            y.freeze()


def ftiaxe_styl(d: Any) -> str:
    """Το δικό μας στυλ, με βάση το `Shaded`. Επιστρέφει το handle του.

    Διορθώνει και όσα έχει ήδη το σχέδιο: ο χρήστης θα πατήσει `Shaded` ή `Realistic`, και δεν πρέπει να δει ακμές ή
    στρογγυλεμένους τοίχους."""
    dic = d.rootdict.get_required_dict("ACAD_VISUALSTYLE")
    if "Shaded" not in dic:
        setup_visual_styles_r2013(d)
    for onoma, times in TIMES_AUTOCAD.items():
        dic[onoma].acad_xdata = _me_times(dic[onoma].acad_xdata, times | {_POIOTITA: ANA_OPSI})
    v = VISUAL_STYLES_R2013["Shaded"]
    e = d.objects.add_dxf_object_with_reactor(
        "VISUALSTYLE",
        {k: x for k, x in v.items() if k != "xdata"}
        | {"description": STYL, "style_type": STYL_PROSARMOSMENO, "owner": dic.dxf.handle},
    )
    e.acad_xdata = _me_times(v["xdata"], TIMES_AUTOCAD["Shaded"] | {_POIOTITA: ANA_OPSI} | DIKES_MAS)
    dic[STYL] = e
    return str(e.dxf.handle)


def _theseis(t: Any) -> dict[int, int]:
    """Αριθμός ιδιότητας → θέση της τιμής της. Μορφή: 70 = πλήθος, μετά ομάδες «τιμή, 176»."""
    if not t or t[0].code != 70:
        raise ValueError("άγνωστη μορφή VISUALSTYLE")
    r: dict[int, int] = {}
    n = 1
    for i, x in enumerate(t[1:], 1):
        if x.code == 176:
            n += 1
        else:
            r.setdefault(n, i)
    return r


def _me_times(xdata: Any, times: dict[int, int]) -> Tags:
    t = Tags(xdata)
    p = _theseis(t)
    for n, timi in times.items():
        t[p[n]] = dxftag(t[p[n]].code, timi)
    return t


def times_styl(e: Any) -> dict[int, Any]:
    """Αριθμός ιδιότητας → τιμή, για κάθε ιδιότητα του στυλ."""
    return {n: e.acad_xdata[i].value for n, i in _theseis(e.acad_xdata).items()}


def poiotita_fotismou(d: Any) -> int | None:
    """Η ποιότητα φωτισμού με την οποία ανοίγει το σχέδιο. None αν ανοίγει χωρίς σκίαση."""
    s = d.entitydb.get(d.viewports.get("*Active")[0].dxf.get("visual_style_handle"))
    if s is None or s.dxf.get("style_type") == 4 or not s.acad_xdata:
        return None
    return int(times_styl(s)[_POIOTITA])


def ftiaxe_opsi(d: Any, a: Any, b: Any) -> None:
    """Το σχέδιο ανοίγει τρισδιάστατο και σκιασμένο, με όλο το κτίριο (από `a` ως `b`) μέσα.

    Τα όρια γράφονται και στο σχέδιο: χωρίς αυτά οι έτοιμες όψεις (Front, Top) άνοιγαν άδειες στο AutoCAD 2021."""
    oria = tuple(map(float, a)), tuple(map(float, b))
    d.modelspace().reset_extents(*oria)
    # το ezdxf 1.4.5 δεν περνά στην κεφαλίδα όριο που είναι ακριβώς (0, 0, 0)
    d.header["$EXTMIN"], d.header["$EXTMAX"] = oria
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
    lathi = Counter((str(k), y) for k, y in ontotites if (k in PAGOMENA) == (y in orata))
    if lathi:
        t = ", ".join(f"{k} στο «{y}» × {n}" for (k, y), n in sorted(lathi.items()))
        raise ValueError(f"χώροι και ανοίγματα πρέπει να είναι σε παγωμένο layer και μόνο αυτά: {t}")
