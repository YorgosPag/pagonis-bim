"""Δύο επίπεδα διατομής από την ίδια πηγή (ADR-0035).

Το **πλήρες** προφίλ (θάλαμοι, χάλυβας, λάστιχα, εγκοπές) είναι για τα σχέδια λεπτομέρειας. Το **ελαφρύ** είναι το
εξωτερικό του περίγραμμα και βγαίνει από το πλήρες, ποτέ με το χέρι. Ό,τι έκλεισε στο ελαφρύ (στενές εγκοπές, πόδια
κουμπώματος) γράφεται ως «κλείσιμο». Έξω από τα κλεισίματα τα δύο περιγράμματα ταυτίζονται μέσα στο ``ORIO_MM``.
"""

from __future__ import annotations

import itertools
import json
import re
from pathlib import Path
from typing import Any

import shapely

ORIO_MM = 0.5
ANALYSI_MM = 0.1
EPAFI_MM = 0.06  # κενό επαφής: η απλοποίηση (0,05) δεν μπάζει το ένα τμήμα στο άλλο
MITRE = "mitre"


def fortose_plires(arxeio: str | Path) -> dict[str, Any]:
    d: dict[str, Any] = json.loads(Path(arxeio).read_text(encoding="utf-8"))
    if not d.get("pigi"):
        raise ValueError(f"{arxeio}: το πλήρες προφίλ δεν γράφει πηγή")
    return d


def schima(d: dict[str, Any], tmima: str) -> Any:
    """Το τμήμα με όλους τους θαλάμους του."""
    p = [shapely.Polygon(q[0], q[1:]).buffer(0) for q in d["tmimata"][tmima]["polygona"]]
    return shapely.union_all(p)


def _polygona(g: Any) -> list[Any]:
    return [p for p in shapely.get_parts(g) if p.geom_type == "Polygon" and p.area > 0]


def gemisma(g: Any) -> Any:
    """Χωρίς θαλάμους: μόνο το εξωτερικό περίγραμμα."""
    return shapely.union_all([shapely.Polygon(p.exterior) for p in _polygona(g)])


def kleisto(g: Any, aktina: float, koutia: list[list[float]]) -> Any:
    """Γεμάτο, με κλειστές τις εγκοπές στενότερες από ``2 × aktina`` και τα δηλωμένα ορθογώνια."""
    f = shapely.union_all([gemisma(g), *(shapely.box(*k) for k in koutia)])
    k = f.buffer(aktina, join_style=MITRE).buffer(-aktina, join_style=MITRE)
    # κρατιούνται μόνο εγκοπές: ό,τι πρόσθεσε το κλείσιμο στις στρογγυλεμένες γωνίες φεύγει
    egkopes = [p.buffer(1e-3, join_style=MITRE) for p in _polygona(k.difference(f)) if _vathos(p, k) > ORIO_MM]
    return gemisma(shapely.union_all([f, *egkopes]))


def _vathos(p: Any, g: Any) -> float:
    """Πόσο βαθιά φτάνει το κομμάτι ``p`` από το περίγραμμα του ``g``."""
    return float(max(shapely.distance(g.boundary, shapely.points(p.exterior.coords))))


def aplopoiise(g: Any, anoxi: float) -> Any:
    """Λιγότερα σημεία, μέσα στην ανοχή. Σημεία στο 0,1 χιλ.: το σχέδιο του καταλόγου δεν δίνει περισσότερο."""
    s = shapely.set_precision(shapely.simplify(g, anoxi), ANALYSI_MM)
    p = [q for q in _polygona(s) if q.area > 0.1]
    if len(p) != 1 or p[0].interiors:
        raise ValueError("το ελαφρύ περίγραμμα δεν είναι ένα απλό πολύγωνο")
    return p[0]


def kleisimata(plires: Any, elafry: Any) -> Any:
    """Κενά του πλήρους βαθύτερα από το όριο, που το ελαφρύ τα γεμίζει."""
    extra = elafry.difference(gemisma(plires).buffer(1e-3))
    kratise = [p for p in _polygona(extra) if _vathos(p, elafry) > ORIO_MM]
    return shapely.union_all(kratise) if kratise else shapely.Polygon()


def elegxos(plires: Any, elafry: Any, dilomena: Any | None = None) -> list[str]:
    """Κενή λίστα = το ελαφρύ είναι το περίγραμμα του πλήρους μέσα στο όριο, έξω από τα δηλωμένα κλεισίματα."""
    f = gemisma(plires)
    zoni = (dilomena if dilomena is not None else shapely.Polygon()).buffer(2 * ORIO_MM)  # μαζί με τα χείλη της εγκοπής
    res = []
    for onoma, a, b in (
        ("το πλήρες βγαίνει έξω από το ελαφρύ", f, elafry),
        ("το ελαφρύ βγαίνει έξω από το πλήρες", elafry, f),
    ):
        x = a.difference(b.buffer(ORIO_MM)).difference(zoni)
        if x.area > 1e-6:
            c = x.representative_point()
            res.append(f"{onoma} κοντά στο ({c.x:.1f}, {c.y:.1f})")
    for onoma, a, b in (("πλήρες", f, elafry), ("ελαφρύ", elafry, f)):
        x = a.boundary.difference(b.boundary.buffer(ORIO_MM)).difference(zoni)
        if x.length > 1e-6:
            c = x.representative_point()
            res.append(f"όριο ({onoma}) πιο μακριά από {ORIO_MM:g} χιλ. κοντά στο ({c.x:.1f}, {c.y:.1f})")
    return res


def _simeia(p: Any) -> list[list[float]]:
    p = shapely.geometry.polygon.orient(p)
    return [[round(x, 1) + 0.0, round(y, 1) + 0.0] for x, y in p.exterior.coords[:-1]]


def ftiaxe_elafry(d: dict[str, Any], kanones: dict[str, Any]) -> dict[str, Any]:
    """Ελαφριές διατομές από το πλήρες, με τη σειρά του ``kanones["tmimata"]``: όποιο έρχεται πρώτο κρατά τον χώρο.

    Κάθε κανόνας: ``apo`` (τμήματα που ενώνονται), ``aktina``, ``koutia``, ``anoxi``, ``afaireite`` (κόβεται από τα
    προηγούμενα), ``orio`` (ορθογώνιο που δεν περνά, π.χ. η όψη του υαλοπίνακα)."""
    ola: dict[str, Any] = {}
    out: dict[str, Any] = {"tmimata": {}, "kleisimata": {}}
    for onoma, k in kanones["tmimata"].items():
        pl = shapely.union_all([schima(d, t) for t in k["apo"]])
        g = aplopoiise(kleisto(pl, float(k["aktina"]), k.get("koutia", [])), float(k["anoxi"]))
        for allo in k.get("afaireite", []):
            g = g.difference(ola[allo].buffer(EPAFI_MM, join_style=MITRE))
        if k.get("afaireite"):
            g = g.buffer(-0.1, join_style=MITRE).buffer(0.1, join_style=MITRE)
            g = aplopoiise(max(_polygona(g), key=lambda p: float(p.area)), 0.05)
        if "orio" in k:
            g = aplopoiise(g.intersection(shapely.box(*k["orio"])), 0.01)
        ola[onoma] = g
        out["tmimata"][onoma] = _simeia(g)
        kl = kleisimata(pl, g)
        out["kleisimata"][onoma] = [[round(v, 1) for v in p.bounds] for p in _polygona(kl)]
        lathi = [] if k.get("afaireite") else elegxos(pl, g, kl)
        if lathi:
            raise ValueError(f"{onoma}: " + " · ".join(lathi))
    # η σιλουέτα όλων μαζί: κόβοντας το ένα από το άλλο δεν χάθηκε τίποτα
    for (na, a), (nb, b) in itertools.combinations(ola.items(), 2):
        if na in kanones.get("anexartita", []) or nb in kanones.get("anexartita", []):
            continue
        if a.intersection(b).area > 0.05:
            raise ValueError(f"ελαφριές διατομές {na} και {nb}: η μία μέσα στην άλλη")
    return out


def elegxos_katalogou(katalogos: dict[str, Any], plires: dict[str, Any]) -> list[str]:
    """Κενή λίστα = οι διατομές του καταλόγου είναι αυτές που βγαίνουν τώρα από το πλήρες προφίλ."""
    nea = ftiaxe_elafry(plires, katalogos["kanones"])["tmimata"]
    palia = katalogos.get("tmimata", {})
    res = [f"{t}: λείπει από τον κατάλογο" for t in nea if t not in palia]
    res += [f"{t}: δεν βγαίνει από το πλήρες προφίλ" for t in palia if t not in nea]
    for t in nea:
        if t in palia:
            d = shapely.hausdorff_distance(shapely.Polygon(nea[t]).exterior, shapely.Polygon(palia[t]).exterior)
            if d > 0.02:
                res.append(f"{t}: ο κατάλογος διαφέρει {d:.2f} χιλ. από το πλήρες προφίλ")
    return res


def keimeno(d: dict[str, Any]) -> str:
    """JSON με κάθε λίστα αριθμών σε μία γραμμή."""
    t = json.dumps(d, ensure_ascii=False, indent=1)
    t = re.sub(r"\[\s+((?:-?[\d.]+,\s+)*-?[\d.]+)\s+\]", lambda m: "[" + re.sub(r"\s+", " ", m[1]) + "]", t)
    return (
        re.sub(r"\[\s+(\[[^\[\]]*\](?:,\s+\[[^\[\]]*\])*)\s+\]", lambda m: "[" + re.sub(r"\s+", " ", m[1]) + "]", t)
        + "\n"
    )
