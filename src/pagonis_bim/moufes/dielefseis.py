# mypy: disallow-untyped-calls=False
"""ΜΟΥΦ-01 «ΠΡΙΝ»: κάθε διέλευση σωλήνα / υδρορροής από πλάκα, τοίχο, δοκό ή κολόνα, σε κομμάτια — μόνο ανάγνωση.

Συμπληρώνει το ``moufes-elegxos`` για μοντέλα όπου ένα ``IfcPipeSegment`` είναι ένωση από ευθύγραμμα κουτιά
(κατακόρυφη + οριζόντια «καμπύλη» στο ίδιο στοιχείο) και οι οπές υπάρχουν μόνο στη γεωμετρία της πλάκας, χωρίς
``IfcOpeningElement`` (#249, #85, #84). Κάθε στοιχείο χωρίζεται σε κομμάτια· για κάθε κομμάτι:

* άξονας, μισό πλάτος σε κάθε διεύθυνση της διατομής (όχι η μεγαλύτερη διάσταση και στις δύο), κλίση, φορά·
* κάθε φορέας που διασχίζει, με είδος ``OPI_IFC`` / ``OPI_GEOMETRIA`` / ``XORIS_OPI`` / ``FEROUSA``, μούφα,
  πλησιέστερη δοκό / κολόνα και απόστασή της, όροφο.

Ευρήματα (οι κωδικοί ΜΟΥΦ-Ε01…Ε07 με το ίδιο νόημα όπως στο ``moufes-elegxos``):

* ``ΜΟΥΦ-Ε01`` (σφάλμα): το κομμάτι περνά μέσα από πλάκα / τοίχο χωρίς οπή (σύγκρουση).
* ``ΜΟΥΦ-Ε02`` (σφάλμα, **φέρων οργανισμός → μόνο στον Γιώργο**): κομμάτι μέσα σε δοκό ή κολόνα.
* ``ΜΟΥΦ-Ε03`` (προειδοποίηση): διέλευση πιο κοντά από το όριο στην ακμή δοκού / κολόνας.
* ``ΜΟΥΦ-Ε04`` (προειδοποίηση): ``IfcOpeningElement`` χωρίς σωλήνα ή χωρίς ``IfcRelVoidsElement``.
* ``ΜΟΥΦ-Ε05`` (σφάλμα): διέλευση από οπή χωρίς μούφα διέλευσης.
* ``ΜΟΥΦ-Ε06`` (σφάλμα): στοιχείο σωλήνα χωρίς θύρες ή με ασύνδετη θύρα.
* ``ΜΟΥΦ-Ε07`` (σφάλμα): αλλαγή διεύθυνσης χωρίς ``IfcPipeFitting`` (και καμπύλη μέσα στο ίδιο στοιχείο).
* ``ΜΟΥΦ-Ε08`` (προειδοποίηση): οπή μόνο στη γεωμετρία του φορέα, χωρίς ``IfcOpeningElement`` / ``IfcRelVoidsElement``.
* ``ΜΟΥΦ-Ε09`` (σφάλμα, #85): σχάρα / σιφώνι (``IfcWasteTerminal``) που δεν συνδέεται με θύρες σε υδρορροή.
* ``ΜΟΥΦ-Ε-ΚΛΙΣΗ`` / ``-ΜΗΔΕΝ`` / ``-ΑΝΤΙΡΡΟΗ`` (σφάλμα): κλίση μη κατακόρυφου κομματιού· η φορά βγαίνει από τη
  γεωμετρία (το άκρο που ακουμπά κατακόρυφη υδρορροή πρέπει να είναι το χαμηλότερο).

Η είσοδος μόνο διαβάζεται. Έξοδος: JSON (σχήμα ``moufes_dielefseis.schema.json``), Markdown, .sha256 και μία
εικόνα PNG ανά όροφο με τα ευρήματα αριθμημένα όπως στον πίνακα.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element
import ifcopenshell.util.system
import ifcopenshell.util.unit as uun
import jsonschema
import numpy as np
from numpy.typing import NDArray
from shapely.geometry import Polygon
from shapely.geometry import box as orthogonio

from ..plegma import plegmata as plegmata_ifc
from ..symfiliosi.eikona import KOKKINO, MAVRO, MPLE, Kamvas
from ..ydrorroes.diorthosi import ELAXISTI_KLISI, PIGI_KLISIS
from .elegxos import (
    _KLASEIS_FEROUSAS,
    _KLASEIS_PLAKAS_TOIXOU,
    _anoigei,
    _apostasi_koution,
    _asyndeti,
    _gonea_anoigmatos,
    _md,
    _pyrasfaleia,
    _r,
    _systima,
    _theseis_thyron,
    _tomi_tmimatos,
    einai_moufa,
    parametroi_arxeiou,
)

PROSARMOGEAS = "pagonis_bim.moufes.dielefseis 1.0"
ARXEIO = "moufes_dielefseis.json"
ARXEIO_MD = "moufes_dielefseis.md"
SXHMA = "moufes_dielefseis.schema.json"
_KATAKORYFO = 0.99
_ESOXI = 0.001  # οι γραμμές μέσα στη διατομή μπαίνουν 1 χιλ. προς τα μέσα
_LOXI = np.array([0.5773, 0.5779, 0.5767])  # διεύθυνση ακτίνας «μέσα / έξω» που δεν πέφτει πάνω σε ακμές κουτιών
_GKRI_PLAKAS = (226, 226, 226)
_GKRI_TOIXOU = (185, 185, 185)
_GKRI_FEROUSAS = (120, 120, 120)

KODIKOI = {
    "ΜΟΥΦ-Ε01": ("sfalma", "σωλήνας μέσα από πλάκα / τοίχο χωρίς οπή"),
    "ΜΟΥΦ-Ε02": ("sfalma", "σωλήνας μέσα σε δοκό / κολόνα (φέρων: απόφαση Γιώργου)"),
    "ΜΟΥΦ-Ε03": ("proeidopoiisi", "διέλευση κοντά στην ακμή δοκού / κολόνας"),
    "ΜΟΥΦ-Ε04": ("proeidopoiisi", "ορφανή οπή IfcOpeningElement"),
    "ΜΟΥΦ-Ε05": ("sfalma", "διέλευση από οπή χωρίς μούφα"),
    "ΜΟΥΦ-Ε06": ("sfalma", "σωλήνας χωρίς θύρες / με ασύνδετη θύρα"),
    "ΜΟΥΦ-Ε07": ("sfalma", "αλλαγή διεύθυνσης χωρίς IfcPipeFitting"),
    "ΜΟΥΦ-Ε08": ("proeidopoiisi", "οπή μόνο στη γεωμετρία, χωρίς IfcOpeningElement"),
    "ΜΟΥΦ-Ε09": ("sfalma", "σχάρα / σιφώνι χωρίς σύνδεση με υδρορροή"),
    "ΜΟΥΦ-Ε-ΚΛΙΣΗ": ("sfalma", "κλίση εκτός ορίων"),
    "ΜΟΥΦ-Ε-ΜΗΔΕΝ": ("sfalma", "μηδενική κλίση μη κατακόρυφου κομματιού"),
    "ΜΟΥΦ-Ε-ΑΝΤΙΡΡΟΗ": ("sfalma", "η κλίση ανεβαίνει προς την υδρορροή"),
}


def parametroi_dielefseon() -> dict[str, dict[str, Any]]:
    d: dict[str, dict[str, Any]] = json.loads(
        (Path(__file__).parent / "parametroi_dielefseis.json").read_text(encoding="utf-8")
    )
    return d


@dataclass(frozen=True)
class Apotelesma:
    dedomena: dict[str, Any]
    eikones: dict[str, bytes]

    @property
    def json_bytes(self) -> bytes:
        return (json.dumps(self.dedomena, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8")


@dataclass
class Kommati:
    """Ευθύγραμμο κομμάτι στοιχείου: ``a`` το άνω άκρο (κέντρο διατομής), ``b`` το κάτω."""

    e: Any
    i: int
    a: NDArray[np.float64]
    b: NDArray[np.float64]
    w: NDArray[np.float64]
    n: NDArray[np.float64]
    hw: float
    hn: float
    korifes: NDArray[np.float64]

    @property
    def kod(self) -> str:
        return f"{self.e.GlobalId}#{self.i}"

    @property
    def onoma(self) -> str:
        return f"{self.e.Name or ''}#{self.i}"

    @property
    def u(self) -> NDArray[np.float64]:
        x = self.b - self.a
        return np.asarray(x / np.linalg.norm(x), dtype=np.float64)

    @property
    def mikos(self) -> float:
        return float(np.linalg.norm(self.b - self.a))

    @property
    def katakoryfo(self) -> bool:
        return abs(float(self.u[2])) >= _KATAKORYFO

    @property
    def kouti(self) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
        return self.korifes.min(axis=0), self.korifes.max(axis=0)

    @property
    def kentro(self) -> NDArray[np.float64]:
        return np.asarray((self.a + self.b) / 2, dtype=np.float64)


# ---------------------------------------------------------------- γεωμετρία


def omades_korifon(v: NDArray[np.float64], tri: NDArray[np.int64]) -> list[NDArray[np.float64]]:
    """Χωρίζει το πλέγμα σε κομμάτια: ανά 12 τρίγωνα με 8 κορυφές (κουτιά), αλλιώς συνεκτικές συνιστώσες."""
    if len(tri) and len(tri) % 12 == 0:
        omades = [np.unique(tri[i : i + 12]) for i in range(0, len(tri), 12)]
        if len(omades) > 1 and all(len(o) == 8 for o in omades):
            return [v[o] for o in omades]
    if not len(tri):
        return [v] if len(v) else []
    _, inv = np.unique(np.round(v, 5), axis=0, return_inverse=True)
    inv = np.asarray(inv).ravel()
    gonios = list(range(int(inv.max()) + 1))

    def riza(x: int) -> int:
        while gonios[x] != x:
            gonios[x] = gonios[gonios[x]]
            x = gonios[x]
        return x

    for a, b, c in inv[tri]:
        for p, q in ((int(a), int(b)), (int(b), int(c))):
            rp, rq = riza(p), riza(q)
            if rp != rq:
                gonios[max(rp, rq)] = min(rp, rq)
    xrisimes = np.unique(tri)
    etiketa = np.array([riza(int(inv[j])) for j in xrisimes])
    return [v[xrisimes[etiketa == r]] for r in sorted(set(etiketa.tolist()))]


def enosi_koution(omades: list[NDArray[np.float64]], anoxi: float) -> list[NDArray[np.float64]]:
    """Ενώνει ομάδες κορυφών με περιβάλλοντα κουτιά που απέχουν ως `anoxi` (μία σχάρα από πολλές λωρίδες)."""
    gonios = list(range(len(omades)))

    def riza(x: int) -> int:
        while gonios[x] != x:
            gonios[x] = gonios[gonios[x]]
            x = gonios[x]
        return x

    oria = [(o.min(axis=0) - anoxi, o.max(axis=0) + anoxi) for o in omades]
    for i in range(len(omades)):
        for j in range(i + 1, len(omades)):
            if bool(np.all(oria[i][0] <= oria[j][1])) and bool(np.all(oria[j][0] <= oria[i][1])):
                ri, rj = riza(i), riza(j)
                if ri != rj:
                    gonios[max(ri, rj)] = min(ri, rj)
    rizes = sorted({riza(i) for i in range(len(omades))})
    return [np.vstack([o for i, o in enumerate(omades) if riza(i) == r]) for r in rizes]


def kommati_apo(e: Any, i: int, v: NDArray[np.float64]) -> Kommati | None:
    """Άξονας (κύρια διεύθυνση), άκρα στο κέντρο της διατομής και μισό πλάτος ανά διεύθυνση της διατομής."""
    if len(v) < 4:
        return None
    c = v.mean(axis=0)
    _, _, vt = np.linalg.svd(v - c, full_matrices=False)
    u, w, n = vt[0], vt[1], vt[2]
    if u[2] > 0:
        u = -u
    pu, pw, pn = (v - c) @ u, (v - c) @ w, (v - c) @ n
    mesi = c + w * (pw.min() + pw.max()) / 2 + n * (pn.min() + pn.max()) / 2
    a, b = mesi + u * pu.min(), mesi + u * pu.max()
    hw, hn = float(np.ptp(pw)) / 2, float(np.ptp(pn)) / 2
    if float(np.ptp(pu)) <= 1e-4 or max(hw, hn) <= 1e-5:
        return None
    return Kommati(e, i, a, b, w, n, hw, hn, v)


def _tomes(p0: NDArray[np.float64], p1: NDArray[np.float64], v: NDArray[np.float64], tri: NDArray[np.int64]) -> int:
    """Πλήθος τριγώνων που τέμνει το τμήμα p0→p1 (Möller–Trumbore, μαζί με τα άκρα)."""
    d = p1 - p0
    a, b, c = v[tri[:, 0]], v[tri[:, 1]], v[tri[:, 2]]
    e1, e2 = b - a, c - a
    h = np.cross(d, e2)
    det = np.einsum("ij,ij->i", e1, h)
    ok = np.abs(det) > 1e-12
    with np.errstate(divide="ignore", invalid="ignore"):
        f = 1.0 / det
        s = p0 - a
        uu = f * np.einsum("ij,ij->i", s, h)
        q = np.cross(s, e1)
        vv = f * (q @ d)
        t = f * np.einsum("ij,ij->i", e2, q)
        return int(np.count_nonzero(ok & (uu >= 0) & (vv >= 0) & (uu + vv <= 1) & (t > 0) & (t < 1)))


def mesa(p: NDArray[np.float64], v: NDArray[np.float64], tri: NDArray[np.int64]) -> bool:
    """Σημείο μέσα σε κλειστό πλέγμα (ακτίνα σε λοξή διεύθυνση, άρτιο–περιττό)."""
    mikos = float(np.ptp(v, axis=0).max()) * 4 + 1.0
    return _tomes(p, p + _LOXI / np.linalg.norm(_LOXI) * mikos, v, tri) % 2 == 1


def sygkrousi(k: Kommati, v: NDArray[np.float64], tri: NDArray[np.int64]) -> bool:
    """Ο άξονας ή οι 4 πλευρές του κομματιού (1 χιλ. μέσα) τέμνουν το πλέγμα, ή το κομμάτι είναι μέσα του."""
    hw, hn = max(k.hw - _ESOXI, 0.0), max(k.hn - _ESOXI, 0.0)
    for dw, dn in ((0.0, 0.0), (hw, 0.0), (-hw, 0.0), (0.0, hn), (0.0, -hn)):
        m = k.w * dw + k.n * dn
        if _tomi_tmimatos(k.a + m, k.b + m, v, tri):
            return True
    return any(mesa(k.a + (k.b - k.a) * t, v, tri) for t in (0.25, 0.5, 0.75))


def perithorio_opis(
    k: Kommati, v: NDArray[np.float64], tri: NDArray[np.int64], perithoria: list[float], elax_pleyres: int
) -> float | None:
    """Το πρώτο περιθώριο στο οποίο ≥ ``elax_pleyres`` από τις 4 πλευρές γύρω από το κομμάτι συναντούν τον φορέα."""
    for d in perithoria:
        pleyres = 0
        for sw, sn in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            m = k.w * sw * (k.hw + d) + k.n * sn * (k.hn + d)
            if _tomi_tmimatos(k.a + m, k.b + m, v, tri):
                pleyres += 1
        if pleyres >= elax_pleyres:
            return d
    return None


def _tomi_koution(a: tuple[Any, Any], b: tuple[Any, Any]) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    lo, hi = np.maximum(a[0], b[0]), np.minimum(a[1], b[1])
    return np.minimum(lo, hi), np.maximum(lo, hi)


def _gonia(a: Kommati, b: Kommati) -> float:
    return float(np.degrees(np.arccos(min(1.0, abs(float(a.u @ b.u))))))


def _apostasi_simeiou_kouti(p: NDArray[np.float64], k: tuple[Any, Any]) -> float:
    return float(np.linalg.norm(np.maximum(0.0, np.maximum(k[0] - p, p - k[1]))))


# ---------------------------------------------------------------- όροφοι


class Orofoi:
    def __init__(self, f: Any, klimaka: float) -> None:
        st = [(float(s.Elevation or 0.0) * klimaka, str(s.Name or "—")) for s in f.by_type("IfcBuildingStorey")]
        self.lista = sorted(st) or [(0.0, "—")]

    def apo_z(self, z: float) -> str:
        onoma = self.lista[0][1]
        for h, o in self.lista:
            if h <= z + 1e-3:
                onoma = o
        return onoma

    @staticmethod
    def periexei(e: Any) -> str | None:
        c = ifcopenshell.util.element.get_container(e)
        return str(c.Name) if c is not None and c.is_a("IfcBuildingStorey") and c.Name else None


def _onoma_png(orofos: str) -> str:
    return "mouf_orofos_" + (re.sub(r"[^A-Za-z0-9_-]", "_", orofos) or "x") + ".png"


# ---------------------------------------------------------------- έλεγχος


def _thesi(p: NDArray[np.float64]) -> list[float]:
    return [_r(float(x), 3) for x in p]


def elegxos(ifc: Path, anatheorisi: str | None = None, eikones: bool = True) -> Apotelesma:
    """Όλες οι διελεύσεις κομματιών σωλήνων από φορείς, κλίσεις, φορά, σχάρες· η είσοδος μόνο διαβάζεται."""
    par = parametroi_arxeiou()
    pd = parametroi_dielefseon()
    anoxi = float(par["anoxi_epafis_m"]["timi"])
    elax_akmis = float(par["elaxisti_apostasi_akmis_m"]["timi"])
    anoxi_orf = float(par["anoxi_orfanis_opis_m"]["timi"])
    mideniki = float(par["mideniki_klisi_pct"]["timi"])
    megisti = par["megisti_klisi_pct"]["timi"]
    elax_gonia = float(par["elaxisti_gonia_moires"]["timi"])
    lexeis = [str(x) for x in par["lexeis_moufas"]["timi"]]
    perithoria = sorted(float(x) for x in pd["perithoria_dokimis_opis_m"]["timi"])
    elax_pleyres = int(pd["elaxistes_pleyres_opis"]["timi"])
    aktina_akmis = float(pd["aktina_anazitisis_akmis_m"]["timi"])
    aktina_ydr = float(pd["aktina_anazitisis_ydrorrois_m"]["timi"])
    anoxi_sxaras = float(pd["anoxi_enosis_sxaras_m"]["timi"])
    elax_pct = ELAXISTI_KLISI * 100.0

    f = ifcopenshell.open(str(ifc))
    klimaka = float(uun.calculate_unit_scale(f))
    orofoi = Orofoi(f, klimaka)
    gid = lambda e: str(e.GlobalId)  # noqa: E731
    sola: list[Any] = sorted(f.by_type("IfcPipeSegment"), key=gid)
    termatika: list[Any] = sorted(f.by_type("IfcWasteTerminal"), key=gid)
    exart_oloi: list[Any] = sorted(f.by_type("IfcPipeFitting"), key=gid)
    moufes = [e for e in exart_oloi if einai_moufa(e, lexeis)]
    exartimata = [e for e in exart_oloi if e not in moufes]
    foreis: list[Any] = sorted([e for k in _KLASEIS_PLAKAS_TOIXOU for e in f.by_type(k)], key=gid)
    ferouses: list[Any] = sorted([e for k in _KLASEIS_FEROUSAS for e in f.by_type(k)], key=gid)
    anoigmata_ifc: list[Any] = [
        o for o in sorted(f.by_type("IfcOpeningElement"), key=gid) if not getattr(o, "HasFillings", None)
    ]
    pl = plegmata_ifc(f, [*sola, *termatika, *exart_oloi, *foreis, *ferouses, *anoigmata_ifc])

    def kouti(e: Any) -> tuple[NDArray[np.float64], NDArray[np.float64]] | None:
        return (pl[e.id()][0].min(axis=0), pl[e.id()][0].max(axis=0)) if e.id() in pl else None

    kouta = {e.id(): kt for e in [*foreis, *ferouses, *exart_oloi, *anoigmata_ifc] if (kt := kouti(e)) is not None}

    parakampsi: list[dict[str, Any]] = []
    kommatia: list[Kommati] = []
    for e in sola:
        if e.id() not in pl:
            parakampsi.append({"global_id": str(e.GlobalId), "onoma": e.Name, "aitia": "XORIS-GEOMETRIA"})
            continue
        omades = omades_korifon(*pl[e.id()])
        for i, kv in enumerate(omades):
            k = kommati_apo(e, i, kv)
            if k is None:
                parakampsi.append({"global_id": f"{e.GlobalId}#{i}", "onoma": e.Name, "aitia": "ARKETA-MIKRO"})
            else:
                kommatia.append(k)

    euremata: list[dict[str, Any]] = []

    def eurima(
        kodikos: str, stoixeia: list[Any], thesi: NDArray[np.float64], orofos: str, perigrafi: str, **x: Any
    ) -> None:
        euremata.append(
            {
                "kodikos": kodikos,
                "varytita": KODIKOI[kodikos][0],
                "stoixeia": [s if isinstance(s, str) else str(s.GlobalId) for s in stoixeia],
                "onomata": [s if isinstance(s, str) else str(s.Name or "") for s in stoixeia],
                "orofos": orofos,
                "thesi": _thesi(thesi),
                "perigrafi": perigrafi,
                **x,
            }
        )

    # ---- διελεύσεις
    megisto_per = max(perithoria) if perithoria else 0.0
    dielefseis: list[dict[str, Any]] = []
    for k in kommatia:
        kk = k.kouti
        diast = max(k.hw, k.hn) + megisto_per
        sygkrouseis_ferouson: list[Any] = []
        for g in ferouses:
            if g.id() not in kouta or not _anoigei(kk, kouta[g.id()], 0.0):
                continue
            if sygkrousi(k, *pl[g.id()]):
                sygkrouseis_ferouson.append(g)
                z = _tomi_koution(kk, kouta[g.id()])
                kentro = (z[0] + z[1]) / 2
                orofos = Orofoi.periexei(g) or orofoi.apo_z(float(kentro[2]))
                dielefseis.append(
                    {
                        "kommati": k.kod,
                        "solinas_onoma": k.onoma,
                        "foreas": str(g.GlobalId),
                        "foreas_onoma": g.Name,
                        "klasi_forea": g.is_a(),
                        "eidos": "FEROUSA",
                        "orofos": orofos,
                        "thesi": _thesi(kentro),
                        "anoigma": None,
                        "perithorio_m": None,
                        "moufa": None,
                        "pyrasfaleia": _pyrasfaleia(g),
                        "kontinoteri_ferousa": None,
                        "apostasi_akmis_m": 0.0,
                    }
                )
                eurima(
                    "ΜΟΥΦ-Ε02",
                    [k.kod, g],
                    kentro,
                    orofos,
                    f"το κομμάτι {k.onoma} περνά μέσα από {g.is_a()} {g.Name or ''} (φέρων: απόφαση Γιώργου)",
                )
        for g in foreis:
            if g.id() not in kouta or not _anoigei(kk, kouta[g.id()], diast):
                continue
            v, tri = pl[g.id()]
            kg = kouta[g.id()]
            if sygkrousi(k, v, tri):
                eidos, per = "XORIS_OPI", None
            else:
                per = perithorio_opis(k, v, tri, perithoria, elax_pleyres)
                if per is None:
                    continue
                eidos = "OPI_GEOMETRIA"
            z = _tomi_koution(kk, kg)
            kentro = (z[0] + z[1]) / 2
            orofos = Orofoi.periexei(g) or orofoi.apo_z(float(kentro[2]))
            opi = next(
                (
                    o
                    for o in anoigmata_ifc
                    if o.id() in kouta and _gonea_anoigmatos(o) == g and _anoigei(kk, kouta[o.id()], anoxi)
                ),
                None,
            )
            if opi is not None and eidos == "OPI_GEOMETRIA":
                eidos = "OPI_IFC"
            moufa = next((m for m in moufes if m.id() in kouta and _anoigei(z, kouta[m.id()], anoxi)), None)
            # πλησιέστερη δοκός / κολόνα (όχι όσες ήδη συγκρούονται με το κομμάτι)
            kontinoteri: tuple[float, Any] | None = None
            for b in ferouses:
                if b in sygkrouseis_ferouson or b.id() not in kouta:
                    continue
                apo = _apostasi_koution(z, kouta[b.id()])
                if apo <= aktina_akmis and (kontinoteri is None or apo < kontinoteri[0]):
                    kontinoteri = (apo, b)
            dielefseis.append(
                {
                    "kommati": k.kod,
                    "solinas_onoma": k.onoma,
                    "foreas": str(g.GlobalId),
                    "foreas_onoma": g.Name,
                    "klasi_forea": g.is_a(),
                    "eidos": eidos,
                    "orofos": orofos,
                    "thesi": _thesi(kentro),
                    "anoigma": str(opi.GlobalId) if opi is not None else None,
                    "perithorio_m": per,
                    "moufa": str(moufa.GlobalId) if moufa is not None else None,
                    "pyrasfaleia": _pyrasfaleia(g),
                    "kontinoteri_ferousa": str(kontinoteri[1].GlobalId) if kontinoteri else None,
                    "apostasi_akmis_m": _r(kontinoteri[0], 3) if kontinoteri else None,
                }
            )
            if eidos == "XORIS_OPI":
                eurima(
                    "ΜΟΥΦ-Ε01",
                    [k.kod, g],
                    kentro,
                    orofos,
                    f"το κομμάτι {k.onoma} περνά μέσα από {g.Name or ''} χωρίς οπή",
                )
                continue
            if eidos == "OPI_GEOMETRIA":
                eurima(
                    "ΜΟΥΦ-Ε08",
                    [k.kod, g],
                    kentro,
                    orofos,
                    f"οπή μόνο στη γεωμετρία του {g.Name or g.is_a()} (περιθώριο ≤ {per} μ.), χωρίς IfcOpeningElement",
                    perithorio_m=per,
                )
            if moufa is None:
                eurima("ΜΟΥΦ-Ε05", [k.kod, g], kentro, orofos, f"διέλευση του {k.onoma} από οπή χωρίς μούφα")
            if kontinoteri is not None and kontinoteri[0] < elax_akmis:
                b = kontinoteri[1]
                eurima(
                    "ΜΟΥΦ-Ε03",
                    [k.kod, g, b],
                    kentro,
                    orofos,
                    f"διέλευση {_r(kontinoteri[0], 3)} μ. από {b.is_a()} {b.Name or ''} (ελάχιστο {elax_akmis} μ.)",
                    apostasi_m=_r(kontinoteri[0], 3),
                )

    # ---- IfcOpeningElement χωρίς σωλήνα
    anoigmata: list[dict[str, Any]] = []
    for o in anoigmata_ifc:
        goneas = _gonea_anoigmatos(o)
        ko = kouta.get(o.id())
        mesa_k = [k for k in kommatia if ko is not None and _anoigei(k.kouti, ko, anoxi_orf)]
        anoigmata.append(
            {
                "global_id": str(o.GlobalId),
                "onoma": o.Name,
                "goneas": str(goneas.GlobalId) if goneas is not None else None,
                "kommatia": [k.kod for k in mesa_k],
            }
        )
        if ko is None:
            continue
        kentro = (ko[0] + ko[1]) / 2
        orofos = (Orofoi.periexei(goneas) if goneas is not None else None) or orofoi.apo_z(float(kentro[2]))
        if goneas is None:
            eurima("ΜΟΥΦ-Ε04", [o], kentro, orofos, "οπή χωρίς IfcRelVoidsElement", aitia="XORIS-GONEA")
        elif not mesa_k:
            eurima("ΜΟΥΦ-Ε04", [o, goneas], kentro, orofos, "οπή χωρίς σωλήνα μέσα της", aitia="XORIS-SOLINA")

    # ---- θύρες ανά στοιχείο
    for e in sola:
        ks = [k for k in kommatia if k.e == e]
        if not ks:
            continue
        th = _theseis_thyron(e, klimaka)
        kentro = ks[0].a
        orofos = orofoi.apo_z(float(min(k.kouti[0][2] for k in ks)))
        if not th:
            eurima("ΜΟΥΦ-Ε06", [e], kentro, orofos, "σωλήνας χωρίς θύρες", aitia="XORIS-THYRES")
        elif (n := _asyndeti(th)) > 0:
            eurima("ΜΟΥΦ-Ε06", [e], kentro, orofos, f"{n} ασύνδετη θύρα", aitia="ASYNDETI-THYRA")

    # ---- αλλαγές διεύθυνσης
    kouta_exart = [(x, pl[x.id()][0]) for x in exartimata if x.id() in pl]
    for i, a in enumerate(kommatia):
        for b in kommatia[i + 1 :]:
            if not _anoigei(a.kouti, b.kouti, anoxi):
                continue
            gonia = _gonia(a, b)
            if gonia < elax_gonia:
                continue
            idio = a.e == b.e
            if not idio and any(
                _anoigei((ve.min(axis=0), ve.max(axis=0)), a.kouti, anoxi)
                and _anoigei((ve.min(axis=0), ve.max(axis=0)), b.kouti, anoxi)
                for _, ve in kouta_exart
            ):
                continue
            z = _tomi_koution(a.kouti, b.kouti)
            kentro = (z[0] + z[1]) / 2
            eurima(
                "ΜΟΥΦ-Ε07",
                [a.kod, b.kod],
                kentro,
                orofoi.apo_z(float(kentro[2])),
                (
                    f"καμπύλη {_r(gonia, 1)}° μέσα στο ίδιο IfcPipeSegment {a.e.Name or ''}"
                    if idio
                    else f"αλλαγή διεύθυνσης {_r(gonia, 1)}° {a.onoma} → {b.onoma} χωρίς IfcPipeFitting"
                ),
                gonia_moires=_r(gonia, 1),
                aitia="IDIO-STOIXEIO" if idio else "XORIS-EXARTIMA",
            )

    # ---- κλίσεις και φορά
    katakoryfa = [k for k in kommatia if k.katakoryfo]
    tmimata: list[dict[str, Any]] = []
    for k in kommatia:
        grammi: dict[str, Any] = {
            "kommati": k.kod,
            "onoma": k.onoma,
            "global_id": str(k.e.GlobalId),
            "orofos": orofoi.apo_z(float(k.kouti[0][2])),
            "systima": _systima(k.e),
            "diatomi_m": [_r(2 * k.hw, 3), _r(2 * k.hn, 3)],
            "mikos_m": _r(k.mikos, 3),
            "ano_m": _thesi(k.a),
            "kato_m": _thesi(k.b),
            "katakoryfo": k.katakoryfo,
            "klisi_pct": None,
            "fora": None,
            "apotelesma": "KATAKORYFO",
            "kodikoi": [],
        }
        tmimata.append(grammi)
        if k.katakoryfo:
            continue
        oriz = float(np.linalg.norm((k.b - k.a)[:2]))
        klisi = 100.0 * abs(float((k.b - k.a)[2])) / oriz if oriz > 1e-6 else 0.0
        grammi["klisi_pct"] = _r(klisi, 3)
        # φορά: το άκρο που ακουμπά κατακόρυφη υδρορροή (άλλο κομμάτι) πρέπει να είναι το κάτω (b)
        pros: str | None = None
        for ky in katakoryfa:
            if ky is k or not _anoigei(k.kouti, ky.kouti, anoxi):
                continue
            da = _apostasi_simeiou_kouti(k.a, ky.kouti)
            db = _apostasi_simeiou_kouti(k.b, ky.kouti)
            pros = "KATO" if db <= da else "ANO"
            break
        grammi["fora"] = (
            "XORIS_KLISI"  # οριζόντιο: δεν ορίζεται φορά ροής
            if klisi < mideniki
            else {"KATO": "PROS_YDRORROI", "ANO": "ANTITHETI"}.get(pros or "", "AGNOSTI")
        )
        kodikoi: list[str] = grammi["kodikoi"]
        orofos = grammi["orofos"]
        if klisi < mideniki:
            kodikoi.append("ΜΟΥΦ-Ε-ΜΗΔΕΝ")
            eurima("ΜΟΥΦ-Ε-ΜΗΔΕΝ", [k.kod], k.kentro, orofos, f"{k.onoma}: μηδενική κλίση", klisi_pct=_r(klisi, 3))
        elif klisi < elax_pct - 1e-9:
            kodikoi.append("ΜΟΥΦ-Ε-ΚΛΙΣΗ")
            eurima(
                "ΜΟΥΦ-Ε-ΚΛΙΣΗ",
                [k.kod],
                k.kentro,
                orofos,
                f"{k.onoma}: κλίση {_r(klisi, 3)} % < ελάχιστο {_r(elax_pct, 3)} %",
                klisi_pct=_r(klisi, 3),
            )
        elif megisti is not None and klisi > float(megisti):
            kodikoi.append("ΜΟΥΦ-Ε-ΚΛΙΣΗ")
            eurima(
                "ΜΟΥΦ-Ε-ΚΛΙΣΗ",
                [k.kod],
                k.kentro,
                orofos,
                f"{k.onoma}: κλίση {_r(klisi, 3)} % > μέγιστο {megisti} %",
                klisi_pct=_r(klisi, 3),
            )
        if klisi >= mideniki and pros == "ANO":
            kodikoi.append("ΜΟΥΦ-Ε-ΑΝΤΙΡΡΟΗ")
            eurima(
                "ΜΟΥΦ-Ε-ΑΝΤΙΡΡΟΗ",
                [k.kod],
                k.kentro,
                orofos,
                f"{k.onoma}: το άκρο προς την υδρορροή είναι το ψηλότερο",
                aitia="GEOMETRIA",
            )
        grammi["apotelesma"] = "OXI" if kodikoi else "NAI"

    # ---- σχάρες / σιφώνια (#85)
    sxares: list[dict[str, Any]] = []
    for e in termatika:
        if e.id() not in pl:
            parakampsi.append({"global_id": str(e.GlobalId), "onoma": e.Name, "aitia": "XORIS-GEOMETRIA"})
            continue
        th = _theseis_thyron(e, klimaka)
        syndedemeni = bool(th) and _asyndeti(th) < len(th)
        systima = _systima(e)
        for i, kv in enumerate(enosi_koution(omades_korifon(*pl[e.id()]), anoxi_sxaras)):
            kentro = (kv.min(axis=0) + kv.max(axis=0)) / 2
            orofos = orofoi.apo_z(float(kentro[2]))
            kontini: tuple[float, Kommati] | None = None
            for ky in katakoryfa:
                d = _apostasi_orizontia(kentro, ky)
                if d <= aktina_ydr and (kontini is None or d < kontini[0]):
                    kontini = (d, ky)
            sxares.append(
                {
                    "sxara": f"{e.GlobalId}#{i}",
                    "onoma": f"{e.Name or ''}#{i}",
                    "orofos": orofos,
                    "thesi": _thesi(kentro),
                    "thyres": len(th),
                    "syndedemeni": syndedemeni,
                    "systima": systima,
                    "kontinoteri_ydrorroi": kontini[1].kod if kontini else None,
                    "kontinoteri_ydrorroi_onoma": kontini[1].onoma if kontini else None,
                    "apostasi_katopsi_m": _r(kontini[0], 3) if kontini else None,
                }
            )
            if not syndedemeni:
                ap = f"{kontini[1].onoma} σε {_r(kontini[0], 2)} μ." if kontini else "καμία κοντά"
                eurima(
                    "ΜΟΥΦ-Ε09",
                    [f"{e.GlobalId}#{i}"],
                    kentro,
                    orofos,
                    f"σχάρα {e.Name or ''}#{i} χωρίς θύρα συνδεδεμένη σε υδρορροή (πλησιέστερη: {ap})",
                    aitia="XORIS-THYRES" if not th else "ASYNDETI-THYRA",
                )

    euremata.sort(key=lambda x: (x["orofos"], x["kodikos"], x["stoixeia"], x["thesi"]))
    for n, x in enumerate(euremata, start=1):
        x["ar"] = n
    kodikoi_olon = sorted({x["kodikos"] for x in euremata})
    ana_eidos = {
        k: sum(1 for d in dielefseis if d["eidos"] == k) for k in ("OPI_IFC", "OPI_GEOMETRIA", "XORIS_OPI", "FEROUSA")
    }
    dielefseis.sort(key=lambda d: (d["orofos"], d["kommati"], d["foreas"]))
    dedomena: dict[str, Any] = {
        "ekdosi_sxhmatos": 1,
        "prosarmogeas": PROSARMOGEAS,
        "pigi_ifc": {
            "arxeio": ifc.name,
            "bytes": ifc.stat().st_size,
            "md5": _md(ifc, "md5"),
            "sha256": _md(ifc, "sha256"),
            "sxhma": str(f.schema),
            "anatheorisi": anatheorisi,
        },
        "parametroi": {**par, **pd, "elaxisti_klisi_pct": {"timi": _r(elax_pct, 3), "pigi": PIGI_KLISIS}},
        "orofoi": [{"onoma": o, "stathmi_m": _r(h, 3)} for h, o in orofoi.lista],
        "kommatia": tmimata,
        "dielefseis": dielefseis,
        "anoigmata": anoigmata,
        "sxares": sxares,
        "euremata": euremata,
        "parakampsi": parakampsi,
        "synolo": {
            "stoixeia_solinon": len(sola),
            "kommatia": len(kommatia),
            "dielefseis": len(dielefseis),
            "ana_eidos": ana_eidos,
            "anoigmata_ifc": len(anoigmata),
            "moufes": len(moufes),
            "exartimata": len(exartimata),
            "sxares": len(sxares),
            "sxares_syndedemenes": sum(1 for s in sxares if s["syndedemeni"]),
            "sfalmata": sum(1 for x in euremata if x["varytita"] == "sfalma"),
            "proeidopoiiseis": sum(1 for x in euremata if x["varytita"] == "proeidopoiisi"),
            "ana_kodiko": {k: sum(1 for x in euremata if x["kodikos"] == k) for k in kodikoi_olon},
            "apotelesma": "OXI" if any(x["varytita"] == "sfalma" for x in euremata) else "NAI",
        },
    }
    epikyrosi(dedomena)
    png: dict[str, bytes] = {}
    if eikones:
        png = _eikones(dedomena, pl, foreis, ferouses, kommatia, orofoi)
    return Apotelesma(dedomena, png)


def _apostasi_orizontia(p: NDArray[np.float64], k: Kommati) -> float:
    """Απόσταση σε κάτοψη από το σημείο ως τον άξονα κατακόρυφου κομματιού."""
    return float(np.linalg.norm((p - k.kentro)[:2]))


def epikyrosi(dedomena: dict[str, Any]) -> None:
    sxhma = json.loads((Path(__file__).parent / "sxhmata" / SXHMA).read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator(sxhma).validate(dedomena)


# ---------------------------------------------------------------- εικόνες


def _provoli(v: NDArray[np.float64], tri: NDArray[np.int64]) -> list[Polygon]:
    ap = []
    for t in tri:
        p = v[t][:, :2]
        e1, e2 = p[1] - p[0], p[2] - p[0]
        if abs(float(e1[0] * e2[1] - e1[1] * e2[0])) > 1e-9:
            ap.append(Polygon(p))
    return ap


def _eikones(
    d: dict[str, Any],
    pl: dict[int, tuple[NDArray[np.float64], NDArray[np.int64]]],
    foreis: list[Any],
    ferouses: list[Any],
    kommatia: list[Kommati],
    orofoi: Orofoi,
) -> dict[str, bytes]:
    """Κάτοψη ανά όροφο: πλάκες ανοιχτό γκρι, τοίχοι γκρι, δοκοί / κολόνες σκούρο, σωλήνες μπλε, ευρήματα κόκκινα."""
    simeia = [pl[e.id()][0] for e in [*foreis, *ferouses] if e.id() in pl] + [k.korifes for k in kommatia]
    if not simeia:
        return {}
    ola = np.vstack(simeia)
    oria = (float(ola[:, 0].min()), float(ola[:, 1].min()), float(ola[:, 0].max()), float(ola[:, 1].max()))
    stathmes = [h for h, _ in orofoi.lista] + [float("inf")]
    ap: dict[str, bytes] = {}
    for j, (h, onoma) in enumerate(orofoi.lista):
        epomeni = stathmes[j + 1]
        euremata = [x for x in d["euremata"] if x["orofos"] == onoma]
        kv = Kamvas(oria)

        def tou_orofou(e: Any, h: float = h, epomeni: float = epomeni, onoma: str = onoma) -> bool:
            o = Orofoi.periexei(e)
            if o is not None:
                return o == onoma
            z = float(pl[e.id()][0][:, 2].min())
            return h - 1e-3 <= z < epomeni

        for xroma, lista in ((_GKRI_PLAKAS, [e for e in foreis if e.is_a("IfcSlab")]),):
            for e in lista:
                if e.id() in pl and tou_orofou(e):
                    for p in _provoli(*pl[e.id()]):
                        kv.gemise(p, xroma)
        for e in foreis:
            if not e.is_a("IfcSlab") and e.id() in pl and tou_orofou(e):
                for p in _provoli(*pl[e.id()]):
                    kv.gemise(p, _GKRI_TOIXOU)
        for e in ferouses:
            if e.id() in pl and tou_orofou(e):
                for p in _provoli(*pl[e.id()]):
                    kv.gemise(p, _GKRI_FEROUSAS)
        for k in kommatia:
            lo, hi = k.kouti
            if hi[2] < h - 1e-3 or lo[2] >= epomeni:
                continue
            kv.gemise(orthogonio(lo[0], lo[1], hi[0], hi[1]), MPLE)
        for x in euremata:
            px, py = x["thesi"][0], x["thesi"][1]
            r = 0.25
            kv.perigramma(orthogonio(px - r, py - r, px + r, py + r), KOKKINO, pachos=3)
        for x in euremata:
            kv.keimeno(x["thesi"][0] + 0.45, x["thesi"][1] + 0.45, str(x["ar"]), KOKKINO, klimaka=3)
        kv.keimeno(oria[0] + 0.5, oria[3] + 0.0, re.sub(r"[^0-9-]", "-", onoma), MAVRO, klimaka=5)
        ap[_onoma_png(onoma)] = kv.png()
    return ap


# ---------------------------------------------------------------- Markdown


_PROTASI_FASIS_2 = """## Φάση 2: πρόταση για την επόμενη αναθεώρηση (καμία αλλαγή τώρα)

Τίποτα από τα παρακάτω δεν γράφτηκε στο μοντέλο. Το δημοσιευμένο IFC δεν αλλάζει ποτέ· οι διορθώσεις μπαίνουν
στην επόμενη αναθεώρηση, μόνο με έγκριση του Γιώργου, μέσα από τη ροή αναθεώρησης μοντέλου.

1. **Οπή ως οντότητα** (για κάθε διέλευση `OPI_GEOMETRIA`): `IfcOpeningElement` (PredefinedType `OPENING`) με
   διατομή = διατομή σωλήνα + περιθώριο (`diazoma_opis_m`) και βάθος = πάχος φορέα, συνδεδεμένο με
   `IfcRelVoidsElement` στην πλάκα / τον τοίχο. Η τρύπα βγαίνει τότε από την αφαίρεση της οπής και όχι από
   «ψημένη» γεωμετρία (λύνει και τα λεπτά τρίγωνα του GLB, #84).
2. **Μούφα διέλευσης**: `IfcPipeFitting` (PredefinedType `USERDEFINED`, ObjectType `SLEEVE` / «μούφα διέλευσης»)
   μέσα στην οπή, πάχος `pachos_moufas_m`, με `IfcRelFillsElement` προς την οπή· όπου ο φορέας έχει
   `FireRating`, σημείωση για σφράγιση πυροπροστασίας (EN 1366-3) — απόφαση μελετητή.
3. **Θύρες και σύστημα**: σε κάθε `IfcPipeSegment` / `IfcPipeFitting` / `IfcWasteTerminal` δύο
   `IfcDistributionPort` (`SINK` πάνω, `SOURCE` κάτω, `FlowDirection`) με `IfcRelNestsElements`· συνδέσεις
   `IfcRelConnectsPorts` στη σειρά σχάρα → οριζόντιος → γωνία → κατακόρυφη υδρορροή· όλα σε ένα
   `IfcDistributionSystem` με PredefinedType `STORMWATER` (`IfcRelAssignsToGroup`), ένα ανά υδρορροή.
4. **Καμπύλες ως εξαρτήματα**: κάθε `IfcPipeSegment` με περισσότερα από ένα κομμάτια (ΜΟΥΦ-Ε07 `IDIO-STOIXEIO`)
   σπάει σε ευθύγραμμα `IfcPipeSegment` + `IfcPipeFitting` `BEND` στις αλλαγές διεύθυνσης.
5. **Κλίση**: κάθε οριζόντιο κομμάτι με κλίση ≥ ελάχιστο προς την υδρορροή (χαμηλότερο άκρο στην υδρορροή).
6. **Φέρων οργανισμός** (ΜΟΥΦ-Ε02, ΜΟΥΦ-Ε03): **καμία αυτόματη διόρθωση**· μετατόπιση της όδευσης ή έγκριση
   στατικού, μόνο με απόφαση του Γιώργου.

Η εντολή `moufes-kataskevi` γράφει ήδη τέτοια στοιχεία σε **νέο** IFC (υποψήφιο), όχι στο δημοσιευμένο.
"""


def md_bytes(a: Apotelesma) -> bytes:
    d = a.dedomena
    s = d["synolo"]
    p = d["pigi_ifc"]
    gr = [
        "# Διελεύσεις σωληνώσεων, μούφες, κλίσεις, σχάρες: ΠΡΙΝ (ΜΟΥΦ-01)",
        "",
        f"Πηγή: `{p['arxeio']}` · sha256 `{p['sha256']}` · αναθεώρηση {p['anatheorisi'] or '—'} · μόνο ανάγνωση",
        "",
        f"**Αποτέλεσμα: {'ΝΑΙ' if s['apotelesma'] == 'NAI' else 'ΟΧΙ'}** · σφάλματα {s['sfalmata']} · "
        f"προειδοποιήσεις {s['proeidopoiiseis']} · στοιχεία σωλήνων {s['stoixeia_solinon']} · "
        f"κομμάτια {s['kommatia']} · διελεύσεις {s['dielefseis']} · IfcOpeningElement {s['anoigmata_ifc']} · "
        f"μούφες {s['moufes']} · σχάρες {s['sxares']} (συνδεδεμένες {s['sxares_syndedemenes']})",
        "",
        "Διελεύσεις ανά είδος: " + " · ".join(f"{k} {n}" for k, n in s["ana_eidos"].items()),
        "",
        "## Ευρήματα ανά κωδικό",
        "",
    ]
    gr += [f"- **{k}** ({KODIKOI[k][1]}): {n}" for k, n in s["ana_kodiko"].items()] or ["Κανένα."]
    gr += [
        "",
        "## Ευρήματα (ο αριθμός είναι ο ίδιος στις εικόνες `mouf_orofos_*.png`)",
        "",
        "| Αρ. | Όροφος | Κωδικός | Βαρύτητα | Θέση x, y, z (μ) | Περιγραφή | Στοιχεία |",
        "|---:|---|---|---|---|---|---|",
    ]
    for x in d["euremata"]:
        st = ", ".join(f"`{g}` {o}".rstrip() for g, o in zip(x["stoixeia"], x["onomata"], strict=True))
        th = ", ".join(f"{c:.2f}" for c in x["thesi"])
        gr.append(f"| {x['ar']} | {x['orofos']} | {x['kodikos']} | {x['varytita']} | {th} | {x['perigrafi']} | {st} |")
    gr += [
        "",
        "## Διελεύσεις",
        "",
        "| Όροφος | Κομμάτι | Φορέας | Είδος | Περιθώριο οπής (μ) | Μούφα | Πλησιέστερη δοκός / κολόνα (μ) |",
        "|---|---|---|---|---:|---|---:|",
    ]
    for x in d["dielefseis"]:
        per = "—" if x["perithorio_m"] is None else f"≤ {x['perithorio_m']}"
        ak = "—" if x["apostasi_akmis_m"] is None else f"{x['apostasi_akmis_m']:.3f}"
        gr.append(
            f"| {x['orofos']} | {x['solinas_onoma']} | {x['klasi_forea']} {x['foreas_onoma'] or ''} | {x['eidos']} "
            f"| {per} | {'ναι' if x['moufa'] else 'όχι'} | {ak} |"
        )
    gr += [
        "",
        "## Κομμάτια: κλίση και φορά",
        "",
        "| Κομμάτι | Όροφος | Διατομή (μ) | Μήκος (μ) | Άνω z | Κάτω z | Κλίση % | Φορά | Αποτέλεσμα |",
        "|---|---|---|---:|---:|---:|---:|---|---|",
    ]
    for x in d["kommatia"]:
        kl = "—" if x["klisi_pct"] is None else f"{x['klisi_pct']:.3f}"
        gr.append(
            f"| {x['onoma']} | {x['orofos']} | {x['diatomi_m'][0]:.3f} × {x['diatomi_m'][1]:.3f} | {x['mikos_m']:.3f} "
            f"| {x['ano_m'][2]:.3f} | {x['kato_m'][2]:.3f} | {kl} | {x['fora'] or '—'} | {x['apotelesma']} |"
        )
    gr += [
        "",
        "## Σχάρες / σιφώνια (#85)",
        "",
        "| Σχάρα | Όροφος | Θύρες | Συνδεδεμένη | Πλησιέστερη υδρορροή | Απόσταση κάτοψης (μ) |",
        "|---|---|---:|---|---|---:|",
    ]
    for x in d["sxares"]:
        ap = "—" if x["apostasi_katopsi_m"] is None else f"{x['apostasi_katopsi_m']:.2f}"
        gr.append(
            f"| {x['onoma']} | {x['orofos']} | {x['thyres']} | {'ναι' if x['syndedemeni'] else 'όχι'} "
            f"| {x['kontinoteri_ydrorroi_onoma'] or '—'} | {ap} |"
        )
    gr += ["", "## Παράμετροι και πηγές", ""]
    for k, v in sorted(d["parametroi"].items()):
        gr.append(f"- `{k}` = {v['timi']} — {v['pigi']}")
    if d["parakampsi"]:
        gr += ["", "## Δεν ελέγχθηκαν", ""]
        gr += [f"- `{x['global_id']}` {x['onoma'] or ''}: {x['aitia']}" for x in d["parakampsi"]]
    gr += ["", _PROTASI_FASIS_2.rstrip()]
    return ("\n".join(gr) + "\n").encode("utf-8")


def grapse(a: Apotelesma, fakelos: Path) -> list[Path]:
    """Γράφει JSON, Markdown, PNG ανά όροφο και το .sha256 του JSON (τελευταίο). Αρνείται φάκελο «public»."""
    if "public" in {x.casefold() for x in fakelos.resolve().parts}:
        raise ValueError("η αναφορά δεν γράφεται σε φάκελο «public»")
    fakelos.mkdir(parents=True, exist_ok=True)
    ap = []
    for onoma, periexomeno in ((ARXEIO, a.json_bytes), (ARXEIO_MD, md_bytes(a)), *sorted(a.eikones.items())):
        q = fakelos / onoma
        q.write_bytes(periexomeno)
        ap.append(q)
    athroisma = fakelos / f"{ARXEIO}.sha256"
    athroisma.write_text(f"{hashlib.sha256(a.json_bytes).hexdigest()}  {ARXEIO}\n", encoding="utf-8")
    ap.append(athroisma)
    return ap
