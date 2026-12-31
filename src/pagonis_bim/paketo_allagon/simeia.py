"""Πού άλλαξε ένα στοιχείο: οι επιφάνειες του νέου που δεν υπάρχουν στο παλιό, και όσες του παλιού έφυγαν (ADR-0026).

Οι επιφάνειες συγκρίνονται επίπεδο με επίπεδο, όχι τρίγωνο με τρίγωνο: μια μικρή εγκοπή αλλάζει όλα τα τρίγωνα μιας
πλάκας, αλλά λίγα εκατοστά της επιφάνειάς της. Όλα σε μέτρα της σελίδας: (x, y, z) του IFC → (x, z, −y)."""

from __future__ import annotations

import contextlib
import json
from collections import Counter
from collections.abc import Callable, Iterator, Mapping
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import ifcopenshell
import numpy as np
import shapely
from numpy.typing import NDArray

from ..plegma import etoima_trigona, roi_plegmaton
from .apothiki import fylaxe_plegma, fylaxe_simeio, kleidi, pare_plegma, pare_simeio
from .apotypoma import KENO_SXIMA, MORFI
from .kopi import plegmata_me_opes

Trigona = NDArray[np.float64]  # (πλήθος, 3 κορυφές, 3 συντεταγμένες)


class DenMetrithike(ValueError):
    """Το σημείο αλλαγής ενός στοιχείου δεν βγήκε· το μήνυμα λέει ποια πράξη απέτυχε."""


# Σχεδιαστικές τιμές χωρίς εξωτερική πηγή, παράμετροι της εντολής.
ANOXI = 0.001  # μ.: επιφάνειες πιο κοντά από τόσο είναι η ίδια
MERIDIO_OLOU = 0.9  # από αυτό το μέρος της νέας επιφάνειας και πάνω, άλλαξε όλο το στοιχείο
ORIO_SIMEIOU = 5000  # χαρακτήρες στο paketo.json ανά στοιχείο: σημείο πιο βαρύ από τόσο γράφεται «όλο»
ERGATES = 4  # διεργασίες για τη σύγκριση: με μία, ο χρόνος του πακέτου μεγαλώνει κατά το ένα τρίτο
OLO = "olo"
Simeio = str | dict[str, list[int]]
MONADA = 0.0001  # μ.: οι συντεταγμένες γράφονται ακέραιες σε αυτή τη μονάδα
_ELAXISTO_EMVADO = 1e-7  # τ.μ.: τρίγωνο χωρίς αξιόπιστη κάθετο
_VIMA_KATHETOU = 0.002
_KANAVOS = 1e-7  # μ.: δέκα χιλιάδες φορές πιο λεπτός από την προεπιλογή της ανοχής
_PERITHORIO = 10  # ανοχές γύρω από το κουτί μιας ομάδας: οι μύτες του περιγράμματος φτάνουν ως 5 (όριο mitre)


@contextlib.contextmanager
def _praxi(onoma: str) -> Iterator[None]:
    try:
        yield
    except (shapely.errors.ShapelyError, ArithmeticError, ValueError) as e:
        raise DenMetrithike(f"{onoma}: {e}") from e


def plegmata_selidas(f: Any, gids: Mapping[str, str], apothiki: Path | None = None) -> dict[str, Trigona]:
    """GlobalId → τρίγωνα στις συντεταγμένες της σελίδας. `gids`: GlobalId → αποτύπωμα της γεωμετρίας του.

    Ό,τι χρειάστηκε τον αργό τριγωνιστή μένει στην αποθήκη, ένα στοιχείο τη φορά: σε διακοπή δεν ξαναβγαίνει."""
    ola = [f.by_guid(g) for g in sorted(gids)]
    pl = etoima_trigona(f, ola)
    pl |= plegmata_me_opes(f, [e for e in ola if e.id() not in pl])
    apo = {e.GlobalId: selidas(*pl[e.id()]) for e in ola if e.id() in pl}
    argi = {int(e.id()): e.GlobalId for e in ola if e.GlobalId not in apo}
    kleidia = {g: kleidi_plegmatos(gids[g]) for g in argi.values()}
    apo |= {g: t for g in argi.values() if (t := pare_plegma(apothiki, kleidia[g])) is not None}
    for i, korifes, trigona in roi_plegmaton(f, [f.by_guid(g) for g in argi.values() if g not in apo]):
        if len(trigona):
            apo[argi[i]] = selidas(korifes, trigona)
            fylaxe_plegma(apothiki, kleidia[argi[i]], apo[argi[i]])
    return apo


def kleidi_plegmatos(geometria: str) -> str:
    """Το `MORFI` μέσα: το ίδιο αποτύπωμα από άλλη μορφή μπορεί να σημαίνει άλλο σχήμα."""
    return f"{geometria}_{MORFI}_{ifcopenshell.version}"


def palia_plegmata(arxeio: Path, gids: Mapping[str, str], apothiki: Path | None = None) -> dict[str, Trigona]:
    return plegmata_selidas(ifcopenshell.open(str(arxeio)), gids, apothiki)


def selidas(korifes: NDArray[Any], trigona: NDArray[Any]) -> Trigona:
    v = np.asarray(korifes, dtype=np.float64)
    r: Trigona = np.stack([v[:, 0], v[:, 2], -v[:, 1]], axis=1)[np.asarray(trigona)]
    return r


def _emvado(t: Trigona) -> NDArray[np.float64]:
    r: NDArray[np.float64] = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1) / 2
    return r


def _idios_ogkos(neo: Trigona, palio: Trigona, anoxi: float) -> bool:
    """Η σύγκριση των επιφανειών δεν βλέπει τη φορά των τριγώνων· ο όγκος τη βλέπει."""
    arxi = neo.reshape(-1, 3).mean(0)
    n, p = (float(np.einsum("ij,ij->", t[:, 0], np.cross(t[:, 1], t[:, 2]))) / 6 for t in (neo - arxi, palio - arxi))
    return abs(n - p) <= anoxi * float(_emvado(neo).sum())


def _korifes(t: Trigona) -> NDArray[np.float64]:
    r: NDArray[np.float64] = np.unique(np.round(t.reshape(-1, 3), 4), axis=0)
    return r


def _metakinithike(neo: Trigona, palio: Trigona, anoxi: float) -> bool:
    """Ίδιο σχήμα σε άλλη θέση."""
    if len(neo) != len(palio):
        return False
    # πρώτα με τη σειρά των τριγώνων όπως είναι, μετά με τις κορυφές ταξινομημένες
    for a, b in ((neo.reshape(-1, 3), palio.reshape(-1, 3)), (_korifes(neo), _korifes(palio))):
        if len(a) == len(b):
            d = a - b
            if np.linalg.norm(d.mean(0)) > anoxi and np.abs(d - d.mean(0)).max() <= anoxi:
                return True
    return False


def _xoris_koina(neo: Trigona, palio: Trigona, anoxi: float) -> tuple[Trigona, Trigona]:
    """Χωρίς τα τρίγωνα που είναι ίδια και στα δύο: σχεδόν όλα, όταν η αλλαγή είναι μικρή."""

    def kleidia(t: Trigona) -> list[tuple[tuple[int, ...], ...]]:
        return [tuple(sorted(map(tuple, x))) for x in np.round(t / anoxi).astype(np.int64).tolist()]

    kn, kp = kleidia(neo), kleidia(palio)
    koina = Counter(kn) & Counter(kp)

    def ypoloipa(t: Trigona, k: list[tuple[tuple[int, ...], ...]]) -> Trigona:
        menoun, kratiso = Counter(koina), []
        for x in k:
            kratiso.append(menoun[x] <= 0)
            menoun[x] -= 1
        return t[np.array(kratiso, dtype=bool)] if k else t

    return ypoloipa(neo, kn), ypoloipa(palio, kp)


def _plegma(s: NDArray[Any]) -> NDArray[Any]:
    """Οι κορυφές πάνω σε κάναβο `_KANAVOS`: σχεδόν διπλές κορυφές και τρύπες χωρίς εμβαδό φεύγουν.
    Με αυτές η GEOS βγάζει περίγραμμα που κόβει τον εαυτό του, ή χάνει μια κανονική τρύπα δίπλα τους.

    Μένουν οι στρογγυλεμένες κορυφές, όχι και ο κάναβος ως ιδιότητα του σχήματος (δεύτερο `set_precision`): με αυτήν το
    `buffer` στρογγυλεύει και τις ενδιάμεσες τομές του, και αφήνει κέλυφος χωρίς εμβαδό μέσα σε άλλο."""
    if not shapely.is_valid(s).all():
        raise ValueError("το περίγραμμα κόβει τον εαυτό του")
    r: NDArray[Any] = shapely.set_precision(shapely.set_precision(s, _KANAVOS), 0)
    return r


def _paraleila(s: NDArray[Any], apostasi: float) -> NDArray[Any]:
    """Το περίγραμμα πιο έξω ή πιο μέσα κατά `apostasi`. Το εμβαδό αλλάζει το πολύ όσο μια λωρίδα τόσο φαρδιά, συν τις
    μύτες (όριο mitre 5)· αλλιώς το αποτέλεσμα είναι λάθος, ακόμη κι αν μοιάζει έγκυρο."""
    r = shapely.buffer(s, apostasi, join_style="mitre")
    d = (shapely.area(r) - shapely.area(s)) * np.sign(apostasi)
    orio = shapely.length(s) * abs(apostasi) + shapely.get_num_coordinates(s) * 25 * apostasi**2
    if ((d < -_ELAXISTO_EMVADO) | (d > orio + _ELAXISTO_EMVADO)).any():
        raise ValueError("το εμβαδό άλλαξε περισσότερο από όσο γίνεται")
    return _plegma(r)


def _enosi(p: NDArray[Any]) -> Any:
    """Η ένωση τριγώνων του ίδιου επιπέδου. Τα τρίγωνα ενός πλέγματος σχεδόν πάντα μοιράζονται ακέραιες ακμές, και τότε
    η ένωση κάλυψης δίνει το ίδιο σε πολύ λιγότερο χρόνο. Αν έλειπε ακμή ή υπήρχε επικάλυψη, θα φαινόταν στο εμβαδό ή
    στην εγκυρότητα, και γίνεται η γενική ένωση. Εκείνη πάνω στον κάναβο: πλέγμα με επικαλύψεις και ακμές που περνούν
    σε κλάσματα του μικρού η μία από την άλλη τη σταματά αλλιώς, ή της δίνει κέλυφος μέσα σε κέλυφος."""
    if len(p) == 1:
        return p[0]
    if len(p):
        with contextlib.suppress(shapely.errors.GEOSException):
            s = shapely.coverage_union_all(p)
            if abs(shapely.area(s) - shapely.area(p).sum()) <= _ELAXISTO_EMVADO / 100 and shapely.is_valid(s):
                return s
    s = shapely.union_all(p, grid_size=_KANAVOS)
    e, perithorio = shapely.area(p), _ELAXISTO_EMVADO * (len(p) + 1)
    if len(p) and not e.max() - perithorio <= shapely.area(s) <= e.sum() + perithorio:
        raise ValueError("η ένωση έχει εμβαδό που δεν γίνεται")
    return s


def _enoseis(p: NDArray[Any], omada: NDArray[np.int64], plithos: int) -> NDArray[Any]:
    """Μία ένωση ανά ομάδα. Το `omada` είναι ταξινομημένο."""
    oria = np.searchsorted(omada, np.arange(plithos + 1)).tolist()
    r = np.empty(plithos, dtype=object)
    for i in range(plithos):
        r[i] = _enosi(p[oria[i] : oria[i + 1]])
    return r


def _konta(a: Trigona, b: Trigona, apostasi: float) -> tuple[NDArray[np.int64], NDArray[np.int64]]:
    """Ζευγάρια (τρίγωνο της `a`, τρίγωνο της `b`) που τα κουτιά τους απέχουν το πολύ `apostasi`."""
    ka, pa, kb, pb = a.min(1) - apostasi, a.max(1) + apostasi, b.min(1), b.max(1)
    dentro = shapely.STRtree(shapely.box(kb[:, 0], kb[:, 2], pb[:, 0], pb[:, 2]))
    i, j = dentro.query(shapely.box(ka[:, 0], ka[:, 2], pa[:, 0], pa[:, 2]))
    mazi = (kb[j, 1] <= pa[i, 1]) & (pb[j, 1] >= ka[i, 1])
    return i[mazi], j[mazi]


def _leipei(a: Trigona, b: Trigona, anoxi: float) -> Trigona:
    """Τα μέρη της επιφάνειας `a` που δεν καλύπτει η `b`, σε τρίγωνα."""
    a = a[_emvado(a) > _ELAXISTO_EMVADO]
    if not len(a):
        return a
    n = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0])
    n /= np.linalg.norm(n, axis=1)[:, None]
    kyrios = np.abs(n).argmax(1)
    n *= np.sign(n[np.arange(len(n)), kyrios])[:, None]  # η φορά δεν μετρά: ίδιο επίπεδο, ίδια κάθετος
    d = np.einsum("ij,ij->i", n, a[:, 0])
    # ομάδα: τα τρίγωνα του ίδιου επιπέδου. Επίπεδό της, το επίπεδο του μεγαλύτερου τριγώνου
    kleidia = np.c_[np.round(n / _VIMA_KATHETOU), np.round(d / anoxi)].astype(np.int64)
    omada = np.unique(kleidia, axis=0, return_inverse=True)[1].reshape(-1)
    seira = np.lexsort((-_emvado(a), omada))
    a, omada = a[seira], omada[seira]
    protes = np.unique(omada, return_index=True)[1]
    proto, plithos = seira[protes], len(protes)
    w, arxi = n[proto], a[protes, 0]
    u = np.eye(3)[(kyrios[proto] + 1) % 3]
    u = u - w * np.einsum("ij,ij->i", u, w)[:, None]
    u /= np.linalg.norm(u, axis=1)[:, None]
    vasi = np.stack([u, np.cross(w, u)], axis=1)

    def polygona(t: Trigona, o: NDArray[np.int64]) -> NDArray[Any]:
        r: NDArray[Any] = shapely.polygons(np.einsum("tij,tkj->tik", t - arxi[o, None], vasi[o]))
        return r

    # μόνο όσα πέφτουν πάνω στο κουτί κάποιου τριγώνου της ομάδας: ένα δάπεδο με πλακάκια έχει χιλιάδες μακριά της
    i, j = _konta(a, b, _PERITHORIO * anoxi)
    zevgi = np.unique(omada[i].astype(np.int64) * len(b) + j)
    ob, jb = zevgi // len(b), zevgi % len(b)
    sto_epipedo = (np.abs(np.einsum("tij,tj->ti", b[jb] - arxi[ob, None], w[ob])) <= anoxi).all(1)
    ob, jb = ob[sto_epipedo], jb[sto_epipedo]
    with np.errstate(divide="ignore", invalid="ignore"):  # προειδοποιήσεις της GEOS σε πολύ λεπτά κομμάτια
        p = polygona(b[jb], ob)
        axizoun = shapely.area(p) > _ELAXISTO_EMVADO
        with _praxi("ένωση επιφανειών"):
            koina = _plegma(_enoseis(p[axizoun], ob[axizoun], plithos))
            sximata = _plegma(_enoseis(polygona(a, omada), omada, plithos))
        # η ανοχή και στο περίγραμμα: ό,τι μένει πιο λεπτό από αυτήν δεν είναι αλλαγή
        with _praxi("αφαίρεση κοινής επιφάνειας"):
            sximata = _plegma(shapely.difference(sximata, _paraleila(koina, anoxi)))
        with _praxi("καθάρισμα λεπτών κομματιών"):
            sximata = _paraleila(_paraleila(sximata, -anoxi / 2), anoxi / 2)
    meri, o = shapely.get_parts(sximata, return_index=True)
    menoun = (shapely.get_type_id(meri) == shapely.GeometryType.POLYGON) & (shapely.area(meri) > _ELAXISTO_EMVADO)
    meri, o = meri[menoun], o[menoun]
    if not len(meri):
        return a[:0]
    with _praxi("τριγωνισμός"):
        tr, k = shapely.get_parts(shapely.constrained_delaunay_triangles(meri), return_index=True)
        if (leipei := abs(shapely.area(tr).sum() - shapely.area(meri).sum())) > _ELAXISTO_EMVADO * len(meri):
            raise ValueError(f"τα τρίγωνα διαφέρουν από το σχήμα κατά {leipei:.2g} τ.μ.")
    o = o[k]
    simeia = shapely.get_coordinates(tr).reshape(-1, 4, 2)[:, :3]
    r: Trigona = np.einsum("tik,tkj->tij", simeia, vasi[o]) + arxi[o, None]
    return r


def _akeraia(t: Trigona) -> list[int]:
    r: list[int] = np.round(t.reshape(-1) / MONADA).astype(np.int64).tolist()
    return r


def simeio(neo: Trigona, palio: Trigona | None, *, anoxi: float = ANOXI, meridio_olou: float = MERIDIO_OLOU) -> Simeio:
    """`OLO`, ή τα τρίγωνα `neo` (επιφάνεια που δεν υπήρχε) και `efyge` (επιφάνεια που δεν υπάρχει πια)."""
    if palio is None or not len(palio) or not len(neo) or _metakinithike(neo, palio, anoxi):
        return OLO
    n, p = _xoris_koina(neo, palio, anoxi)
    nea = _leipei(n, p, anoxi)
    if _emvado(nea).sum() >= meridio_olou * _emvado(neo).sum():
        return OLO
    d = {"neo": nea, "efyge": _leipei(p, n, anoxi)}
    return {k: _akeraia(t) for k, t in d.items() if len(t)}


def me_orio(pou: Mapping[str, Simeio], orio: int) -> tuple[dict[str, Simeio], set[str]]:
    """Σημείο που θα έπιανε πάνω από `orio` χαρακτήρες γίνεται `OLO`· και ποια GlobalId το έπαθαν."""
    varia = {g for g, s in pou.items() if isinstance(s, dict) and len(json.dumps(s, separators=(",", ":"))) > orio}
    return {g: OLO if g in varia else s for g, s in pou.items()}, varia


def _ena(o: tuple[Trigona, Trigona | None, float, float]) -> tuple[Simeio, str | None]:
    """Το σημείο, και γιατί δεν μετρήθηκε. Ό,τι δεν μετρήθηκε γράφεται «όλο»: ποτέ «ίδιο», ποτέ ως μικρή αλλαγή."""
    neo, palio, anoxi, meridio = o
    try:
        return simeio(neo, palio, anoxi=anoxi, meridio_olou=meridio), None
    except DenMetrithike as e:
        return OLO, str(e)


XORIS_TRIGONA = "δεν βγήκαν τρίγωνα από το νέο IFC"


def sygkrisi(
    ergates: ProcessPoolExecutor,
    palio: Path,
    f: Any,
    zevgi: Mapping[str, tuple[str, str]],
    apothiki: Path | None,
    *,
    anoxi: float,
    meridio_olou: float,
    simeiose: Callable[[str], None] = lambda vima: None,
) -> tuple[dict[str, Simeio], set[str], dict[str, str]]:
    """Το σημείο αλλαγής ανά GlobalId, όσα έχουν στην πραγματικότητα το ίδιο σχήμα, κομμένο σε άλλα τρίγωνα, και
    όσα δεν μετρήθηκαν με τον λόγο. `zevgi`: GlobalId → αποτύπωμα της γεωμετρίας στο παλιό και στο νέο IFC (`f`).

    Η σύγκριση ενός στοιχείου εξαρτάται μόνο από τα δύο αποτυπώματα και τις παραμέτρους. Μένει στην αποθήκη μόλις βγει:
    τα IFC ανοίγουν για πλέγματα μόνο για όσα στοιχεία λείπουν από εκεί. Τα πλέγματα του παλιού διαβάζονται σε άλλη
    διεργασία, όσο η κύρια διαβάζει του νέου."""
    kleidia = {g: kleidi(*z, anoxi, meridio_olou) for g, z in zevgi.items()}
    etoima = {g: e for g in zevgi if (e := pare_simeio(apothiki, kleidia[g])) is not None}
    menoun = sorted(set(zevgi) - set(etoima))

    def krata(g: str, simeio: Simeio | None, idio: bool, logos: str | None) -> None:
        etoima[g] = (simeio, idio, logos)
        fylaxe_simeio(apothiki, kleidia[g], simeio, idio, logos)

    if menoun:
        mellon = ergates.submit(palia_plegmata, palio, {g: zevgi[g][0] for g in menoun}, apothiki)
        nea = plegmata_selidas(f, {g: zevgi[g][1] for g in menoun}, apothiki)
        simeiose("πλέγματα του νέου")
        palia = mellon.result()
        for g in menoun:
            if g not in nea:  # στοιχείο χωρίς σχήμα δεν έχει σημείο· με σχήμα και χωρίς τρίγωνα, δεν μετρήθηκε
                krata(g, *((None, False, None) if zevgi[g][1] == KENO_SXIMA else (OLO, False, XORIS_TRIGONA)))
        gids = sorted(nea, key=lambda g: (-len(nea[g]), g))  # πρώτα τα βαριά, για να μοιραστούν στις διεργασίες
        eisodoi = [(nea[g], palia.get(g), anoxi, meridio_olou) for g in gids]
        for g, (s, logos) in zip(gids, ergates.map(_ena, eisodoi, chunksize=2), strict=True):
            krata(g, s, bool(not s and _idios_ogkos(nea[g], palia[g], anoxi)), logos)
    pou = {g: s for g, (s, _, _) in etoima.items() if s is not None}
    idia = {g for g, (_, idio, _) in etoima.items() if idio}
    return pou, idia, {g: logos for g, (_, _, logos) in etoima.items() if logos is not None}


@contextlib.contextmanager
def ergates() -> Iterator[ProcessPoolExecutor]:
    """Οι διεργασίες ξεκινούν μόνο αν τους ανατεθεί δουλειά. Σε σφάλμα δεν περιμένει ό,τι δεν άρχισε."""
    p = ProcessPoolExecutor(max_workers=ERGATES)
    try:
        yield p
    finally:
        p.shutdown(wait=True, cancel_futures=True)
