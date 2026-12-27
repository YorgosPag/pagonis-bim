# mypy: disallow-untyped-calls=False
"""ADR-0010: η εσωτερική σκάλα μιας μεζονέτας, από το IFC (Κ-099), για τη μελέτη κάθε επιπέδου.

Η σκάλα βρίσκεται με γεωμετρία, ποτέ με όνομα: τα πατήματα ενός ``IfcStair`` (ή ``IfcStairFlight`` χωρίς γονέα), δικά
του ή των μερών του σε οποιοδήποτε βάθος, που ανεβαίνουν από τη στάθμη του ενός επιπέδου ως τη στάθμη του επόμενου, μέσα
στο περίγραμμα του ακινήτου. Πάτημα = οι οριζόντιες επιφάνειες που κοιτούν προς τα πάνω στην ίδια στάθμη.

Στο κάτω επίπεδο δεσμεύεται το ίχνος των πατημάτων· στο πάνω το κενό: το ``IfcOpeningElement`` της πλάκας, αλλιώς το
ίδιο ίχνος (και γράφεται ως έλλειψη). Μονάδες εδώ: μέτρα κόσμου.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import ifcopenshell.geom
import ifcopenshell.util.element as uel
import numpy as np
from shapely.geometry import LineString, Polygon
from shapely.geometry.polygon import orient

from ..plegma import rythmiseis
from ..symfiliosi.geometria import Plegma, apotyposa, enosi, kommatia

AFETIRIA, AFIXI = "αφετηρία", "άφιξη"  # ο ρόλος της σκάλας στο επίπεδο: από εδώ ανεβαίνει / εδώ φτάνει
APO_ANOIGMA, APO_IXNOS = "IfcOpeningElement", "ίχνος σκαλιών"
_ORIZONTIA = 0.99  # συνημίτονο της κλίσης: αριθμητική ανοχή του «οριζόντιο», όχι σχεδιαστική τιμή
_EPAFI_M2 = 1e-4  # μικρότερη κοινή επιφάνεια είναι επαφή ακμών: αριθμητική ανοχή


@dataclass(frozen=True)
class Patima:
    z: float
    q: Any  # κάτοψη


@dataclass(frozen=True)
class SkalaIfc:
    """Μία σκάλα του μοντέλου με όλα τα πατήματά της, από κάτω προς τα πάνω."""

    e: Any
    patimata: tuple[Patima, ...]


@dataclass(frozen=True)
class Anodos:
    """Το κομμάτι μιας σκάλας που ενώνει δύο διαδοχικά επίπεδα ενός ακινήτου."""

    e: Any
    patimata: tuple[Patima, ...]
    ixnos: Any


def stoixeia_skalas(f: Any, par: Mapping[str, Any]) -> list[tuple[Any, list[Any]]]:
    """(σκάλα, τα στοιχεία με το σχήμα της). Σκάλα μέσα σε άλλη σκάλα, σε όποιο βάθος, μετρά μόνο μέσω εκείνης.

    Κλάδος που ξεκινά από κιγκλίδωμα, επένδυση ή φέρον μέλος (``skala_klaseis_ektos``) δεν δίνει πατήματα, ακόμη κι αν
    τα μέρη του είναι ``IfcBuildingElementPart``.
    """
    klaseis, ektos = list(par["skala_klaseis_meron"]), list(par["skala_klaseis_ektos"])
    skales = [*f.by_type("IfcStair"), *f.by_type("IfcStairFlight")]
    mesa = {x.id() for e in skales for x in uel.get_decomposition(e)}
    ap = []
    for e in skales:
        if e.id() in mesa:
            continue
        ola: dict[int, Any] = {}
        oura = [e]
        while oura:
            x = oura.pop()
            if x.id() in ola or any(map(x.is_a, ektos)):
                continue
            ola[x.id()] = x
            oura += [m for rel in x.IsDecomposedBy for m in rel.RelatedObjects]
        meri = [x for _, x in sorted(ola.items()) if x.Representation is not None and any(map(x.is_a, klaseis))]
        ap.append((e, meri))
    return ap


def patimata(plegmata: Iterable[Plegma], elaxisto_rixti: float, elaxisto_emvado: float) -> tuple[Patima, ...]:
    """Τα πατήματα από κάτω προς τα πάνω· στάθμες πιο κοντά από ``elaxisto_rixti`` (σκαλί και επένδυση) είναι ένα."""
    trigona: list[tuple[float, Any]] = []
    for korifes, tr in plegmata:
        a, b, c = korifes[tr[:, 0]], korifes[tr[:, 1]], korifes[tr[:, 2]]
        n = np.cross(b - a, c - a)
        ok = n[:, 2] > _ORIZONTIA * np.maximum(np.linalg.norm(n, axis=1), 1e-9)
        for t in np.stack([a, b, c], 1)[ok]:
            q = Polygon([(float(p[0]), float(p[1])) for p in t])
            if q.is_valid and q.area > 1e-8:
                trigona.append((float(t[:, 2].mean()), q))
    omades: list[list[tuple[float, Any]]] = []
    for z, q in sorted(trigona, key=lambda x: x[0]):
        if not omades or z - omades[-1][0][0] >= elaxisto_rixti:
            omades.append([])
        omades[-1].append((z, q))
    ola = [Patima(max(z for z, _ in om), _kleise(enosi([q for _, q in om]), 0.001)) for om in omades]
    return tuple(p for p in ola if p.q.area >= elaxisto_emvado)


def _kleise(g: Any, keno: float) -> Any:
    """Κλείνει κενά ως ``keno`` ανάμεσα σε κομμάτια."""
    return g.buffer(keno / 2, join_style=2).buffer(-keno / 2, join_style=2)


def anodos(s: SkalaIfc, z0: float, z1: float, kato: Any, par: Mapping[str, Any]) -> Anodos | None:
    """Το κομμάτι της ``s`` από τη στάθμη ``z0`` ως τη ``z1``· ``None`` αν δεν τις ενώνει ή δεν είναι στο ακίνητο.

    ``kato``: το περίγραμμα του ακινήτου στο κάτω επίπεδο. Περισσότερο από το μισό ίχνος μέσα σε αυτό ⇒ η σκάλα είναι
    του ακινήτου, ποτέ δύο ακινήτων μαζί.
    """
    rixti, akro = float(par["skala_elaxisto_rixti_m"]), float(par["skala_megisti_apostasi_stathmis_m"])
    pat = tuple(p for p in s.patimata if z0 + rixti < p.z <= z1 + rixti)
    if len(pat) < 2 or pat[0].z - z0 > akro or z1 - pat[-1].z > akro:
        return None
    ixnos = _kleise(enosi([p.q for p in pat]), float(par["skala_anoxi_enosis_m"]))
    if ixnos.intersection(kato).area <= float(par["skala_elaxisto_meridio"]) * ixnos.area:
        return None
    return Anodos(s.e, pat, ixnos)


def keno_plakas(plakes: Iterable[Any], ixnos: Any, z: float, par: Mapping[str, Any]) -> tuple[Any | None, str]:
    """(κενό, αιτία): το κενό της σκάλας στη στάθμη ``z`` από τα ``IfcOpeningElement`` των πλακών.

    ``plakes``: στοιχεία με ``e``, ``zmin``, ``zmax``. Μοναδικό κριτήριο είναι πόσο ίχνος καλύπτουν τα ανοίγματα
    (``skala_elaxisto_meridio_kenou``), όχι πόσο μεγάλα είναι: το κενό μπορεί να είναι πολύ φαρδύτερο από τη σκάλα, ενώ
    οπή σωλήνα μέσα στο ίχνος δεν είναι κενό σκάλας. Χωρίς κενό (``None``) η αιτία λέει γιατί.
    """
    akro = float(par["skala_megisti_apostasi_stathmis_m"])
    kena, akyra = [], 0
    for t in plakes:
        if abs(t.zmax - z) > akro:
            continue
        for rel in getattr(t.e, "HasOpenings", None) or ():
            q = _katopsi_anoigmatos(rel.RelatedOpeningElement)
            if q is None:
                akyra += 1
            elif q.intersection(ixnos).area > _EPAFI_M2:
                kena.append(q)
    keno = enosi(kena)
    kalypsi, orio = keno.intersection(ixnos).area / ixnos.area, float(par["skala_elaxisto_meridio_kenou"])
    if kena and kalypsi >= orio:
        return keno, ""
    if kena:
        aitia = f"τα IfcOpeningElement της πλάκας καλύπτουν μόνο το {kalypsi:.0%} των σκαλιών (όριο {orio:.0%})"
    else:
        aitia = "δεν υπάρχει IfcOpeningElement της πλάκας πάνω από τα σκαλιά"
    return None, aitia + (f"· {akyra} χωρίς έγκυρη γεωμετρία" if akyra else "")


def _katopsi_anoigmatos(e: Any) -> Any | None:
    if e.Representation is None:
        return None
    try:
        forma: Any = ifcopenshell.geom.create_shape(rythmiseis(), e)
    except RuntimeError:  # άνοιγμα χωρίς έγκυρο στερεό: δεν αποδεικνύει κενό
        return None
    g = forma.geometry
    q = apotyposa((np.asarray(g.verts).reshape(-1, 3), np.asarray(g.faces, dtype=np.int64).reshape(-1, 3)))
    return None if q.is_empty else q


def platyskalo(a: Anodos, rolos: str, keno: Any, domatia: Any, par: Mapping[str, Any]) -> Any | None:
    """Το ελεύθερο πλατύσκαλο μπροστά στο πρώτο (αφετηρία) ή μετά το τελευταίο (άφιξη) πάτημα.

    Πλάτος = η ακμή του πατήματος, βάθος = παράμετρος, μέσα στα δωμάτια του επιπέδου. Κομμάτι πίσω από τοίχο δεν είναι
    πλατύσκαλο. ``None`` ⇒ η ακμή δεν ακουμπά σε δάπεδο δωματίου (τοίχος ή κενό ανάμεσα).
    """
    akro, epomeno = (a.patimata[0], a.patimata[1]) if rolos == AFETIRIA else (a.patimata[-1], a.patimata[-2])
    p, q = akro.q.centroid, epomeno.q.centroid
    dx, dy = p.x - q.x, p.y - q.y
    kyrio = orient(max(kommatia(akro.q), key=lambda g: g.area).simplify(0.01))
    c = list(kyrio.exterior.coords)

    def vathmos(e: tuple[Any, Any]) -> float:  # μήκος ακμής × πόσο κοιτά προς τα έξω από τη σκάλα
        (x0, y0), (x1, y1) = e
        return float((y1 - y0) * dx - (x1 - x0) * dy)

    (x0, y0), (x1, y1) = max(((c[i], c[i + 1]) for i in range(len(c) - 1)), key=vathmos)
    m = math.dist((x0, y0), (x1, y1))
    v = float(par["skala_vathos_platyskalou_m"])
    nx, ny = (y1 - y0) / m * v, -(x1 - x0) / m * v
    orth = Polygon([(x0, y0), (x1, y1), (x1 + nx, y1 + ny), (x0 + nx, y0 + ny)])
    akmi = LineString([(x0, y0), (x1, y1)])
    meri = kommatia(orth.intersection(domatia).difference(keno))
    konta = [g for g in meri if g.distance(akmi) <= float(par["skala_anoxi_enosis_m"])]
    return max(konta, key=lambda g: g.area) if konta else None


def eggrafi(
    a: Anodos,
    rolos: str,
    apo: str,
    pros: str,
    keno: Any,
    pigi: str,
    plat: Any | None,
    z: float,
    par: Mapping[str, Any],
    polygono: Callable[[Any], list[list[float]]],
    simeio: Callable[[float, float], list[float]],
) -> dict[str, Any]:
    """Η σκάλα όπως γράφεται στο ``skales`` του επιπέδου με δάπεδο ``z`` (συντεταγμένες και εκατοστά σελίδας)."""

    def kyrio(g: Any) -> list[list[float]]:
        return polygono(max(kommatia(g.simplify(0.002)), key=lambda q: q.area))

    return {
        "rolos": rolos,
        "apo": apo,
        "pros": pros,
        "global_id": str(a.e.GlobalId),
        "onoma": str(a.e.Name or ""),
        "perigramma": [polygono(g) for g in kommatia(keno.simplify(0.002))],
        "pigi_perigrammatos": pigi,
        "patimata": [{"p": kyrio(p.q), "y": round((p.z - z) * 100.0, 1)} for p in a.patimata],
        "fora": [simeio(p.q.centroid.x, p.q.centroid.y) for p in a.patimata],
        "platyskalo": [] if plat is None else kyrio(plat),
        "vathos_platyskalou_cm": round(float(par["skala_vathos_platyskalou_m"]) * 100.0, 1),
    }


def afetiria_diadromis(epipeda: Sequence[Mapping[str, Any]]) -> list[dict[str, str]]:
    """Από πού ξεκινά ο έλεγχος διαδρομών (6b) σε κάθε επίπεδο, από κάτω προς τα πάνω.

    Εξώπορτα στο επίπεδο ⇒ από αυτήν. Αλλιώς από τη σκάλα που φέρνει από την πλευρά της εξώπορτας· αν το ακίνητο δεν
    έχει εξώπορτα στο μοντέλο, μόνο τα πάνω επίπεδα έχουν αποδεδειγμένη αφετηρία, την άφιξη της σκάλας. Ό,τι δεν
    αποδεικνύεται έχει κενό ``eidos`` και ``aitia``: ο έλεγχος το γράφει ΔΕΝ ΕΛΕΓΧΘΗΚΕ.
    """
    me_eisodo = [i for i, d in enumerate(epipeda) if any(a.get("eisodos") for a in d.get("anoigmata", []))]
    ap: list[dict[str, str]] = []
    for i, d in enumerate(epipeda):
        if i in me_eisodo:
            ap.append({"eidos": "εξώπορτα"})
            continue
        if not me_eisodo and i == 0:
            ap.append({"eidos": "", "aitia": "το ακίνητο δεν έχει εξώπορτα στο μοντέλο"})
            continue
        rolos = AFIXI if not me_eisodo or min(me_eisodo) < i else AFETIRIA
        dikes = [s for s in d.get("skales", []) if s["rolos"] == rolos]
        if not dikes:
            ap.append({"eidos": "", "aitia": "το επίπεδο δεν έχει εξώπορτα και η εσωτερική σκάλα δεν βρέθηκε"})
        elif not any(s["platyskalo"] for s in dikes):
            ap.append({"eidos": "", "aitia": f"η {rolos} της σκάλας δεν ακουμπά σε δάπεδο δωματίου του επιπέδου"})
        else:
            ap.append({"eidos": "σκάλα", "rolos": rolos})
    return ap
