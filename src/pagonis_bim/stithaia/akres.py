"""ΣΤΗΘ-01 (#343): κάγκελο ή στηθαίο σε κάθε ελεύθερη άκρη πλάκας, από το IFC (μόνο ανάγνωση).

Πλάκες: κάθε ``IfcSlab`` που το όνομα, ο τύπος, το layer ή κάποιος γονέας του έχει λέξη του ``Parametroi.lexeis``
(εξώστης, ημιυπαίθριος, ως αρχή λέξης ή μέρος της) ή ολόκληρη λέξη του ``Parametroi.lexeis_olokliris`` (δώμα: όχι
«ΔΩΜΑΤΙΟ»), ή ``PredefinedType`` ROOF. Η κάτοψή τους (ένωση των τριγώνων, κόσμος, μέτρα)
απλοποιείται και κάθε πλευρά του εξωτερικού ορίου είναι μία **άκρη** (`akri`: αύξων αριθμός από το 0).

Μια άκρη **κλείνει** (δεν είναι ελεύθερη) όπου ακουμπά άλλη πλάκα με κοινό ύψος, ή τοίχο που ανεβαίνει τουλάχιστον
``ypsos_toixou`` πάνω από την πλάκα (η όψη του κτιρίου). Στο ελεύθερο μήκος της ψάχνεται, μέσα σε ζώνη ``zoni`` σε
κάτοψη και σε ζώνη ύψους πάνω από την πλάκα:

* **κάγκελο** = ``IfcRailing`` (όχι HANDRAIL)·
* **στηθαίο** = ``IfcWall`` με ``PredefinedType`` PARAPET, ή χαμηλός τοίχος (κάτω από ``ypsos_toixou``) που μετρά
  ως στηθαίο με προειδοποίηση να πάρει τον τύπο PARAPET (IFC4: ρητή ένδειξη, όχι εικασία λογισμικού).

Ευρήματα:

* STITH-XORIS (σφάλμα): ελεύθερη άκρη, ή κομμάτι της ≥ ``elaxisto``, χωρίς κάγκελο ή στηθαίο·
* STITH-TYPOS (σφάλμα): η άκρη έχει άλλον τύπο από τον αναμενόμενο (``anamenomena``: ανά πλάκα ή ανά άκρη)·
* STITH-PARAPET (προειδοποίηση): χαμηλός τοίχος χωρίς PredefinedType PARAPET στη θέση στηθαίου·
* STITH-YLIKO (σφάλμα): ``IfcRailing`` με υλικό που δεν έχει λέξη της λίστας κιγκλιδωμάτων (π.χ. «ΥΛΙΚΟ_ΥΔΡΟΡΡΟΗΣ»)·
* STITH-XORIS-YLIKO (προειδοποίηση): ``IfcRailing`` χωρίς υλικό·
* STITH-PAXOS (προειδοποίηση): ``IfcRailing`` χωρίς εμβαδό σε κάτοψη (επίπεδη γεωμετρία, μηδενικό πάχος): δεν μετρά
  σε καμία άκρη·
* STITH-EKTOS (προειδοποίηση): ``IfcRailing`` που μόνο κατά ``kalypsi_ektos`` ή λιγότερο του μήκους του βρίσκεται
  πάνω σε ελεύθερη άκρη των πλακών, στη ζώνη ύψους της πλάκας της (λάθος θέση, π.χ. κλείνει ημιυπαίθριο ή διατρέχει
  την όψη).

Όριο: ελέγχονται μόνο οι πλευρές του **εξωτερικού** ορίου κάθε πλάκας· εσωτερικά ανοίγματα (τρύπες της κάτοψης, π.χ.
φρεάτιο σκάλας) δεν ελέγχονται.

Όλες οι τιμές είναι παράμετροι (ΠΑΡ-01) «χωρίς πηγή»: ανοχές γεωμετρίας και λέξεις αναγνώρισης, όχι κανόνες. Ίδιο
IFC και ίδιες παράμετροι ⇒ ίδιο αποτέλεσμα (σταθερή σειρά κατά GlobalId).
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import numpy as np
import shapely
from numpy.typing import NDArray
from shapely.geometry import LineString, Polygon

from ..dedomena3d.stathmes import orofos_tou
from ..plegma import plegmata

EKDOSI = 1
TYPOI = ("kagkelo", "stithaio")
PIGI = "χωρίς πηγή (ανοχές γεωμετρίας και λέξεις αναγνώρισης, ΣΤΗΘ-01 #343)"
SFALMATA = ("STITH-XORIS", "STITH-TYPOS", "STITH-YLIKO")


@dataclass(frozen=True)
class Parametroi:
    lexeis: tuple[str, ...] = ("ΕΞΩΣΤ", "ΜΠΑΛΚΟΝ", "BALCON", "BALKON", "ΗΜΙΥΠΑΙΘ", "ΤΑΡΑΤΣ")  # μέρος λέξης
    lexeis_olokliris: tuple[str, ...] = ("ΔΩΜΑ", "ΔΩΜΑΤΟΣ", "ΔΩΜΑΤΑ", "ΔΩΜΑΤΩΝ")  # μόνο ολόκληρη λέξη (όχι ΔΩΜΑΤΙΟ)
    ylika_kagkelou: tuple[str, ...] = (
        "ΚΑΓΚΕΛ",
        "ΚΙΓΚΛΙΔ",
        "ΚΟΥΠΑΣΤ",
        "ΑΛΟΥΜΙΝ",
        "ΙΝΟΧ",
        "INOX",
        "ΑΝΟΞΕΙΔ",
        "ΣΙΔΗΡ",
        "ΧΑΛΥΒ",
        "ΜΕΤΑΛ",
        "ΓΥΑΛ",
        "ΞΥΛ",
        "STEEL",
        "ALUMIN",
        "GLASS",
        "METAL",
        "WOOD",
        "RAIL",
    )
    zoni: float = 0.30  # m, απόσταση σε κάτοψη κάγκελου / στηθαίου από την άκρη
    anoxi_epafis: float = 0.02  # m, «ακουμπά» άλλη πλάκα ή τοίχο
    ypsos_toixou: float = 1.50  # m πάνω από την πλάκα: ψηλότερος τοίχος κλείνει την άκρη, χαμηλότερος = στηθαίο
    zoni_ypsous: tuple[float, float] = (-0.30, 1.50)  # m γύρω από την πάνω στάθμη της πλάκας
    anoxi_vasis: float = 0.50  # m: κάγκελο / στηθαίο ξεκινά το πολύ τόσο κάτω από την πάνω στάθμη της πλάκας
    anoxi_vasis_toixou: float = 0.05  # m: τοίχος που κλείνει την άκρη ξεκινά το πολύ τόσο πάνω από την πλάκα
    anoxi_koinou_ypsous: float = 1e-3  # m: δύο πλάκες «σε κοινό ύψος» όταν τα ύψη τους επικαλύπτονται τόσο
    elaxisto: float = 0.10  # m, μικρότερα κομμάτια (γωνίες, αρμοί) δεν μετρούν
    aplopoiisi: float = 0.01  # m, απλοποίηση του ορίου της πλάκας πριν από τον χωρισμό σε άκρες
    kalypsi: float = 0.90  # κλάσμα του ελεύθερου μήκους για «η άκρη έχει κάγκελο / στηθαίο»
    kalypsi_ektos: float = 0.50  # κλάσμα του μήκους ενός κάγκελου πάνω σε ελεύθερη άκρη, κάτω από αυτό: STITH-EKTOS
    anamenomena: dict[str, str] = field(default_factory=dict)  # "GID" ή "GID:akri" → kagkelo | stithaio

    def __post_init__(self) -> None:
        for k, v in self.anamenomena.items():
            if v not in TYPOI:
                raise ValueError(f"αναμενόμενος τύπος {v!r} για {k}: δώσε {' ή '.join(TYPOI)}")
        if not (0 < self.kalypsi <= 1 and 0 <= self.kalypsi_ektos <= 1):
            raise ValueError("τα κλάσματα κάλυψης είναι μεταξύ 0 και 1")
        if (
            min(self.zoni, self.anoxi_epafis, self.ypsos_toixou, self.elaxisto) <= 0
            or min(self.aplopoiisi, self.anoxi_vasis, self.anoxi_vasis_toixou, self.anoxi_koinou_ypsous) < 0
        ):
            raise ValueError("οι αποστάσεις είναι θετικές")


def _kanoniko(keimeno: object) -> str:
    s = unicodedata.normalize("NFD", str(keimeno or ""))
    return "".join(ch for ch in s if not unicodedata.combining(ch)).upper()


def _exei(keimeno: object, lexeis: tuple[str, ...]) -> bool:
    k = _kanoniko(keimeno)
    return any(_kanoniko(x) in k for x in lexeis)


def _onomata(el: Any) -> list[str]:
    """Όνομα, ObjectType, τύπος, layers του στοιχείου και ονόματα των γονέων του (σύνθεση)."""
    ap: list[str] = []
    tr: Any = el
    while tr is not None and not tr.is_a("IfcSpatialElement"):
        typos = uel.get_type(tr)
        ap += [str(x) for x in (tr.Name, getattr(tr, "ObjectType", None), typos and typos.Name) if x]
        tr = uel.get_aggregate(tr)
    rep = getattr(el, "Representation", None)
    for sr in getattr(rep, "Representations", None) or []:
        for obj in [sr, *(sr.Items or [])]:
            ap += [str(ly.Name) for ly in getattr(obj, "LayerAssignment", None) or [] if ly.Name]
    c4d = uel.get_psets(el).get("PGH_C4D") or {}
    if c4d.get("Layer_C4D"):
        ap.append(str(c4d["Layer_C4D"]))
    return ap


def _exei_lexi(keimeno: object, lexeis: tuple[str, ...]) -> bool:
    """Ολόκληρη λέξη: πριν και μετά όχι γράμμα ή ψηφίο (η κάτω παύλα και τα κενά χωρίζουν)."""
    k = _kanoniko(keimeno)
    return any(re.search(rf"(?<![^\W_]){re.escape(_kanoniko(x))}(?![^\W_])", k) for x in lexeis)


def einai_plaka_akris(el: Any, p: Parametroi) -> bool:
    if (getattr(el, "PredefinedType", None) or "") == "ROOF":
        return True
    return any(_exei(x, p.lexeis) or _exei_lexi(x, p.lexeis_olokliris) for x in _onomata(el))


@dataclass(frozen=True)
class Geo:
    el: Any
    kato: Any  # κάτοψη (shapely)
    z0: float
    z1: float


def _geo(el: Any, v: NDArray[np.float64], t: NDArray[np.int64]) -> Geo:
    tri = v[t]
    ps = [Polygon(x[:, :2]) for x in tri]
    kato = shapely.union_all([q.buffer(0) for q in ps if q.area > 1e-9]) if ps else Polygon()
    return Geo(el, kato, float(v[:, 2].min()), float(v[:, 2].max()))


def _ylika(el: Any) -> list[str]:
    ap: list[str] = []
    for m in uel.get_materials(el) or []:
        ap += [str(x) for x in (getattr(m, "Name", None), getattr(m, "Category", None)) if x]
    return ap


def _evrima(kodikos: str, el: Any, keimeno: str, **alla: Any) -> dict[str, Any]:
    orofos = orofos_tou(el)
    return {
        "kodikos": kodikos,
        "varytita": "sfalma" if kodikos in SFALMATA else "proeidopoiisi",
        "global_id": str(el.GlobalId),
        "onoma": str(el.Name) if el.Name else None,
        "orofos": str(orofos.Name) if orofos is not None and orofos.Name else None,
        "keimeno": keimeno,
        **alla,
    }


def _plevres(kato: Any, aplopoiisi: float) -> list[LineString]:
    """Οι πλευρές των εξωτερικών ορίων της κάτοψης (μετά την απλοποίηση), με σταθερή σειρά."""
    ap: list[LineString] = []
    for g in sorted(shapely.get_parts(kato), key=lambda g: (round(g.bounds[0], 3), round(g.bounds[1], 3))):
        orio = Polygon(g.exterior).simplify(aplopoiisi, preserve_topology=True)
        c = list(orio.exterior.coords)
        ap += [LineString([c[i], c[i + 1]]) for i in range(len(c) - 1)]
    return ap


def _enosi(geo: list[Any]) -> Any:
    return shapely.union_all(geo) if geo else Polygon()


def elegxos(f: Any, p: Parametroi | None = None) -> dict[str, Any]:
    """Οι άκρες των πλακών, ο τύπος τους και τα ευρήματα (λεξικό για JSON)."""
    p = p or Parametroi()
    plakes_akris = sorted(
        (e for e in f.by_type("IfcSlab") if e.Representation is not None and einai_plaka_akris(e, p)),
        key=lambda e: str(e.GlobalId),
    )
    alles_plakes = [
        e for e in f.by_type("IfcSlab") if e.Representation is not None and e.id() not in {x.id() for x in plakes_akris}
    ]
    kagkela = sorted(
        (
            e
            for e in f.by_type("IfcRailing")
            if e.Representation is not None and (getattr(e, "PredefinedType", None) or "") != "HANDRAIL"
        ),
        key=lambda e: str(e.GlobalId),
    )
    toixoi = sorted((e for e in f.by_type("IfcWall") if e.Representation is not None), key=lambda e: str(e.GlobalId))
    pl = plegmata(f, [*plakes_akris, *alles_plakes, *kagkela, *toixoi])
    # το `plegmata` δίνει ήδη μέτρα για κάθε μονάδα αρχείου· καμία δεύτερη μετατροπή (όπως στο #363)
    g = {i: _geo(f.by_id(i), v, t) for i, (v, t) in pl.items()}

    def geo(lista: list[Any]) -> list[Geo]:
        return [g[e.id()] for e in lista if e.id() in g]

    plakes, kag, toi = geo(plakes_akris), geo(kagkela), geo(toixoi)
    oles_plakes = plakes + geo(alles_plakes)
    akres: list[dict[str, Any]] = []
    evrimata: list[dict[str, Any]] = []
    eleytheres: list[tuple[Any, float, float]] = []  # (ελεύθερο κομμάτι, ζώνη ύψους της πλάκας του)
    xamiloi: set[str] = set()
    for pg in plakes:
        z_a, z_b = pg.z1 + p.zoni_ypsous[0], pg.z1 + p.zoni_ypsous[1]
        kleisto = _enosi(
            [
                o.kato.buffer(p.anoxi_epafis)
                for o in oles_plakes
                if o.el is not pg.el and min(pg.z1, o.z1) > max(pg.z0, o.z0) - p.anoxi_koinou_ypsous
            ]
            + [
                t.kato.buffer(p.anoxi_epafis)
                for t in toi
                if t.z0 <= pg.z1 + p.anoxi_vasis_toixou and t.z1 >= pg.z1 + p.ypsos_toixou
            ]
        )
        # η βάση μετρά: τοίχος / κάγκελο του κάτω ορόφου (τελειώνει κάτω από την πλάκα) δεν είναι στηθαίο της
        konta = [
            x
            for x in (*kag, *toi)
            if x.z1 > z_a and pg.z1 - p.anoxi_vasis <= x.z0 < z_b and x.z1 < pg.z1 + p.ypsos_toixou
        ]
        z_kag = _enosi([x.kato.buffer(p.zoni) for x in konta if x.el.is_a("IfcRailing")])
        stith = [x for x in konta if x.el.is_a("IfcWall")]
        z_sti = _enosi([x.kato.buffer(p.zoni) for x in stith])
        for i, pleyra in enumerate(_plevres(pg.kato, p.aplopoiisi)):
            eleythero = pleyra.difference(kleisto)
            mikos = float(eleythero.length)
            if mikos < p.elaxisto:
                continue
            eleytheres.append((eleythero, z_a, z_b))
            m_kag = float(eleythero.intersection(z_kag).length)
            m_sti = float(eleythero.intersection(z_sti).length)
            m_ola = float(eleythero.intersection(z_kag.union(z_sti)).length)
            orio = p.kalypsi * mikos  # οι γωνίες (κάγκελο της διπλανής άκρης μέσα στη ζώνη) δεν αλλάζουν τον τύπο
            typos = (
                "kagkelo"
                if m_kag >= orio > m_sti
                else "stithaio"
                if m_sti >= orio > m_kag
                else "mikto"
                if m_ola >= orio
                else None
            )
            gid = str(pg.el.GlobalId)
            anam = p.anamenomena.get(f"{gid}:{i}", p.anamenomena.get(gid))
            (x0, y0), (x1, y1) = pleyra.coords
            akri = {
                "global_id": gid,
                "onoma": str(pg.el.Name) if pg.el.Name else None,
                "akri": i,
                "apo_m": [round(x0, 3) + 0.0, round(y0, 3) + 0.0],
                "eos_m": [round(x1, 3) + 0.0, round(y1, 3) + 0.0],
                "eleythero_m": round(mikos, 3),
                "kagkelo_m": round(m_kag, 3),
                "stithaio_m": round(m_sti, 3),
                "typos": typos,
                "anamenomeno": anam,
                "stoixeia": sorted(
                    str(x.el.GlobalId) for x in konta if not eleythero.intersection(x.kato.buffer(p.zoni)).is_empty
                ),
            }
            akres.append(akri)
            leipei = mikos - m_ola
            perigrafi = f"άκρη {i} της {pg.el.Name or gid} ({mikos:.2f} m ελεύθερη)"
            if leipei >= p.elaxisto:
                evrimata.append(
                    _evrima("STITH-XORIS", pg.el, f"{perigrafi}: {leipei:.2f} m χωρίς κάγκελο ή στηθαίο", akri=i)
                )
            if anam is not None and typos not in (None, anam):
                evrimata.append(
                    _evrima("STITH-TYPOS", pg.el, f"{perigrafi}: βρέθηκε {typos}, αναμένεται {anam}", akri=i)
                )
            for s in stith:
                if (getattr(s.el, "PredefinedType", None) or "") != "PARAPET" and not eleythero.intersection(
                    s.kato.buffer(p.zoni)
                ).is_empty:
                    xamiloi.add(str(s.el.GlobalId))
    for s in toi:
        if str(s.el.GlobalId) in xamiloi:
            evrimata.append(
                _evrima(
                    "STITH-PARAPET",
                    s.el,
                    "χαμηλός τοίχος σε ελεύθερη άκρη πλάκας χωρίς PredefinedType PARAPET (IFC4)",
                )
            )
    for kg in kag:
        ylika = _ylika(kg.el)
        if not ylika:
            evrimata.append(_evrima("STITH-XORIS-YLIKO", kg.el, "κάγκελο χωρίς υλικό"))
        elif not any(_exei(y, p.ylika_kagkelou) for y in ylika):
            evrimata.append(
                _evrima("STITH-YLIKO", kg.el, f"κάγκελο με υλικό εκτός λίστας κιγκλιδωμάτων: {', '.join(ylika)}")
            )
        if kg.kato.is_empty or kg.kato.area <= 0:
            evrimata.append(
                _evrima("STITH-PAXOS", kg.el, "κάγκελο χωρίς πάχος σε κάτοψη (επίπεδη γεωμετρία): δεν μετρά σε άκρη")
            )
            continue
        zoni_akron = _enosi([e.buffer(p.zoni) for e, za, zb in eleytheres if kg.z1 > za and kg.z0 < zb])
        rect = kg.kato.minimum_rotated_rectangle
        c = list(rect.exterior.coords) if rect.geom_type == "Polygon" else []
        mikos_k = max((LineString(c[i : i + 2]).length for i in range(len(c) - 1)), default=0.0)
        mesa = float(kg.kato.intersection(zoni_akron).area / kg.kato.area)
        if mikos_k >= p.elaxisto and mesa < p.kalypsi_ektos:
            evrimata.append(
                _evrima(
                    "STITH-EKTOS",
                    kg.el,
                    f"κάγκελο {mikos_k:.2f} m: μόνο {mesa:.0%} πάνω σε ελεύθερη άκρη πλάκας (λάθος θέση;)",
                )
            )
    evrimata.sort(key=lambda e: (e["kodikos"], e["global_id"], e.get("akri", -1)))
    return {
        "akres": akres,
        "evrimata": evrimata,
        "plakes": len(plakes),
        "kagkela": len(kag),
        "sfalmata": sum(e["varytita"] == "sfalma" for e in evrimata),
        "proeidopoiiseis": sum(e["varytita"] != "sfalma" for e in evrimata),
    }


def elegxos_arxeiou(arxeio: Path, p: Parametroi | None = None) -> dict[str, Any]:
    """Ανοίγει το IFC μόνο για ανάγνωση· η αναφορά έχει sha256 της πηγής (Κ-099) και τις παραμέτρους."""
    try:
        f = ifcopenshell.open(str(arxeio))
    except (OSError, RuntimeError) as e:
        raise ValueError(f"δεν διαβάζεται το IFC {arxeio}: {e}") from e
    p = p or Parametroi()
    ap = elegxos(f, p)
    return {
        "ekdosi": EKDOSI,
        "pigi_ifc": {"arxeio": str(arxeio), "sha256": hashlib.sha256(arxeio.read_bytes()).hexdigest()},
        "parametroi": {
            "lexeis": list(p.lexeis),
            "lexeis_olokliris": list(p.lexeis_olokliris),
            "ylika_kagkelou": list(p.ylika_kagkelou),
            "zoni_m": p.zoni,
            "ypsos_toixou_m": p.ypsos_toixou,
            "zoni_ypsous_m": list(p.zoni_ypsous),
            "anoxi_vasis_m": p.anoxi_vasis,
            "anoxi_vasis_toixou_m": p.anoxi_vasis_toixou,
            "anoxi_koinou_ypsous_m": p.anoxi_koinou_ypsous,
            "elaxisto_m": p.elaxisto,
            "kalypsi": p.kalypsi,
            "kalypsi_ektos": p.kalypsi_ektos,
            "anamenomena": dict(sorted(p.anamenomena.items())),
            "pigi": PIGI,
        },
        **ap,
    }


_ANAMENOMENO = re.compile(r"^([^=:]+)(?::(\d+))?=(\w+)$")


def anamenomena(times: list[str]) -> dict[str, str]:
    """«GID=stithaio» (όλη η πλάκα) ή «GID:3=kagkelo» (μία άκρη) → λεξικό για τις ``Parametroi``."""
    ap: dict[str, str] = {}
    for t in times:
        m = _ANAMENOMENO.match(t.strip())
        if m is None:
            raise ValueError(f"δώσε GID=τύπος ή GID:άκρη=τύπος, π.χ. 2xY…:3=stithaio: {t}")
        ap[m[1] if m[2] is None else f"{m[1]}:{m[2]}"] = m[3]
    return ap
