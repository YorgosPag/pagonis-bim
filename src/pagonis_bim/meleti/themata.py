"""Θέματα συντονισμού (``themata``) της σελίδας μελέτης από / προς BCF 3.0 (ΜΕΛ-ΘΕΜ-BCF, #450).

Τα θέματα **δεν** μπαίνουν στο IFC: η πηγή τους είναι το BCF του έργου (πρότυπο buildingSMART). Ένα θέμα της
σελίδας είναι ``{"b": [x0, z0, x1, z1, y0, y1], "t": κείμενο}``: κάτοψη σε μονάδες σελίδας (``Plaisio``) και
ύψη από το δάπεδο του ορόφου, στην ίδια κλίμακα. Στο BCF το κουτί γράφεται ως κουτί τομής του viewpoint (έξι
``ClippingPlane``) σε m και άξονες IFC. Θέμα χωρίς κουτί παίρνει το περιβάλλον κουτί των στοιχείων του
(``Components``). Ένα θέμα πάει στο ακίνητο που περιέχει το κέντρο του κουτιού (κάτοψη και όροφος).

Προαιρετικά ένα θέμα έχει και ``elegxos`` / ``refs``, όπως τα ``evrimata``. Το ``Topic Guid`` βγαίνει από αυτά και
από τη θέση σε κάνναβο (``evrima_kleidi``). Με προηγούμενο BCF ένα θέμα κρατά το GUID που είχε εκεί.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from shapely.geometry import Point

from ..entoles_koina import bcf
from ..plegma import plegmata
from . import evrima_kleidi as ek

MEGISTOS_TITLOS = 255  # όριο του Title στα εργαλεία BCF· το πλήρες κείμενο τότε πάει στο Description


class Klimaka(Protocol):
    """Ό,τι χρειάζεται από το ``paragogi.Plaisio``: σημείο αρχής (m) και μονάδες σελίδας ανά m."""

    x0: float
    y0: float
    k: float


def se_kosmo(b: Sequence[float], pl: Klimaka, z_orofou: float) -> bcf.Kouti:
    """``b`` της σελίδας → κουτί κόσμου (m): xmin, ymin, zmin, xmax, ymax, zmax."""
    x0, z0, x1, z1, y0, y1 = (float(v) for v in b)
    return (
        x0 / pl.k + pl.x0,
        z0 / pl.k + pl.y0,
        z_orofou + y0 / pl.k,
        x1 / pl.k + pl.x0,
        z1 / pl.k + pl.y0,
        z_orofou + y1 / pl.k,
    )


def _r(v: float) -> float:
    return round(v, 1) + 0.0  # + 0.0: όχι «-0.0» στο JSON


def se_selida(k: bcf.Kouti, pl: Klimaka, z_orofou: float) -> list[float]:
    """Κουτί κόσμου → ``b`` της σελίδας (στρογγύλευση 0,1 όπως οι άλλοι πίνακες)."""
    xmin, ymin, zmin, xmax, ymax, zmax = k
    return [
        _r((xmin - pl.x0) * pl.k),
        _r((ymin - pl.y0) * pl.k),
        _r((xmax - pl.x0) * pl.k),
        _r((ymax - pl.y0) * pl.k),
        _r((zmin - z_orofou) * pl.k),
        _r((zmax - z_orofou) * pl.k),
    ]


def keimeno(th: bcf.Thema) -> str:
    """``t`` της σελίδας: τίτλος + περιγραφή (περιγραφή που ξεκινά με τον τίτλο = το πλήρες κείμενο)."""
    titlos, perigrafi = ek.omalo_keimeno(th.titlos), ek.omalo_keimeno(th.perigrafi)
    if not perigrafi:
        return titlos
    if perigrafi.startswith(titlos):
        return perigrafi
    return f"{titlos} · {perigrafi}" if titlos else perigrafi


Kleidi = tuple[ek.Kleidi, tuple[int, int, int]]


def _omades(d: Mapping[str, Any], vima: float) -> dict[Kleidi, list[int]]:
    """Θέσεις στα ``themata`` ανά (έλεγχος και ``refs``, κελί κάτοψης και ύψους)· σειρά κατά κουτί και κείμενο."""
    themata = d.get("themata", [])
    out: dict[Kleidi, list[int]] = {}
    for i, th in enumerate(themata):
        x0, z0, x1, z1, y0, y1 = (float(v) for v in th["b"])
        x, z = ek.keli_simeiou(*ek.kentro([x0, z0, x1, z1]), vima)
        y, _ = ek.keli_simeiou((y0 + y1) / 2, 0.0, vima)
        out.setdefault((ek.kleidi({"elegxos": "", **th}), (x, z, y)), []).append(i)
    for theseis in out.values():
        theseis.sort(key=lambda i: ([float(v) for v in themata[i]["b"]], str(themata[i]["t"])))
    return out


def _guid(kleidi: str, n: int) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, kleidi if n == 1 else f"{kleidi}#{n}"))


def guids_thematon(d: Mapping[str, Any], vima: float) -> list[str]:
    """Το ``Topic Guid`` κάθε θέματος, με τη σειρά του ``themata`` (βήμα καννάβου ``vima`` σε μονάδες σελίδας)."""
    out = [""] * len(d.get("themata", []))
    for ((elegxos, refs), keli), theseis in _omades(d, vima).items():
        taytotita = json.dumps([elegxos, refs, keli], ensure_ascii=False)
        for n, i in enumerate(theseis, 1):
            out[i] = _guid(f"pagonis-bim/meleti/{d.get('arithmos', '')}/thema/{taytotita}", n)
    return out


def idia_kleidia(d: Mapping[str, Any], vima: float) -> list[list[str]]:
    """Κείμενα θεμάτων που δεν ξεχωρίζουν ούτε με τον κάνναβο: το GUID τους μπορεί να αλλάξει χέρια (ΠΡΟΣΟΧΗ)."""
    return [[str(d["themata"][i]["t"]) for i in theseis] for theseis in _omades(d, vima).values() if len(theseis) > 1]


def _kentro(k: bcf.Kouti | None) -> ek.Simeio:
    return None if k is None else [(k[j] + k[j + 3]) / 2 for j in range(3)]


def allages_guid(yparxonta: Sequence[bcf.Thema], nea: Sequence[bcf.NeoThema]) -> dict[str, Any]:
    """Τι άλλαξε από το προηγούμενο BCF στα ``nea`` (``apo_selida`` με το ίδιο ``prin``)· κενό αν τίποτα.

    ``allages_keimenou``: ίδιο GUID, άλλο κείμενο. ``antistoixia``: παλιό → νέο GUID θέματος με ίδιο κείμενο που
    μετακινήθηκε πέρα από ένα βήμα, κοντινότερο πρώτο. ``xoris_antistoixia``: όσα δεν βγαίνουν πια, ή άλλαξαν και
    θέση και κείμενο (το BCF δεν κρατά έλεγχο / ``refs``, άρα δεν μαντεύεται).
    """
    ana_guid = {t.guid: t for t in nea}
    keimena = [
        {"guid": t.guid, "palio": keimeno(t), "neo": _keimeno_neou(ana_guid[t.guid])}
        for t in yparxonta
        if t.guid in ana_guid and keimeno(t) != _keimeno_neou(ana_guid[t.guid])
    ]
    ektos = [t for t in yparxonta if t.guid not in ana_guid]
    zeygi: dict[str, str] = {}
    piasmena = {t.guid for t in yparxonta}
    ypopsifia = sorted(
        (ek.apostasi(_kentro(t.kouti), _kentro(n.kouti)), t.guid, n.guid)
        for t in ektos
        for n in nea
        if keimeno(t) == _keimeno_neou(n)
    )
    for _, palio, neo in ypopsifia:
        if palio not in zeygi and neo not in piasmena:
            zeygi[palio] = neo
            piasmena.add(neo)
    out = {
        "allages_keimenou": keimena,
        "antistoixia": [{"palio": t.guid, "neo": zeygi[t.guid]} for t in ektos if t.guid in zeygi],
        "xoris_antistoixia": [
            {"guid": t.guid, "titlos": t.titlos, "katastasi": t.katastasi} for t in ektos if t.guid not in zeygi
        ],
    }
    return out if ektos or keimena else {}


def _keimeno_neou(n: bcf.NeoThema) -> str:
    return ek.omalo_keimeno(n.perigrafi or n.titlos)


def apo_selida(
    d: Mapping[str, Any],
    pl: Klimaka,
    z_orofou: float,
    vima: float,
    katastasi: str = "Open",
    prin: Sequence[bcf.Thema] = (),
) -> list[bcf.NeoThema]:
    """Τα ``themata`` μιας σελίδας ως νέα θέματα BCF (``guids_thematon``, κουτί τομής, χωρίς στοιχεία).

    Με ``prin`` κάθε θέμα κρατά το GUID του πλησιέστερου παλιού με το ίδιο κείμενο, έως ένα βήμα καννάβου
    (``evrima_kleidi.diatirise``)· το BCF δεν κρατά έλεγχο / ``refs``, γι' αυτό η ταυτότητα εκεί είναι το κείμενο.
    """
    themata = d.get("themata", [])
    guids = guids_thematon(d, vima)
    if prin:
        nea = [
            (g, t, t, _kentro(se_kosmo(th["b"], pl, z_orofou)))
            for g, th in zip(guids, themata, strict=True)
            for t in (ek.omalo_keimeno(str(th["t"])),)
        ]
        guids = ek.diatirise(nea, {t.guid: (keimeno(t), keimeno(t), _kentro(t.kouti)) for t in prin}, vima / pl.k)
    out = []
    for th, guid in zip(themata, guids, strict=True):
        t = str(th["t"])
        out.append(
            bcf.NeoThema(
                guid=guid,
                titlos=t[:MEGISTOS_TITLOS],
                tipos="Issue",
                katastasi=katastasi,
                perigrafi=t if len(t) > MEGISTOS_TITLOS else "",
                guids_stoixeion=[],
                kouti=se_kosmo(th["b"], pl, z_orofou),
            )
        )
    return out


def anoixta(themata: Sequence[bcf.Thema], katastaseis: Sequence[str]) -> list[bcf.Thema]:
    """Μόνο τα θέματα σε ανοιχτή κατάσταση (``TopicStatus`` στη λίστα, χωρίς διάκριση πεζών / κεφαλαίων)."""
    k = {s.casefold() for s in katastaseis}
    return [th for th in themata if th.katastasi.casefold() in k]


@dataclass
class Akinito:
    """Η θέση ενός ακινήτου που παράχθηκε: περίγραμμα κάτοψης (m) και όροφος (z δαπέδου, z επόμενου)."""

    kodikos: str
    kato: Any
    z: float
    z_epomenou: float
    dapedo: float = 0.0  # τελικό δάπεδο πάνω από το z: το 0 των υψών της σελίδας (ADR-0022)


@dataclass
class Topothetisi:
    themata: dict[str, list[dict[str, Any]]] = field(default_factory=dict)  # ανά ακίνητο, για τη σελίδα
    prosoxes: dict[str, list[str]] = field(default_factory=dict)  # ανά ακίνητο, γραμμές ΠΡΟΣΟΧΗ
    xoris_thesi: list[str] = field(default_factory=list)  # ΠΡΟΣΟΧΗ χωρίς ακίνητο (στην αναφορά)
    ektos: int = 0  # θέματα σε ακίνητα που δεν παράχθηκαν


def _kouti_plegmaton(pl: Mapping[int, Any], ids: Sequence[int]) -> bcf.Kouti | None:
    kor = [pl[i][0] for i in ids if i in pl and len(pl[i][0])]
    if not kor:
        return None
    mn = [min(float(v[:, j].min()) for v in kor) for j in range(3)]
    mx = [max(float(v[:, j].max()) for v in kor) for j in range(3)]
    return (mn[0], mn[1], mn[2], mx[0], mx[1], mx[2])


def topothetise(
    themata: Sequence[bcf.Thema],
    f: Any,
    akinita: Sequence[Akinito],
    pl: Klimaka,
    *,
    nimata: int | None = None,
) -> Topothetisi:
    """Κάθε θέμα στο ακίνητο που περιέχει το κέντρο του κουτιού του· GlobalId που λείπει → ΠΡΟΣΟΧΗ, όχι σιωπή."""
    ap = Topothetisi()
    stoixeia: dict[str, Any] = {}
    leipoun: dict[str, list[str]] = {}
    for th in themata:
        for g in th.guids_stoixeion:
            if g in stoixeia or g in leipoun.get(th.guid, []):
                continue
            try:
                stoixeia[g] = f.by_guid(g)
            except RuntimeError:
                leipoun.setdefault(th.guid, []).append(g)
    xreiazontai = {g for th in themata if th.kouti is None for g in th.guids_stoixeion if g in stoixeia}
    plegma = plegmata(f, [stoixeia[g] for g in sorted(xreiazontai)], nimata=nimata) if xreiazontai else {}
    for th in themata:
        t = keimeno(th)
        k = th.kouti or _kouti_plegmaton(plegma, [stoixeia[g].id() for g in th.guids_stoixeion if g in stoixeia])
        lathos = leipoun.get(th.guid, [])
        minyma = f"θέμα BCF «{t}»: τα στοιχεία {', '.join(lathos)} δεν υπάρχουν στο IFC" if lathos else ""
        if k is None:
            ap.xoris_thesi.append(minyma or f"θέμα BCF «{t}»: χωρίς κουτί τομής και χωρίς στοιχεία με γεωμετρία")
            continue
        kentro = Point((k[0] + k[3]) / 2, (k[1] + k[4]) / 2)
        zk = (k[2] + k[5]) / 2
        ak = next((a for a in akinita if a.z - 1e-6 <= zk < a.z_epomenou and a.kato.covers(kentro)), None)
        if ak is None:
            ap.ektos += 1
            if minyma:
                ap.xoris_thesi.append(minyma)
            continue
        ap.themata.setdefault(ak.kodikos, []).append({"b": se_selida(k, pl, ak.z + ak.dapedo), "t": t})
        if minyma:
            ap.prosoxes.setdefault(ak.kodikos, []).append(minyma)
    for lista in ap.themata.values():
        lista.sort(key=lambda x: (x["b"], x["t"]))
    return ap
