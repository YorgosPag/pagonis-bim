"""Κλειστές περιοχές (δωμάτια) από τα στερεά ενός ορόφου, αντιστοίχιση με ετικέτες, ακίνητο, αρίθμηση, ύψη (ΔΩΜ-01).

Ό,τι κάνουν το Revit / ArchiCAD με τα «room bounding» στοιχεία: η ένωση τοίχων, υποστυλωμάτων και κουφωμάτων
(πόρτες / παράθυρα κλείνουν το άνοιγμα στη γραμμή του τοίχου) χωρίζει την κάτοψη σε κλειστές περιοχές. Κάθε εσωτερικό
κενό της ένωσης είναι ένα δωμάτιο, με όριο την παρειά των τοίχων. Μικρά κενά ανάμεσα σε στοιχεία που «σχεδόν»
ακουμπούν κλείνουν με μικρή διόγκωση (`R_KLEISIMATOS`), όπως το `symfiliosi.nok.mikto`.

Πόρτα που δεν υπάρχει στο μοντέλο αφήνει κενό στον τοίχο. Όπως οι «room separation lines» του Revit, κάθε άκρο τοίχου
που «κοιτάζει» άλλο στοιχείο κλείνει με **γέφυρα** στο πάχος του τοίχου (`gefyres`): έως `GEFYRA_MEGISTI` όταν
απέναντι είναι κάθετος τοίχος (πόρτα δίπλα σε γωνία), έως `GEFYRA_EYTHEIA` όταν απέναντι είναι η συνέχεια του τοίχου
στην ίδια ευθεία, υποστύλωμα ή κούφωμα (άνοιγμα μπαλκονόπορτας ή πέρασμα χωρίς κούφωμα).
Οι γέφυρες είναι μόνο όρια δωματίων· φαίνονται χωριστά στις εικόνες και μετρούν στην αναφορά.

Καθαρή γεωμετρία (shapely), σε μέτρα· χωρίς IFC.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
from shapely.geometry import LineString, Point, Polygon

from ..symfiliosi.geometria import MITRE, enosi, kommatia

R_KLEISIMATOS = 0.04  # m· κλείνει χαραμάδες έως 8 εκ. ανάμεσα σε στοιχεία
ELAX_DOMATIO = 1.0  # m²· μικρότερη κλειστή περιοχή = φρεάτιο / κενό, όχι δωμάτιο (μόνο στην αναφορά)
ELAX_KOINO_AKINITOU = 0.5  # ποσοστό του δωματίου μέσα στο ακίνητο για να ανήκει σε αυτό
ANOXI_DAPEDOU = 0.45  # m· πλάκα δαπέδου: πάνω παρειά ως τόσο από τη στάθμη του ορόφου (όπως η symfiliosi)
ELAX_YPSOS = 1.8  # m· οροφή: η πρώτη πλάκα από πάνω με κάτω παρειά πάνω από δάπεδο + τόσο
XORIS_ETIKETA = "χωρίς ετικέτα"
GEFYRA_MEGISTI = 1.10  # m· άνοιγμα χωρίς κούφωμα προς κάθετο τοίχο (πόρτα)
GEFYRA_EYTHEIA = 2.60  # m· άνοιγμα χωρίς κούφωμα στην ίδια ευθεία (μπαλκονόπορτα, πέρασμα)
GONIA_MEGISTI = 1.0  # m· ανοιχτή γωνία ανάμεσα σε ελεύθερα άκρα κάθετων τοίχων
GEFYRA_ELAX = 0.02  # m· μικρότερο κενό το κλείνει ήδη η διόγκωση
MEGISTO_PACHOS_TOIXOU = 0.6  # m· πιο χοντρό «τοίχωμα» = όχι τοίχος (δεν κάνει γέφυρες)


@dataclass
class Domatio:
    orofos: str
    poly: Any
    etiketes: list[str] = field(default_factory=list)
    akinito: str | None = None
    arithmos: str = ""
    dapedo: float = 0.0  # m κόσμου
    orofi: float = 0.0  # m κόσμου
    pigi_ypsous: str = ""
    pigi: str = ""  # πηγή ονόματος (ΔΩΜ-02): ετικέτα DWG / πρόταση / διπλό→χωρίστηκε / διπλό→ενιαίο
    protasi: str = ""  # προτεινόμενο όνομα για δωμάτιο χωρίς ετικέτα (ΔΩΜ-02)
    aitiologia: str = ""
    onoma_apofasis: str = ""  # όνομα από απόφαση του μελετητή (ΔΩΜ-03), π.χ. «ΚΟΥΖΙΝΑ – ΣΑΛΟΝΙ»
    egkrisi: str = ""  # στήλη «Έγκριση» του πίνακα (ΔΩΜ-03): συμπληρώνεται μόνο από καταγεγραμμένη απόφαση
    portes: int = 0  # πόσες IfcDoor έχει το δωμάτιο (ΠΡΟΣΒ-01)
    anoigmata: int = 0  # πόσα ανοίγματα χωρίς κούφωμα και γραμμές διαχωρισμού έχει (ΠΡΟΣΒ-01)
    syndeseis: int = 0  # σε πόσους άλλους χώρους (όχι έξω / εξώστες) οδηγούν όλα αυτά (ΠΡΟΣΒ-01)

    @property
    def onoma(self) -> str:
        if self.onoma_apofasis:
            return self.onoma_apofasis
        if self.etiketes:
            return " / ".join(self.etiketes)
        return self.protasi or XORIS_ETIKETA

    @property
    def emvado(self) -> float:
        return float(self.poly.area)

    @property
    def ypsos(self) -> float:
        return self.orofi - self.dapedo


@dataclass
class Perigrammata:
    domatia: list[Domatio]
    mikra: list[Any]  # κλειστές περιοχές κάτω από το ελάχιστο εμβαδό
    kelyfos: Any  # το περίγραμμα του κτιρίου (ένωση στερεών με τα εσωτερικά τους γεμάτα)
    gefyres: list[Any] = field(default_factory=list)


def _orthogonio(q: Any) -> tuple[np.ndarray, np.ndarray, float, float] | None:
    """(κέντρο, μοναδιαίο κατά μήκος, μήκος, πάχος) του ελάχιστου περιστραμμένου ορθογωνίου, αν το q είναι «ραβδί»."""
    r = q.minimum_rotated_rectangle
    if r.geom_type != "Polygon" or r.area <= 0 or q.area < 0.8 * r.area:
        return None
    c = np.asarray(r.exterior.coords)[:4]
    a, b = c[1] - c[0], c[2] - c[1]
    la, lb = float(np.hypot(*a)), float(np.hypot(*b))
    u, L, t = (a / la, la, lb) if la >= lb else (b / lb, lb, la)
    if t <= 0 or t > MEGISTO_PACHOS_TOIXOU or 1.5 * t > L:
        return None
    return c.mean(axis=0), u, L, t


def _lorida(a: np.ndarray, u: np.ndarray, mikos: float, platos: float) -> Polygon:
    n = np.array([-u[1], u[0]]) * platos / 2
    b = a + u * mikos
    return Polygon([tuple(a + n), tuple(b + n), tuple(b - n), tuple(a - n)])


def gefyres(
    sterea: Any,
    toixoi: list[Any],
    *,
    megisti: float = GEFYRA_MEGISTI,
    eytheia: float = GEFYRA_EYTHEIA,
    gonia: float = GONIA_MEGISTI,
) -> list[Any]:
    """Γέφυρες στα ανοίγματα χωρίς κούφωμα: από κάθε άκρο τοίχου ως το πρώτο στοιχείο μπροστά του, έως `megisti`
    αν αυτό είναι κάθετος τοίχος, αλλιώς έως `eytheia`· και ανάμεσα σε ελεύθερα άκρα κάθετων τοίχων σε ανοιχτή
    γωνία έως `gonia`."""
    rabdoi = [(q, _orthogonio(q)) for w in toixoi for q in kommatia(w)]
    ap: list[Any] = []
    eleythera: list[tuple[int, np.ndarray, Any]] = []  # (τοίχος, κατεύθυνση, ακμή άκρου) χωρίς τίποτα μπροστά
    for i, (q, o) in enumerate(rabdoi):
        if o is None:
            continue
        c, u, L, t = o
        for sgn in (1.0, -1.0):
            v = u * sgn
            akro = c + v * L / 2
            probe = _lorida(akro, v, eytheia, 0.8 * t)
            hit = probe.intersection(sterea).difference(q.buffer(1e-3))
            if hit.area < 1e-5:
                n = np.array([-u[1], u[0]]) * t / 2
                eleythera.append((i, u, LineString([tuple(akro + n), tuple(akro - n)])))
                continue
            d = min(float(np.dot(np.asarray(k.exterior.coords) - akro, v).min()) for k in kommatia(hit))
            if d <= GEFYRA_ELAX:
                continue
            # τι είναι το πρώτο στοιχείο μπροστά: κάθετος τοίχος → μόνο έως `megisti`
            kathetos = False
            for q2, o2 in rabdoi:
                if q2 is q or o2 is None or not q2.intersects(probe):
                    continue
                h2 = q2.intersection(probe)
                d2 = min(float(np.dot(np.asarray(k.exterior.coords) - akro, v).min()) for k in kommatia(h2))
                if d2 <= d + 0.01 and abs(float(np.dot(o2[1], u))) < 0.5:
                    kathetos = True
                    break
            if d <= (megisti if kathetos else eytheia):
                ap.append(_lorida(akro, v, d, t))
    # ανοιχτές γωνίες: ελεύθερα άκρα κάθετων τοίχων κοντά το ένα στο άλλο → το κυρτό περίβλημα των δύο ακμών
    for a in range(len(eleythera)):
        for b in range(a + 1, len(eleythera)):
            (ia, ua, ea), (ib, ub, eb) = eleythera[a], eleythera[b]
            if ia == ib or abs(float(np.dot(ua, ub))) >= 0.5:
                continue
            if GEFYRA_ELAX < ea.distance(eb) <= gonia:
                ap.append(ea.union(eb).convex_hull)
    return ap


def kleistes(
    orofos: str,
    sterea: Any,
    *,
    toixoi: list[Any] | None = None,
    r: float = R_KLEISIMATOS,
    elax: float = ELAX_DOMATIO,
) -> Perigrammata:
    """Τα δωμάτια ενός ορόφου: τα εσωτερικά κενά της ένωσης των στερεών (με τις γέφυρες των τοίχων `toixoi`,
    διογκωμένης κατά r), μείον τα στερεά και τις γέφυρες."""
    gf = gefyres(sterea, toixoi) if toixoi else []
    if gf:
        sterea = enosi([sterea, *gf])
    G = sterea.buffer(r, join_style=MITRE) if not sterea.is_empty else Polygon()
    domatia: list[Domatio] = []
    mikra: list[Any] = []
    gemata = []
    for q in kommatia(G):
        gemata.append(Polygon(q.exterior))
        for i in q.interiors:
            d = Polygon(i).buffer(r, join_style=MITRE).difference(sterea)
            d = max(kommatia(d), key=lambda p: p.area, default=Polygon())
            if d.is_empty:
                continue
            if d.area < elax:
                mikra.append(d)
            else:
                domatia.append(Domatio(orofos, d))
    return Perigrammata(domatia, mikra, enosi(gemata), gf)


@dataclass
class Antistoixisi:
    xoris_kleisimo: list[tuple[str, float, float]]  # ετικέτα μέσα στο κτίριο αλλά σε καμία κλειστή περιοχή
    syxonevmena: list[Domatio]  # δωμάτια με πάνω από μία ετικέτα (πιθανώς άνοιγμα χωρίς κούφωμα)
    ektos: int  # ετικέτες έξω από το κτίριο (π.χ. άλλο κτίριο του ίδιου σχεδίου)
    se_mikra: list[tuple[str, float, float]]  # ετικέτα μέσα σε περιοχή κάτω από το ελάχιστο εμβαδό
    ektos_etiketes: list[tuple[str, float, float]] = field(default_factory=list)  # οι ίδιες οι `ektos`


def antistoixise(p: Perigrammata, etiketes: list[tuple[str, float, float]], *, ktirio: Any = None) -> Antistoixisi:
    """Κάθε ετικέτα (κείμενο, x, y) στο δωμάτιο που την περιέχει (με σειρά: από πάνω προς τα κάτω, από αριστερά).

    «Μέσα στο κτίριο» = στο περίγραμμα των στερεών ή στο `ktirio` (π.χ. τα όρια των ακινήτων του ορόφου)."""
    mesa = p.kelyfos if ktirio is None or ktirio.is_empty else p.kelyfos.union(ktirio)
    xk: list[tuple[str, float, float]] = []
    sm: list[tuple[str, float, float]] = []
    ektos: list[tuple[str, float, float]] = []
    for k, x, y in sorted(etiketes, key=lambda t: (-t[2], t[1], t[0])):
        s = Point(x, y)
        d = next((d for d in p.domatia if d.poly.covers(s)), None)
        if d is not None:
            d.etiketes.append(k)
        elif any(m.covers(s) for m in p.mikra):
            sm.append((k, x, y))
        elif mesa.covers(s):
            xk.append((k, x, y))
        else:
            ektos.append((k, x, y))
    return Antistoixisi(xk, [d for d in p.domatia if len(d.etiketes) > 1], len(ektos), sm, ektos)


def akinito(d: Domatio, akinita: list[tuple[str, Any]], elax: float = ELAX_KOINO_AKINITOU) -> str | None:
    """Ο κωδικός του ακινήτου με τη μεγαλύτερη επικάλυψη, αν καλύπτει τουλάχιστον `elax` του δωματίου."""
    best, kod = 0.0, None
    for k, g in akinita:
        a = d.poly.intersection(g).area if d.poly.intersects(g) else 0.0
        if a > best:
            best, kod = a, k
    return kod if d.emvado > 0 and best / d.emvado >= elax else None


def arithmise(domatia: list[Domatio]) -> None:
    """Αρίθμηση ανά ακίνητο (ή ανά όροφο για όσα δεν ανήκουν σε ακίνητο) από τα ΒΔ προς τα ΝΑ.

    Καλείται **μία φορά για όλο το κτίριο** (η λίστα έρχεται κατά όροφο, από κάτω προς τα πάνω): το `<ακίνητο>-NN`
    συνεχίζει από όροφο σε όροφο (μεζονέτες), το `<όροφος>-Κ-NN` μένει ανά όροφο.
    Σειρά: όροφος (όπως στη λίστα), η προβολή του αντιπροσωπευτικού σημείου στη διεύθυνση ΒΔ→ΝΑ (x − y),
    και μετά y φθίνον, x αύξον. Αριθμός: `<ακίνητο>-NN` ή `<όροφος>-Κ-NN`."""
    seira: dict[str, int] = {}
    for d in domatia:
        seira.setdefault(d.orofos, len(seira))
    omades: dict[str, list[Domatio]] = {}
    for d in domatia:
        omades.setdefault(d.akinito or f"{d.orofos}-Κ", []).append(d)
    for prothema, lista in omades.items():

        def kleidi(d: Domatio) -> tuple[int, float, float, float]:
            q = d.poly.representative_point()
            return (seira[d.orofos], round(q.x - q.y, 3), round(-q.y, 3), round(q.x, 3))

        for i, d in enumerate(sorted(lista, key=kleidi), 1):
            d.arithmos = f"{prothema}-{i:02d}"


def ypsi(d: Domatio, z_orofou: float, z_epomenou: float | None, plakes: list[tuple[float, float, Any]]) -> None:
    """Δάπεδο = πάνω παρειά της πλάκας κάτω από το δωμάτιο (±ANOXI_DAPEDOU από τη στάθμη), αλλιώς η στάθμη.
    Οροφή = κάτω παρειά της πρώτης πλάκας από πάνω που καλύπτει το δωμάτιο, μόνο ως τη στάθμη του επόμενου ορόφου
    (±ANOXI_DAPEDOU)· αλλιώς η στάθμη του επόμενου ορόφου, ώστε φρεάτια (ασανσέρ, κλιμακοστάσιο) χωρίς πλάκα
    να μη διασχίζουν τους πάνω ορόφους.

    `plakes`: (zmin, zmax, αποτύπωμα)."""
    s = d.poly.representative_point()
    pano = [(zmin, zmax) for zmin, zmax, g in plakes if g.covers(s)]
    dapeda = [zmax for _, zmax in pano if abs(zmax - z_orofou) <= ANOXI_DAPEDOU]
    d.dapedo = max(dapeda) if dapeda else z_orofou
    orio = None if z_epomenou is None else z_epomenou + ANOXI_DAPEDOU
    orofes = [zmin for zmin, _ in pano if zmin > d.dapedo + ELAX_YPSOS and (orio is None or zmin <= orio)]
    if orofes:
        d.orofi, d.pigi_ypsous = min(orofes), "πλάκα"
    elif z_epomenou is not None:
        d.orofi, d.pigi_ypsous = z_epomenou, "στάθμη επόμενου ορόφου"
    else:
        d.orofi, d.pigi_ypsous = d.dapedo + 3.0, "χωρίς πλάκα από πάνω (3,00 m)"
