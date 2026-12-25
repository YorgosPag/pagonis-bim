"""Κενό ή σχισμή ανάμεσα σε έκκεντρη δοκό και τοίχο, ως εύρημα από τη γεωμετρία του IFC.

Δύο μορφές, και οι δύο φαίνονται στο ταβάνι του χώρου και θέλουν γέμισμα ή μετακίνηση στοιχείου:

- **Κενό:** ο τοίχος σταματά στην κάτω στάθμη της δοκού και η δοκός δεν τον σκεπάζει σε όλο του το πλάτος. Πάνω από
  το υπόλοιπο πλάτος μένει κενό ως την πλάκα.
- **Σχισμή:** ο τοίχος ανεβαίνει δίπλα στη δοκό, παράλληλα, χωρίς να την ακουμπά.

Ό,τι γεμίζει τη θέση (άλλος τοίχος, δοκός, σενάζ, υποστύλωμα, θερμομόνωση) αφαιρείται, άρα δεν βγαίνει εύρημα.
Μόνο ανάγνωση: καμία συμπλήρωση στη μελέτη, η διόρθωση γίνεται στο IFC. Τα όρια είναι παράμετροι
(``parametroi_meletis.json``, ``dokos_*``).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from shapely.geometry import box

from ..symfiliosi.geometria import MITRE, anoigma, apotyposa, enosi, kommatia, tomi
from .elegxoi import PROSOXI, Evrima

if TYPE_CHECKING:
    from .paragogi import Stoixeio

ELEGXOS = "dokos_toixos"
KENO, SXISMI = "κενό", "σχισμή"


@dataclass(frozen=True)
class Thesi:
    """Ένα κενό ή μία σχισμή, σε μέτρα κόσμου."""

    eidos: str
    g: Any
    platos: float
    mikos: float
    ypsos: float
    os_plaka: bool
    dokos: str
    toixos: str


def _onoma(t: Stoixeio) -> str:
    return str(t.e.Name or t.e.GlobalId)


def _konta(ts: Iterable[Stoixeio], g: Any) -> list[Stoixeio]:
    """Όσα έχουν κουτί κάτοψης που ακουμπά το ``g`` (γρήγορο φίλτρο πριν από τις τομές)."""
    ap = []
    for t in ts:
        xy = t.plegma[0][:, :2]
        if box(*xy.min(0), *xy.max(0)).intersects(g):
            ap.append(t)
    return ap


def _epafi(q: Any, g: Any, anoxi: float) -> float:
    """Μήκος του περιγράμματος του ``q`` που ακουμπά στο ``g`` (χωρίς την ανοχή στις δύο άκρες του)."""
    return max(float(q.exterior.intersection(g.buffer(anoxi, join_style=MITRE)).length) - 2 * anoxi, 0.0)


def theseis(
    dokoi: Iterable[Stoixeio],
    toixoi: Iterable[Stoixeio],
    gemismata: Iterable[Stoixeio],
    plakes: Iterable[Stoixeio],
    zona: Any,
    par: Mapping[str, Any],
) -> list[Thesi]:
    """Τα κενά και οι σχισμές μέσα στη ``zona``.

    ``dokoi``: οι δοκοί που ελέγχονται. ``gemismata``: κάθε άλλο συμπαγές στοιχείο που μπορεί να γεμίζει τη θέση
    (και όλες οι δοκοί). ``plakes``: για το ύψος του κενού ως την κάτω στάθμη της πλάκας.
    """
    anoxi = float(par["dokos_anoxi_epafis_m"])
    min_platos = float(par["dokos_elaxisto_platos_m"])
    max_keno = float(par["dokos_megisto_platos_kenou_m"])
    max_sxismi = float(par["dokos_megisto_platos_sxismis_m"])
    min_mikos = float(par["dokos_elaxisto_mikos_m"])
    vima_z = float(par["dokos_vima_stathmis_m"])
    zoni = zona.buffer(max(max_keno, max_sxismi), join_style=MITRE)
    dokoi, toixoi, gemismata, plakes = (_konta(ts, zoni) for ts in (dokoi, toixoi, gemismata, plakes))
    katopseis: dict[int, Any] = {}  # η κάτοψη μιας πλάκας είναι ακριβή και τη ζητά κάθε δοκός

    def katopsi(p: Stoixeio) -> Any:
        if id(p) not in katopseis:
            katopseis[id(p)] = apotyposa(p.plegma).intersection(zoni)
        return katopseis[id(p)]

    ap: list[Thesi] = []

    def dekta(g: Any, dokos: Any, gemata: Any, megisto: float) -> list[tuple[Any, float, float]]:
        """Τα κομμάτια του ``g`` που μένουν άδεια δίπλα στη δοκό: (κομμάτι, πλάτος, μήκος)."""
        idi = enosi(th.g for th in ap)  # δύο συνεχόμενες δοκοί δεν δίνουν το ίδιο εύρημα δύο φορές
        ola = []
        for q in kommatia(anoigma(g.difference(gemata).difference(idi), min_platos / 2)):
            mikos = _epafi(q, dokos, anoxi)
            if mikos >= min_mikos and min_platos <= (platos := float(q.area) / mikos) <= megisto + anoxi:
                ola.append((q, platos, mikos))
        return ola

    for b in sorted(dokoi, key=lambda t: (_onoma(t), str(t.e.GlobalId))):
        olo = apotyposa(b.plegma)
        if olo.is_empty or not olo.intersects(zona):
            continue
        perioxi = olo.buffer(max(max_keno, max_sxismi), join_style=MITRE).intersection(zona)
        pano = [(p.zmin, katopsi(p)) for p in _konta(plakes, perioxi) if p.zmin > b.zmin + vima_z]
        orofi = min([z for z, g in pano if g.intersects(perioxi)] + [b.zmax])
        mesi = (b.zmin + orofi) / 2
        dokos = tomi(b.plegma, mesi)
        if dokos.is_empty:
            continue
        geitonikoi = _konta(toixoi, perioxi)
        tomes = [(t, tomi(t.plegma, mesi)) for t in geitonikoi if t.zmin < mesi < t.zmax]
        gemata = enosi(
            [dokos]
            + [g for _, g in tomes]
            + [tomi(t.plegma, mesi) for t in _konta(gemismata, perioxi) if t.zmin < mesi < t.zmax]
        )
        kato_z = b.zmin - vima_z
        for t in geitonikoi:
            if not t.zmin < kato_z < t.zmax:
                continue
            for q, platos, mikos in dekta(tomi(t.plegma, kato_z).intersection(perioxi), dokos, gemata, max_keno):
                z_plakas = min((z for z, g in pano if g.intersection(q).area > q.area / 2), default=None)
                ypsos = (b.zmax if z_plakas is None else z_plakas) - b.zmin
                ap.append(Thesi(KENO, q, platos, mikos, ypsos, z_plakas is not None, _onoma(b), _onoma(t)))
        r = max_sxismi / 2 + anoxi
        for t, w in tomes:
            if w.is_empty or w.distance(dokos) > max_sxismi:
                continue
            klisto = enosi([dokos, w]).buffer(r, join_style=MITRE).buffer(-r, join_style=MITRE).intersection(zona)
            lorides = [q for q in kommatia(klisto.difference(gemata)) if _epafi(q, w, anoxi) >= min_mikos]
            for q, platos, mikos in dekta(enosi(lorides), dokos, gemata, max_sxismi):
                ap.append(Thesi(SXISMI, q, platos, mikos, orofi - b.zmin, True, _onoma(b), _onoma(t)))
    return ap


def _ek(m: float) -> str:
    return f"{m * 100:.1f}".rstrip("0").rstrip(".").replace(".", ",")


def evrima(th: Thesi, bbox: list[float]) -> Evrima:
    """Το εύρημα της σελίδας (και του BCF) για μία θέση."""
    os = "ως την πλάκα" if th.os_plaka else "ως την πάνω στάθμη της δοκού"
    if th.eidos == KENO:
        t = (
            f"κενό {_ek(th.platos)} × {_ek(th.ypsos)} εκ. {os}, μήκος {_ek(th.mikos)} εκ.: ο τοίχος {th.toixos} "
            f"σταματά στη στάθμη της έκκεντρης δοκού {th.dokos}"
        )
    else:
        t = (
            f"σχισμή {_ek(th.platos)} εκ. σε κάτοψη, μήκος {_ek(th.mikos)} εκ., ανάμεσα στη δοκό {th.dokos} "
            f"και τον τοίχο {th.toixos}"
        )
    return Evrima(PROSOXI, t, ELEGXOS, [th.dokos, th.toixos], bbox)


def grapse(d: dict[str, Any], evrimata: list[Evrima]) -> None:
    """Προσθέτει τα ευρήματα στη σελίδα ``d`` (μετά τους υπόλοιπους ελέγχους) και στα πλήθη της."""
    d["evrimata"] = list(d.get("evrimata", [])) + [e.se_dict() for e in evrimata]
    d.setdefault("res", []).extend([e.k, e.t] for e in evrimata)
    if "summary" in d:
        d["summary"]["PROSOXH"] = int(d["summary"].get("PROSOXH", 0)) + len(evrimata)
    d.setdefault("paragogi", {})[ELEGXOS] = {"apo": "pagonis_bim.meleti.dokos_toixos", "evrimata": len(evrimata)}
