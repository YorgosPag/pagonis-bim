"""ΚΟΥΦ-01 #193: ονοματοδοσία κουφωμάτων — αναφορά, πρόταση και (με έγκριση) διόρθωση σε ΝΕΟ IFC.

Στο IFC που βγάζει ο μετατροπέας από το Cinema 4D, κάθε κούφωμα είναι ένα γονικό ``IfcWindow`` / ``IfcDoor`` με τον
κωδικό του (π.χ. ``F3-03``, στο ``Tag`` ή στο ``Name``) και τα μέρη του (``IfcRelAggregates``) κρατούν το γενικό όνομα
του Cinema 4D (``ΤΕΛΑΡΟ``, ``ΦΥΛΛΑΡΑΚΙΑ.1`` …). Έτσι, σε έναν πίνακα ποσοτήτων ή στο Bonsai, ένα «ΦΥΛΛΑΡΑΚΙΑ» δεν
λέει σε ποιο κούφωμα ανήκει. Ο έλεγχος γράφει:

* ``KOUF-ONOMA-MEROS``: μέρος κουφώματος χωρίς τον κωδικό του γονικού στο όνομα. Πρόταση: ``<κωδικός>_<ρόλος>``
  (ο ρόλος = το όνομα του Cinema 4D χωρίς την κατάληξη ``.1`` / ``_2``), με αύξοντα ``_01``, ``_02`` … όταν το ίδιο
  κούφωμα έχει περισσότερα μέρη με τον ίδιο ρόλο (σειρά: GlobalId). Κατά το Type_Subtype_Differentiator του
  BIM Object Standard, όπως η ονοματοδοσία υλικών του έργου.
* ``KOUF-ONOMA-ASYMFONO``: μέρος με κωδικό στο όνομα, άλλον από του γονικού του (λάθος ένταξη ή λάθος όνομα): μόνο
  αναφορά, καμία πρόταση.
* ``KOUF-ONOMA-XORIS-KODIKO``: κούφωμα χωρίς κωδικό (ούτε ``Tag`` ούτε ``Name``)· τα μέρη του μένουν όπως είναι.
* ``KOUF-ONOMA-ORFANO``: στοιχείο με όνομα μέρους κουφώματος (``ΤΕΛΑΡΟ``, ``ΦΥΛΛΑΡΑΚΙΑ`` …) που δεν ανήκει σε
  κανένα κούφωμα: μόνο αναφορά.
* ``KOUF-ONOMA-IDIOS-KODIKOS`` (προειδοποίηση): ο ίδιος κωδικός σε περισσότερα από ένα κουφώματα. Αν ο κωδικός είναι
  τύπος, είναι σωστό· αν είναι αριθμός κουφώματος, όχι. Το αποφασίζει ο μελετητής.

Η διόρθωση αλλάζει **μόνο** το ``Name`` των μερών με πρόταση. GlobalId, ``Tag``, ιδιότητες και γεωμετρία μένουν
ίδια· το παλιό όνομα μένει στην αναφορά (και στο ``PGH_C4D`` / ``Όνομα_C4D``, όπου υπάρχει). Ίδιο IFC ⇒ ίδια
αναφορά (σταθερή σειρά, καμία ώρα εκτέλεσης).
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ifcopenshell

PROSARMOGEAS = "pagonis_bim.koufomata.onomata 1.0"
ARXEIO = "koufomata_onomata.json"
ARXEIO_MD = "koufomata_onomata.md"
_APAGOREYMENOS_FAKELOS = "public"
# ίδιο μοτίβο με τον μετατροπέα (vendor/claude_bim/c4d_se_ifc.py): F = παράθυρο, Θ = θύρα
KODIKOS = re.compile(r"([FΘ]\d-\d+[A-ZΑ-Ω]?)")
_KATALIXI = re.compile(r"(?:[._]\d+)+$")
# ονόματα μερών κουφώματος στο Cinema 4D (montelo_3d_glb.py, εγχ. §77, §82.6)
MERI: tuple[str, ...] = (
    "ΤΕΛΑΡΟ",
    "ΦΥΛΛΑΡΑΚΙΑ",
    "ΦΥΛΛΟ",
    "ΚΑΣΑ",
    "ΚΟΥΤΙ_",
    "ΣΥΣΤΗΜΑ_ΤΖΑΜΙΩΝ",
    "ΤΖΑΜΙ",
    "ΟΔΗΓΟΣ",
    "ΠΡΟΦΙΛ",
    "ΚΑΤΩΚΑΣΙ",
    "ΧΕΡΟΥΛΙ",
)
VARYTITA = {
    "KOUF-ONOMA-MEROS": "sfalma",
    "KOUF-ONOMA-ASYMFONO": "sfalma",
    "KOUF-ONOMA-XORIS-KODIKO": "sfalma",
    "KOUF-ONOMA-ORFANO": "sfalma",
    "KOUF-ONOMA-IDIOS-KODIKOS": "proeidopoiisi",
}


@dataclass(frozen=True)
class Apotelesma:
    anafora: dict[str, Any]

    @property
    def periexomeno(self) -> bytes:
        return (json.dumps(self.anafora, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8")


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def kodikos(el: Any) -> str | None:
    """Ο κωδικός του κουφώματος: από το ``Tag``, αλλιώς από το ``Name``."""
    for timi in (getattr(el, "Tag", None), getattr(el, "Name", None)):
        m = KODIKOS.search(str(timi or ""))
        if m:
            return m.group(1)
    return None


def rolos(onoma: str) -> str:
    """``ΦΥΛΛΑΡΑΚΙΑ.1`` → ``ΦΥΛΛΑΡΑΚΙΑ``, ``ΤΕΛΑΡΟ_2`` → ``ΤΕΛΑΡΟ`` (κεφαλαία, χωρίς κενά στα άκρα)."""
    r = _KATALIXI.sub("", onoma.strip()).strip(" _.").upper()
    return r or onoma.strip().upper()


def _einai_meros(onoma: str) -> bool:
    o = onoma.strip().upper()
    return any(o.startswith(m) for m in MERI)


def _meri(el: Any) -> list[Any]:
    return sorted(
        (m for rel in (getattr(el, "IsDecomposedBy", None) or ()) for m in rel.RelatedObjects),
        key=lambda m: str(m.GlobalId),
    )


def _eyrima(kodikos_evrimatos: str, global_id: str, keimeno: str, **alla: Any) -> dict[str, Any]:
    return {
        "kodikos": kodikos_evrimatos,
        "varytita": VARYTITA[kodikos_evrimatos],
        "global_id": global_id,
        "keimeno": keimeno,
        **alla,
    }


def elegxos_arxeiou(f: Any) -> dict[str, Any]:
    """Ο έλεγχος σε ανοιχτό IFC: κουφώματα, μέρη, προτάσεις, ευρήματα (μόνο ανάγνωση)."""
    koufomata = sorted([*f.by_type("IfcWindow"), *f.by_type("IfcDoor")], key=lambda e: str(e.GlobalId))
    evrimata: list[dict[str, Any]] = []
    lista: list[dict[str, Any]] = []
    meri_koufomaton: set[int] = set()
    kodikoi: Counter[str] = Counter()
    for k in koufomata:
        kod = kodikos(k)
        meri = _meri(k)
        meri_koufomaton.update(int(m.id()) for m in meri)
        if kod is None:
            evrimata.append(
                _eyrima("KOUF-ONOMA-XORIS-KODIKO", k.GlobalId, f"{k.is_a()} «{k.Name}» χωρίς κωδικό (Tag / Name)")
            )
        else:
            kodikoi[kod] += 1
        roloi = Counter(rolos(str(m.Name or "")) for m in meri)
        auxon: Counter[str] = Counter()
        grammes_meron: list[dict[str, Any]] = []
        for m in meri:
            onoma = str(m.Name or "")
            r = rolos(onoma)
            auxon[r] += 1
            allos = KODIKOS.search(onoma)
            protasi: str | None = None
            if kod is not None and allos is not None and allos.group(1) != kod:
                evrimata.append(
                    _eyrima(
                        "KOUF-ONOMA-ASYMFONO",
                        m.GlobalId,
                        f"«{onoma}» μέσα στο {kod}, αλλά με κωδικό {allos.group(1)}",
                        koufoma=k.GlobalId,
                    )
                )
            elif kod is not None and allos is None:
                protasi = f"{kod}_{r}" + (f"_{auxon[r]:02d}" if roloi[r] > 1 else "")
                evrimata.append(
                    _eyrima(
                        "KOUF-ONOMA-MEROS",
                        m.GlobalId,
                        f"«{onoma}» μέσα στο {kod} χωρίς τον κωδικό του",
                        koufoma=k.GlobalId,
                        protasi=protasi,
                    )
                )
            grammes_meron.append(
                {"global_id": m.GlobalId, "klasi": m.is_a(), "onoma": onoma or None, "rolos": r, "protasi": protasi}
            )
        lista.append(
            {
                "global_id": k.GlobalId,
                "klasi": k.is_a(),
                "onoma": k.Name,
                "tag": k.Tag,
                "kodikos": kod,
                "meri": grammes_meron,
            }
        )
    for kod, plithos in sorted(kodikoi.items()):
        if plithos > 1:
            gids = sorted(str(k["global_id"]) for k in lista if k["kodikos"] == kod)
            evrimata.append(
                _eyrima(
                    "KOUF-ONOMA-IDIOS-KODIKOS",
                    gids[0],
                    f"ο κωδικός {kod} σε {plithos} κουφώματα",
                    global_ids=gids,
                )
            )
    for el in sorted(f.by_type("IfcElement"), key=lambda e: str(e.GlobalId)):
        if el.is_a("IfcWindow") or el.is_a("IfcDoor") or int(el.id()) in meri_koufomaton:
            continue
        if _einai_meros(str(el.Name or "")):
            evrimata.append(
                _eyrima(
                    "KOUF-ONOMA-ORFANO",
                    el.GlobalId,
                    f"{el.is_a()} «{el.Name}» με όνομα μέρους κουφώματος, έξω από κάθε κούφωμα",
                )
            )
    evrimata.sort(key=lambda e: (e["kodikos"], e["global_id"]))
    ana_kodiko = Counter(e["kodikos"] for e in evrimata)
    return {
        "synopsi": {
            "koufomata": len(lista),
            "meri": sum(len(k["meri"]) for k in lista),
            "protaseis": sum(1 for k in lista for m in k["meri"] if m["protasi"]),
            "sfalmata": sum(1 for e in evrimata if e["varytita"] == "sfalma"),
            "proeidopoiiseis": sum(1 for e in evrimata if e["varytita"] == "proeidopoiisi"),
            "ana_kodiko": dict(sorted(ana_kodiko.items())),
        },
        "koufomata": lista,
        "evrimata": evrimata,
    }


def _elegxos_fakelou(p: Path) -> None:
    pliris = p.resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in pliris.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {pliris}")


def markdown(anafora: dict[str, Any]) -> str:
    """Αναφορά για ανθρώπους (ελληνικά): σύνοψη, πίνακας προτάσεων, υπόλοιπα ευρήματα."""
    s = anafora["synopsi"]
    g = [
        "# Ονοματοδοσία κουφωμάτων (ΚΟΥΦ-01)",
        "",
        f"**Πηγή:** `{anafora['eisodos']['arxeio']}` · sha256 `{anafora['eisodos']['sha256']}`",
        "",
        f"Κουφώματα {s['koufomata']} · μέρη {s['meri']} · προτάσεις ονόματος {s['protaseis']} · "
        f"σφάλματα {s['sfalmata']} · προειδοποιήσεις {s['proeidopoiiseis']}",
        "",
    ]
    protaseis = [e for e in anafora["evrimata"] if e.get("protasi")]
    if protaseis:
        onomata = {m["global_id"]: m["onoma"] for k in anafora["koufomata"] for m in k["meri"]}
        g += ["## Προτάσεις", "", "| GlobalId | Σήμερα | Πρόταση |", "|---|---|---|"]
        g += [f"| `{e['global_id']}` | {onomata.get(e['global_id']) or ''} | {e['protasi']} |" for e in protaseis]
        g.append("")
    alla = [e for e in anafora["evrimata"] if not e.get("protasi")]
    if alla:
        g += ["## Άλλα ευρήματα (χωρίς πρόταση)", "", "| Κωδικός | GlobalId | Περιγραφή |", "|---|---|---|"]
        g += [f"| {e['kodikos']} | `{e['global_id']}` | {e['keimeno']} |" for e in alla]
        g.append("")
    return "\n".join(g)


def anafora(ifc: Path, fakelos: Path, antikatastasi: bool = False) -> tuple[Apotelesma, list[Path]]:
    """Μόνο ανάγνωση: γράφει ``koufomata_onomata.json`` και ``.md`` στον φάκελο (ποτέ κάτω από public)."""
    ifc, fakelos = Path(ifc), Path(fakelos)
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    _elegxos_fakelou(fakelos)
    stoxoi = [fakelos / ARXEIO, fakelos / ARXEIO_MD]
    if not antikatastasi:
        for p in stoxoi:
            if p.exists():
                raise ValueError(f"υπάρχει ήδη: {p} (για αντικατάσταση: --force)")
    d: dict[str, Any] = {
        "prosarmogeas": PROSARMOGEAS,
        "eisodos": {"arxeio": ifc.name, "sha256": _sha(ifc)},
        **elegxos_arxeiou(ifcopenshell.open(str(ifc))),
    }
    a = Apotelesma(anafora=d)
    fakelos.mkdir(parents=True, exist_ok=True)
    stoxoi[0].write_bytes(a.periexomeno)
    stoxoi[1].write_text(markdown(d), encoding="utf-8")
    return a, stoxoi


def arxeio_anaforas_diorthosis(exodos: Path) -> Path:
    return exodos.with_name(f"{exodos.stem}.onomata.json")


def diorthosi(eisodos: Path, exodos: Path, antikatastasi: bool = False) -> Apotelesma:
    """Εφαρμόζει τις προτάσεις (μόνο ``Name`` μερών) σε ΝΕΟ IFC και ξαναελέγχει το νέο αρχείο."""
    eisodos, exodos = Path(eisodos), Path(exodos)
    if not eisodos.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {eisodos}")
    _elegxos_fakelou(exodos)
    if eisodos.resolve() == exodos.resolve() or (exodos.exists() and eisodos.samefile(exodos)):
        raise ValueError("η έξοδος δεν μπορεί να είναι το ίδιο αρχείο με την είσοδο (η είσοδος δεν αλλάζει ποτέ)")
    if not antikatastasi:
        for p in (exodos, arxeio_anaforas_diorthosis(exodos)):
            if p.exists():
                raise ValueError(f"υπάρχει ήδη: {p} (για αντικατάσταση: --force)")
    f = ifcopenshell.open(str(eisodos))
    prin = elegxos_arxeiou(f)
    allages: list[dict[str, Any]] = []
    for e in prin["evrimata"]:
        if e.get("protasi"):
            el = f.by_guid(e["global_id"])
            allages.append({"global_id": e["global_id"], "prin": el.Name, "meta": e["protasi"]})
            el.Name = e["protasi"]
    exodos.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(exodos))
    meta = elegxos_arxeiou(ifcopenshell.open(str(exodos)))
    ana_kodiko: defaultdict[str, list[int]] = defaultdict(lambda: [0, 0])
    for e in prin["evrimata"]:
        ana_kodiko[e["kodikos"]][0] += 1
    for e in meta["evrimata"]:
        ana_kodiko[e["kodikos"]][1] += 1
    return Apotelesma(
        anafora={
            "prosarmogeas": PROSARMOGEAS,
            "eisodos": {"arxeio": eisodos.name, "sha256": _sha(eisodos)},
            "exodos": {"arxeio": exodos.name, "sha256": _sha(exodos)},
            "allages": allages,
            "synopsi": {
                "metonomasies": len(allages),
                "evrimata_prin_meta": {k: v for k, v in sorted(ana_kodiko.items())},
            },
            "prin": prin["evrimata"],
            "meta": meta["evrimata"],
        }
    )


__all__ = [
    "ARXEIO",
    "ARXEIO_MD",
    "KODIKOS",
    "MERI",
    "anafora",
    "arxeio_anaforas_diorthosis",
    "diorthosi",
    "elegxos_arxeiou",
    "kodikos",
    "markdown",
    "rolos",
]
