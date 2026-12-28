"""Έλεγχος πληρότητας σχεδίων DXF πριν στηθεί το 3D: τι λείπει, τι θέλει επιβεβαίωση, ανά όροφο (ΡΟΗ-3D-03).

Δουλεύει στα δικά μας τρισδιάστατα DXF, με κρυφά στοιχεία, και σε σχέδια άλλου προγράμματος, χωρίς. Μόνο διαβάζει.
Δεν μαντεύει: ό,τι θα έπαιρνε προεπιλογή στην εισαγωγή γράφεται ως εύρημα."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from fnmatch import fnmatchcase
from pathlib import Path
from statistics import median
from typing import Any

from ezdxf import bbox, units
from ezdxf.enums import InsertUnits
from ezdxf.filemanagement import readfile
from ezdxf.lldxf.const import DXFError

from ..katopseis.ifc import sha256
from .montelo import ME_PAXOS as _ME_PAXOS
from .taftotita import (
    ANTIGRAFO,
    ARXIKO,
    KOMMATI,
    METAKINIMENO,
    Antikeimeno,
    Taftotites,
    allaxe_ypsometro,
    allo_megethos,
    taftotites,
)
from .theasi import MIN_ARNISIS, einai_theasi

ARXEIO_JSON, ARXEIO_KEIMENOU = "elegxos_eisodou.json", "elegxos_eisodou.txt"
LEIPEI, EPIVEVAIOSE = "leipei", "epivevaiose"
TITLOI = ((LEIPEI, "Λείπουν ή θέλουν διόρθωση"), (EPIVEVAIOSE, "Επιβεβαίωσε"))
Roloi = Mapping[str, Sequence[str]]
# ρόλος → κλάσεις IFC ή layers. Τα layers είναι όσα διαβάζει ήδη η `symfiliosi` από κατόψεις· άλλα με --roloi
ROLOI: Roloi = {
    "τοίχοι": ("IfcWall*", "A-WALL*"),
    "κολόνες": ("IfcColumn*", "S-COLS*"),
    "πλάκες": ("IfcSlab*", "A-FLOR-BALC*"),
    "πόρτες": ("IfcDoor*", "A-DOOR*"),
    "παράθυρα": ("IfcWindow*", "A-GLAZ*"),
    "σκάλες": ("IfcStair*", "A-FLOR-STRS*"),
}
APARAITITOI = ("τοίχοι",)  # οι άλλοι ρόλοι μπορεί νόμιμα να λείπουν από έναν όροφο: θέλουν μόνο επιβεβαίωση
ME_PODIA = ("IfcDoor*", "IfcWindow*", "IfcOpeningElement*")
ME_PAXOS = tuple(f"{k}*" for k in _ME_PAXOS)  # όσα παίρνουν πάχος και στην εξαγωγή
XORIS_YLIKO = ("IfcOpeningElement*", "IfcSpace*")
PLEVRA_KTIRIOU = (3.0, 300.0)  # m: μέγεθος σχεδίου έξω από αυτά δείχνει λάθος μονάδα· επιλογή μας, χωρίς πηγή
KATO_APO_TI_STATHMI = 0.5  # m: πλάκα ή δοκάρι λίγο κάτω από τη στάθμη ανήκει ακόμη στον όροφο· επιλογή μας
MEGISTA_ONOMATA = 8


@dataclass
class Evrima:
    arxeio: str
    orofos: str | None
    olo_to_arxeio: bool
    eidos: str
    kodikos: str
    keimeno: str
    stoixeia: list[str] = field(default_factory=list)


Vale = Callable[..., None]


def _tairiazei(onoma: str, motiva: Iterable[str]) -> bool:
    return any(fnmatchcase(onoma, m) for m in motiva)


def _klasi(a: Antikeimeno) -> str:
    return str(a.idio.get("IfcClass", ""))


def rolos(a: Antikeimeno, roloi: Roloi) -> str | None:
    onoma = _klasi(a) or a.layer  # αν το αντικείμενο γράφει τι είναι, το layer δεν μετρά
    return next((r for r, motiva in roloi.items() if _tairiazei(onoma, motiva)), None)


def _onoma(a: Antikeimeno) -> str:
    n = a.idio.get("Name") or a.gid
    return f"«{n}»" if n else f"{a.ontotita.dxftype()} {a.handle}"


def _arithmos(x: float) -> str:
    return f"{x:.2f}".replace(".", ",")


def _plithos(n: int, ena: str, polla: str) -> str:
    return f"{n} {ena if n == 1 else polla}"


def _stathmes(ola: Iterable[Antikeimeno]) -> list[tuple[float, str]]:
    """Στάθμη κάθε ορόφου από όσα αντικείμενα τον γράφουν: ακριβώς όπου υπάρχει ποδιά, αλλιώς η μεσαία αρχή τους."""
    podia: dict[str, list[float]] = defaultdict(list)
    alla: dict[str, list[float]] = defaultdict(list)
    for a in ola:
        if a.katastasi == ARXIKO and a.thesi is not None and a.idio.get("Storey") is not None:
            s = a.idio.get("SillHeight")
            (alla if s is None else podia)[str(a.idio["Storey"])].append(a.thesi[2] - float(s or 0))
    return sorted((median(podia.get(o) or alla[o]), o) for o in podia.keys() | alla.keys())


def _orofos(a: Antikeimeno, stathmes: list[tuple[float, str]], tou_arxeiou: str | None) -> str | None:
    # το αντίγραφο ανήκει εκεί που βρίσκεται· το κομμάτι εκεί που γράφει το στοιχείο του, αν το γράφει
    # όποιο άλλαξε ύψος κρίνεται από το σχέδιο: τα κρυφά στοιχεία γράφουν ακόμη τον παλιό όροφο
    if a.idio.get("Storey") is not None and a.katastasi != ANTIGRAFO and not allaxe_ypsometro(a):
        return str(a.idio["Storey"])
    if not stathmes:
        return tou_arxeiou
    if a.thesi is None:
        return None
    z = a.thesi[2]
    return next((o for s, o in reversed(stathmes) if z >= s - KATO_APO_TI_STATHMI), stathmes[0][1])


def _monades(d: Any, ola: list[Antikeimeno]) -> str:
    k = int(d.header.get("$INSUNITS", 0))
    b = bbox.extents((a.ontotita for a in ola), fast=True)
    xy = (float(b.size.x), float(b.size.y)) if b.has_data else (0.0, 0.0)

    def logiko(s: float) -> bool:
        return PLEVRA_KTIRIOU[0] <= max(xy) * s <= PLEVRA_KTIRIOU[1]

    if k:
        s = float(units.conversion_factor(InsertUnits(k), InsertUnits.Meters))
        t = f"μονάδα σχεδίου {units.decode(k)}, άρα όλο το σχέδιο είναι "
        t += f"{_arithmos(xy[0] * s)} × {_arithmos(xy[1] * s)} m"
        return t if logiko(s) else f"{t}. Το μέγεθος δεν μοιάζει με κτίριο"
    y = [n for n, s in (("m", 1.0), ("cm", 0.01), ("mm", 0.001)) if logiko(s)]
    t = f"το σχέδιο δεν γράφει μονάδα και έχει μέγεθος {_arithmos(xy[0])} × {_arithmos(xy[1])}, που ταιριάζει σε "
    return t + (" ή ".join(y) if y else "καμία από τις m, cm, mm")


def _tou_arxeiou(d: Any, t: Taftotites, ifc_sha: str | None, vale: Vale) -> None:
    if not t.ola:
        vale(LEIPEI, "adeio", "κανένα σχήμα στον χώρο σχεδίασης (Model)")
    else:
        vale(EPIVEVAIOSE, "monades", _monades(d, t.ola))
    pigi = str(dict(d.header.custom_vars.properties).get("IFC sha256") or "")
    if any(a.gid for a in t.ola):
        if not pigi:
            vale(LEIPEI, "pigi", "δεν γράφει από ποιο μοντέλο βγήκε (sha256 του IFC)")
        elif ifc_sha and pigi != ifc_sha:
            vale(EPIVEVAIOSE, "pigi", f"βγήκε από άλλη έκδοση του μοντέλου (sha256 {pigi[:12]})")
    elif t.ola:
        vale(
            LEIPEI,
            "xoris_stoixeia",
            "κανένα αντικείμενο δεν γράφει ύψος, πάχος, υλικό, ποδιά: όλα θα πάρουν προεπιλογή",
        )
    ksena = Counter(e.dxftype() for e in d.modelspace() if e.dxftype() in ("ACAD_PROXY_ENTITY", "OLE2FRAME", "IMAGE"))
    if ksena:
        s = ", ".join(f"{k} {v}" for k, v in sorted(ksena.items()))
        vale(LEIPEI, "den_diavazontai", f"αντικείμενα άλλου προγράμματος ή εικόνες, δεν διαβάζονται: {s}")
    if x := sorted(b.name for b in d.blocks if b.block is not None and b.block.is_xref):
        vale(LEIPEI, "xref", f"εξωτερικά σχέδια που δεν είναι μέσα στο αρχείο: {', '.join(x)}")


def _tou_orofou(qs: list[Antikeimeno], t: Taftotites, roloi: Roloi, vale: Vale) -> None:
    def lista(eidos: str, kodikos: str, ti: str, s: list[Antikeimeno]) -> None:
        if s:
            vale(eidos, kodikos, f"{ti}: {len(s)}", [_onoma(a) for a in s])

    ana: dict[str | None, list[Antikeimeno]] = defaultdict(list)
    for a in qs:
        ana[rolos(a, roloi)].append(a)
    for r in roloi:
        if r not in ana:
            vale(LEIPEI if r in APARAITITOI else EPIVEVAIOSE, "rolos", f"δεν βρέθηκαν {r}")

    lista(
        *(LEIPEI, "diplos_kodikos", "αντίγραφα με τον κωδικό IFC του αρχικού, θέλουν δικό τους"),
        [a for a in qs if a.katastasi == ANTIGRAFO],
    )
    kommatia = [a for a in qs if a.katastasi == KOMMATI]
    if kommatia:
        g = sorted({str(a.gid): _onoma(a) if a.idio.get("Name") else str(a.gid) for a in kommatia}.values())
        vale(LEIPEI, "spasmeno", f"στοιχεία που έσπασαν σε κομμάτια, θέλουν να γίνουν πάλι ένα: {len(g)}", g)

    me = [a for a in qs if a.gid and a.katastasi != KOMMATI]
    for pedio, ti, afora in (
        ("Height", "ύψος", ("*",)),
        ("Material", "υλικό", ("*",)),
        ("Thickness", "πάχος", ME_PAXOS),
        ("SillHeight", "ποδιά", ME_PODIA),
    ):
        s = [a for a in me if a.idio.get(pedio) is None and _tairiazei(_klasi(a), afora)]
        if pedio == "Material":
            s = [a for a in s if not _tairiazei(_klasi(a), XORIS_YLIKO)]
        lista(EPIVEVAIOSE, "xoris_timi", f"χωρίς {ti}", s)
    lista(EPIVEVAIOSE, "metakinimeno", "άλλαξε η θέση ή η αρχή τους", [a for a in me if a.katastasi == METAKINIMENO])
    lista(
        *(EPIVEVAIOSE, "allo_megethos", "άλλαξε το μέγεθός τους, μέτρα από το σχέδιο και όχι από τα κρυφά στοιχεία"),
        [a for a in me if allo_megethos(a)],
    )
    lista(
        EPIVEVAIOSE,
        "allo_layer",
        "μπήκαν σε άλλο layer",
        [a for a in me if a.idio.get("OriginalLayer", a.layer) != a.layer],
    )
    lista(
        EPIVEVAIOSE,
        "allo_ypsos",
        "το ύψος στο σχέδιο δεν είναι αυτό που γράφει το στοιχείο",
        [a for a in me if _allo_ypsos(a)],
    )
    yparxoun = {a.gid for a in t.ola}
    lista(
        *(EPIVEVAIOSE, "xoris_forea", "λείπει ο τοίχος ή το άνοιγμα όπου ανήκουν"),
        [a for a in me if (h := a.idio.get("HostGlobalId")) and h not in yparxoun],
    )

    nea = [a for a in qs if a.gid is None]
    if len(nea) < len(t.ola):  # σε σχέδιο χωρίς κανέναν κωδικό το είπε ήδη το εύρημα του αρχείου
        for r_, s in ana.items():
            if r_ is not None:
                lista(
                    EPIVEVAIOSE,
                    "neo",
                    f"νέα χωρίς στοιχεία, θα πάρουν προεπιλογή, {r_}",
                    [a for a in s if a.gid is None],
                )
    layers: dict[str, list[Antikeimeno]] = defaultdict(list)
    for a in ana.get(None, ()):
        if a.gid is None:
            layers[a.layer].append(a)
    for y, s in sorted(layers.items()):
        lista(EPIVEVAIOSE, "agnosto_layer", f"άγνωστο τι είναι όσα έχει το layer «{y}»", s)
    lista(
        *(EPIVEVAIOSE, "anoixto", "περίγραμμα τοίχου ή κολόνας που δεν κλείνει"),
        [a for r in ("τοίχοι", "κολόνες") for a in ana.get(r, ()) if _anoixto(a)],
    )


def _allo_ypsos(a: Antikeimeno) -> bool:
    h = a.idio.get("Height")
    return a.ontotita.dxftype() == "LWPOLYLINE" and h is not None and abs(a.ontotita.dxf.thickness - float(h)) > 1e-3


def _anoixto(a: Antikeimeno) -> bool:
    return a.ontotita.dxftype() in ("LWPOLYLINE", "POLYLINE") and not a.ontotita.is_closed


def elegxe(
    arxeia: Sequence[Path],
    *,
    ifc: Path | None = None,
    roloi: Roloi = ROLOI,
    orofoi: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """`orofoi`: όνομα αρχείου → όροφος, για σχέδια που δεν τον γράφουν μέσα τους."""
    if len({p.name for p in arxeia}) != len(arxeia):
        raise ValueError("δύο αρχεία έχουν το ίδιο όνομα")
    if x := sorted((orofoi or {}).keys() - {p.name for p in arxeia}):
        raise ValueError(f"δόθηκε όροφος για αρχείο που δεν ελέγχεται: {', '.join(x)}")
    ifc_sha = sha256(ifc) if ifc else None
    ev: list[Evrima] = []
    an: list[dict[str, Any]] = []
    pou: dict[str, list[str]] = defaultdict(list)
    for p in arxeia:

        def vale(
            eidos: str,
            kod: str,
            k: str,
            s: Iterable[str] = (),
            *,
            orofos: str | None = None,
            olo: bool = True,
            onoma: str = p.name,
        ) -> None:
            ev.append(Evrima(onoma, orofos, olo, eidos, kod, k, list(s)))

        an.append({"arxeio": p.name, "sha256": sha256(p), "antikeimena": 0, "me_kodiko": 0, "orofoi": []})
        try:
            if p.suffix.lower() != ".dxf":
                raise ValueError("δεν είναι DXF, αποθήκευσέ το ως DXF")
            d = readfile(p)
        except (OSError, ValueError, DXFError) as e:
            vale(LEIPEI, "den_anoigei", f"δεν διαβάστηκε: {e}")
            continue
        if einai_theasi(d):
            vale(LEIPEI, "theasi", MIN_ARNISIS)
            continue
        t = taftotites(d.modelspace())
        _tou_arxeiou(d, t, ifc_sha, vale)
        stathmes, tou = _stathmes(t.ola), (orofoi or {}).get(p.name)
        if t.ola and not stathmes and tou is None:
            vale(LEIPEI, "orofos", "δεν γράφει ποιος όροφος είναι και σε ποια στάθμη")
        ana: dict[str | None, list[Antikeimeno]] = defaultdict(list)
        for a in t.ola:
            ana[_orofos(a, stathmes, tou)].append(a)
        z = {o: s for s, o in stathmes}
        for o in sorted(ana, key=lambda o: (o is None, z.get(o or "", 0.0), o or "")):
            _tou_orofou(ana[o], t, roloi, lambda *a, o=o, vale=vale: vale(*a, orofos=o, olo=False))
            an[-1]["orofoi"].append({"onoma": o, "antikeimena": len(ana[o])})
        gids = {a.gid for a in t.ola if a.gid}
        an[-1] |= {"antikeimena": len(t.ola), "me_kodiko": sum(a.gid is not None for a in t.ola)}
        for g in gids:
            pou[g].append(p.name)
    for a_ in an:
        koina = sorted(g for g, q in pou.items() if len(q) > 1 and a_["arxeio"] in q)
        if koina:
            k = f"στοιχεία με τον ίδιο κωδικό IFC και σε άλλο αρχείο: {len(koina)}"
            ev.append(Evrima(a_["arxeio"], None, True, LEIPEI, "diplos_kodikos", k, koina))
    return {
        "ekdosi": 1,
        "ifc_sha256": ifc_sha,
        "arxeia": an,
        "synopsi": {k: sum(e.eidos == k for e in ev) for k, _ in TITLOI},
        "evrimata": [asdict(e) for e in ev],
    }


def _omada(ev: list[dict[str, Any]], esoxi: str) -> list[str]:
    g = []
    for eidos, titlos in TITLOI:
        q = [e for e in ev if e["eidos"] == eidos]
        if q:
            g.append(f"{esoxi}{titlos}")
        for e in q:
            g.append(f"{esoxi}  - {e['keimeno']}")
            s = [x for x in e["stoixeia"] if x.startswith("«")]  # ανώνυμα: μόνο στο JSON, με το handle τους
            if s:
                alla = f" και άλλα {len(s) - MEGISTA_ONOMATA}" if len(s) > MEGISTA_ONOMATA else ""
                g.append(f"{esoxi}      {', '.join(s[:MEGISTA_ONOMATA])}{alla}")
    return g


def keimeno(r: dict[str, Any]) -> str:
    sy = r["synopsi"]
    g = [
        "Έλεγχος σχεδίων πριν στηθεί το 3D",
        f"{_plithos(len(r['arxeia']), 'αρχείο', 'αρχεία')} · λείπουν ή θέλουν διόρθωση {sy[LEIPEI]} · "
        f"για επιβεβαίωση {sy[EPIVEVAIOSE]}",
        "Ο έλεγχος μόνο ενημερώνει. Δεν αλλάζει τα σχέδια.",
    ]
    for a in r["arxeia"]:
        ev = [e for e in r["evrimata"] if e["arxeio"] == a["arxeio"]]
        g += [
            "",
            f"{a['arxeio']}: {_plithos(a['antikeimena'], 'αντικείμενο', 'αντικείμενα')}, "
            f"{a['me_kodiko']} με κωδικό IFC",
        ]
        g += _omada([e for e in ev if e["olo_to_arxeio"]], "  ")
        for o in a["orofoi"]:
            titlos = f"Όροφος {o['onoma']}" if o["onoma"] is not None else "Χωρίς όροφο"
            g.append(f"  {titlos} ({_plithos(o['antikeimena'], 'αντικείμενο', 'αντικείμενα')})")
            q = [e for e in ev if not e["olo_to_arxeio"] and e["orofos"] == o["onoma"]]
            g += _omada(q, "    ") or ["    Πλήρης"]
    return "\n".join(g) + "\n"


def grapse(r: dict[str, Any], fakelos: Path) -> list[Path]:
    fakelos.mkdir(parents=True, exist_ok=True)
    j, k = fakelos / ARXEIO_JSON, fakelos / ARXEIO_KEIMENOU
    j.write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    k.write_text(keimeno(r), encoding="utf-8", newline="\n")
    return [j, k]
