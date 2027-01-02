"""Αφαιρούμενα πετάσματα (καφασωτά) και χαμηλά τοιχάκια στους ημιυπαίθριους (ADR-0018).

Δύο κανόνες, για κάθε έργο. Και οι δύο είναι **ερμηνεία μηχανικού**: ο ορισμός του ανοικτού ημιυπαίθριου (ν. 5306/2026,
άρθρο 197 ορ. 6· ανοιχτό μήκος τουλάχιστον 35 % του περιγράμματος) δεν μιλά για καφασωτά ούτε δίνει ύψος στηθαίου.

1. Το καφασωτό βγαίνει και μπαίνει. Δεν είναι τοίχος και δεν κλείνει πλευρά. Αν από κάτω έχει τοιχάκι, η πλευρά κρίνεται
   μόνο από το ύψος του, πάνω από το τελικό δάπεδο.
2. Δύο ημιυπαίθριοι του ίδιου κτιρίου με χαμηλό τοιχάκι ανάμεσα, με ή χωρίς καφασωτό, μετρούν ως ένας, κι ας αλλάζει η
   ιδιοκτησία.

Το πέτασμα αναγνωρίζεται από ιδιότητα, τύπο ή layer του στοιχείου IFC, ποτέ από το όνομά του.
"""

from __future__ import annotations

from collections.abc import Callable
from itertools import pairwise
from math import sqrt
from typing import Any

import ifcopenshell.util.element as uel
from shapely.geometry import LineString
from shapely.ops import unary_union

LAYER = "ΠΕΤΑΣΜΑ"
PSETS = frozenset({"Pagonis_Kafasoto"})
TYPOI = frozenset({"ΚΑΦΑΣΩΤΟ", "LATTICE", "TRELLIS"})
LAYERS = frozenset({"ΠΕΤΑΣΜΑ", "ΠΕΤΑΣΜΑΤΑ", "ΚΑΦΑΣΩΤΑ"})
# Προεπιλογές των παραμέτρων `AKRI_XORISMATOS_M`, `ELAX_EPAFI_M`, `ZONI_KAFASOTOU_M` (`nok_grafeiou.PROEPILOGES`)
AKRI = 0.03  # μ., πόσο κοντά στον ημιυπαίθριο θεωρείται ότι το χώρισμα τον αγγίζει (χωρίς πηγή)
ELAX_EPAFI = 0.5  # μ., ελάχιστο κοινό μήκος χαμηλού χωρίσματος για να ενωθούν (χωρίς πηγή)
ZONI = 0.30  # μ., πλάτος ζώνης δίπλα στην ανοιχτή γραμμή όπου μετριέται το καφασωτό (χωρίς πηγή)


def einai_petasma(el: Any, layers: dict[int, str]) -> bool:
    """Καφασωτό από σύνολο ιδιοτήτων, τύπο (ObjectType / ElementType) ή layer. `layers`: id αναπαράστασης → layer."""
    typos = uel.get_type(el)
    onomata = {(x or "").strip().upper() for x in (el.ObjectType, getattr(typos, "ElementType", None))}
    if onomata & TYPOI or PSETS & set(uel.get_psets(el)):
        return True
    reps = el.Representation.Representations if el.Representation else ()
    return any(layers.get(i) in LAYERS for r in reps for i in (r.id(), *(it.id() for it in r.Items)))


def me_petasmata(mod: Any) -> Any:
    """Βάζει την αναγνώριση στο module εισόδων ΝΟΚ του `vendor/` χωρίς να αλλάξει το αντίγραφο: layer `ΠΕΤΑΣΜΑ`.

    Στοιχείο με διαδρομή C4D παίρνει το layer από το δικό του σύνολο ιδιοτήτων, γι' αυτό διορθώνεται μετά το `load`."""
    layer_ifc: Callable[[Any, Any], str] = mod.layer_ifc
    load: Callable[[str], tuple[Any, list[dict[str, Any]]]] = mod.load

    def neo_layer(el: Any, layers: dict[int, str]) -> str:
        return LAYER if einai_petasma(el, layers) else layer_ifc(el, layers)

    def neo_load(path: str) -> tuple[Any, list[dict[str, Any]]]:
        f, E = load(path)
        layers = mod.presentation_layers(f)
        c4d = {
            uel.get_pset(el, "PGH_C4D", "Διαδρομή_C4D")
            for el in f.by_type("IfcElement")
            if el.Representation and einai_petasma(el, layers)
        } - {None}
        for e in E:
            if e["path"] in c4d:
                e["ly"] = LAYER
        return f, E

    mod.layer_ifc, mod.load = neo_layer, neo_load
    return mod


def _polygona(g: Any) -> list[Any]:
    return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and not p.is_empty]


def _platos(p: Any) -> float:
    """Πάχος λωρίδας από εμβαδόν και περίμετρο (ακριβές σε ορθογώνιο, με όποια στροφή)."""
    miso = float(p.length) / 2
    return (miso - sqrt(max(miso**2 - 4 * float(p.area), 0.0))) / 2


def xamila_anoixta(xamila: Any, highw: Any, eso: Any, epafi: float) -> Any:
    """Χαμηλά τοιχάκια που είναι ανοιχτή πλευρά, όποια στοιχεία κι αν έχουν στα άκρα τους και όποιο δοκάρι κι αν περνά
    από πάνω. `xamila`: τα στοιχεία που δεν φτάνουν ψηλά, ολόκληρα. `highw`: ό,τι φτάνει ψηλά (τοίχος, κούφωμα, πρέκι).

    Κλειστό μένει, σε όλο το πάχος του, το μήκος που έχει κάτι από πάνω του, κι ας είναι το κούφωμα πιο λεπτό από την
    ποδιά. Κλειστή μένει και η ποδιά δίπλα σε εσωτερικό δάπεδο: ως `epafi` (μ.) μακριά, στο 1/4 του μήκους της."""
    r = []
    for olo in _polygona(xamila):
        w = _platos(olo)
        pano = olo.intersection(highw).buffer(-0.005, join_style=2).buffer(0.005, join_style=2)
        # το φάρδεμα κατά w πιάνει όλο το πάχος, αλλά και w κατά μήκος: αυτό το δίνει πίσω το δεύτερο φάρδεμα
        elefthero = olo.difference(pano.buffer(w, join_style=2)).buffer(w, join_style=2)
        for p_ in _polygona(olo.difference(highw.buffer(0.002, join_style=2)).intersection(elefthero)):
            x0, y0, x1, y1 = p_.bounds
            orio = 0.25 * max(x1 - x0, y1 - y0)
            dipla = eso.boundary.intersection(p_.buffer(epafi, join_style=2)).length - 2 * epafi
            if p_.area >= 0.01 and dipla < orio and p_.intersection(eso).area < 0.25 * p_.area:
                r.append(p_)
    return unary_union(r).buffer(0.002, join_style=2)


def _mikos_epafis(xoros: Any, xorisma: Any, psila: Any, akri: float) -> float:
    """Μέτρα που το χαμηλό χώρισμα αγγίζει τον χώρο, χωρίς όσα έχουν ψηλό εμπόδιο ως `akri` (μ.) από τη λωρίδα επαφής.

    Έτσι και ψηλό χώρισμα ενός εκατοστού στην άκρη κόβει την επαφή. Το φάρδεμα στο τέλος δίνει πίσω όσο μήκος χάθηκε
    δίπλα σε κολόνα ή τοίχο· άνοιγμα ανάμεσα σε ψηλά στοιχεία πιο στενό από `2 * akri` δεν μετρά."""
    lorida = xoros.buffer(akri, join_style="mitre").intersection(xorisma)
    elefthero = lorida.difference(psila.buffer(akri, join_style="mitre")).buffer(akri, join_style="mitre")
    return float(elefthero.intersection(lorida).area) / akri


def enosi_imiypaithrion(
    xoroi: list[Any], psila: Any, paxos: float, akri: float = AKRI, elax_epafi: float = ELAX_EPAFI
) -> list[tuple[Any, bool]]:
    """[(περίγραμμα, είναι ενωμένο)]: ενώνει όσους χωρίζει μόνο χαμηλό τοιχάκι πάχους ως `paxos` (μ.).

    `psila`: ό,τι ανεβαίνει πάνω από το επιτρεπτό ύψος χωρίσματος (τοίχοι, κολόνες), χωρίς τα καφασωτά.
    Αν δεν βγει ένα κομμάτι που περιέχει και τους δύο, μένουν χωριστοί: κανένας χώρος δεν χάνεται."""
    psila = psila.buffer(0.005, join_style="mitre")
    L = [(q, False) for q in xoroi]
    i = 0
    while i < len(L):
        a = L[i][0]
        for j in range(i + 1, len(L)):
            b = L[j][0]
            if a.distance(b) > paxos + 0.02:
                continue
            d = (paxos + 0.02) / 2 + 0.005
            ab = unary_union([a, b])
            kena = ab.buffer(d, join_style="mitre").buffer(-d, join_style="mitre").difference(ab)
            kena = kena.difference(psila)
            z = [q for q in _polygona(kena) if q.distance(a) < akri and q.distance(b) < akri]
            if sum(min(_mikos_epafis(x, q, psila, akri) for x in (a, b)) for q in z) < elax_epafi:
                continue
            w = unary_union([ab, *z]).buffer(0.01, join_style="mitre").buffer(-0.01, join_style="mitre")
            eniaio = next((p for p in _polygona(w) if ab.difference(p).area < 1e-3), None)
            if eniaio is None:
                continue
            L[i] = (eniaio, True)
            del L[j]
            i = -1
            break
        i += 1
    return L


def mikos_petasmatos(anoixto: Any, petasma: Any, zoni: float = ZONI) -> float:
    """Μέτρα της ανοιχτής γραμμής που έχουν παράλληλο καφασωτό ως `zoni` (μ.) δίπλα. Μόνο αναφορά: μετρούν ανοιχτά."""
    mikos = 0.0
    grammes = [g for g in getattr(anoixto, "geoms", [anoixto]) if isinstance(g, LineString) and not g.is_empty]
    for g in grammes:
        s = list(g.coords)
        for a, b in pairwise(s):
            e = LineString([a, b])
            if e.length < 1e-9:
                continue
            ux, uy = (b[0] - a[0]) / e.length, (b[1] - a[1]) / e.length
            for p in _polygona(petasma):
                k = _polygona(e.buffer(zoni, cap_style="flat").intersection(p))
                t = [x * ux + y * uy for q in k for x, y in q.exterior.coords]
                n = [y * ux - x * uy for q in k for x, y in q.exterior.coords]
                if t and max(t) - min(t) > max(n) - min(n):
                    mikos += max(t) - min(t)
    return mikos
