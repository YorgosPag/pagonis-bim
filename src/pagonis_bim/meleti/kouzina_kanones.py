"""ΚΟΥΖ-01 (#530): οι κανόνες της κουζίνας (NKBA, Approved Document M, NSW ADG, EN 1116).

Χωρίς τοποθέτηση: μόνο μετρήσεις. Το ``topothetisi`` τους χρησιμοποιεί με δύο τρόπους:

* **κουζίνα του μοντέλου** (IfcFurniture): μένει όπου την έβαλε ο μηχανικός· ό,τι δεν τηρείται γίνεται
  ``ΠΡΟΣΟΧΗ`` με πρόταση, ποτέ μετακίνηση·
* **αυτόματη θέση**, μόνο όταν το μοντέλο δεν έχει κουζίνα: οι ίδιες μετρήσεις βαθμολογούν κάθε σειρά
  κομματιών και κάθε θέση.

Η σειρά του πάγκου μετριέται «ξεδιπλωμένη» (μία διάσταση): για κάθε κέντρο εργασίας (νεροχύτης, εστίες,
ψυγείο) ο συνεχόμενος πάγκος αριστερά και δεξιά του. Ο πάγκος σταματά σε κέντρο ή σε ψηλό κομμάτι.
Οι τιμές των κανόνων είναι στο ``kanones_domation.json`` (τμήμα ``kouzina``) με την πηγή τους.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from shapely.geometry import LineString, Polygon

from . import kanones as kn

Simeio = tuple[float, float]
# (τι δεν τηρείται, πρόταση)
Paravasi = tuple[str, str]


class Pleura(Protocol):
    """Τοίχος του χώρου (``topothetisi.Toixos``)."""

    a: Simeio
    u: Simeio
    n: Simeio
    mhkos: float


@dataclass(frozen=True)
class KanonesKouzinas:
    """Οι κανόνες του τμήματος ``kouzina``· αποστάσεις σε μονάδες της σελίδας (``k`` ανά εκ.)."""

    k: float
    elefthero: float
    elaxisto_elefthero: float
    neroxyths: tuple[float, float]
    proetoimasia: float
    estiwn: tuple[float, float]
    psygeiou: float
    trigono: tuple[float, float]
    parathyro: float
    anoxi: float
    epafi: float
    dielefsi: float
    ypsos_pagkou: float  # εκ. (όπως τα y των επίπλων)
    prostheta: tuple[float, ...]
    megisto_prostheton: int
    ypopsifies: int
    kentra: Mapping[str, str]
    anagnwrisi: tuple[str, ...]
    onoma_gwnias: str
    ygroi_katigories: tuple[str, ...]
    ygroi_onomata: tuple[str, ...]
    apostasi_ygrou: float
    v_paravasis: float
    v_ygrou: float
    v_mhkous: float  # ανά μονάδα της σελίδας
    v_gwnias: float
    endeixi_ifc: str

    @classmethod
    def apo(cls, kan: Mapping[str, Any], k: float) -> KanonesKouzinas:
        def t(kleidi: str) -> Any:
            return kn.timi(dict(kan), "kouzina", kleidi)

        def zeugos(kleidi: str) -> tuple[float, float]:
            a, b = (float(v) * k for v in t(kleidi))
            return a, b

        ygroi = t("ygroi_xwroi")
        return cls(
            k=k,
            elefthero=float(t("elefthero_mprosta_cm")) * k,
            elaxisto_elefthero=float(t("elaxisto_elefthero_cm")) * k,
            neroxyths=zeugos("pagkos_neroxyth_cm"),
            proetoimasia=float(t("pagkos_proetoimasias_cm")) * k,
            estiwn=zeugos("pagkos_estiwn_cm"),
            psygeiou=float(t("pagkos_psygeiou_cm")) * k,
            trigono=zeugos("trigono_pleura_cm"),
            parathyro=float(t("vathos_apo_parathyro_cm")) * k,
            anoxi=float(t("anoxi_nkba_cm")) * k,
            epafi=float(t("anoxi_epafis_cm")) * k,
            dielefsi=float(t("anoxi_dielefsis_cm")) * k,
            ypsos_pagkou=float(t("ypsos_pagkou_cm")),
            prostheta=tuple(float(v) * k for v in t("platos_prostheton_cm")),
            megisto_prostheton=int(t("megisto_prostheton")),
            ypopsifies=int(t("ypopsifies_seires")),
            kentra=dict(t("kentra")),
            anagnwrisi=tuple(str(v).upper() for v in t("anagnwrisi")),
            onoma_gwnias=str(t("onoma_gwnias")),
            ygroi_katigories=tuple(str(v) for v in ygroi.get("katigories", [])),
            ygroi_onomata=tuple(str(v).upper() for v in ygroi.get("onomata", [])),
            apostasi_ygrou=float(t("apostasi_ygrou_toixou_cm")) * k,
            v_paravasis=float(t("varos_paravasis")),
            v_ygrou=float(t("varos_ygrou_toixou")),
            v_mhkous=float(t("varos_mhkous_ana_m")) / (100.0 * k),
            v_gwnias=float(t("varos_gwnias")),
            endeixi_ifc=str(t("endeixi_ifc")),
        )

    def cm(self, v: float) -> int:
        return round(v / self.k)

    def kentro(self, onoma: str) -> str | None:
        """Το κέντρο εργασίας (κλειδί του ``kentra``) που δείχνει το όνομα, ή None."""
        n = onoma.upper()
        for kentro, kommati in self.kentra.items():
            if str(kommati).upper() in n:
                return kentro
        return None

    def anhkei(self, onoma: str) -> bool:
        """Έπιπλο της κουζίνας (πάγκος, συσκευή, ψυγείο)."""
        n = onoma.upper()
        return any(a in n for a in self.anagnwrisi)

    def ygros(self, r: Mapping[str, Any]) -> bool:
        """Χώρος με αποχέτευση (λουτρό, WC, φρεάτιο)."""
        onoma = str(r.get("name") or "").upper()
        return str(r.get("katigoria") or "") in self.ygroi_katigories or any(o in onoma for o in self.ygroi_onomata)


@dataclass(frozen=True)
class Kommati:
    """Ένα κομμάτι της σειράς: πλάτος κατά μήκος του πάγκου (μονάδες σελίδας) και ρόλος."""

    n: str
    platos: float
    kentro: str | None
    psilo: bool

    @property
    def pagkos(self) -> bool:
        """Επιφάνεια εργασίας (ούτε κέντρο ούτε ψηλό)."""
        return self.kentro is None and not self.psilo


def kommati(kk: KanonesKouzinas, n: str, platos: float, y1: float) -> Kommati:
    return Kommati(n, platos, kk.kentro(n), y1 > kk.ypsos_pagkou)


# ---------------------------------------------------------------- μία διάσταση
def plevres_seiras(seira: Sequence[Kommati]) -> tuple[dict[str, list[tuple[float, float]]], list[str]]:
    """Για κάθε κέντρο ο συνεχόμενος πάγκος αριστερά / δεξιά· και τα ψηλά κομμάτια ανάμεσα σε κέντρα."""

    def athroisma(theseis: Iterable[int]) -> float:
        s = 0.0
        for j in theseis:
            if not seira[j].pagkos:
                break
            s += seira[j].platos
        return s

    plevres: dict[str, list[tuple[float, float]]] = {}
    for i, km in enumerate(seira):
        if km.kentro is not None:
            plevres.setdefault(km.kentro, []).append(
                (athroisma(range(i - 1, -1, -1)), athroisma(range(i + 1, len(seira))))
            )
    psila = [
        km.n
        for i, km in enumerate(seira)
        if km.psilo
        and any(s.kentro is not None for s in seira[:i])
        and any(s.kentro is not None for s in seira[i + 1 :])
    ]
    return plevres, psila


def paravaseis(
    kk: KanonesKouzinas, plevres: Mapping[str, list[tuple[float, float]]], psila: Iterable[str]
) -> list[Paravasi]:
    """Οι κανόνες NKBA του πάγκου γύρω από τα κέντρα εργασίας."""
    out: list[Paravasi] = []
    a, c = kk.anoxi, kk.cm
    for p in plevres.get("ΝΕΡΟΧΥΤΗΣ", []):
        mx, mn = max(p), min(p)
        if mx < kk.neroxyths[0] - a or mn < kk.neroxyths[1] - a:
            out.append(
                (
                    f"πάγκος δίπλα στον νεροχύτη {c(mx)} / {c(mn)} εκ. "
                    f"(NKBA: ≥ {c(kk.neroxyths[0])} στη μία πλευρά, ≥ {c(kk.neroxyths[1])} στην άλλη)",
                    f"πάγκος {c(kk.neroxyths[0])} και {c(kk.neroxyths[1])} εκ. στις δύο πλευρές του νεροχύτη",
                )
            )
        if mx < kk.proetoimasia - a:
            out.append(
                (
                    f"συνεχόμενος πάγκος προετοιμασίας δίπλα στον νεροχύτη {c(mx)} εκ. (NKBA ≥ {c(kk.proetoimasia)})",
                    f"πάγκος {c(kk.proetoimasia)} εκ. χωρίς διακοπή δίπλα στον νεροχύτη",
                )
            )
    for p in plevres.get("ΕΣΤΙΕΣ", []):
        mx, mn = max(p), min(p)
        if mx < kk.estiwn[0] - a or mn < kk.estiwn[1] - a:
            out.append(
                (
                    f"πάγκος δίπλα στις εστίες {c(mx)} / {c(mn)} εκ. "
                    f"(NKBA: ≥ {c(kk.estiwn[0])} στη μία πλευρά, ≥ {c(kk.estiwn[1])} στην άλλη)",
                    "οι εστίες όχι στην άκρη της σειράς: πάγκος και από τις δύο πλευρές",
                )
            )
    for p in plevres.get("ΨΥΓΕΙΟ", []):
        if max(p) < kk.psygeiou - a:
            out.append(
                (
                    f"πάγκος δίπλα στο ψυγείο {c(max(p))} εκ. (NKBA ≥ {c(kk.psygeiou)} στην πλευρά του χερουλιού)",
                    f"πάγκος {c(kk.psygeiou)} εκ. δίπλα στο ψυγείο",
                )
            )
    for n in psila:
        out.append(
            (
                f"το {n} (ψηλό) είναι ανάμεσα σε δύο κέντρα εργασίας (NKBA)",
                "το ψηλό κομμάτι στην άκρη της σειράς",
            )
        )
    return out


# ---------------------------------------------------------------- δύο διαστάσεις
def trigono(kk: KanonesKouzinas, kentra: Mapping[str, Simeio]) -> list[Paravasi]:
    """Οι πλευρές του τριγώνου εργασίας (το σύνολο το ελέγχει ήδη το ``elegxoi.trigono``)."""
    out: list[Paravasi] = []
    kleidia = [k for k in kk.kentra if k in kentra]
    if len(kleidia) < 3:
        return out
    lo, hi = kk.trigono
    for a, b in itertools.combinations(kleidia, 2):
        d = math.dist(kentra[a], kentra[b])
        if d < lo - kk.anoxi or d > hi + kk.anoxi:
            out.append(
                (
                    f"πλευρά τριγώνου {a}–{b} {kk.cm(d)} εκ. (NKBA {kk.cm(lo)}–{kk.cm(hi)})",
                    f"απόσταση {a}–{b} ανάμεσα σε {kk.cm(lo)} και {kk.cm(hi)} εκ.",
                )
            )
    return out


def trigono_polygono(kk: KanonesKouzinas, kentra: Mapping[str, Simeio]) -> Polygon | None:
    """Το τρίγωνο εργασίας, ή None όταν λείπει κέντρο ή τα κέντρα είναι στην ίδια ευθεία."""
    simeia = [kentra[k] for k in kk.kentra if k in kentra]
    if len(simeia) < 3:
        return None
    g = Polygon(simeia)
    return g if g.area > kk.epafi * kk.epafi else None


def grammes_dielefsis(portes: Iterable[LineString]) -> list[LineString]:
    """Η κύρια διέλευση: η ευθεία από κάθε πόρτα του χώρου σε κάθε άλλη."""
    mesa = [g.interpolate(0.5, normalized=True) for g in portes]
    return [LineString([a, b]) for a, b in itertools.combinations(mesa, 2)]


def dielefsi(kk: KanonesKouzinas, grammes: Iterable[LineString], g: Polygon) -> bool:
    return any(line.intersection(g).length > kk.dielefsi for line in grammes)


def provoli(g: Polygon, t: Pleura) -> tuple[float, float, float]:
    """Ελάχιστο / μέγιστο κατά μήκος του τοίχου και μέγιστο βάθος προς τα μέσα."""
    (ax, ay), (ux, uy), (nx, ny) = t.a, t.u, t.n
    s = [(px - ax) * ux + (py - ay) * uy for px, py in g.exterior.coords]
    d = [(px - ax) * nx + (py - ay) * ny for px, py in g.exterior.coords]
    return min(s), max(s), max(d)


def _plisiesteros(g: Polygon, toixoi: Sequence[Pleura]) -> int:
    def apostasi(t: Pleura) -> float:
        b = (t.a[0] + t.u[0] * t.mhkos, t.a[1] + t.u[1] * t.mhkos)
        return float(g.distance(LineString([t.a, b])))

    return min(range(len(toixoi)), key=lambda i: apostasi(toixoi[i]))


@dataclass
class Analysi:
    """Η κουζίνα του μοντέλου μετρημένη: πλευρές των κέντρων, ψηλά ανάμεσα, κέντρα, ομάδες ανά τοίχο."""

    plevres: dict[str, list[tuple[float, float]]]
    psila: list[str]
    kentra: dict[str, Simeio]
    omades: dict[int, list[int]]  # τοίχος → κομμάτια με την πλάτη τους σε αυτόν
    toix: list[int]  # ο τοίχος κάθε κομματιού
    kommatia: list[Kommati]
    g: list[Polygon]


def analyse(kk: KanonesKouzinas, toixoi: Sequence[Pleura], epipla: Sequence[tuple[str, Polygon, float]]) -> Analysi:
    """Μετρά κομμάτια σε δύο διαστάσεις: συνεχόμενα όσα απέχουν ως ``anoxi_epafis``.

    ``epipla``: (όνομα, κάτοψη, y1) των κομματιών του δαπέδου (όχι τα πάνω ντουλάπια).
    """
    g = [e[1] for e in epipla]
    toix = [_plisiesteros(q, toixoi) for q in g]
    kom = []
    for (n, q, y1), i in zip(epipla, toix, strict=True):
        s0, s1, _ = provoli(q, toixoi[i])
        kom.append(kommati(kk, n, s1 - s0, y1))
    geitones = [[j for j in range(len(g)) if j != i and g[i].distance(g[j]) <= kk.epafi] for i in range(len(g))]
    kentra_g = [(q.centroid.x, q.centroid.y) for q in g]

    def pleura(i: int, prosimo: float) -> list[int]:
        ux, uy = toixoi[toix[i]].u
        (cx, cy) = kentra_g[i]
        return [j for j in geitones[i] if ((kentra_g[j][0] - cx) * ux + (kentra_g[j][1] - cy) * uy) * prosimo > 0]

    def sarwse(arxes: list[int], ektos: int, dekto: Any) -> list[int]:
        eida = {ektos}
        oura = [j for j in arxes if dekto(j)]
        eida.update(oura)
        out: list[int] = []
        while oura:
            j = oura.pop()
            out.append(j)
            for m in geitones[j]:
                if m not in eida and dekto(m):
                    eida.add(m)
                    oura.append(m)
        return out

    plevres: dict[str, list[tuple[float, float]]] = {}
    kentra: dict[str, Simeio] = {}
    psila: list[str] = []
    for i, km in enumerate(kom):
        if km.kentro is not None:
            mhkh = tuple(
                sum(kom[j].platos for j in sarwse(pleura(i, s), i, lambda m: kom[m].pagkos)) for s in (-1.0, 1.0)
            )
            plevres.setdefault(km.kentro, []).append((mhkh[0], mhkh[1]))
            kentra.setdefault(km.kentro, kentra_g[i])
        if km.psilo:
            ola = [sarwse(pleura(i, s), i, lambda m: True) for s in (-1.0, 1.0)]
            if all(any(kom[j].kentro is not None for j in o) for o in ola):
                psila.append(km.n)
    omades: dict[int, list[int]] = {}
    for i, t in enumerate(toix):
        omades.setdefault(t, []).append(i)
    return Analysi(plevres, psila, kentra, omades, toix, kom, g)
