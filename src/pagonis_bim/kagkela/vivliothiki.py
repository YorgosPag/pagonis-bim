"""ΚΑΓ-01 (#110): βιβλιοθήκη τύπων κάγκελου (``IfcRailingType``), όπως στο Revit / ArchiCAD.

Σε ΑΝΤΙΓΡΑΦΟ του IFC (η είσοδος δεν αλλάζει ποτέ):

* μπαίνουν οι τύποι της βιβλιοθήκης ``TYPOI`` ως ``IfcRailingType`` με ``Pset_RailingCommon`` (Height,
  IsExternal) και ``PGH_Κάγκελο`` (τρόπος στήριξης, πλήρωση, κενό κάτω ράβδου, απόσταση ορθοστατών, γωνιακή
  σύνδεση, θερμοδιακοπή, υλικό …)· όσοι υπάρχουν ήδη (ίδιο ``Name``) ενημερώνονται μόνο στις τιμές της
  βιβλιοθήκης που λείπουν ή διαφέρουν, και κάθε αλλαγή γράφεται στην αναφορά·
* με ``anatheseis`` (κάγκελο → κωδικός τύπου) κάθε ``IfcRailing`` (GlobalId ή Name) παίρνει τον τύπο του
  (``IfcRelDefinesByType``)· η αλλαγή τύπου σε έναν εξώστη είναι μία γραμμή, και οι έλεγχοι (``kagkela``,
  ``kagkela-statiki``) διαβάζουν τις ιδιότητες του νέου τύπου χωρίς χειροκίνητη επεξεργασία. Ιδιότητα του ίδιου του
  κάγκελου υπερισχύει του τύπου (IFC): η αναφορά τη δείχνει ως προειδοποίηση.

Τι ΔΕΝ μπαίνει: οι αντοχές των αγκυρίων (N_Rd, V_Rd) και η ροπή αντοχής του προφίλ U. Είναι του συγκεκριμένου
προϊόντος (ETA / φύλλο του κατασκευαστή) και τις βάζει η μελέτη στον τύπο· ως τότε ο στατικός έλεγχος λέει
«δεν ελέγχθηκε» και ποια τιμή λείπει. Η γεωμετρία (μέρη ``IfcMember``, ορθοστάτες, κενό κάτω ράβδου στο 3D) είναι
η φάση 2, στην πηγή του Claude.

Ντετερμινιστικό: GlobalId από uuid5 (τύπος: από τον κωδικό, ώστε να είναι ίδιος σε κάθε έκδοση του κτιρίου· τα
υπόλοιπα νέα: από το sha256 της εισόδου και τη σειρά δημιουργίας). Ίδια είσοδος ⇒ ίδια bytes.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.type
import ifcopenshell.guid
import ifcopenshell.util.element as uel
import ifcopenshell.util.unit as uun

PROSARMOGEAS = "pagonis_bim.kagkela.vivliothiki 1.0"
PSET = "PGH_Κάγκελο"
PSET_COMMON = "Pset_RailingCommon"
_NS = uuid.UUID("5f1c2a7e-3b8d-4c19-9e2a-0d4b6c8a1110")  # ΚΑΓ-01: χώρος ονομάτων για τα GlobalId

# Τιμή μήκους σε μέτρα: ("m", x). Γίνεται IfcLengthMeasure στη μονάδα μήκους του μοντέλου.


@dataclass(frozen=True)
class Typos:
    kodikos: str
    perigrafi: str
    predefined: str
    ypsos_m: float
    idiotites: dict[str, Any]


def _m(x: float) -> tuple[str, float]:
    return ("m", x)


_KOINA: dict[str, Any] = {
    "ΚενόΚάτωΡάβδου": _m(0.04),  # 3–5 εκ. για απορροή / καθαρισμό· πάντα 0 < κενό ≤ 10 εκ. (Κ-060)
    "ΜέγιστοΚενόΠλήρωσης": _m(0.10),  # σφαίρα 10 εκ. δεν περνά (Κ-060, BS 6180)
}

TYPOI: tuple[Typos, ...] = (
    Typos(
        "KAG_RAVDOI_PLAI",
        "Κάγκελο με κάθετες ράβδους, ορθοστάτες στο πλάι της πλάκας (side / fascia)",
        "GUARDRAIL",
        1.00,
        {
            "ΤρόποςΣτήριξης": "PLAI",
            "ΕίδοςΠλήρωσης": "RAVDOI",
            **_KOINA,
            "ΑπόστασηΟρθοστατών": _m(1.00),
            "ΜοχλοβραχίοναςΑγκυρίων": _m(0.10),
            "ΓωνιακήΣύνδεση": "ORTHOSTATIS",
            "ΤρύπαΣτοΜάρμαρο": False,
            "Θερμοδιακοπή": True,  # το στήριγμα περνά την ETICS (έλεγχος στο #90)
            "Υλικό": "Χάλυβας S235, γαλβάνισμα εν θερμώ και βαφή",
        },
    ),
    Typos(
        "KAG_RAVDOI_PANW",
        "Κάγκελο με κάθετες ράβδους, ορθοστάτες από πάνω με πλάκα στήριξης κάτω από το μάρμαρο (top / base plate)",
        "GUARDRAIL",
        1.00,
        {
            "ΤρόποςΣτήριξης": "PANW",
            "ΕίδοςΠλήρωσης": "RAVDOI",
            **_KOINA,
            "ΑπόστασηΟρθοστατών": _m(1.00),
            "ΜοχλοβραχίοναςΑγκυρίων": _m(0.10),
            "ΓωνιακήΣύνδεση": "ORTHOSTATIS",
            "ΤρύπαΣτοΜάρμαρο": True,
            "ΠλάκαΣτήριξηςΚάτωΑπόΜάρμαρο": True,
            "Σφράγιση": True,
            "Θερμοδιακοπή": False,
            "Υλικό": "Χάλυβας S235, γαλβάνισμα εν θερμώ και βαφή",
        },
    ),
    Typos(
        "KAG_GYALI_U",
        "Γυάλινο κάγκελο σε προφίλ U από πάνω, με κουπαστή",
        "BALUSTRADE",
        1.00,
        {
            "ΤρόποςΣτήριξης": "GYALI_U",
            "ΕίδοςΠλήρωσης": "GYALI",
            "ΑπόστασηΑγκυρίων": _m(0.30),
            "ΜοχλοβραχίοναςΑγκυρίων": _m(0.10),
            "ΓωνιακήΣύνδεση": "FALTSOGONIA",  # φαλτσογωνιά 45° στο προφίλ και στην κουπαστή (Κ-056)
            "ΤρύπαΣτοΜάρμαρο": True,
            "Σφράγιση": True,
            "Θερμοδιακοπή": False,
            "Γυαλί": "Triplex 10+10 με PVB 1,52 (EN 16612 / EN 14449)",
            "Υλικό": "Προφίλ U αλουμινίου, κουπαστή ανοξείδωτη",
        },
    ),
)


@dataclass(frozen=True)
class Apotelesma:
    arxeio: Path
    anafora: dict[str, Any]

    @property
    def periexomeno(self) -> bytes:
        return (json.dumps(self.anafora, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8")


def typos(kodikos: str) -> Typos:
    for t in TYPOI:
        if t.kodikos == kodikos:
            return t
    raise ValueError(f"άγνωστος τύπος κάγκελου «{kodikos}» (υπάρχουν: {', '.join(t.kodikos for t in TYPOI)})")


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _guid(kleidi: str) -> str:
    return str(ifcopenshell.guid.compress(uuid.uuid5(_NS, kleidi).hex))


def _ekfr(x: Any) -> Any:
    """Τιμή για την αναφορά (μήκη σε μέτρα)."""
    if isinstance(x, tuple):
        return round(float(x[1]), 4) + 0.0
    return x


def _timi_ifc(f: Any, x: Any, klimaka: float) -> Any:
    if isinstance(x, tuple):
        return f.createIfcLengthMeasure(x[1] / klimaka)
    return x


def _isa(palia: Any, nea: Any, klimaka: float) -> bool:
    if isinstance(nea, tuple):
        if isinstance(palia, bool) or not isinstance(palia, (int, float)):
            return False
        return bool(abs(float(palia) * klimaka - float(nea[1])) < 1e-6)
    return type(palia) is type(nea) and bool(palia == nea)


def _pset(f: Any, ontotita: Any, onoma: str) -> Any:
    for rel in getattr(ontotita, "HasPropertySets", None) or ():
        if rel.is_a("IfcPropertySet") and rel.Name == onoma:
            return rel
    return ifcopenshell.api.pset.add_pset(f, product=ontotita, name=onoma)


def _efarmogi(f: Any, rt: Any, t: Typos, klimaka: float) -> list[str]:
    """Βάζει στον τύπο τις τιμές της βιβλιοθήκης· επιστρέφει τις αλλαγές (κενό = ήδη ίδιος)."""
    allages: list[str] = []
    if rt.PredefinedType != t.predefined:
        allages.append(f"PredefinedType: {rt.PredefinedType} → {t.predefined}")
        rt.PredefinedType = t.predefined
    if (rt.Description or None) != t.perigrafi:
        allages.append("Description")
        rt.Description = t.perigrafi
    psets = uel.get_psets(rt, psets_only=True)
    for onoma, times in (
        (PSET_COMMON, {"Height": _m(t.ypsos_m), "IsExternal": True}),
        (PSET, {"ΚωδικόςΤύπου": t.kodikos, **t.idiotites}),
    ):
        yparxousa = psets.get(onoma, {})
        diafores = {k: v for k, v in sorted(times.items()) if not _isa(yparxousa.get(k), v, klimaka)}
        if not diafores:
            continue
        for k, v in diafores.items():
            palia = yparxousa.get(k)
            allages.append(
                f"{onoma}.{k}: {'—' if palia is None else palia} → {_ekfr(v)}"
                if palia is None or not isinstance(v, tuple)
                else f"{onoma}.{k}: {round(float(palia) * klimaka, 4)} → {_ekfr(v)} m"
            )
        ifcopenshell.api.pset.edit_pset(
            f,
            pset=_pset(f, rt, onoma),
            properties={k: _timi_ifc(f, v, klimaka) for k, v in diafores.items()},
        )
    return allages


def _kagkelo(f: Any, kleidi: str) -> Any:
    try:
        el = f.by_guid(kleidi)
    except RuntimeError:
        el = None
    if el is not None and el.is_a("IfcRailing"):
        return el
    vrethikan = [r for r in f.by_type("IfcRailing") if r.Name == kleidi]
    if len(vrethikan) != 1:
        raise ValueError(f"κάγκελο «{kleidi}»: βρέθηκαν {len(vrethikan)} IfcRailing με αυτό το GlobalId / Name")
    return vrethikan[0]


def vivliothiki(eisodos: Path, exodos: Path, anatheseis: dict[str, str] | None = None) -> Apotelesma:
    """Γράφει στο ``exodos`` αντίγραφο του ``eisodos`` με τους τύπους της βιβλιοθήκης (και τις αναθέσεις)."""
    if eisodos.resolve() == exodos.resolve():
        raise ValueError("η έξοδος δεν μπορεί να είναι το ίδιο αρχείο με την είσοδο (η είσοδος δεν αλλάζει ποτέ)")
    anatheseis = dict(sorted((anatheseis or {}).items()))
    for kodikos in anatheseis.values():
        typos(kodikos)
    sha_eisodou = _sha(eisodos)
    f = ifcopenshell.open(str(eisodos))
    klimaka = float(uun.calculate_unit_scale(f))
    teleytaio = max((e.id() for e in f), default=0)

    anafora: dict[str, Any] = {
        "prosarmogeas": PROSARMOGEAS,
        "eisodos": {"arxeio": eisodos.name, "sha256": sha_eisodou},
        "typoi": [],
        "anatheseis": [],
        "proeidopoiiseis": [],
    }
    typoi_ifc: dict[str, Any] = {}
    for t in TYPOI:
        idioi = sorted((rt for rt in f.by_type("IfcRailingType") if rt.Name == t.kodikos), key=lambda e: e.id())
        if len(idioi) > 1:
            anafora["proeidopoiiseis"].append(
                f"{t.kodikos}: {len(idioi)} IfcRailingType με το ίδιο όνομα· ενημερώθηκε ο πρώτος ({idioi[0].GlobalId})"
            )
        if idioi:
            rt, energeia = idioi[0], "yparxei"
        else:
            rt = ifcopenshell.api.root.create_entity(
                f, ifc_class="IfcRailingType", name=t.kodikos, predefined_type=t.predefined
            )
            rt.GlobalId = _guid(f"typos/{t.kodikos}")
            energeia = "neos"
        allages = _efarmogi(f, rt, t, klimaka)
        if energeia == "yparxei":
            energeia = "enimerothike" if allages else "idios"
        typoi_ifc[t.kodikos] = rt
        anafora["typoi"].append(
            {"kodikos": t.kodikos, "globalid": rt.GlobalId, "energeia": energeia, "allages": allages}
        )

    for kleidi, kodikos in anatheseis.items():
        r = _kagkelo(f, kleidi)
        prin = uel.get_type(r)
        rt = typoi_ifc[kodikos]
        eggrafi: dict[str, Any] = {
            "kagkelo": r.Name,
            "globalid": r.GlobalId,
            "apo": None if prin is None else prin.Name,
            "se": kodikos,
        }
        if prin != rt:
            ifcopenshell.api.type.assign_type(f, related_objects=[r], relating_type=rt)
        idies = uel.get_psets(r, psets_only=True)
        yperisxyoun = sorted(
            f"{onoma}.{k}"
            for onoma in (PSET_COMMON, PSET)
            for k in idies.get(onoma, {})
            if k != "id" and k in ({"Height", "IsExternal"} if onoma == PSET_COMMON else {*typos(kodikos).idiotites})
        )
        if yperisxyoun:
            anafora["proeidopoiiseis"].append(
                f"{r.Name} ({r.GlobalId}): ιδιότητες του ίδιου του κάγκελου υπερισχύουν του τύπου {kodikos}: "
                + ", ".join(yperisxyoun)
            )
        anafora["anatheseis"].append(eggrafi)

    for i, e in enumerate(sorted((e for e in f if e.id() > teleytaio), key=lambda e: e.id())):
        if e.is_a("IfcRoot") and not e.is_a("IfcRailingType"):
            e.GlobalId = _guid(f"{sha_eisodou}/{i}")

    exodos.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(exodos))
    anafora["exodos"] = {"arxeio": exodos.name, "sha256": _sha(exodos)}
    return Apotelesma(exodos, anafora)


def pinakas_md() -> str:
    """Ο κατάλογος της βιβλιοθήκης σε Markdown (για το README / το μητρώο ως πρότυπο γραφείου)."""
    onomata = sorted({k for t in TYPOI for k in t.idiotites})
    grammes = [
        "| Ιδιότητα | " + " | ".join(t.kodikos for t in TYPOI) + " |",
        "|---|" + "---|" * len(TYPOI),
        "| PredefinedType | " + " | ".join(t.predefined for t in TYPOI) + " |",
        "| Pset_RailingCommon.Height (m) | " + " | ".join(f"{t.ypsos_m:.2f}" for t in TYPOI) + " |",
    ]
    for k in onomata:
        times = []
        for t in TYPOI:
            v = t.idiotites.get(k)
            times.append("—" if v is None else f"{_ekfr(v)} m" if isinstance(v, tuple) else str(_ekfr(v)))
        grammes.append(f"| {k} | " + " | ".join(times) + " |")
    return "\n".join(grammes) + "\n"
