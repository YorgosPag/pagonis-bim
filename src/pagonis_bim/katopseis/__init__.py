"""Κατόψεις DXF ανά όροφο από το IFC (ΚΑΤΟΨ-DWG-01, #259): το IFC είναι η πηγή (Κ-099), οι κατόψεις προβολή του.

`exagage` διαβάζει το IFC (μόνο ανάγνωση) και γράφει ένα DXF ανά όροφο, με τις στρώσεις των προκαταρκτικών κατόψεων,
ώστε ο έλεγχος ΝΟΚ και η `symfiliosi` να τα διαβάζουν χωρίς αλλαγή. Προαιρετικά μια εικόνα PNG ανά όροφο.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..plegma_apothiki import Metrisi
from ..symfiliosi import dxf as dxf_anagnosi
from ..symfiliosi import eikona
from ..symfiliosi.geometria import enosi
from . import dxf, sxedio
from .ifc import Montelo, Orofos, diavase

ARXEIO_ANAFORAS = "katopseis.json"
EKDOSI = 1


@dataclass
class Apotelesma:
    anafora: dict[str, Any]
    arxeia: list[Path]
    apothiki: Metrisi | None = None


# Μεταγραφή ελληνικών σε λατινικά για ονόματα αρχείων (απλοποιημένο ΕΛΟΤ 743· πρότυπο επί πληρωμής, μόνο
# παραπομπή): δίψηφα πρώτα, τόνοι και διαλυτικά αφαιρούνται πριν.
_DIPSIFA = {"ου": "ou", "αυ": "av", "ευ": "ev", "ηυ": "iv", "γγ": "ng", "γκ": "gk", "γξ": "nx", "γχ": "nch"}
_GRAMMATA = dict(
    zip(
        "αβγδεζηθικλμνξοπρσςτυφχψω",
        [
            "a",
            "v",
            "g",
            "d",
            "e",
            "z",
            "i",
            "th",
            "i",
            "k",
            "l",
            "m",
            "n",
            "x",
            "o",
            "p",
            "r",
            "s",
            "s",
            "t",
            "y",
            "f",
            "ch",
            "ps",
            "o",
        ],
        strict=True,
    )
)


def latinika(keimeno: str) -> str:
    """Ελληνικά → λατινικά (απλοποιημένο ΕΛΟΤ 743)· ό,τι άλλο μένει ως έχει. Κεφαλαίο πρώτο γράμμα διατηρείται."""
    xoris_tonous = "".join(c for c in unicodedata.normalize("NFD", keimeno) if unicodedata.category(c) != "Mn")
    ap: list[str] = []
    i = 0
    while i < len(xoris_tonous):
        c = xoris_tonous[i]
        diplo = xoris_tonous[i : i + 2].lower()
        if diplo in _DIPSIFA:
            lat, i = _DIPSIFA[diplo], i + 2
        else:
            lat, i = _GRAMMATA.get(c.lower(), c), i + 1
        ap.append(lat[:1].upper() + lat[1:] if c.isupper() and c.lower() != c else lat)
    return "".join(ap)


def onoma_arxeiou(o: Orofos, ifc: Path) -> str:
    """`A-FPnn_<IFC>.dxf` για όροφο με όνομα αριθμό 0..99 (το διαβάζει η `symfiliosi`), αλλιώς `A-FP-<όνομα>_…`.

    Ελληνικά ονόματα (ορόφου ή IFC) μεταγράφονται σε λατινικά (`latinika`), ώστε δύο όροφοι με διαφορετικό ελληνικό
    όνομα να μη δίνουν το ίδιο αρχείο (#405)· ό,τι δεν γίνεται λατινικό γίνεται «-» / «_».
    """
    stelexos = re.sub(r"[^A-Za-z0-9._-]+", "_", latinika(ifc.stem)).strip("_") or "ifc"
    onoma = o.onoma.strip()
    if re.fullmatch(r"\d{1,2}", onoma):
        return f"A-FP{int(onoma):02d}_{stelexos}.dxf"
    asfales = re.sub(r"[^A-Za-z0-9]+", "-", latinika(onoma)).strip("-")
    return f"A-FP-{asfales or 'X'}_{stelexos}.dxf"


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def epilexe_orofous(orofoi: list[Orofos], zitoumenoi: tuple[str, ...]) -> list[int]:
    """Θέσεις των ορόφων που ζητήθηκαν (όνομα όπως στο IFC· για αριθμούς «05» = «5»), κατά στάθμη, χωρίς διπλούς."""

    def arithmos(s: str) -> str:
        return str(int(s)) if re.fullmatch(r"\d+", s) else s

    onomata = [o.onoma.strip() for o in orofoi]
    ap: set[int] = set()
    for z in (x.strip() for x in zitoumenoi):
        theseis = [i for i, n in enumerate(onomata) if n == z] or [
            i for i, n in enumerate(onomata) if arithmos(n) == arithmos(z)
        ]
        if not theseis:
            raise ValueError(f"δεν υπάρχει όροφος {z!r} στο IFC (υπάρχουν: {', '.join(onomata)})")
        ap.update(theseis)
    return sorted(ap)


def eikona_dxf(arxeio_dxf: Path, arxeio_png: Path) -> None:
    """PNG προεπισκόπησης από το DXF που γράφτηκε (τομές γκρι / κόκκινες, γραμμές ανά στρώση)."""
    k = dxf_anagnosi.diavase(arxeio_dxf)
    gem = {s: enosi(g) for s, g in k.gemismata.items()}
    tmimata = [(s, t) for s, ts in k.grammes.items() for t in ts]
    oria_l = [g.bounds for g in gem.values() if not g.is_empty]
    oria_l += [(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])) for _, (a, b) in tmimata]
    if not oria_l:
        arxeio_png.write_bytes(eikona.Kamvas((0.0, 0.0, 1.0, 1.0)).png())
        return
    kv = eikona.Kamvas(
        (min(b[0] for b in oria_l), min(b[1] for b in oria_l), max(b[2] for b in oria_l), max(b[3] for b in oria_l))
    )
    for s, g in sorted(gem.items()):
        kv.gemise(g, eikona.ROZ if s.startswith("S-") else eikona.GKRI)
    xromata = {"A-DOOR": eikona.MPLE, "A-GLAZ-SILL": eikona.MPLE, sxedio.S_PANO: eikona.ROZ}
    for s, (a, b) in tmimata:
        kv.grammi(a, b, xromata.get(s, eikona.MAVRO))
    arxeio_png.write_bytes(kv.png())


def _exodoi(
    orofoi_ifc: list[Orofos],
    ifc: Path,
    fakelos: Path,
    orofoi: tuple[str, ...],
    png: bool,
    force: bool,
    apothiki: Path | None,
) -> tuple[list[int], list[str]]:
    """(θέσεις ορόφων που θα γραφτούν, όνομα DXF κάθε ορόφου), ή σφάλμα αν κάποιο αρχείο εξόδου δεν επιτρέπεται.

    Δεν γράφει τίποτα και θέλει μόνο τους ορόφους: τρέχει πριν ανοίξει η αποθήκη και πριν από τον τριγωνισμό."""
    if not orofoi_ifc:
        raise ValueError("το IFC δεν έχει ορόφους (IfcBuildingStorey)")
    onomata = [onoma_arxeiou(o, ifc) for o in orofoi_ifc]
    if len(set(onomata)) != len(onomata):
        raise ValueError(f"δύο όροφοι δίνουν το ίδιο όνομα αρχείου: {', '.join(sorted(onomata))}")
    theseis = epilexe_orofous(orofoi_ifc, orofoi) if orofoi else list(range(len(orofoi_ifc)))
    exodoi = [fakelos / onomata[i] for i in theseis] + [fakelos / ARXEIO_ANAFORAS]
    if png:
        exodoi += [fakelos / (Path(onomata[i]).stem + ".png") for i in theseis]
    for p in exodoi:
        if p.exists() and p.resolve() == ifc.resolve():
            raise ValueError(f"η έξοδος θα έγραφε πάνω στην είσοδο: {p}")
        if apothiki is not None and p.resolve() == apothiki.resolve():
            raise ValueError(f"η έξοδος θα έγραφε πάνω στην αποθήκη: {p}")
    if orofoi and fakelos.is_dir():  # ADR-0007: μερική εξαγωγή ποτέ δίπλα σε ό,τι δεν ξαναγράφει η ίδια
        dika_mas = {p.resolve() for p in exodoi}
        if apothiki is not None:
            a = apothiki.resolve()
            dika_mas |= {a, *(a.with_name(a.name + x) for x in ("-wal", "-shm", "-journal"))}

        def einai_diko_mas(p: Path) -> bool:
            r = p.resolve()
            if not p.is_dir():
                return r in dika_mas
            # υποφάκελος που έχει μόνο την αποθήκη
            return any(r in x.parents for x in dika_mas) and all(einai_diko_mas(q) for q in p.iterdir())

        xena = sorted(p.name for p in fakelos.iterdir() if not einai_diko_mas(p))
        if xena:
            raise ValueError(
                f"εξαγωγή κάποιων ορόφων μόνο σε κενό ή δικό της φάκελο (ADR-0007)· ο {fakelos} έχει ήδη: "
                + ", ".join(xena[:5])
                + (" …" if len(xena) > 5 else "")
            )
    ypar = [p for p in exodoi if p.exists()]
    if ypar and not force:
        raise ValueError(f"υπάρχει ήδη: {ypar[0]} (χρειάζεται --force)")
    return theseis, onomata


def exagage(
    ifc: Path,
    fakelos: Path,
    ypsi: tuple[float, ...] = sxedio.YPSI_TOMIS,
    png: bool = False,
    nimata: int | None = None,
    force: bool = False,
    montelo: Montelo | None = None,
    meri_skalas: tuple[str, ...] = sxedio.ANTIKEIMENA_MERON_SKALAS,
    apothiki: Path | None = None,
    orofoi: tuple[str, ...] = (),
) -> Apotelesma:
    """Ένα DXF ανά όροφο στο `fakelos` + `katopseis.json` (+ PNG). Υπάρχοντα αρχεία μόνο με `force`.

    `apothiki`: αρχείο με έτοιμα πλέγματα (ΚΑΤΟΨ-ΑΠΟΘ-01)· αλλάζει μόνο ο χρόνος, ποτέ το αποτέλεσμα. `orofoi`: μόνο
    αυτοί οι όροφοι (κενό = όλοι), μόνο σε κενό ή δικό τους φάκελο (ADR-0007)· κάθε DXF βγαίνει ίδιο με της πλήρους
    εξαγωγής."""
    ifc, fakelos = Path(ifc), Path(fakelos)
    if not ypsi or any(y <= 0 for y in ypsi):
        raise ValueError("τα ύψη τομής πρέπει να είναι θετικά (μέτρα από τη στάθμη του ορόφου)")
    apothiki = Path(apothiki) if apothiki is not None else None
    if montelo is not None and apothiki is not None:
        raise ValueError("με έτοιμο montelo δεν γίνεται τριγωνισμός: η apothiki δίνεται στη diavase, όχι εδώ")
    theseis: list[int] = []
    onomata: list[str] = []

    def elegxos(o: list[Orofos]) -> None:
        theseis[:], onomata[:] = _exodoi(o, ifc, fakelos, orofoi, png, force, apothiki)

    if montelo is not None:
        elegxos(montelo.orofoi)
        m = montelo
    else:
        m = diavase(ifc, nimata=nimata, apothiki=apothiki, elegxos_orofon=elegxos)
    fakelos.mkdir(parents=True, exist_ok=True)

    arxeia: list[Path] = []
    orofoi_anaf: list[dict[str, Any]] = []
    for i in theseis:
        o, onoma = m.orofoi[i], onomata[i]
        k = sxedio.katopsi(m, i, ypsi, meri_skalas)
        p = fakelos / onoma
        ypsi_txt = " / ".join(f"+{y:.2f}".replace(".", ",") for y in ypsi)
        titlos = f"Κάτοψη ορόφου {o.onoma} · τομή {ypsi_txt} · από {ifc.name} · sha256 {m.sha256[:16]}"
        dxf.grapse(k, p, titlos)
        arxeia.append(p)
        eggrafi: dict[str, Any] = {
            "orofos": o.onoma,
            "stathmi": round(o.z, 4) + 0.0,
            "ypsi_tomis": [round(h, 4) + 0.0 for h in k.ypsi],
            "dxf": p.name,
            "sha256": _sha256(p),
            "plithos": dict(sorted(k.plithos.items())),
        }
        if k.xoris_symvolo:
            eggrafi["xoris_symvolo"] = sorted(k.xoris_symvolo)
        if k.keni_tomi:
            eggrafi["keni_tomi"] = sorted(k.keni_tomi)
        if png:
            q = fakelos / (Path(onoma).stem + ".png")
            eikona_dxf(p, q)
            arxeia.append(q)
            eggrafi["png"] = q.name
        orofoi_anaf.append(eggrafi)

    sxediastikan = set(sxedio.LOIPA) | {"IfcDoor", "IfcWindow", "IfcSlab", *sxedio.KLASEIS_SKALAS}
    paraleipsi: dict[str, int] = {}
    for st in m.stoixeia:
        if (
            st.klasi in sxediastikan
            or any(st.klasi.startswith(c) for c in sxedio.KLASEIS_TOIXON)
            or sxedio.einai_skala(st, meri_skalas)
        ):
            continue
        paraleipsi[st.klasi] = paraleipsi.get(st.klasi, 0) + 1
    anafora: dict[str, Any] = {
        "ekdosi": EKDOSI,
        "ifc": {"arxeio": ifc.name, "sha256": m.sha256},
        "ypsi_tomis_apo_stathmi": list(ypsi),
        "meri_skalas": list(meri_skalas),
        "orofoi": orofoi_anaf,
        "den_sxediastikan": dict(sorted(paraleipsi.items())),
        "xoris_geometria": m.xoris_geometria,
    }
    if orofoi:
        anafora["epilogi_orofon"] = {
            "grafikan": [m.orofoi[i].onoma for i in theseis],
            "den_grafikan": [m.orofoi[i].onoma for i in range(len(m.orofoi)) if i not in theseis],
        }
    q = fakelos / ARXEIO_ANAFORAS
    q.write_text(json.dumps(anafora, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    arxeia.append(q)
    return Apotelesma(anafora, arxeia, m.apothiki)
