"""Ενώσεις τοίχων στη μετακίνηση (ΜΕΤ-01 απόφαση 1, #305): η ένωση μένει κλειστή, όπως στα Revit / ArchiCAD.

Για κάθε `IfcRelConnectsPathElements` ενός τοίχου W που μετακινείται κατά v (μόνο το οριζόντιο μέρος vh μετρά), με
γείτονα N, άξονες d (τοπικός X, οριζόντιος) και κάθετες n = (−d.y, d.x, 0):

| Περίπτωση | Τι αλλάζει |
|---|---|
| η άκρη του N (ATSTART / ATEND) πατά στον W | η άκρη του N κατά t·d_N, t = (vh·n_W) / (d_N·n_W) |
| η άκρη του W (ATSTART / ATEND) πατά στον N | η άκρη του W κατά t·d_W, t = −(vh·n_N) / (d_W·n_N) |
| συγγραμμικοί (d_N·n_W ≈ 0), άκρη με άκρη | ο N ακολουθεί κατά vh·d_N· αν vh έχει κάθετη συνιστώσα → θέμα |

Ένωση Γ: και οι δύο άκρες· ένωση Τ: μόνο η άκρη που πατά στο ATPATH του άλλου. Στο ATEND το μήκος μεγαλώνει κατά t,
στο ATSTART μικραίνει κατά t. Κινούνται οι κορυφές του προφίλ και του άξονα από τη μεριά της άκρης (λοξές γωνίες
μένουν σωστές).

Δεν αλλάζει τίποτα (→ «θέλει απόφαση» + θέμα BCF) όταν: ο γείτονας είναι φέρων / αμφίβολος / όχι τοίχος, ο τύπος
σύνδεσης είναι NOTDEFINED, η γεωμετρία δεν υποστηρίζεται (`geometria`), το νέο μήκος πέφτει κάτω από το ελάχιστο,
άνοιγμα ή κούφωμα πλησιάζει τη νέα άκρη περισσότερο από το όριο, δύο ενώσεις ζητούν άλλη μετατόπιση στην ίδια άκρη ή ο
γείτονας μετακινείται με άλλο διάνυσμα.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import ifcopenshell
import ifcopenshell.geom
import numpy as np

from ..entoles_koina.feron import logos_aporripsis
from .geometria import Adynato, monadiko, neo_profil, simeia_profil, thesi

AKRES = ("ATSTART", "ATEND")
MIKRO = 1e-9
PARALLILA = 1e-6


@dataclass(frozen=True)
class Prosarmogi:
    """Μετατόπιση `t` (m) της άκρης `akri` του τοίχου `guid` κατά τον άξονά του, λόγω της ένωσης με τον `apo`·
    `aitia` είναι ο τοίχος που μετακινείται και τη ζήτησε."""

    guid: str
    akri: str
    t: float
    apo: str
    aitia: str


@dataclass(frozen=True)
class Apotyxia:
    guid: str
    geitones: tuple[str, ...]
    logos: str


@dataclass
class _Plaisio:
    m: np.ndarray  # κόσμος, m
    k: float  # μονάδα αρχείου → m
    x0: float  # τοπικό x της αρχής (m)
    x1: float  # τοπικό x του τέλους (m)
    soma: list[tuple[Any, np.ndarray]]  # (IfcExtrudedAreaSolid, Position σε μονάδες αρχείου)
    axones: list[Any]

    @property
    def d(self) -> np.ndarray:
        d: np.ndarray = self.m[:3, 0] / np.linalg.norm(self.m[:3, 0])
        return d

    @property
    def n(self) -> np.ndarray:
        d = self.d
        return np.array([-d[1], d[0], 0.0])


def _plaisio(f: Any, el: Any, m: np.ndarray, k: float) -> _Plaisio:
    """Το πλαίσιο του τοίχου και τα κομμάτια γεωμετρίας που θα αλλάξουν· `Adynato` αν δεν υποστηρίζεται."""
    if abs(float(m[2, 0])) > PARALLILA:
        raise Adynato("ο άξονας του τοίχου δεν είναι οριζόντιος")
    pds = getattr(el, "Representation", None)
    if pds is None:
        raise Adynato("ο τοίχος δεν έχει γεωμετρία")
    if not monadiko(f, pds):
        raise Adynato("κοινή γεωμετρία με άλλο στοιχείο")
    soma: list[tuple[Any, np.ndarray]] = []
    axones: list[Any] = []
    xs_soma: list[float] = []
    xs_axona: list[float] = []
    for r in pds.Representations:
        if not monadiko(f, r):
            raise Adynato(f"κοινή αναπαράσταση «{r.RepresentationIdentifier}»")
        if r.RepresentationIdentifier == "Body":
            for it in r.Items:
                if not it.is_a("IfcExtrudedAreaSolid"):
                    raise Adynato(f"σώμα {it.is_a()} (υποστηρίζεται μόνο IfcExtrudedAreaSolid)")
                if not monadiko(f, it) or not monadiko(f, it.SweptArea):
                    raise Adynato("κοινό στερεό ή προφίλ με άλλο στοιχείο")
                p = thesi(it.Position)
                if abs(float((np.linalg.inv(p)[:3, :3] @ np.array([1.0, 0.0, 0.0]))[2])) > PARALLILA:
                    raise Adynato("το επίπεδο του προφίλ δεν περιέχει τον άξονα του τοίχου")
                for x, y in simeia_profil(it.SweptArea):
                    xs_soma.append(float((p @ np.array([x, y, 0.0, 1.0]))[0]))
                soma.append((it, p))
        elif r.RepresentationIdentifier == "Axis":
            for it in r.Items:
                xs_axona.extend(x for x, _ in _simeia_axona(it))
                axones.append(it)
        else:
            raise Adynato(f"αναπαράσταση «{r.RepresentationIdentifier}» (υποστηρίζονται Body και Axis)")
    if not soma:
        raise Adynato("ο τοίχος δεν έχει σώμα (Body)")
    xs = xs_axona or xs_soma
    return _Plaisio(m=m, k=k, x0=min(xs) * k, x1=max(xs) * k, soma=soma, axones=axones)


def _simeia_axona(c: Any) -> list[tuple[float, float]]:
    if c.is_a("IfcPolyline"):
        return [(float(x.Coordinates[0]), float(x.Coordinates[1])) for x in c.Points]
    if c.is_a("IfcIndexedPolyCurve") and not c.Segments:
        return [(float(x[0]), float(x[1])) for x in c.Points.CoordList]
    raise Adynato(f"άξονας {c.is_a()}")


def _geitones(el: Any) -> list[tuple[Any, str, str]]:
    """(γείτονας, τύπος σύνδεσης του el, τύπος σύνδεσης του γείτονα) για κάθε IfcRelConnectsPathElements."""
    out: list[tuple[Any, str, str]] = []
    for r in getattr(el, "ConnectedTo", None) or ():
        if r.is_a("IfcRelConnectsPathElements"):
            out.append((r.RelatedElement, str(r.RelatingConnectionType), str(r.RelatedConnectionType)))
    for r in getattr(el, "ConnectedFrom", None) or ():
        if r.is_a("IfcRelConnectsPathElements"):
            out.append((r.RelatingElement, str(r.RelatedConnectionType), str(r.RelatingConnectionType)))
    return sorted(out, key=lambda x: str(x[0].GlobalId))


def exei_enoseis(el: Any) -> bool:
    return bool(_geitones(el))


def _ypologise(w: _Plaisio, n: _Plaisio, tw: str, tn: str, vh: np.ndarray) -> list[tuple[str, str, float]]:
    """[(ποιος: "W" / "N", άκρη, t)] για μία ένωση."""
    if "NOTDEFINED" in (tw, tn):
        raise Adynato("τύπος σύνδεσης NOTDEFINED")
    out: list[tuple[str, str, float]] = []
    dn_nw = float(n.d @ w.n)
    if abs(dn_nw) < PARALLILA:  # συγγραμμικοί
        if tw not in AKRES or tn not in AKRES:
            raise Adynato("παράλληλοι τοίχοι με ένωση σε ATPATH")
        if abs(float(vh @ w.n)) > MIKRO:
            raise Adynato("συγγραμμική ένωση και μετακίνηση κάθετα στον άξονα")
        return [("N", tn, float(vh @ n.d))]
    if tn in AKRES:
        out.append(("N", tn, float(vh @ w.n) / dn_nw))
    if tw in AKRES:
        out.append(("W", tw, -float(vh @ n.n) / float(w.d @ n.n)))
    return out


def _anoigmata_x(f: Any, el: Any, p: _Plaisio, prin: dict[str, np.ndarray]) -> list[tuple[float, float]]:
    """Εύρος (min, max) στο τοπικό x του τοίχου (m) κάθε ανοίγματος και κουφώματος του τοίχου."""
    mi = np.linalg.inv(p.m)
    out: list[tuple[float, float]] = []
    rs = ifcopenshell.geom.settings()  # type: ignore[no-untyped-call]
    rs.set("use-world-coords", True)
    for r in getattr(el, "HasOpenings", None) or ():
        op = r.RelatedOpeningElement
        for x in [op, *(fr.RelatedBuildingElement for fr in (getattr(op, "HasFillings", None) or ()))]:
            simeia: np.ndarray
            try:
                if getattr(x, "Representation", None) is None:
                    raise RuntimeError
                sh: Any = ifcopenshell.geom.create_shape(rs, x)
                simeia = np.asarray(sh.geometry.verts, dtype=float).reshape(-1, 3)
            except (RuntimeError, ValueError, TypeError):
                simeia = prin[str(x.GlobalId)][:3, 3].reshape(1, 3) if str(x.GlobalId) in prin else np.zeros((0, 3))
            if len(simeia):
                lx = (mi @ np.c_[simeia, np.ones(len(simeia))].T)[0]
                out.append((float(lx.min()), float(lx.max())))
    return out


def lyse(
    f: Any,
    kinoumena: dict[str, np.ndarray],
    prin: dict[str, np.ndarray],
    k: float,
    par: dict[str, Any],
) -> tuple[list[Prosarmogi], dict[str, Apotyxia]]:
    """Οι προσαρμογές άκρων για όσους τοίχους του `kinoumena` έχουν ενώσεις, και οι αποτυχίες (δεν μετακινούνται).

    Επαναλαμβάνεται ώσπου να σταθεροποιηθεί: ένας τοίχος που αποτυγχάνει μένει στη θέση του και οι ενώσεις των
    υπολοίπων ξαναϋπολογίζονται με αυτόν ακίνητο.
    """
    apotyxies: dict[str, Apotyxia] = {}
    plaisia: dict[str, _Plaisio | Adynato] = {}

    def plaisio(el: Any) -> _Plaisio:
        g = str(el.GlobalId)
        if g not in plaisia:
            try:
                plaisia[g] = _plaisio(f, el, prin[g], k)
            except Adynato as e:
                plaisia[g] = e
        x = plaisia[g]
        if isinstance(x, Adynato):
            raise x
        return x

    while True:
        energa = {g: v for g, v in kinoumena.items() if g not in apotyxies}
        prosarmoges: list[Prosarmogi] = []
        nees: dict[str, Apotyxia] = {}
        for g in sorted(energa):
            el = f.by_guid(g)
            geit = _geitones(el)
            if not geit:
                continue
            vh = np.array([energa[g][0], energa[g][1], 0.0])
            dikes: list[Prosarmogi] = []
            try:
                w = plaisio(el)
                for nel, tw, tn in geit:
                    gn = str(nel.GlobalId)
                    if gn in energa:
                        if np.allclose(energa[gn], energa[g], atol=MIKRO):
                            continue  # μετακινούνται μαζί: η ένωση μένει ως έχει
                        raise Adynato(f"ο γείτονας {gn} μετακινείται με άλλο διάνυσμα")
                    if not nel.is_a("IfcWall"):
                        raise Adynato(f"ο γείτονας {gn} δεν είναι τοίχος ({nel.is_a()})")
                    logos = logos_aporripsis(nel, par)
                    if logos is not None:
                        raise Adynato(f"γείτονας {gn}: {logos}")
                    for poios, akri, t in _ypologise(w, plaisio(nel), tw, tn, vh):
                        if abs(t) > MIKRO:
                            dikes.append(Prosarmogi(g if poios == "W" else gn, akri, t, gn if poios == "W" else g, g))
            except Adynato as e:
                nees[g] = Apotyxia(g, tuple(str(x[0].GlobalId) for x in geit), str(e))
                continue
            prosarmoges.extend(dikes)
        nees.update(_elegxoi(f, prosarmoges, plaisio, prin, par, nees))
        if not nees:
            return prosarmoges, apotyxies
        apotyxies.update(nees)


def _elegxoi(
    f: Any,
    prosarmoges: list[Prosarmogi],
    plaisio: Any,
    prin: dict[str, np.ndarray],
    par: dict[str, Any],
    idi: dict[str, Apotyxia],
) -> dict[str, Apotyxia]:
    """Αντιφατικά t στην ίδια άκρη, ελάχιστο μήκος, ανοίγματα κοντά στη νέα άκρη· η αποτυχία χρεώνεται στον τοίχο
    που μετακινείται και ζήτησε την προσαρμογή (`aitia`)."""
    lmin = float(par["elaxisto_mikos_toixou_m"])
    dmin = float(par["elaxisti_apostasi_anoigmatos_m"])
    nees: dict[str, Apotyxia] = {}
    ana_akri: dict[tuple[str, str], list[Prosarmogi]] = {}
    for p in prosarmoges:
        ana_akri.setdefault((p.guid, p.akri), []).append(p)
    ana_toixo: dict[str, dict[str, float]] = {}
    for (g, akri), ps in sorted(ana_akri.items()):
        if any(abs(p.t - ps[0].t) > MIKRO for p in ps):
            for p in ps:
                _xreose(nees, idi, p, "δύο ενώσεις ζητούν διαφορετική μετατόπιση της ίδιας άκρης")
            continue
        ana_toixo.setdefault(g, {})[akri] = ps[0].t
    for g, akres in sorted(ana_toixo.items()):
        el = f.by_guid(g)
        pl = plaisio(el)
        x0 = pl.x0 + akres.get("ATSTART", 0.0)
        x1 = pl.x1 + akres.get("ATEND", 0.0)
        logos = ""
        if x1 - x0 < lmin:
            logos = f"το μήκος του {g} γίνεται {x1 - x0:.3f} m (ελάχιστο {lmin} m)"
        else:
            for a, b in _anoigmata_x(f, el, pl, prin):
                if ("ATSTART" in akres and a < x0 + dmin) or ("ATEND" in akres and b > x1 - dmin):
                    logos = f"άνοιγμα ή κούφωμα του {g} κοντά στη νέα άκρη (όριο {dmin} m)"
                    break
        if logos:
            for p in prosarmoges:
                if p.guid == g:
                    _xreose(nees, idi, p, logos)
    return nees


def _xreose(nees: dict[str, Apotyxia], idi: dict[str, Apotyxia], p: Prosarmogi, logos: str) -> None:
    """Η αποτυχία πάει στον τοίχο που μετακινείται και ζήτησε την προσαρμογή."""
    if p.aitia not in idi and p.aitia not in nees:
        nees[p.aitia] = Apotyxia(p.aitia, (p.apo if p.apo != p.aitia else p.guid,), logos)


def efarmose_prosarmoges(f: Any, prosarmoges: list[Prosarmogi], prin: dict[str, np.ndarray], k: float) -> None:
    """Αλλάζει τη γεωμετρία (σώμα + άξονας) στις άκρες με ΝΕΑ προφίλ / καμπύλες· η τοποθέτηση δεν αλλάζει."""
    ana_toixo: dict[str, dict[str, float]] = {}
    for p in prosarmoges:
        ana_toixo.setdefault(p.guid, {})[p.akri] = p.t
    for g, akres in sorted(ana_toixo.items()):
        el = f.by_guid(g)
        pl = _plaisio(f, el, prin[g], k)
        meso = (pl.x0 + pl.x1) / 2 / k

        def metatopisi(x_topiko: float, akres: dict[str, float] = akres, meso: float = meso) -> float:
            akri = "ATEND" if x_topiko > meso else "ATSTART"
            return akres.get(akri, 0.0) / k

        for solid, pos in pl.soma:
            pi = np.linalg.inv(pos)
            nea: list[tuple[float, float]] = []
            for x, y in simeia_profil(solid.SweptArea):
                topiko = pos @ np.array([x, y, 0.0, 1.0])
                topiko[0] += metatopisi(float(topiko[0]))
                q = pi @ topiko
                nea.append((float(q[0]), float(q[1])))
            solid.SweptArea = neo_profil(f, solid.SweptArea, nea)
        for r in el.Representation.Representations:
            if r.RepresentationIdentifier != "Axis":
                continue
            items = []
            for c in r.Items:
                pts = [(x + metatopisi(x), y) for x, y in _simeia_axona(c)]
                items.append(
                    f.create_entity(
                        "IfcPolyline",
                        Points=[f.create_entity("IfcCartesianPoint", Coordinates=(float(x), float(y))) for x, y in pts],
                    )
                )
            r.Items = items
