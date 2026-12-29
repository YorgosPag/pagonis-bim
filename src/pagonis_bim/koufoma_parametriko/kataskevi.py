"""Από παράμετροι σε κλειστά στερεά: κάσα, κολονάκι, φύλλα, πηχάκια, υαλοπίνακας, σιδερικά, ρολό (ADR-0035).

Κάθε διάσταση διατομής έρχεται από κατάλογο (``katalogoi/*.json``) που γράφει την πηγή του. Ό,τι δεν έχει πηγή το
λέει ο κατάλογος. Κανένα κομμάτι δεν μπαίνει μέσα σε άλλο: όπου δύο κομμάτια συναντιούνται, ακουμπούν σε επίπεδο.
"""

from __future__ import annotations

import itertools
import json
import math
from dataclasses import dataclass, replace
from importlib import resources
from pathlib import Path
from typing import Any

import shapely

from .geometria import Simeio2, Stereo, dachtylidi, dachtylidi_kyklou, kouti, prisma

PROFIL, LASTICHA, TZAMI, SIDERIKA, ROLO = "profil", "lasticha", "tzami", "siderika", "rolo"
APOSTATIS = "apostatis"  # το πλαίσιο που κρατά χωριστά τα τζάμια ενός υαλοπίνακα
ENIAIO = "eniaio"  # υαλοπίνακας ένα σώμα: η σύνθεση δεν έχει πηγή

KASA, FYLLO, PICHAKI, YALOPINAKAS = "kasa", "fyllo", "pichaki", "yalopinakas"
XEROULI, MENTESES_KATO, MENTESES_PANO = "xerouli", "menteses_kato", "menteses_pano"
SYROMENA = ("syromeno", "syromeno_statero")  # «tropos» του καταλόγου
KOUTI, AXONAS, TYLIGMENO, ODIGOS = "kouti", "axonas", "tyligmeno", "odigos"
TYPIKO, PROTO, TERMATIKO = "typiko", "proto", "termatiko"

Kleidi = tuple[str, int]


def fortose_katalogo(onoma: str) -> dict[str, Any]:
    """Κατάλογος του πακέτου με όνομα, ή αρχείο .json με διαδρομή."""
    if onoma.endswith(".json"):
        keimeno = Path(onoma).read_text(encoding="utf-8")
    else:
        keimeno = (resources.files(__package__) / "katalogoi" / f"{onoma.lower()}.json").read_text(encoding="utf-8")
    d: dict[str, Any] = json.loads(keimeno)
    if not d.get("pigi"):
        raise ValueError(f"ο κατάλογος {onoma} δεν γράφει πηγή")
    return d


DIAIRESEIS = ("mesi", "isa_tzamia")


@dataclass(frozen=True)
class Parametroi:
    """Ένα κούφωμα. Μήκη σε χιλ. ``ypsos`` είναι το ύψος της κάσας, χωρίς το κουτί του ρολού."""

    platos: float
    ypsos: float
    fylla: int = 1
    fora: str = "aristera"  # μεντεσέδες του μονόφυλλου, όπως φαίνεται από έξω: aristera, dexia ή pano (ανάκλιση)
    statero: bool = False
    seira: str | None = "aluplast_ideal_4000"  # None = μόνο το ρολό, κάσα και φύλλα δεν χτίζονται
    tzami_pachos: float | None = None  # None = του καταλόγου
    tzami_synthesi: str | None = None  # π.χ. «4-12-4-12-4» από έξω· None = του καταλόγου· «eniaio» = ένα σώμα
    rolo: str | None = None  # κατάλογος ρολού
    fyllaraki: str | None = None  # κατάλογος φυλλαριού με πίνακα διαμέτρων· None = το φυλλαράκι του ρολού
    xerouli_ypsos: float | None = None  # άξονας του χερουλιού πάνω από την κάτω ακμή της κάσας· None = μισό ύψος
    vathos_koutiou: float | None = None  # None = του καταλόγου
    kouti_thesi: float | None = None  # έξω όψη του κουτιού από την έξω όψη της κάσας· None = από την κουρτίνα
    fyllarakia_mm: tuple[float, float, float] | None = None  # ύψη πρώτο, τυπικό (= βήμα), τερματικό· None = καταλόγου
    y_kasas: float = 0.0  # έξω όψη της νέας κάσας από την έξω όψη της παλιάς· αρνητικό = πιο έξω
    vythisi: float = 0.0  # πόσο κατεβαίνει το κάτω προφίλ της κάσας κάτω από το τελικό δάπεδο
    diairesi: str = "mesi"  # σταθερό και συρόμενο: κολονάκι στη μέση, ή εκεί που τα δύο ορατά τζάμια βγαίνουν ίσα

    def elegxos(self) -> None:
        if not (math.isfinite(self.platos) and math.isfinite(self.ypsos) and self.platos > 0 and self.ypsos > 0):
            raise ValueError("πλάτος και ύψος: θετικοί αριθμοί")
        if self.fylla not in (1, 2):
            raise ValueError("φύλλα: 1 ή 2")
        if not (math.isfinite(self.y_kasas) and math.isfinite(self.vythisi) and self.vythisi >= 0):
            raise ValueError("βύθιση της κάσας: μηδέν ή θετικός αριθμός")
        if self.diairesi not in DIAIRESEIS:
            raise ValueError(f"διαίρεση: {' ή '.join(DIAIRESEIS)}")
        if self.fora not in ("aristera", "dexia", "pano") or (self.fora == "pano" and self.fylla == 2):
            raise ValueError("φορά: aristera, dexia, ή pano μόνο στο μονόφυλλο")


@dataclass(frozen=True)
class Koufoma:
    p: Parametroi
    mere: dict[Kleidi, tuple[Stereo, ...]]
    fyllarakia: tuple[tuple[str, float], ...]  # (είδος, κάτω ακμή) από κάτω προς τα πάνω
    fatnomata: tuple[tuple[float, float], ...]  # ακμές «εικονικής κάσας» κάθε φύλλου
    emvado_tzamiou_mm2: float  # ορατός υαλοπίνακας
    ypsos_koutiou: float
    piges: tuple[str, ...]

    @property
    def ypsos_synoliko(self) -> float:
        return self.p.ypsos + self.ypsos_koutiou


def _zeygi(d: Any) -> list[Simeio2]:
    return [(float(a), float(b)) for a, b in d]


def _polygono(n: int, aktina: float, strofi: float = 0.0) -> list[Simeio2]:
    return [
        (aktina * math.cos(strofi + 2 * math.pi * i / n), aktina * math.sin(strofi + 2 * math.pi * i / n))
        for i in range(n)
    ]


def diatomi_fyllarakiou(pachos: float, ypsos: float) -> list[Simeio2]:
    """Οκτάγωνη διατομή, βάθος κεντραρισμένο στο 0, κάτω ακμή στο 0 (όπως το ``SlatProfile``)."""
    b, h = pachos / 2, ypsos
    k, q = min(5.0, h / 4), b * 0.55
    return [(-q, 0.0), (q, 0.0), (b, k), (b, h - k), (q, h), (-q, h), (-b, h - k), (-b, k)]


def _kolonaki(k: dict[str, Any], xc: float, H: float) -> list[Stereo]:
    """Το κολονάκι γύρω από το ``xc``. Τα άκρα του κόβονται πάνω στη διατομή της οριζόντιας κάσας, λωρίδα λωρίδα."""
    kasa = _zeygi(k["tmimata"]["kasa"])
    kol = shapely.Polygon([(xc + h, d) for d, h in _zeygi(k["tmimata"]["kolonaki"])])
    y: list[float] = []
    for d in sorted({d for d, _ in kasa}):  # τα βάθη όπου αλλάζει το πάνω περίγραμμα της κάσας
        if not y or d - y[-1] > 0.05:
            y.append(d)

    def pano(m: float) -> float:
        return max(
            p[1] + (q[1] - p[1]) * (m - p[0]) / (q[0] - p[0])
            for p, q in zip(kasa, [*kasa[1:], kasa[0]], strict=True)
            if min(p[0], q[0]) <= m <= max(p[0], q[0]) and p[0] != q[0]
        )

    res = []
    for a, b in itertools.pairwise(y):
        # μέσα στη λωρίδα το περίγραμμα είναι ευθεία: δύο εσωτερικά σημεία δίνουν τις άκρες της
        h1, h2 = pano(a + (b - a) / 4), pano(b - (b - a) / 4)
        ha, hb = h1 - (h2 - h1) / 2, h2 + (h2 - h1) / 2

        def klisi(q: Simeio2, a: float = a, b: float = b, ha: float = ha, hb: float = hb) -> float:
            return ha + (hb - ha) * (q[1] - a) / (b - a)

        for g in shapely.get_parts(kol.intersection(shapely.box(xc - 1e3, a, xc + 1e3, b))):
            if g.geom_type == "Polygon" and g.area > 0.01:
                poly = [(round(u, 3), round(v, 3)) for u, v in g.exterior.coords[:-1]]
                res.append(prisma(poly, "z", klisi, lambda q, f=klisi: H - f(q), PROFIL))  # type: ignore[misc]
    return res


def pichaki_gia(k: dict[str, Any], tzami: float) -> dict[str, Any]:
    """Το πηχάκι του καταλόγου για αυτό το πάχος υαλοπίνακα."""
    for q in k["pichakia"]:
        if q["tzami"][0] <= tzami <= q["tzami"][1]:
            return dict(q)
    dektos = ", ".join(f"{q['tzami'][0]:g}–{q['tzami'][1]:g}" for q in k["pichakia"])
    raise ValueError(f"υαλοπίνακας {tzami:g} χιλ.: ο κατάλογος της {k['seira']} έχει πηχάκι για {dektos}")


def synthesi_tzamiou(p: Parametroi, k: dict[str, Any]) -> tuple[float, ...]:
    """Πάχη από έξω προς τα μέσα: τζάμι, κενό, τζάμι … Κενή όταν ο υαλοπίνακας μένει ένα σώμα.

    Το άθροισμα πρέπει να είναι το πάχος του υαλοπίνακα, αλλιώς σφάλμα."""
    if p.tzami_synthesi == ENIAIO:
        return ()
    t = float(k["tzami_pachos"] if p.tzami_pachos is None else p.tzami_pachos)
    keimeno = p.tzami_synthesi or k.get("syntheseis", {}).get(f"{t:g}")
    if keimeno is None:
        return ()
    try:
        d = tuple(float(x.replace(",", ".")) for x in keimeno.split("-"))
    except ValueError:
        d = ()
    if len(d) % 2 == 0 or not all(math.isfinite(x) and x > 0 for x in d):
        raise ValueError(f"σύνθεση υαλοπίνακα «{keimeno}»: τζάμι-κενό-τζάμι, π.χ. 4-16-4")
    if abs(sum(d) - t) > 0.01:
        raise ValueError(f"σύνθεση υαλοπίνακα «{keimeno}»: άθροισμα {sum(d):g} χιλ., το πάχος είναι {t:g}")
    return d


def perigrafi_synthesis(d: tuple[float, ...]) -> str | None:
    if not d:
        return None
    n = len(d) // 2 + 1
    return f"{ {1: 'μονό', 2: 'διπλό', 3: 'τριπλό'}.get(n, f'{n} τζάμια') }, {'-'.join(f'{x:g}' for x in d)}"


def _tzamia(
    p: Parametroi, k: dict[str, Any], xa: float, xb: float, za: float, zb: float, y0: float
) -> tuple[Stereo, ...]:
    """Ο υαλοπίνακας στο ορθογώνιο: ένα σώμα ανά τζάμι και ένας αποστάτης σε κάθε κενό. Το κενό δεν είναι σώμα."""
    d = synthesi_tzamiou(p, k)
    if not d:
        t = float(k["tzami_pachos"] if p.tzami_pachos is None else p.tzami_pachos)
        return (kouti(xa, xb, y0, y0 + t, za, zb, TZAMI),)
    r = fortose_katalogo("yalopinakas")
    h0 = float(r["apostatis_apo_akmi"])
    h1 = h0 + float(r["apostatis_ypsos"])
    y = [y0 + sum(d[:i]) for i in range(len(d) + 1)]
    tzamia = [kouti(xa, xb, y[i], y[i + 1], za, zb, TZAMI) for i in range(0, len(d), 2)]
    kena = [
        dachtylidi([(y[i], h0), (y[i + 1], h0), (y[i + 1], h1), (y[i], h1)], xa, xb, za, zb, APOSTATIS)
        for i in range(1, len(d), 2)
    ]
    return (*tzamia, *kena)


def _anoigomeno(p: Parametroi, k: dict[str, Any]) -> tuple[dict[Kleidi, tuple[Stereo, ...]], list[Any], float]:
    W, H = p.platos, p.ypsos
    m: dict[Kleidi, tuple[Stereo, ...]] = {}
    T = {n: _zeygi(q) for n, q in k["tmimata"].items()}
    kasa = [dachtylidi(T["kasa"], 0, W, 0, H, PROFIL)]
    s = float(k["kolonaki_metatopisi"])
    if p.fylla == 2:
        kasa += _kolonaki(k, W / 2, H)
        fat = [(0.0, W / 2 + s), (W / 2 - s, W)]
    else:
        fat = [(0.0, W)]
    kasa += [dachtylidi(T["kasa_lasticho"], xa, xb, 0, H, LASTICHA) for xa, xb in fat]
    m[(KASA, 0)] = tuple(kasa)

    t = float(k["tzami_pachos"] if p.tzami_pachos is None else p.tzami_pachos)
    pich = T[pichaki_gia(k, t)["tmima"]]
    y0 = float(k["tzami_exo_opsi"])
    # το λάστιχο του πηχακιού ακουμπά στη μέσα όψη του υαλοπίνακα
    las = [(d + y0 + t - float(k["lasticho_mesa_gia_opsi"]), h) for d, h in T["tzami_lasticho_mesa"]]
    a = float(k["tzami_akmi"])
    z1 = max(h for _, h in T["fyllo"])
    emvado = 0.0
    for i, (xa, xb) in enumerate(fat):
        m[(FYLLO, i)] = (
            dachtylidi(T["fyllo"], xa, xb, 0, H, PROFIL),
            dachtylidi(T["fyllo_lasticho_mesa"], xa, xb, 0, H, LASTICHA),
        )
        m[(PICHAKI, i)] = (dachtylidi(pich, xa, xb, 0, H, PROFIL),)
        m[(YALOPINAKAS, i)] = (
            *_tzamia(p, k, xa + a, xb - a, a, H - a, y0),
            dachtylidi(T["tzami_lasticho_exo"], xa, xb, 0, H, LASTICHA),
            dachtylidi(las, xa, xb, 0, H, LASTICHA),
        )
        emvado += (xb - xa - 2 * z1) * (H - 2 * z1)
        if p.statero:
            continue
        aristera = (i == 0) if p.fylla == 2 else p.fora == "aristera"
        xm, ym = k["mentese_thesi"]
        ypsos_x = H / 2 if p.xerouli_ypsos is None else p.xerouli_ypsos
        yf, xa_x = float(k["fyllo_mesa_opsi"]), float(k["xerouli_apostasi"])
        if p.fora == "pano" and p.fylla == 1:
            tomi = [(ym + v, H - xm + u) for u, v in _polygono(8, 6.0, math.pi / 8)]
            for eidos, xk in ((MENTESES_KATO, 0.8 * W), (MENTESES_PANO, 0.2 * W)):
                m[(eidos, i)] = (prisma(tomi, "x", xk - 46.0, xk + 46.0, SIDERIKA),)
            m[(XEROULI, i)] = _xerouli(W / 2, yf, xa_x, orizontio=True)
            continue
        x = xa + xm if aristera else xb - xm
        kyklos = [(x + u, ym + v) for u, v in _polygono(8, 6.0, math.pi / 8)]
        for eidos, zk in ((MENTESES_KATO, 53.0), (MENTESES_PANO, H - 145.0)):
            m[(eidos, i)] = (prisma(kyklos, "z", zk, zk + 92.0, SIDERIKA),)
        m[(XEROULI, i)] = _xerouli(xb - xa_x if aristera else xa + xa_x, yf, ypsos_x)
    return m, fat, emvado


def _xerouli(x: float, y: float, z: float, *, orizontio: bool = False) -> tuple[Stereo, ...]:
    """Ροζέτα, λαιμός και λαβή προς τα κάτω (θέση κλειστό). Το σχήμα είναι σχηματικό, χωρίς πηγή.

    ``orizontio``: πάνω σε οριζόντιο προφίλ, κεντραρισμένο στο ``x``."""

    def pano_se(poly: list[Simeio2]) -> list[Simeio2]:
        return [(x + v + 44, z + u) for u, v in poly] if orizontio else [(x + u, z + v) for u, v in poly]

    def okta(b: float, h: float, c: float) -> list[Simeio2]:
        return [(-b + c, -h), (b - c, -h), (b, -h + c), (b, h - c), (b - c, h), (-b + c, h), (-b, h - c), (-b, -h + c)]

    rozeta = pano_se(okta(14, 35, 4))
    laimos = pano_se(_polygono(8, 9.0, math.pi / 8))
    lavi = pano_se([(u, v - 55) for u, v in okta(10.5, 68, 5)])
    return (
        prisma(rozeta, "y", y, y + 10, SIDERIKA),
        prisma(laimos, "y", y + 10, y + 40, SIDERIKA),
        prisma(lavi, "y", y + 40, y + 55, SIDERIKA),
    )


def elegxos_tzamiou(k: dict[str, Any], tzami: float) -> None:
    """Σφάλμα αν η σειρά δεν παίρνει υαλοπίνακα με αυτό το πάχος."""
    if "pichakia" in k:
        pichaki_gia(k, tzami)
    elif tzami != k["tzami_pachos"]:
        raise ValueError(f"{k['seira']}: υαλοπίνακας {k['tzami_pachos']:g} χιλ., άλλο πάχος δεν έχει πηγή")


def _syromeno(p: Parametroi, k: dict[str, Any]) -> tuple[dict[Kleidi, tuple[Stereo, ...]], list[Any], float]:
    if p.fylla != 2:
        raise ValueError(f"{k['seira']}: μόνο δίφυλλο")
    if p.tzami_pachos is not None:
        elegxos_tzamiou(k, p.tzami_pachos)
    W, H = p.platos, p.ypsos
    m: dict[Kleidi, tuple[Stereo, ...]] = {(KASA, 0): (dachtylidi(_zeygi(k["tmimata"]["kasa"]), 0, W, 0, H, PROFIL),)}
    fyllo = _zeygi(k["tmimata"]["fyllo"])
    lasticha = [_zeygi(k["tmimata"][n]) for n in ("tzami_lasticho_exo", "tzami_lasticho_mesa")]
    # τα δύο φύλλα σκεπάζονται στη μέση κατά ένα ολόκληρο προφίλ
    h0 = min(h for _, h in fyllo)
    s = h0 + float(k["fyllo_ypsos"]) / 2
    fat = [(0.0, W / 2 + s), (W / 2 - s, W)]
    a, y0 = float(k["tzami_akmi"]), float(k["tzami_exo_opsi"])
    z1 = max(h for _, h in fyllo)
    # όπως στη φορά του μονόφυλλου: «aristera» = το αριστερό φύλλο τρέχει στην έξω τροχιά
    exo = 0 if p.fora == "aristera" else 1
    for i, (xa, xb) in enumerate(fat):
        dy = float(k["trochies"][0 if i == exo else 1])
        m[(FYLLO, i)] = (dachtylidi(fyllo, xa, xb, 0, H, PROFIL).metakinisi(0, dy, 0),)
        m[(YALOPINAKAS, i)] = tuple(
            q.metakinisi(0, dy, 0)
            for q in (
                *_tzamia(p, k, xa + a, xb - a, a, H - a, y0),
                *(dachtylidi(q, xa, xb, 0, H, LASTICHA) for q in lasticha),
            )
        )
    emvado = (W - 2 * z1 - float(k["fyllo_ypsos"])) * (H - 2 * z1)
    return m, fat, emvado


def _psila(k: dict[str, Any], tmima: str) -> float:
    return max(float(h) for _, h in k["tmimata"][tmima])


def apostasi_kolonakiou(p: Parametroi, k: dict[str, Any]) -> float:
    """Άξονας του κολονακιού από την άκρη της κάσας στην πλευρά του σταθερού.

    Ορατό σταθερό = c + s - 2·κάσα, ορατό συρόμενο = W - c + s - 2·φύλλο. Ίσα όταν c = W/2 - (φύλλο - κάσα)."""
    if p.diairesi == "mesi":
        return p.platos / 2
    return p.platos / 2 - (_psila(k, "fyllo") - _psila(k, "kasa"))


def diastaseis_fyllou(p: Parametroi, k: dict[str, Any]) -> tuple[float, float] | None:
    """Εξωτερικό πλάτος και ύψος του συρόμενου φύλλου (χιλ.), μόνο για σταθερό και συρόμενο."""
    if k["tropos"] != "syromeno_statero":
        return None
    h0 = min(float(h) for _, h in k["tmimata"]["fyllo"])
    platos = p.platos - apostasi_kolonakiou(p, k) + float(k["kolonaki_metatopisi"]) - 2 * h0
    return platos, p.ypsos + p.vythisi - float(k["fyllo_pano_katevasma"]) - 2 * h0


def ektos_orion(p: Parametroi, k: dict[str, Any]) -> list[str]:
    """Όσα μέτρα περνούν τα ``oria`` του καταλόγου. Χωρίς ``oria`` δεν ελέγχεται τίποτα."""
    o, res = k.get("oria", {}), []
    for onoma, kleidi, metra in (
        ("κούφωμα", "koufoma", (p.platos, p.ypsos + p.vythisi)),
        ("συρόμενο φύλλο", "fyllo", diastaseis_fyllou(p, k)),
    ):
        if metra is None:
            continue
        for ti, orio, praxi in (("πάνω από το μέγιστο", "megisto", 1), ("κάτω από το ελάχιστο", "elachisto", -1)):
            q = o.get(f"{kleidi}_{orio}")
            if q and any(praxi * (m - float(x)) > 0 for m, x in zip(metra, q, strict=True)):
                res.append(f"{onoma} {metra[0]:g}×{metra[1]:g} χιλ., {ti} του καταλόγου {q[0]:g}×{q[1]:g}")
        logos = o.get(f"{kleidi}_logos_megistos")
        if logos and metra[1] / metra[0] > float(logos):
            res.append(f"{onoma} {metra[0]:g}×{metra[1]:g} χιλ., πιο ψηλόστενο από 1:{logos:g} του καταλόγου")
    return res


def _syromeno_statero(p: Parametroi, k: dict[str, Any]) -> tuple[dict[Kleidi, tuple[Stereo, ...]], list[Any], float]:
    """Ένα σταθερό φύλλο (υαλοπίνακας μέσα στην κάσα) και ένα συρόμενο στη μέσα πλευρά.

    ``fora`` όπως στα συρόμενα: το φύλλο της έξω τροχιάς, εδώ το σταθερό. Στη θέση του σταθερού φύλλου μπαίνουν το
    κολονάκι και το πηχάκι του. Το προσαρμογικό τρέχει γύρω από το άνοιγμα του συρόμενου."""
    if p.fylla != 2:
        raise ValueError(f"{k['seira']}: μόνο δίφυλλο")
    t = float(k["tzami_pachos"] if p.tzami_pachos is None else p.tzami_pachos)
    W, H = p.platos, p.ypsos
    T = {n: _zeygi(q) for n, q in k["tmimata"].items()}
    pich = T[pichaki_gia(k, t)["tmima"]]
    s, a, y0 = (float(k[x]) for x in ("kolonaki_metatopisi", "tzami_akmi", "tzami_exo_opsi"))
    ex = 0 if p.fora == "aristera" else 1
    c = apostasi_kolonakiou(p, k)
    xc = c if ex == 0 else W - c
    fat = [(0.0, xc + s), (xc - s, W)]
    (ea, eb), (sa, sb) = fat[ex], fat[1 - ex]
    m: dict[Kleidi, tuple[Stereo, ...]] = {}
    ka = min(h for _, h in T["odigos_kato"])  # οι οδηγοί πατούν στην κάσα και σταματούν στα πλαϊνά της
    m[(KASA, 0)] = (
        dachtylidi(T["kasa"], 0, W, 0, H, PROFIL),
        dachtylidi(T["prosarmogi"], sa, sb, 0, H, PROFIL),
        prisma(T["odigos_kato"], "x", ka, W - ka, PROFIL),
        prisma([(d, H - h) for d, h in T["odigos_pano"]], "x", ka, W - ka, PROFIL),
    )

    def yalopinakas(xa: float, xb: float, za: float, zb: float) -> tuple[Stereo, ...]:
        return (
            *_tzamia(p, k, xa + a, xb - a, za + a, zb - a, y0),
            *(dachtylidi(T[n], xa, xb, za, zb, LASTICHA) for n in ("tzami_lasticho_exo", "tzami_lasticho_mesa")),
        )

    m[(FYLLO, ex)] = tuple(_kolonaki(k, xc, H))
    m[(PICHAKI, ex)] = (dachtylidi(pich, ea, eb, 0, H, PROFIL),)
    m[(YALOPINAKAS, ex)] = yalopinakas(ea, eb, 0, H)
    # το συρόμενο: ο υαλοπίνακας και το πηχάκι κάθονται στο φύλλο όπως στην κάσα, πιο μέσα κατά «fyllo_pichaki»
    dy, e, zp = float(k["fyllo_vathos"]), float(k["fyllo_pichaki"]), H - float(k["fyllo_pano_katevasma"])
    m[(FYLLO, 1 - ex)] = (dachtylidi(T["fyllo"], sa, sb, 0, zp, PROFIL).metakinisi(0, dy, 0),)
    m[(PICHAKI, 1 - ex)] = (dachtylidi(pich, sa + e, sb - e, e, zp - e, PROFIL).metakinisi(0, dy, 0),)
    m[(YALOPINAKAS, 1 - ex)] = tuple(q.metakinisi(0, dy, 0) for q in yalopinakas(sa + e, sb - e, e, zp - e))
    z1, z2 = max(h for _, h in T["kasa"]), max(h for _, h in T["fyllo"])
    emvado = (eb - ea - 2 * z1) * (H - 2 * z1) + (sb - sa - 2 * z2) * (zp - 2 * z2)
    return m, fat, emvado


def eleythero(p: Parametroi, k: dict[str, Any]) -> tuple[float, float] | None:
    """Καθαρό πλάτος και ύψος με το συρόμενο φύλλο ανοιχτό (χιλ.), μόνο για σταθερό και συρόμενο.

    Ανοιχτό = το φύλλο φτάνει στο απέναντι πλαϊνό με το κενό που έχει κλειστό. Το πλάτος το ορίζει ό,τι προεξέχει
    περισσότερο: το προσαρμογικό στο κολονάκι ή η πίσω ακμή του φύλλου. Αναστολέας και χερούλι δεν μετριούνται."""
    if k["tropos"] != "syromeno_statero":
        return None
    h = _psila(k, "prosarmogi")
    fyllo = diastaseis_fyllou(p, k)
    assert fyllo is not None
    kolonaki = apostasi_kolonakiou(p, k) - float(k["kolonaki_metatopisi"]) + h
    piso_akmi = min(float(z) for _, z in k["tmimata"]["fyllo"]) + fyllo[0]
    return p.platos - h - max(kolonaki, piso_akmi), p.ypsos + p.vythisi - 2 * h


def katalogos_rolou(rolo: str, fyllaraki: str | None = None) -> dict[str, Any]:
    """Το κουτί, ο οδηγός και ο άξονας του ``rolo`` με το φυλλαράκι του ``fyllaraki``· None = του ``rolo``."""
    r = fortose_katalogo(rolo)
    if fyllaraki is None:
        return r
    f = fortose_katalogo(fyllaraki)
    if f["axonas_diametros"] != r["axonas_diametros"]:
        raise ValueError(f"φυλλαράκι {f['kodikos']}: πίνακας για άξονα {f['axonas_diametros']:g}, όχι του κουτιού")
    return r | {
        "fyllaraki_ypsos": f["ypsos"],
        "proto_ypsos": f["ypsos"],
        "fyllaraki_pachos": f["pachos"],
        "fyllaraki_pigi": f["pigi"],
        "fyllaraki_diafora": None,
        "pinakas": f,
    }


CHORA, ORIAKA, DEN_CHORA, EKTOS_PINAKA = "χωρά", "χωρά οριακά", "δεν χωρά", "εκτός πίνακα"


@dataclass(frozen=True)
class Tyligma:
    """Το ρολό όλο ανοιχτό."""

    ypsos: float  # ύψος κουρτίνας που τυλίγεται
    diametros: float | None  # None = το ύψος περνά την τελευταία γραμμή του πίνακα
    megisti: float  # όση χωρά στο κουτί γύρω από τον άξονα, με τον αέρα του καταλόγου σε κάθε πλευρά
    choros: float  # το ίδιο χωρίς αέρα
    grammi: float | None = None  # η γραμμή του πίνακα κατασκευαστή· None = από τον τύπο
    alles: tuple[tuple[str, float | None, float, str], ...] = ()  # άλλη πηγή: όνομα, διάμετρος, επιπλέον χώρος, κρίση

    @property
    def chora(self) -> bool:
        return self.diametros is not None and self.diametros <= self.megisti

    @property
    def krisi(self) -> str:
        """``χωρά οριακά``: μπαίνει στο κουτί αλλά με λιγότερο αέρα, ή άλλη πηγή λέει ότι δεν μπαίνει."""
        if self.diametros is None:
            return EKTOS_PINAKA
        if self.diametros > self.choros:
            return DEN_CHORA
        return CHORA if self.chora and all(k == CHORA for *_, k in self.alles) else ORIAKA


def _grammi(ypsos: float, pinakas: Any) -> tuple[float | None, float | None]:
    """Η πρώτη γραμμή του πίνακα που καλύπτει το ύψος: (ύψος, διάμετρος)."""
    return min(((float(h), float(d)) for h, d in pinakas if h >= ypsos), default=(None, None))


def _alli_pigi(ypsos: float, q: dict[str, Any], choros: float) -> tuple[str, float | None, float, str]:
    _, d = _grammi(ypsos, q["diametroi"])
    epipleon = float(q["choros_epipleon"])
    krisi = EKTOS_PINAKA if d is None else (CHORA if d + epipleon <= choros else DEN_CHORA)
    return str(q["pigi"]), d, epipleon, krisi


def tyligma(ypsos: float, r: dict[str, Any]) -> Tyligma:
    """Διάμετρος από τον πίνακα του κατασκευαστή, στην πρώτη γραμμή που καλύπτει το ύψος μαζί με ό,τι μένει στο κουτί.

    Χωρίς πίνακα: εμβαδό του ρολού = ύψος × πάχος φυλλαριού, γύρω από τον άξονα."""
    axonas, t = float(r["axonas_diametros"]), float(r["fyllaraki_pachos"])
    tx, meta = float(r["toixoma"]), float(r["axonas_apo_kourtina"]) + float(r["kourtina_apo_exo_koutiou"])
    choros = min(float(r["ypsos"]) - 2 * tx, 2 * (float(r["vathos"]) - tx - meta), 2 * (meta - tx))
    megisti = choros - 2 * float(r["aeras_rolou"])
    pin = r.get("pinakas")
    if pin is None:
        return Tyligma(ypsos, math.sqrt(axonas**2 + 4 * ypsos * t / math.pi), megisti, choros)
    olo = ypsos + float(pin["ypsos_sto_kouti"])
    h, d = _grammi(olo, pin["diametroi"])
    alles = tuple(_alli_pigi(olo, q, choros) for q in pin.get("alles_piges", ()))
    return Tyligma(olo, d, megisti, choros, h, alles)


def ektos_orion_rolou(platos: float, ypsos: float, r: dict[str, Any]) -> list[str]:
    """Πλάτος και εμβαδόν της κουρτίνας πάνω από όσο επιτρέπει ο πίνακας του φυλλαριού."""
    pin = r.get("pinakas")
    if pin is None:
        return []
    res, m2 = [], platos * ypsos / 1e6
    if platos > float(pin["platos_megisto"]):
        res.append(f"ρολό: πλάτος {platos:g}, επιτρέπεται ως {pin['platos_megisto']:g}")
    if m2 > float(pin["emvado_megisto_m2"]):
        res.append(f"ρολό: εμβαδόν {m2:.2f} m², επιτρέπεται ως {pin['emvado_megisto_m2']:g}")
    return res


def _rolo(
    p: Parametroi, r: dict[str, Any], y_kourtinas: float
) -> tuple[dict[Kleidi, tuple[Stereo, ...]], list[tuple[str, float]]]:
    W, H = p.platos, p.ypsos
    D = float(r["vathos"] if p.vathos_koutiou is None else p.vathos_koutiou)
    Y, tx, ks = float(r["ypsos"]), float(r["toixoma"]), float(r["schismi_platos"]) / 2
    a = y_kourtinas - float(r["kourtina_apo_exo_koutiou"]) if p.kouti_thesi is None else p.kouti_thesi
    c = y_kourtinas
    if not a + tx < c - ks < c + ks < a + D - tx:
        raise ValueError("η σχισμή του κουτιού δεν πέφτει πάνω στην κουρτίνα")
    kap = float(r["kapaki"])
    tomi = [
        (c + ks, H), (a + D, H), (a + D, H + Y), (a, H + Y), (a, H), (c - ks, H), (c - ks, H + tx), (a + tx, H + tx),
        (a + tx, H + Y - tx), (a + D - tx, H + Y - tx), (a + D - tx, H + tx), (c + ks, H + tx),
    ]  # fmt: skip
    m: dict[Kleidi, tuple[Stereo, ...]] = {
        (KOUTI, 0): (
            prisma(tomi, "x", kap, W - kap, ROLO),
            kouti(0, kap, a, a + D, H, H + Y, ROLO),
            kouti(W - kap, W, a, a + D, H, H + Y, ROLO),
        )
    }
    kentro = (c + float(r["axonas_apo_kourtina"]), H + Y / 2)
    # κλειστή κουρτίνα: μένει τυλιγμένη στον άξονα μόνο η τελευταία στροφή
    R = float(r["axonas_diametros"]) / 2 / math.cos(math.pi / 8) / math.cos(math.pi / 16) + float(r["fyllaraki_pachos"])
    axonas = _polygono(8, float(r["axonas_diametros"]) / 2 / math.cos(math.pi / 8), math.pi / 8)
    m[(AXONAS, 0)] = (prisma([(kentro[0] + u, kentro[1] + v) for u, v in axonas], "x", kap, W - kap, ROLO),)
    e = float(r["perithorio_akrou"])
    n = 16
    esoteriko = _polygono(n, float(r["axonas_diametros"]) / 2 / math.cos(math.pi / 8) / math.cos(math.pi / n), 0)
    m[(TYLIGMENO, 0)] = (dachtylidi_kyklou(kentro, _polygono(n, R), esoteriko, kap + e, W - kap - e, ROLO),)
    ow, od, ot = (float(r[x]) for x in ("odigos_platos", "odigos_vathos", "odigos_toixoma"))
    u0, u1 = c - od / 2, c + od / 2
    u = [(0, u0), (ow, u0), (ow, u0 + ot), (ot, u0 + ot), (ot, u1 - ot), (ow, u1 - ot), (ow, u1), (0.0, u1)]
    m[(ODIGOS, 0)] = (prisma(u, "z", 0, H, ROLO),)
    m[(ODIGOS, 1)] = (prisma([(W - x, y) for x, y in u], "z", 0, H, ROLO),)

    b = float(r["fyllaraki_pachos"]) / 2
    hp, p1, ht = p.fyllarakia_mm or tuple(float(r[x]) for x in ("proto_ypsos", "fyllaraki_ypsos", "termatiko_ypsos"))
    bt = float(r["termatiko_pachos"]) / 2

    for eidos, bb, hh in ((TYPIKO, b, p1), (PROTO, b, hp), (TERMATIKO, bt, ht)):
        m[(eidos, 0)] = (prisma([(c + y, z) for y, z in diatomi_fyllarakiou(2 * bb, hh)], "x", e, W - e, ROLO),)
    plithos = max(0, math.ceil((H - hp - ht) / p1 - 1e-3))
    fyl = [(TERMATIKO, 0.0)] + [(TYPIKO, ht + i * p1) for i in range(plithos)] + [(PROTO, ht + plithos * p1)]
    if fyl[-1][1] + hp > H + Y - tx:
        raise ValueError("η κουρτίνα δεν χωρά στο κουτί")
    return m, fyl


def kataskevase(p: Parametroi, y_kourtinas: float = -62.0) -> Koufoma:
    """``y_kourtinas``: άξονας της κουρτίνας από την έξω όψη της κάσας (αρνητικό = έξω)."""
    p.elegxos()
    m: dict[Kleidi, tuple[Stereo, ...]] = {}
    fat: list[Any] = []
    emvado = 0.0
    piges: list[str] = []
    if p.seira is not None:
        k = fortose_katalogo(p.seira)
        chtise = {"syromeno": _syromeno, "syromeno_statero": _syromeno_statero}.get(k["tropos"], _anoigomeno)
        m, fat, emvado = chtise(replace(p, ypsos=p.ypsos + p.vythisi), k)
        if p.y_kasas or p.vythisi:
            m = {q: tuple(s.metakinisi(0, p.y_kasas, -p.vythisi) for s in st) for q, st in m.items()}
        piges.append(str(k["pigi"]))
    fyl: list[tuple[str, float]] = []
    ypsos_koutiou = 0.0
    if p.rolo is not None:
        r = katalogos_rolou(p.rolo, p.fyllaraki)
        if p.y_kasas and y_kourtinas + float(r["odigos_vathos"]) / 2 > p.y_kasas:
            raise ValueError("η κάσα πέφτει πάνω στον οδηγό του ρολού")
        mr, fyl = _rolo(p, r, y_kourtinas)
        m |= mr
        piges.append(str(r["pigi"]))
        ypsos_koutiou = float(r["ypsos"])
    return Koufoma(p, m, tuple(fyl), tuple(fat), emvado, ypsos_koutiou, tuple(piges))
