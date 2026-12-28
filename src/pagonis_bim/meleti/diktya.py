"""Είδη, συσκευές, κουτιά στηλών και παροχές από τα μοντέλα Η/Μ του έργου, για την κάτοψη μελέτης (ADR-0016).

Μία πηγή: ό,τι έχει θέση στο μοντέλο των δικτύων δεν ξανατοποθετείται από τους κανόνες της επίπλωσης. Τα μοντέλα
έχουν το ίδιο σύστημα συντεταγμένων με το αρχιτεκτονικό (μέτρα κόσμου). Μόνο ανάγνωση.

- ``IfcSanitaryTerminal`` / ``IfcElectricAppliance``: έπιπλα της σελίδας, με όνομα από το ``PredefinedType``.
- ``IfcCovering`` ``CLADDING``: κουτιά στηλών και προτοίχια. Κλείνουν δάπεδο: κανένα είδος πάνω τους.
- ``IfcTank``: θερμαντήρες νερού, από το όνομά τους. Άλλες δεξαμενές είναι άγνωστο είδος.
- ``IfcPipeFitting`` / ``IfcDistributionChamberElement`` με λέξη συλλέκτη στο όνομα: η θέση των συλλεκτών.
- ``IfcElectricDistributionBoard`` με λέξη πίνακα ή υποπίνακα στο όνομα: η θέση τους.
- ``IfcOutlet``: από το όνομά τους βρίσκεται ποια συσκευή της κουζίνας εξυπηρετούν.

Τίποτα δεν χάνεται σιωπηλά: κάθε στοιχείο πάει σε έναν χώρο ή γράφεται γιατί δεν πήγε (``katataxe``), και μοντέλο
χωρίς κανένα ταίριασμα σταματά την παραγωγή (``Katataxi.logariasmos``).
"""

from __future__ import annotations

import hashlib
import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import numpy as np
import shapely
from shapely.geometry import Point

from ..plegma import plegmata
from ..symfiliosi.geometria import apotyposa, kommatia
from .prothema import lexeis

KLASEIS_EIDON = ("IfcSanitaryTerminal", "IfcElectricAppliance", "IfcTank")

KLASEIS_SYLLEKTON = ("IfcPipeFitting", "IfcDistributionChamberElement", "IfcElectricDistributionBoard")


@dataclass(frozen=True)
class Eidos:
    """Στοιχείο με σώμα στον χώρο: είδος υγιεινής, συσκευή, κουτί στήλης ή προτοίχιο. ``n`` κενό = άγνωστο είδος."""

    n: str
    typos_ifc: str
    global_id: str
    arxeio: str
    q: Any  # κάτοψη, μέτρα κόσμου
    zmin: float
    zmax: float
    onoma: str = ""  # το όνομα στο μοντέλο, για τα μηνύματα
    kwd: str = ""  # Tag του IFC


@dataclass(frozen=True)
class Paroxi:
    """Παροχή συσκευής: ποιο κομμάτι κουζίνας εξυπηρετεί και πού βρίσκεται (μέτρα κόσμου)."""

    n: str
    x: float
    y: float
    z: float
    global_id: str
    arxeio: str
    onoma: str = ""


@dataclass
class Diktya:
    eidi: list[Eidos] = field(default_factory=list)
    agnosta: list[Eidos] = field(default_factory=list)  # με σώμα, χωρίς γνωστό PredefinedType
    kalymmata: list[Eidos] = field(default_factory=list)
    paroxes: list[Paroxi] = field(default_factory=list)
    syllektes: list[Eidos] = field(default_factory=list)  # ``n``: η ετικέτα της σελίδας
    piges: list[dict[str, str]] = field(default_factory=list)
    prosoxi: list[str] = field(default_factory=list)
    # μοντέλο → είδη που βρέθηκαν και δεν σχεδιάζονται (``thesi_ypo_meleti``)
    ypo_meleti: dict[str, set[str]] = field(default_factory=dict)


def paroxi_apo_onoma(onoma: object, lexeis_paroxon: Mapping[str, Iterable[str]]) -> str | None:
    """Ποιο κομμάτι εξυπηρετεί η παροχή, από λέξεις του ονόματός της· με πολλά, το πρώτο των κανόνων."""
    keimeno = lexeis(onoma)
    return next((n for n, ls in lexeis_paroxon.items() if any(lx in keimeno for lx in ls)), None)


def diavase_diktya(arxeia: Iterable[Path], par: Mapping[str, Any], *, nimata: int | None = None) -> Diktya:
    """Διαβάζει τα μοντέλα Η/Μ. ``par``: η παράμετρος ``diktya`` του ``parametroi_meletis.json``.

    Στοιχείο χωρίς σώμα ή χωρίς αποτύπωμα στην κάτοψη δεν σταματά την παραγωγή: γράφεται στο ``prosoxi``.
    """
    ap = Diktya()
    for p in arxeia:
        f: Any = ifcopenshell.open(str(p))
        ap.piges.append({"arxeio": p.name, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()})
        eidi = [e for k in KLASEIS_EIDON for e in f.by_type(k)]
        kalymmata = [e for e in f.by_type("IfcCovering") if uel.get_predefined_type(e) in par["typoi_kalymmaton"]]
        prizes = [(n, e) for e in f.by_type("IfcOutlet") if (n := paroxi_apo_onoma(e.Name, par["paroxes"])) is not None]
        syllektes = [
            (n, e)
            for k in KLASEIS_SYLLEKTON
            for e in f.by_type(k)
            if (n := paroxi_apo_onoma(e.Name, par["syllektes"])) is not None
        ]
        pl = plegmata(f, eidi + kalymmata + [e for _, e in prizes + syllektes], nimata=nimata)
        for e in eidi:
            typos = str(uel.get_predefined_type(e) or "")
            if e.is_a("IfcTank"):
                n = paroxi_apo_onoma(e.Name, par["dexamenes"]) or ""
            else:
                n = str(par["onomata_eidon"].get(typos, ""))
            if n in par["thesi_ypo_meleti"]:
                ap.ypo_meleti.setdefault(p.name, set()).add(n)
                continue
            meri = _kommatia_eidous(e, pl.get(e.id()), n, typos, p.name, ap.prosoxi)
            if meri and n:
                ap.eidi.append(meri[0])
            elif meri:
                ap.prosoxi.append(
                    f"{p.name}: είδος {e.Name or e.GlobalId} χωρίς γνωστό PredefinedType ({typos or '—'})"
                )
                ap.agnosta.append(meri[0])
        for e in kalymmata:  # ένα IfcCovering μπορεί να ντύνει πολλές στήλες: κάθε κομμάτι του με το δικό του ύψος
            for k in _kommatia_eidous(e, pl.get(e.id()), "", "", p.name, ap.prosoxi):
                psilo = k.zmax - k.zmin >= float(par["elaxisto_ypsos_koutiou_stilis_m"])
                onoma = str(par["onoma_koutiou_stilis" if psilo else "onoma_protoixiou"])
                ap.kalymmata.append(replace(k, n=onoma))
        for n, e in syllektes:
            ap.syllektes += _kommatia_eidous(e, pl.get(e.id()), n, "", p.name, ap.prosoxi)[:1]
        for n, e in prizes:
            if (m := pl.get(e.id())) is None:
                ap.prosoxi.append(f"{p.name}: η παροχή {e.Name or e.GlobalId} δεν έχει σώμα, δεν ξέρουμε πού είναι")
                continue
            v = m[0]
            x, y, z = ((float(a) + float(b)) / 2 for a, b in zip(v.min(axis=0), v.max(axis=0), strict=True))
            ap.paroxes.append(Paroxi(n, x, y, z, str(e.GlobalId), p.name, str(e.Name or "")))
    return ap


def _kommatia_eidous(e: Any, plegma: Any, n: str, typos: str, arxeio: str, prosoxi: list[str]) -> list[Eidos]:
    """Τα χωριστά κομμάτια του στοιχείου στην κάτοψη, το μεγαλύτερο πρώτο· κανένα → γραμμή στο ``prosoxi``."""
    onoma = str(e.Name or e.GlobalId)
    meri = [] if plegma is None else sorted(kommatia(apotyposa(plegma)), key=lambda g: -g.area)
    if not meri:
        ti = "δεν έχει σώμα" if plegma is None else "δεν έχει αποτύπωμα στην κάτοψη (ανοιχτή ή κατακόρυφη επιφάνεια)"
        prosoxi.append(f"{arxeio}: {e.is_a()} {onoma} ({e.GlobalId}) {ti}, δεν σχεδιάζεται")
        return []
    v = np.asarray(plegma[0], dtype=float)
    ap = []
    for q in meri:
        zs = v[shapely.contains_xy(q.buffer(1e-3), v[:, 0], v[:, 1]), 2] if len(meri) > 1 else v[:, 2]
        ap.append(
            Eidos(
                n,
                typos,
                str(e.GlobalId),
                arxeio,
                q,
                float(zs.min()),
                float(zs.max()),
                onoma,
                str(getattr(e, "Tag", "") or ""),
            )
        )
    return ap


# ------------------------------------------------------------------------------------------------- σε ποιον χώρο


@dataclass(frozen=True)
class Thesi:
    """Ένας χώρος του κτιρίου όπως τον βλέπουν τα είδη: κλειδί (GlobalId), κάτοψη, στάθμη του και του επόμενου."""

    kleidi: str
    q: Any
    z: float
    z_epomenou: float
    kouzina: bool = False
    akinito: str = ""  # ο κωδικός του ακινήτου του χώρου· στοιχείο που τον γράφει στο Tag του μένει σε αυτό


@dataclass
class Katataxi:
    """Κάθε στοιχείο των Η/Μ σε έναν χώρο (κλειδί = GlobalId του IfcSpace), ή ο λόγος που δεν μπήκε σε κανέναν."""

    eidi: dict[str, list[Eidos]] = field(default_factory=dict)
    agnosta: dict[str, list[Eidos]] = field(default_factory=dict)
    kalymmata: dict[str, list[tuple[Eidos, Any]]] = field(default_factory=dict)
    paroxes: dict[str, list[Paroxi]] = field(default_factory=dict)
    syllektes: dict[str, list[Eidos]] = field(default_factory=dict)
    konta: dict[str, list[str]] = field(default_factory=dict)  # δεν μπήκαν, αλλά είναι δίπλα σε αυτόν τον χώρο
    ektos: list[str] = field(default_factory=list)  # όλα όσα δεν μπήκαν πουθενά
    logariasmos: list[dict[str, Any]] = field(default_factory=list)  # ανά μοντέλο: πόσα έχει, πόσα μπήκαν


def katataxe(d: Diktya, theseis: Sequence[Thesi], par: Mapping[str, Any], elaxisto_m2: float) -> Katataxi:
    """Μοιράζει τα στοιχεία των Η/Μ στους χώρους όλου του κτιρίου, μία φορά, με το id του χώρου και όχι με το όνομα.

    Είδος: ο χώρος που έχει τουλάχιστον το μισό του. Κουτί: κάθε χώρος που κόβει, σε όποιον όροφο πατά (κουτί ενιαίο
    σε όλο το ύψος του κτιρίου μετρά σε κάθε όροφο). Παροχή: ο πιο κοντινός χώρος του ορόφου ως την ανοχή.
    """
    ap = Katataxi()
    dz, geitonia = float(par["anoxi_vasis_m"]), float(par["anoxi_paroxis_domatiou_m"])
    mesa: dict[str, dict[str, int]] = {p["arxeio"]: {"eidi": 0, "kalymmata": 0, "paroxes": 0} for p in d.piges}

    def ektos(e: Eidos | Paroxi, ti: str, giati: str, g: Any, orofos: Iterable[Thesi]) -> None:
        keimeno = f"{ti} {e.onoma or e.global_id} ({e.arxeio}): {giati}, δεν σχεδιάζεται"
        ap.ektos.append(keimeno)
        konta = min(orofos, key=lambda t: (t.q.distance(g), t.kleidi), default=None)
        if konta is not None and konta.q.distance(g) <= geitonia:
            ap.konta.setdefault(konta.kleidi, []).append(keimeno)

    for lista, pou, ti in ((d.eidi, ap.eidi, "είδος"), (d.agnosta, ap.agnosta, "άγνωστο είδος")):
        for e in sorted(lista, key=lambda e: e.global_id):
            orofos = [t for t in theseis if t.z - dz <= e.zmin < t.z_epomenou - dz]
            t = max(orofos, key=lambda t: t.q.intersection(e.q).area, default=None)
            if t is not None and t.q.intersection(e.q).area >= e.q.area / 2:
                pou.setdefault(t.kleidi, []).append(e)
                mesa[e.arxeio]["eidi"] += 1
            else:
                giati = "το μισό και πλέον είναι έξω από κάθε δωμάτιο" if t is not None else "σε στάθμη χωρίς δωμάτια"
                ektos(e, ti, giati, e.q, orofos)
    for e in sorted(d.kalymmata, key=lambda e: (e.global_id, e.q.bounds)):
        orofos = [t for t in theseis if e.zmin <= t.z + dz and e.zmax > t.z + dz]
        meri = [(t, q) for t in orofos for q in kommatia(e.q.intersection(t.q)) if q.area >= elaxisto_m2]
        for t, q in meri:
            ap.kalymmata.setdefault(t.kleidi, []).append((e, q))
        mesa[e.arxeio]["kalymmata"] += bool(meri)
        if not meri:
            ektos(e, "κουτί", "δεν πατά στο δάπεδο κανενός δωματίου", e.q, orofos)
    simeia: list[Paroxi | Eidos] = [*d.paroxes, *d.syllektes]
    for p in sorted(simeia, key=lambda p: p.global_id):
        g, pz = (Point(p.x, p.y), p.z) if isinstance(p, Paroxi) else (p.q.centroid, (p.zmin + p.zmax) / 2)
        orofos = [t for t in theseis if t.z <= pz < t.z_epomenou]
        # πίνακας χωνευτός σε κοινό τοίχο: ο πιο κοντινός χώρος μπορεί να είναι του γείτονα
        dikoi = [t for t in orofos if isinstance(p, Eidos) and t.akinito and t.akinito in p.kwd] or orofos
        t = min(dikoi, key=lambda t: (round(t.q.distance(g), 4), not t.kouzina, t.kleidi), default=None)
        apost = math.inf if t is None else t.q.distance(g)
        if t is not None and apost <= geitonia:
            if isinstance(p, Paroxi):
                ap.paroxes.setdefault(t.kleidi, []).append(p)
            else:
                ap.syllektes.setdefault(t.kleidi, []).append(p)
            mesa[p.arxeio]["paroxes"] += 1
        else:
            giati = (
                f"{round(apost * 100)} εκ. από το πιο κοντινό δωμάτιο" if t is not None else "σε στάθμη χωρίς δωμάτια"
            )
            ektos(p, "παροχή", giati, g, orofos)
    for pigi in d.piges:
        a = pigi["arxeio"]
        exei = {
            "eidi": sum(e.arxeio == a for e in d.eidi + d.agnosta),
            "kalymmata": sum(e.arxeio == a for e in d.kalymmata),
            "paroxes": sum(p.arxeio == a for p in simeia),
        }
        ap.logariasmos.append({"arxeio": a, **{k: [mesa[a][k], n] for k, n in exei.items()}})
    adeia = [x["arxeio"] for x in ap.logariasmos if not sum(x[k][0] for k in ("eidi", "kalymmata", "paroxes"))]
    if adeia := [a for a in adeia if a not in d.ypo_meleti]:  # είδη που παραλείπονται επίτηδες: δεν είναι άλλο έργο
        raise ValueError(
            f"μοντέλο Η/Μ χωρίς κανένα είδος, κουτί ή παροχή σε δωμάτιο του κτιρίου: {', '.join(adeia)}. Άλλη θέση,"
            " άλλο έργο, ή μοντέλο που δεν χρειάζεται στο --diktya"
        )
    return ap
