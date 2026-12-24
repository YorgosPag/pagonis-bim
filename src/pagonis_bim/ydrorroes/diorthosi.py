# mypy: disallow-untyped-calls=False
"""ΔΙΚ-01: υδρορροές κάτω από εξώστες, διόρθωση σε ΑΝΤΙΓΡΑΦΟ του IFC με εντολές ``ifcopenshell.api`` (όπως το Bonsai).

Η μετατροπή από το C4D γράφει κάθε κομμάτι υδρορροής ως συμπαγές κουτί (``IfcPipeSegment`` RIGIDSEGMENT, π.χ. 12×6)
και τη σχάρα ως ``IfcWasteTerminal``, χωρίς εξαρτήματα, θύρες και σύστημα (εισιτήριο #85). Εδώ, για κάθε **αλυσίδα**
κουτιών που ακουμπούν (ανοχή 1 εκ.) και καταλήγει σε κατακόρυφη υδρορροή:

* **Σχάρα:** η πλησιέστερη ``IfcWasteTerminal`` πάνω από την αρχή της αλυσίδας (σε κάτοψη ≤ 10 εκ. από τον άξονα).
  Αν η αλυσίδα αρχίζει με οριζόντιο κομμάτι, μπαίνει νέο κατακόρυφο κομμάτι (κάθοδος) από τη σχάρα ως τον άξονά του·
  αν αρχίζει με κατακόρυφο, αυτό μακραίνει ως τη σχάρα. Η πλάκα που διαπερνά παίρνει ``IfcOpeningElement`` (OPENING)
  με ``IfcRelVoidsElement``, διατομή σωλήνα + 1 εκ. (Εγχειρίδιο κτιρίου).
* **Κλίση:** κάθε οριζόντιο κομμάτι πέφτει προς την κατακόρυφη τουλάχιστον κατά το ελάχιστο (προεπιλογή 2 %, Κ-105)·
  το ανάντη άκρο μένει στη θέση του (κάτω από την πλάκα), χαμηλώνει το κατάντη και μαζί η κορυφή της κατακόρυφης.
* **Γωνίες:** σε κάθε αλλαγή διεύθυνσης ``IfcPipeFitting`` BEND με μούφες: εξωτερική διατομή μεγαλύτερη από τον
  σωλήνα κατά το πάχος μούφας ανά πλευρά, και οι σωλήνες μπαίνουν μέσα κατά το βάθος εισχώρησης.
* **Θύρες και σύστημα:** ``IfcDistributionPort`` (``IfcRelNests``) σε κάθε στοιχείο, ``IfcRelConnectsPorts`` κατά
  τη ροή (σχάρα → … → έξοδος) και ``IfcDistributionSystem`` STORMWATER, όπως Revit MEP / Bonsai.

Τα κουτιά ξαναγράφονται παραμετρικά (``IfcExtrudedAreaSolid`` με ``IfcRectangleProfileDef``, τοπικός άξονας z κατά
τη ροή), όπως τα σωληνωτά στοιχεία του Bonsai. Ό,τι δεν είναι καθαρή αλυσίδα (διακλάδωση, λοξό, όχι κουτί, συνεχόμενα
κομμάτια χωρίς αλλαγή διεύθυνσης, ήδη με θύρες) δεν αγγίζεται· γράφεται στην αναφορά με την αιτία. Ντετερμινιστικό:
GlobalId από το αρχικό στοιχείο / το sha256 της εισόδου, σταθερή ώρα στην κεφαλίδα.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.feature
import ifcopenshell.api.geometry
import ifcopenshell.api.material
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.system
import ifcopenshell.util.element
import ifcopenshell.util.placement
import ifcopenshell.util.system
import ifcopenshell.util.unit as uun
import numpy as np
from numpy.typing import NDArray

from ..plegma import plegmata as plegmata_ifc
from ..toixoi.xorismos import Apotelesma, _guid, _sha

PROSARMOGEAS = "pagonis_bim.ydrorroes 1.0"

ELAXISTI_KLISI = 0.02  # Κ-105 σημ. 1 (2 % στη μελέτη)
PIGI_KLISIS = (
    "Κ-105 σημ. 1 (κλίσεις απορροής: 2 % στη μελέτη, ποτέ κάτω από 1:80)· EN 12056-3 / κατασκευαστές ≥ 1 % για "
    "οριζόντιους σωλήνες ομβρίων (#85). Εγγραφή μητρώου ειδικά για σωλήνες: εκκρεμεί (ΠΗΓ-01, #87)"
)
PERITHORIO_ANOIGMATOS = 0.01  # άνοιγμα πλάκας = διατομή + 1 εκ. (Εγχειρίδιο κτιρίου, #85 σχόλιο 20/12)
VATHOS_EISXORISIS = 0.05  # τυπικό βάθος μούφας υδρορροής PVC-U (καταλόγου· εγγραφή μητρώου εκκρεμεί, #87)
PAXOS_MOUFAS = 0.004  # ανά πλευρά (καταλόγου· εγγραφή μητρώου εκκρεμεί, #87)
PIGI_MOUFAS = "EN 12200-1 / EN 12056-3· τυπικές τιμές καταλόγου (Wavin, Polypipe)· εγγραφή μητρώου εκκρεμεί (#87)"

ANOXI_EPAFIS = 0.01  # στοιχεία που ακουμπούν (#85 βήμα 2)
ANOXI_SXARAS = 0.10  # σχάρα πάνω από τον άξονα, σε κάτοψη
_KATAKORYFO = 0.995  # |συνημίτονο| με τον z
_ORIZONTIO = 0.10  # |z| του άξονα (ως ~6°)
_KOUTI = 0.03  # σχετική διαφορά όγκου από ορθογώνιο κουτί
_KYLINDROS = 0.03  # σχετική διαφορά όγκου από κύλινδρο (τεσσελωμένη κυκλική διατομή IFC, #379)
_PARALLHLA = math.cos(math.radians(5.0))
_EZ = np.array([0.0, 0.0, 1.0])


@dataclass
class Tmima:
    """Κομμάτι σωλήνα σε συντεταγμένες κόσμου (μέτρα): άξονας αρχή → τέλος κατά τη ροή, διατομή b (κατά w) × h.

    Για κυκλική διατομή (``kykliko``), ``b == h == διάμετρος``· βλ. ``_analysi``.
    """

    stoixeio: Any  # None ως τη δημιουργία (νέα κάθοδος)
    arxi: NDArray[np.float64]
    telos: NDArray[np.float64]
    w: NDArray[np.float64]
    b: float
    h: float
    katakoryfo: bool
    neo: bool = False
    prin: dict[str, Any] = field(default_factory=dict)
    kykliko: bool = False

    @property
    def u(self) -> NDArray[np.float64]:
        d = self.telos - self.arxi
        return np.asarray(d / np.linalg.norm(d), dtype=np.float64)

    @property
    def misos(self) -> float:
        return max(self.b, self.h) / 2.0


def _strogg(p: NDArray[np.float64] | list[float]) -> list[float]:
    return [round(float(x), 4) for x in p]


def _ogkos(v: NDArray[np.float64], t: NDArray[np.int64]) -> float:
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    return float(abs(np.einsum("ij,ij->i", a, np.cross(b, c)).sum()) / 6.0)


def kykliko_profil(e: Any) -> Any | None:
    """Το ``IfcCircleProfileDef`` (ή ``IfcCircleHollowProfileDef``) της εξώθησης σώματος του στοιχείου, αλλιώς
    ``None``. Από εδώ (από το IFC), όχι από τον όγκο, βγαίνει αν μια διατομή είναι κυκλική (#379)."""
    if e.Representation is None:
        return None
    for r in e.Representation.Representations:
        for it in r.Items:
            if it.is_a("IfcExtrudedAreaSolid") and it.SweptArea.is_a("IfcCircleProfileDef"):
                return it.SweptArea
    return None


def logos_koilou(profil: Any) -> float:
    """Λόγος εσωτερικής / εξωτερικής διαμέτρου: 0 για συμπαγές ``IfcCircleProfileDef``, (R − t) / R για κοίλο."""
    if profil.is_a("IfcCircleHollowProfileDef"):
        return max(0.0, 1.0 - float(profil.WallThickness) / float(profil.Radius))
    return 0.0


def _analysi(
    e: Any, v: NDArray[np.float64], t: NDArray[np.int64], *, kykliko: bool = False, koilo: float = 0.0
) -> Tmima | str:
    """Κουτί → άξονας και διατομή· αν ``kykliko`` (κυκλικό προφίλ στο IFC, ``kykliko_profil``, #379), κύλινδρος →
    άξονας και διάμετρος (``b == h``), με ``koilo`` τον λόγο ``logos_koilou`` (δακτύλιος)· αλλιώς η αιτία."""
    c = v.mean(axis=0)
    _, _, vt = np.linalg.svd(v - c, full_matrices=False)
    u = vt[0] / np.linalg.norm(vt[0])
    if abs(u[2]) >= _KATAKORYFO:
        u = _EZ.copy()
        xy = v[:, :2] - c[:2]
        _, _, vxy = np.linalg.svd(xy, full_matrices=False)
        w = np.array([vxy[0][0], vxy[0][1], 0.0])
        katakoryfo = True
    elif abs(u[2]) <= _ORIZONTIO:
        w = np.cross(_EZ, u)
        katakoryfo = False
    else:
        return "LOXO"
    w = w / np.linalg.norm(w)
    if w[0] < -1e-9 or (abs(w[0]) <= 1e-9 and w[1] < 0):
        w = -w
    n = np.cross(u, w)
    pu, pw, pn = (v - c) @ u, (v - c) @ w, (v - c) @ n
    L, b, h = float(np.ptp(pu)), float(np.ptp(pw)), float(np.ptp(pn))
    if min(L, b, h) <= 1e-4:
        return "OXI-KOUTI"
    ogkos = _ogkos(v, t)
    mesi = (
        c + u * float(pu.max() + pu.min()) / 2 + w * float(pw.max() + pw.min()) / 2 + n * float(pn.max() + pn.min()) / 2
    )
    if kykliko:
        d = (b + h) / 2
        ogkos_kylindrou = math.pi / 4 * d * d * L * (1.0 - koilo * koilo)
        if abs(ogkos - ogkos_kylindrou) <= _KYLINDROS * ogkos_kylindrou:
            return Tmima(e, mesi - u * L / 2, mesi + u * L / 2, w, d, d, katakoryfo, kykliko=True)
    elif abs(ogkos - L * b * h) <= _KOUTI * L * b * h:
        return Tmima(e, mesi - u * L / 2, mesi + u * L / 2, w, b, h, katakoryfo)
    return "OXI-KOUTI"


def _aggizoun(a: NDArray[np.float64], b: NDArray[np.float64]) -> bool:
    return bool(
        np.all(a.min(axis=0) - ANOXI_EPAFIS <= b.max(axis=0)) and np.all(b.min(axis=0) - ANOXI_EPAFIS <= a.max(axis=0))
    )


def _komvos(a: Tmima, b: Tmima) -> NDArray[np.float64]:
    """Το πλησιέστερο σημείο ανάμεσα στους δύο άξονες (μέσο)."""
    d1, d2, r = a.u, b.u, a.arxi - b.arxi
    aa, bb, cc, dd, ee = d1 @ d1, d1 @ d2, d2 @ d2, d1 @ r, d2 @ r
    den = aa * cc - bb * bb
    s = (bb * ee - cc * dd) / den
    tt = (aa * ee - bb * dd) / den
    return np.asarray((a.arxi + s * d1 + b.arxi + tt * d2) / 2, dtype=np.float64)


def _alysides(tmimata: list[Tmima], v: dict[int, NDArray[np.float64]]) -> list[list[Tmima] | tuple[str, list[Tmima]]]:
    """Συνεκτικά σύνολα κομματιών που ακουμπούν· διατεταγμένα κατά τη ροή ή (αιτία, κομμάτια)."""
    n = len(tmimata)
    geit: list[list[int]] = [[] for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if _aggizoun(v[tmimata[i].stoixeio.id()], v[tmimata[j].stoixeio.id()]):
                geit[i].append(j)
                geit[j].append(i)
    eidomena: set[int] = set()
    ap: list[list[Tmima] | tuple[str, list[Tmima]]] = []
    for i in range(n):
        if i in eidomena:
            continue
        omada, stoiva = [], [i]
        eidomena.add(i)
        while stoiva:
            k = stoiva.pop()
            omada.append(k)
            for j in geit[k]:
                if j not in eidomena:
                    eidomena.add(j)
                    stoiva.append(j)
        meli = [tmimata[k] for k in sorted(omada)]
        akra = [k for k in omada if len(geit[k]) <= 1]
        if any(len(geit[k]) > 2 for k in omada) or (len(akra) != 2 and len(omada) > 1):
            ap.append(("DIAKLADOSI", meli))
            continue
        if len(omada) == 1:
            seira = [omada[0]]
        else:
            # κατάντη άκρο: η κατακόρυφη με το χαμηλότερο σημείο
            akra.sort(key=lambda k: (not tmimata[k].katakoryfo, float(v[tmimata[k].stoixeio.id()][:, 2].min())))
            seira = [akra[0]]
            while len(seira) < len(omada):
                seira.append(next(j for j in geit[seira[-1]] if j not in seira))
            seira.reverse()
        al = [tmimata[k] for k in seira]
        if any(abs(float(al[k].u @ al[k + 1].u)) >= _PARALLHLA for k in range(len(al) - 1)):
            ap.append(("SYNEXOMENA", al))
            continue
        if any(_tafi(al[k - 1], al[k], al[k + 1]) for k in range(1, len(al) - 1)):
            ap.append(("DIAKLADOSI", al))
            continue
        if not al[-1].katakoryfo:
            ap.append(("XORIS-KATAKORYFI", al))
            continue
        _prosanatolismos(al)
        ap.append(al)
    return ap


def _tafi(a: Tmima, b: Tmima, c: Tmima) -> bool:
    """Δύο κομμάτια στο ίδιο άκρο του μεσαίου (σχήμα Τ): διακλάδωση, όχι αλυσίδα."""
    return bool(np.linalg.norm(_komvos(a, b) - _komvos(b, c)) < 2 * max(a.misos, b.misos, c.misos) + ANOXI_EPAFIS)


def _prosanatolismos(al: list[Tmima]) -> None:
    """Αρχή → τέλος κατά τη ροή (από τη σχάρα προς την έξοδο)."""
    if len(al) == 1:
        t = al[0]
        if t.arxi[2] < t.telos[2]:
            t.arxi, t.telos = t.telos, t.arxi
        return
    for k, t in enumerate(al):
        if k + 1 < len(al):
            j = _komvos(t, al[k + 1])
            if np.linalg.norm(t.arxi - j) < np.linalg.norm(t.telos - j):
                t.arxi, t.telos = t.telos, t.arxi
        else:
            j = _komvos(al[k - 1], t)
            if np.linalg.norm(t.telos - j) < np.linalg.norm(t.arxi - j):
                t.arxi, t.telos = t.telos, t.arxi


def _apostasi_kat(p: NDArray[np.float64], t: Tmima) -> tuple[float, float]:
    """(απόσταση σε κάτοψη από τον άξονα, θέση κατά μήκος σε κάτοψη) του p ως προς το κομμάτι."""
    if t.katakoryfo:
        return float(np.linalg.norm(p[:2] - t.arxi[:2])), 0.0
    d = t.telos[:2] - t.arxi[:2]
    L = float(np.linalg.norm(d))
    d = d / L
    r = p[:2] - t.arxi[:2]
    s = float(r @ d)
    return float(abs(r[0] * d[1] - r[1] * d[0])), s


def _vres_sxara(t: Tmima, sxares: list[tuple[Any, NDArray[np.float64]]], piasmenes: set[int]) -> Any | None:
    ypopsifies = []
    L = float(np.linalg.norm(t.telos[:2] - t.arxi[:2]))
    for s, v in sxares:
        if s.id() in piasmenes:
            continue
        kentro = (v.min(axis=0) + v.max(axis=0)) / 2
        apo, thesi = _apostasi_kat(kentro, t)
        z_kato = float(v[:, 2].min())
        if apo > ANOXI_SXARAS or z_kato < float(max(t.arxi[2], t.telos[2])) - ANOXI_EPAFIS:
            continue
        if not t.katakoryfo and not -ANOXI_SXARAS <= thesi <= L + ANOXI_SXARAS:
            continue
        ypopsifies.append((round(apo, 4), round(z_kato - float(t.arxi[2]), 4), str(s.GlobalId), s, v))
    if not ypopsifies:
        return None
    ypopsifies.sort(key=lambda x: x[:3])
    return ypopsifies[0][3], ypopsifies[0][4]


def _diatrisi(x: float, y: float, v: NDArray[np.float64], tri: NDArray[np.int64]) -> list[float]:
    """Τα z όπου η κατακόρυφη από το (x, y) τέμνει τα τρίγωνα."""
    a, b, c = v[tri[:, 0]], v[tri[:, 1]], v[tri[:, 2]]
    det = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
    ok = np.abs(det) > 1e-12
    with np.errstate(divide="ignore", invalid="ignore"):
        l1 = ((b[:, 1] - c[:, 1]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (y - c[:, 1])) / det
        l2 = ((c[:, 1] - a[:, 1]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (y - c[:, 1])) / det
        l3 = 1 - l1 - l2
        mesa = ok & (l1 >= -1e-9) & (l2 >= -1e-9) & (l3 >= -1e-9)
        z = l1 * a[:, 2] + l2 * b[:, 2] + l3 * c[:, 2]
    return sorted({round(float(q), 5) for q in z[mesa]})


# ---------------------------------------------------------------- γραφή IFC


class _Grafeas:
    def __init__(self, f: Any, plaisio: Any, klimaka: float) -> None:
        self.f, self.plaisio, self.k = f, plaisio, klimaka

    def _shmeio(self, p: NDArray[np.float64] | list[float]) -> Any:
        return self.f.create_entity("IfcCartesianPoint", Coordinates=[float(x) / self.k for x in p])

    def _dieuthynsi(self, d: NDArray[np.float64]) -> Any:
        return self.f.create_entity("IfcDirection", DirectionRatios=[float(x) for x in d])

    def stereo(
        self, arxi: NDArray[np.float64], u: NDArray[np.float64], w: NDArray[np.float64], b: float, h: float, L: float
    ) -> Any:
        """Ορθογώνια διατομή b (κατά w) × h, από την αρχή κατά u, μήκος L — σε συντεταγμένες χωρίς στροφή."""
        profil = self.f.create_entity("IfcRectangleProfileDef", ProfileType="AREA", XDim=b / self.k, YDim=h / self.k)
        thesi = self.f.create_entity(
            "IfcAxis2Placement3D",
            Location=self._shmeio(arxi),
            Axis=self._dieuthynsi(u),
            RefDirection=self._dieuthynsi(w),
        )
        return self.f.create_entity(
            "IfcExtrudedAreaSolid",
            SweptArea=profil,
            Position=thesi,
            ExtrudedDirection=self._dieuthynsi(_EZ),
            Depth=L / self.k,
        )

    def soma(self, stoixeio: Any, arxi: NDArray[np.float64], stereoi: list[Any]) -> None:
        """Νέο Body (SweptSolid) και θέση με άξονες κόσμου στο σημείο αρχή· το παλιό Body αφαιρείται."""
        if stoixeio.Representation is not None:
            for rep in list(stoixeio.Representation.Representations):
                if rep.RepresentationIdentifier == "Body":
                    ifcopenshell.api.geometry.unassign_representation(self.f, product=stoixeio, representation=rep)
                    ifcopenshell.api.geometry.remove_representation(self.f, representation=rep)
        m = np.eye(4)
        m[:3, 3] = arxi
        ifcopenshell.api.geometry.edit_object_placement(self.f, product=stoixeio, matrix=m, is_si=True)
        rep = self.f.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=self.plaisio,
            RepresentationIdentifier="Body",
            RepresentationType="SweptSolid",
            Items=stereoi,
        )
        ifcopenshell.api.geometry.assign_representation(self.f, product=stoixeio, representation=rep)

    def thyra(self, stoixeio: Any, p: NDArray[np.float64], roi: str) -> Any:
        """``IfcDistributionPort`` στο σημείο p (κόσμος), σχετικά με τη θέση του στοιχείου."""
        thyra = ifcopenshell.api.system.add_port(self.f, element=stoixeio)
        thyra.FlowDirection = roi
        thyra.PredefinedType = "PIPE"
        thyra.SystemType = "STORMWATER"
        m = ifcopenshell.util.placement.get_local_placement(stoixeio.ObjectPlacement)
        topiko = np.linalg.inv(m) @ np.append(np.asarray(p) / self.k, 1.0)
        thyra.ObjectPlacement = self.f.create_entity(
            "IfcLocalPlacement",
            PlacementRelTo=stoixeio.ObjectPlacement,
            RelativePlacement=self.f.create_entity(
                "IfcAxis2Placement3D",
                Location=self.f.create_entity("IfcCartesianPoint", Coordinates=[float(x) for x in topiko[:3]]),
            ),
        )
        return thyra


def _gonia_monadas(f: Any) -> float:
    """Συντελεστής από μοίρες στη μονάδα γωνίας του έργου."""
    monada = uun.get_project_unit(f, "PLANEANGLEUNIT")
    if monada is not None and monada.is_a("IfcConversionBasedUnit") and "DEGREE" in str(monada.Name).upper():
        return 1.0
    return math.pi / 180.0


def _neo_tmima(f: Any, pigi: Tmima, kathodos: Tmima) -> None:
    """Το νέο κατακόρυφο κομμάτι (κάθοδος) με όνομα, τύπο, όροφο και υλικό από το οριζόντιο."""
    ne = ifcopenshell.api.root.create_entity(f, ifc_class="IfcPipeSegment", predefined_type="RIGIDSEGMENT")
    ne.GlobalId = _guid(pigi.stoixeio.GlobalId, "ydr/kathodos")
    ne.Name = f"{pigi.stoixeio.Name or 'ΥΔΡΟΡΡΟΗ'}_ΚΑΘΟΔΟΣ"
    ne.ObjectType = pigi.stoixeio.ObjectType
    ne.Description = "ΔΙΚ-01: κάθοδος από τη σχάρα μέσα από την πλάκα"
    orofos = ifcopenshell.util.element.get_container(pigi.stoixeio)
    if orofos is not None:
        ifcopenshell.api.spatial.assign_container(f, products=[ne], relating_structure=orofos)
    yliko = ifcopenshell.util.element.get_material(pigi.stoixeio, should_skip_usage=True)
    if yliko is not None and yliko.is_a("IfcMaterial"):
        ifcopenshell.api.material.assign_material(f, products=[ne], type="IfcMaterial", material=yliko)
    kathodos.stoixeio = ne


def _geometria(
    al: list[Tmima], sxares: list[tuple[Any, NDArray[np.float64]]], piasmenes: set[int], klisi: float
) -> tuple[Any, float]:
    """Σχάρα (κάθοδος / επέκταση) και κλίση, μόνο στη γεωμετρία· κανένα IFC ακόμη. Επιστρέφει (σχάρα, z σχάρας)."""
    proti = al[0]
    sxara, z_sxaras = None, math.nan
    vrethike = _vres_sxara(proti, sxares, piasmenes)
    if vrethike is not None:
        sxara, vs = vrethike
        kentro = (vs.min(axis=0) + vs.max(axis=0)) / 2
        z_sxaras = float(vs[:, 2].min())
        if proti.katakoryfo:
            proti.arxi = np.array([proti.arxi[0], proti.arxi[1], z_sxaras])
        else:
            d = proti.telos - proti.arxi
            s = float((kentro[:2] - proti.arxi[:2]) @ d[:2]) / float(d[:2] @ d[:2])
            simeio = proti.arxi + s * d
            proti.arxi = simeio
            kathodos = Tmima(
                None,
                np.array([simeio[0], simeio[1], z_sxaras]),
                simeio.copy(),
                proti.w,
                proti.b,
                proti.h,
                True,
                neo=True,
            )
            al.insert(0, kathodos)
    # κλίση: το ανάντη άκρο κάθε οριζόντιου μένει, χαμηλώνει το κατάντη και μαζί η αρχή του επόμενου
    for k, t in enumerate(al):
        if k > 0 and (t.katakoryfo or not al[k - 1].katakoryfo):
            t.arxi = np.array([t.arxi[0], t.arxi[1], al[k - 1].telos[2]])
        if not t.katakoryfo:
            L = float(np.linalg.norm(t.telos[:2] - t.arxi[:2]))
            ptosi = max(float(t.arxi[2] - t.telos[2]), klisi * L)
            t.telos = np.array([t.telos[0], t.telos[1], t.arxi[2] - ptosi])
    if al[-1].arxi[2] - al[-1].telos[2] <= 2 * max(al[-1].b, al[-1].h):
        raise _Parakampsi("KONTI-KATAKORYFI")
    return sxara, z_sxaras


def _diorthose_alysida(
    f: Any,
    gr: _Grafeas,
    al: list[Tmima],
    sxares: list[tuple[Any, NDArray[np.float64]]],
    plakes: list[tuple[Any, NDArray[np.float64], NDArray[np.int64]]],
    piasmenes: set[int],
    klisi: float,
    perithorio: float,
    systima: Any,
) -> dict[str, Any]:
    for t in al:
        t.prin = {
            "arxi": _strogg(t.arxi),
            "telos": _strogg(t.telos),
            "mikos": round(float(np.linalg.norm(t.telos - t.arxi)), 4),
        }
    eggrafi: dict[str, Any] = {"tmimata": [], "gonies": [], "anoigmata": []}
    proti = al[0]
    sxara, z_sxaras = _geometria(al, sxares, piasmenes, klisi)
    if sxara is not None:
        piasmenes.add(sxara.id())
    if al[0].stoixeio is None:
        _neo_tmima(f, proti, al[0])

    # 1. διέλευση από πλάκα: άνοιγμα διατομή + περιθώριο
    if sxara is not None:
        k0 = al[0]
        z_kato = float(min(k0.arxi[2], k0.telos[2]))
        for plaka, pv, pt in plakes:
            z = _diatrisi(float(k0.arxi[0]), float(k0.arxi[1]), pv, pt)
            if not any(z_kato - ANOXI_EPAFIS <= q <= z_sxaras + ANOXI_EPAFIS for q in z):
                continue
            z0, z1 = min(z), max(z)
            anoigma = ifcopenshell.api.root.create_entity(f, ifc_class="IfcOpeningElement", predefined_type="OPENING")
            anoigma.GlobalId = _guid(plaka.GlobalId, f"ydr/anoigma/{proti.stoixeio.GlobalId}")
            anoigma.Name = "ΔΙΚ-01 διέλευση υδρορροής"
            vasi = np.array([k0.arxi[0], k0.arxi[1], z0 - 0.01])
            b, h = k0.b + perithorio, k0.h + perithorio
            gr.soma(anoigma, vasi, [gr.stereo(np.zeros(3), _EZ, k0.w, b, h, z1 - z0 + 0.02)])
            ifcopenshell.api.feature.add_feature(f, feature=anoigma, element=plaka)
            eggrafi["anoigmata"].append(
                {
                    "plaka": plaka.GlobalId,
                    "global_id": anoigma.GlobalId,
                    "diastaseis_m": [round(b, 4), round(h, 4)],
                    "z_m": [round(z0, 4), round(z1, 4)],
                }
            )

    # 2. κόμβοι και γωνίες με μούφες
    komvoi = [_komvos(al[k], al[k + 1]) for k in range(len(al) - 1)]
    for k, j in enumerate(komvoi):
        al[k].telos = j.copy()
        al[k + 1].arxi = j.copy()
    orofos = ifcopenshell.util.element.get_container(al[-1].stoixeio)
    t2 = 2 * PAXOS_MOUFAS
    gonies: list[tuple[Any, NDArray[np.float64]]] = []
    for k, j in enumerate(komvoi):
        a, b_ = al[k], al[k + 1]
        s = max(a.misos, b_.misos)
        ua, ub = a.u, b_.u
        gonia = ifcopenshell.api.root.create_entity(f, ifc_class="IfcPipeFitting", predefined_type="BEND")
        gonia.GlobalId = _guid(a.stoixeio.GlobalId, f"ydr/gonia/{b_.stoixeio.GlobalId}")
        gonia.Name = f"{a.stoixeio.Name or 'ΥΔΡΟΡΡΟΗ'}_ΓΩΝΙΑ"
        if orofos is not None:
            ifcopenshell.api.spatial.assign_container(f, products=[gonia], relating_structure=orofos)
        mikos_poda = 2 * s + VATHOS_EISXORISIS + PAXOS_MOUFAS
        gr.soma(
            gonia,
            j,
            [
                gr.stereo(-ua * (s + VATHOS_EISXORISIS), ua, a.w, a.b + t2, a.h + t2, mikos_poda),
                gr.stereo(-ub * (s + PAXOS_MOUFAS), ub, b_.w, b_.b + t2, b_.h + t2, mikos_poda),
            ],
        )
        moires = round(math.degrees(math.acos(max(-1.0, min(1.0, float(ua @ ub))))), 2)
        pset = ifcopenshell.api.pset.add_pset(f, product=gonia, name="Pset_PipeFittingTypeBend")
        ifcopenshell.api.pset.edit_pset(f, pset=pset, properties={"BendAngle": moires * _gonia_monadas(f)})
        pset = ifcopenshell.api.pset.add_pset(f, product=gonia, name="PagonisBIM_Moufa")
        ifcopenshell.api.pset.edit_pset(
            f,
            pset=pset,
            properties={"VathosEisxorisis": VATHOS_EISXORISIS, "PaxosMoufas": PAXOS_MOUFAS, "Pigi": PIGI_MOUFAS},
        )
        gonies.append((gonia, j))
        eggrafi["gonies"].append(
            {
                "global_id": gonia.GlobalId,
                "thesi_m": _strogg(j),
                "gonia_moires": moires,
                "anamesa": [a.stoixeio.GlobalId, b_.stoixeio.GlobalId],
                "exoteriki_diatomi_m": [round(a.b + t2, 4), round(a.h + t2, 4)],
                "vathos_eisxorisis_m": VATHOS_EISXORISIS,
            }
        )

    # 3. σωλήνες ξανά, παραμετρικά: σταματούν μισή διατομή πριν από τον κόμβο, άρα μπαίνουν στη μούφα κατά το βάθος
    for k, t in enumerate(al):
        a0 = t.arxi + (t.u * max(t.misos, al[k - 1].misos) if k > 0 else 0.0)
        a1 = t.telos - (t.u * max(t.misos, al[k + 1].misos) if k + 1 < len(al) else 0.0)
        gr.soma(t.stoixeio, a0, [gr.stereo(np.zeros(3), t.u, t.w, t.b, t.h, float(np.linalg.norm(a1 - a0)))])
        meta: dict[str, Any] = {
            "arxi": _strogg(t.arxi),
            "telos": _strogg(t.telos),
            "mikos": round(float(np.linalg.norm(t.telos - t.arxi)), 4),
        }
        if not t.katakoryfo:
            k_meta = float(t.arxi[2] - t.telos[2]) / float(np.linalg.norm(t.telos[:2] - t.arxi[:2]))
            meta["klisi_pct"] = round(100 * k_meta, 3)
            if t.prin:
                dxp = float(np.linalg.norm(np.asarray(t.prin["telos"][:2]) - np.asarray(t.prin["arxi"][:2])))
                t.prin["klisi_pct"] = round(100 * (t.prin["arxi"][2] - t.prin["telos"][2]) / dxp, 3)
            pset = ifcopenshell.api.pset.add_pset(f, product=t.stoixeio, name="Pset_PipeSegmentOccurrence")
            ifcopenshell.api.pset.edit_pset(f, pset=pset, properties={"Gradient": round(k_meta, 5)})
            pset = ifcopenshell.api.pset.add_pset(f, product=t.stoixeio, name="PagonisBIM_Klisi")
            ifcopenshell.api.pset.edit_pset(f, pset=pset, properties={"ElaxistiKlisi": klisi, "Pigi": PIGI_KLISIS})
        eggrafi["tmimata"].append(
            {
                "global_id": t.stoixeio.GlobalId,
                "onoma": t.stoixeio.Name,
                "eidos": "katakoryfo" if t.katakoryfo else "orizontio",
                "neo": t.neo,
                "diatomi_m": [round(t.b, 4), round(t.h, 4)],
                "prin": None if t.neo else t.prin,
                "meta": meta,
            }
        )

    # 4. θύρες κατά τη ροή (σχάρα → σωλήνες / γωνίες → έξοδος) και σύστημα όμβριων
    seira: list[tuple[Any, NDArray[np.float64], NDArray[np.float64]]] = []
    if sxara is not None:
        seira.append((sxara, al[0].arxi, al[0].arxi))
    for k, t in enumerate(al):
        seira.append((t.stoixeio, t.arxi, t.telos))
        if k < len(gonies):
            seira.append((gonies[k][0], gonies[k][1], gonies[k][1]))
    proigoumeni = None
    thyres = 0
    for k, (e, eis, ex) in enumerate(seira):
        if k > 0 or sxara is None:
            eisodos = gr.thyra(e, eis, "SINK")
            thyres += 1
            if proigoumeni is not None:
                ifcopenshell.api.system.connect_port(f, port1=proigoumeni, port2=eisodos, direction="SOURCE")
        proigoumeni = gr.thyra(e, ex, "SOURCE")
        thyres += 1
    ifcopenshell.api.system.assign_system(f, products=[e for e, _, _ in seira], system=systima)
    eggrafi["sxara"] = None if sxara is None else sxara.GlobalId
    eggrafi["thyres"] = thyres
    eggrafi["syndeseis"] = len(seira) - 1
    eggrafi["exodos_m"] = _strogg(al[-1].telos)
    return eggrafi


class _Parakampsi(Exception):
    pass


def diorthosi(
    eisodos: Path, exodos: Path, klisi: float = ELAXISTI_KLISI, perithorio: float = PERITHORIO_ANOIGMATOS
) -> Apotelesma:
    """Γράφει νέο IFC με διορθωμένες υδρορροές· η είσοδος δεν αλλάζει."""
    if exodos.resolve() == eisodos.resolve():
        raise ValueError("η έξοδος πρέπει να είναι άλλο αρχείο από την είσοδο")
    if not 0 < klisi < 0.2:
        raise ValueError(f"κλίση εκτός ορίων (0–20 %): {klisi}")
    sha = _sha(eisodos)
    f = ifcopenshell.open(str(eisodos))
    megisto_prin = max((e.id() for e in f), default=0)
    klimaka = float(uun.calculate_unit_scale(f))

    sola: list[Any] = sorted(f.by_type("IfcPipeSegment"), key=lambda e: str(e.GlobalId))
    sxares_ifc: list[Any] = sorted(f.by_type("IfcWasteTerminal"), key=lambda e: str(e.GlobalId))
    plakes_ifc: list[Any] = sorted(f.by_type("IfcSlab"), key=lambda e: str(e.GlobalId))
    pl = plegmata_ifc(f, [*sola, *sxares_ifc, *plakes_ifc])

    anafora: dict[str, Any] = {
        "prosarmogeas": PROSARMOGEAS,
        "eisodos": {"arxeio": eisodos.name, "sha256": sha},
        "parametroi": {
            "elaxisti_klisi": klisi,
            "pigi_klisis": PIGI_KLISIS,
            "perithorio_anoigmatos_m": perithorio,
            "vathos_eisxorisis_m": VATHOS_EISXORISIS,
            "paxos_moufas_m": PAXOS_MOUFAS,
            "pigi_moufas": PIGI_MOUFAS,
        },
        "alysides": [],
        "parakampsi": [],
    }

    tmimata: list[Tmima] = []
    for e in sola:
        if e.id() not in pl:
            anafora["parakampsi"].append({"global_id": e.GlobalId, "onoma": e.Name, "aitia": "XORIS-GEOMETRIA"})
            continue
        if ifcopenshell.util.system.get_ports(e):
            anafora["parakampsi"].append({"global_id": e.GlobalId, "onoma": e.Name, "aitia": "HDH-SYNDEDEMENO"})
            continue
        if any(i.is_a("IfcMappedItem") for r in e.Representation.Representations for i in r.Items):
            anafora["parakampsi"].append({"global_id": e.GlobalId, "onoma": e.Name, "aitia": "MAPPED"})
            continue
        if kykliko_profil(e) is not None:  # μόνο κουτιά (παλιά μοντέλα C4D)· τα κυκλικά μένουν ως έχουν (#379)
            anafora["parakampsi"].append({"global_id": e.GlobalId, "onoma": e.Name, "aitia": "KYKLIKI-DIATOMI"})
            continue
        a = _analysi(e, *pl[e.id()])
        if isinstance(a, str):
            anafora["parakampsi"].append({"global_id": e.GlobalId, "onoma": e.Name, "aitia": a})
            continue
        tmimata.append(a)

    korifes = {e: v for e, (v, _) in pl.items()}
    sxares = [(s, pl[s.id()][0]) for s in sxares_ifc if s.id() in pl]
    plakes = [(p, *pl[p.id()]) for p in plakes_ifc if p.id() in pl]
    plaisio = next(
        (
            c
            for c in f.by_type("IfcGeometricRepresentationSubContext")
            if c.ContextIdentifier == "Body" and c.TargetView == "MODEL_VIEW"
        ),
        None,
    ) or next(c for c in f.by_type("IfcGeometricRepresentationContext") if c.ContextType == "Model")
    gr = _Grafeas(f, plaisio, klimaka)

    systima = next((s for s in f.by_type("IfcDistributionSystem") if s.PredefinedType == "STORMWATER"), None)
    piasmenes: set[int] = set()
    for al in _alysides(tmimata, korifes):
        if isinstance(al, tuple):
            aitia, meli = al
            for t in meli:
                anafora["parakampsi"].append(
                    {"global_id": t.stoixeio.GlobalId, "onoma": t.stoixeio.Name, "aitia": aitia}
                )
            continue
        if systima is None:
            systima = ifcopenshell.api.system.add_system(f, ifc_class="IfcDistributionSystem")
            systima.PredefinedType = "STORMWATER"
            systima.Name = "Όμβρια"
            systima.GlobalId = _guid(sha, "ydr/systima")
        try:
            anafora["alysides"].append(
                _diorthose_alysida(f, gr, al, sxares, plakes, piasmenes, klisi, perithorio, systima)
            )
        except _Parakampsi as ex:  # κατακόρυφη πολύ κοντή μετά την κλίση: τίποτα δεν γράφτηκε ακόμη
            for t in (t for t in al if t.stoixeio is not None):
                anafora["parakampsi"].append(
                    {"global_id": t.stoixeio.GlobalId, "onoma": t.stoixeio.Name, "aitia": str(ex)}
                )

    # ντετερμινιστικά GlobalId για ό,τι νέο έφτιαξαν οι εντολές του api (θύρες, σχέσεις)
    xrisimopoiimena = {str(e.GlobalId) for e in f.by_type("IfcRoot") if e.id() <= megisto_prin}
    for e in sorted((e for e in f.by_type("IfcRoot") if e.id() > megisto_prin), key=lambda e: e.id()):
        if str(e.GlobalId) in xrisimopoiimena or not _orismeno(e):
            e.GlobalId = _guid(sha, f"ydr/{e.is_a()}/{e.id() - megisto_prin}")
        xrisimopoiimena.add(str(e.GlobalId))

    _taxinomise_synola(f, megisto_prin)

    anafora["synolo"] = {
        "alysides": len(anafora["alysides"]),
        "gonies": sum(len(a["gonies"]) for a in anafora["alysides"]),
        "anoigmata": sum(len(a["anoigmata"]) for a in anafora["alysides"]),
        "nea_tmimata": sum(1 for a in anafora["alysides"] for t in a["tmimata"] if t["neo"]),
        "thyres": sum(a["thyres"] for a in anafora["alysides"]),
        "syndeseis": sum(a["syndeseis"] for a in anafora["alysides"]),
        "sxares_asyndetes": sorted(str(s.GlobalId) for s in sxares_ifc if s.id() not in piasmenes),
        "parakampsi": len(anafora["parakampsi"]),
    }
    f.header.file_name.time_stamp = "2000-01-01T00:00:00"
    exodos.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(exodos))
    anafora["exodos"] = {"arxeio": exodos.name, "sha256": _sha(exodos)}
    return Apotelesma(exodos, anafora)


_SYNOLA = {
    "IfcRelContainedInSpatialStructure": "RelatedElements",
    "IfcRelAssignsToGroup": "RelatedObjects",
    "IfcRelAssociatesMaterial": "RelatedObjects",
    "IfcRelDefinesByProperties": "RelatedObjects",
    "IfcRelAggregates": "RelatedObjects",
    # LIST στο IFC, αλλά για τις θύρες (IfcDistributionPort) η σειρά δεν έχει νόημα· το api τις φωλιάζει με
    # σειρά που αλλάζει από τρέξιμο σε τρέξιμο (φάνηκε στο CI των Windows)
    "IfcRelNests": "RelatedObjects",
}


def _taxinomise_synola(f: Any, megisto_prin: int) -> None:
    """Τα SET του IFC δεν έχουν σειρά, αλλά οι εντολές του api τα γράφουν με τυχαία· όσα πήραν νέο στοιχείο
    ταξινομούνται κατά αριθμό, ώστε το αρχείο να βγαίνει ίδιο byte προς byte."""
    for klasi, pedio in _SYNOLA.items():
        for r in f.by_type(klasi):
            meli = getattr(r, pedio)
            if meli and any(m.id() > megisto_prin for m in meli):
                setattr(r, pedio, sorted(meli, key=lambda m: m.id()))


_ORISMENA = ("IfcPipeSegment", "IfcPipeFitting", "IfcOpeningElement", "IfcDistributionSystem")


def _orismeno(e: Any) -> bool:
    """Στοιχεία που πήραν ήδη GlobalId από τον κώδικα (σταθερό κλειδί)· τα υπόλοιπα παίρνουν από τη σειρά."""
    return bool(e.is_a() in _ORISMENA)
