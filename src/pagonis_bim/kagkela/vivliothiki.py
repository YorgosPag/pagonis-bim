"""ΚΑΓ-01 (#110): βιβλιοθήκη τύπων κάγκελου (``IfcRailingType``), όπως στο Revit / ArchiCAD.

Σε ΑΝΤΙΓΡΑΦΟ του IFC (η είσοδος δεν αλλάζει ποτέ):

* μπαίνουν οι τύποι της βιβλιοθήκης ``TYPOI`` ως ``IfcRailingType`` με ``Pset_RailingCommon`` (Height,
  IsExternal) και ``PGH_Κάγκελο`` (τρόπος στήριξης, πλήρωση, κενό κάτω ράβδου, απόσταση ορθοστατών, γωνιακή
  σύνδεση, θερμοδιακοπή, υλικό …)· όσοι υπάρχουν ήδη (ίδιο ``Name``) ενημερώνονται μόνο στις τιμές της
  βιβλιοθήκης που λείπουν ή διαφέρουν, και κάθε αλλαγή γράφεται στην αναφορά·
* οι τύποι δηλώνονται στο ``IfcProject`` (``IfcRelDeclares``) και όσοι έχουν ράβδους χάλυβα παίρνουν
  ``IfcMaterial`` «S235» (``IfcRelAssociatesMaterial``), αν δεν έχουν ήδη υλικό·
* με ``anatheseis`` (κάγκελο → κωδικός τύπου) κάθε ``IfcRailing`` (GlobalId ή Name) παίρνει τον τύπο του
  (``IfcRelDefinesByType``)· η αλλαγή τύπου σε έναν εξώστη είναι μία γραμμή, και οι έλεγχοι (``kagkela``,
  ``kagkela-statiki``) διαβάζουν τις ιδιότητες του νέου τύπου χωρίς χειροκίνητη επεξεργασία. Ιδιότητα του ίδιου του
  κάγκελου υπερισχύει του τύπου (IFC): η αναφορά τη δείχνει ως προειδοποίηση.

Τι ΔΕΝ μπαίνει: οι αντοχές των αγκυρίων (N_Rd, V_Rd) και η ροπή αντοχής του προφίλ U. Είναι του συγκεκριμένου
προϊόντος (ETA / φύλλο του κατασκευαστή) και τις βάζει η μελέτη στον τύπο· ως τότε ο στατικός έλεγχος λέει
«δεν ελέγχθηκε» και ποια τιμή λείπει. Η γεωμετρία (μέρη ``IfcMember``, ορθοστάτες, κενό κάτω ράβδου στο 3D) είναι
η φάση 2, στην πηγή του Claude.

Έξοδος: ποτέ το ίδιο αρχείο με την είσοδο, ποτέ κάτω από φάκελο ``public``, και άρνηση αν το αρχείο εξόδου (ή η
αναφορά του) υπάρχει ήδη, εκτός με ``antikatastasi=True`` (``--force``).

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
import ifcopenshell.api.material
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.type
import ifcopenshell.guid
import ifcopenshell.util.element as uel
import ifcopenshell.util.unit as uun

PROSARMOGEAS = "pagonis_bim.kagkela.vivliothiki 1.0"
PSET = "PGH_Κάγκελο"
PSET_COMMON = "Pset_RailingCommon"
_APAGOREYMENOS_FAKELOS = "public"
_NS = uuid.UUID("5f1c2a7e-3b8d-4c19-9e2a-0d4b6c8a1110")  # ΚΑΓ-01: χώρος ονομάτων για τα GlobalId

# Τιμή μήκους σε μέτρα: ("m", x). Όλα τα μήκη της βιβλιοθήκης είναι θετικά, άρα γίνονται IfcPositiveLengthMeasure
# στη μονάδα μήκους του μοντέλου (όπως το Pset_RailingCommon.Height του προτύπου).
_MIKOS = "IfcPositiveLengthMeasure"


@dataclass(frozen=True)
class Typos:
    kodikos: str
    perigrafi: str
    predefined: str
    ypsos_m: float
    idiotites: dict[str, Any]
    yliko: str | None = None  # IfcMaterial του τύπου (το διαβάζει ο στατικός έλεγχος για το fy)


def _m(x: float) -> tuple[str, float]:
    return ("m", x)


_KOINA: dict[str, Any] = {
    "ΚατηγορίαΧρήσης": "A",  # EN 1991-1-1 Πίν. 6.1 / 6.12: κατοικία (τη διαβάζει ο kagkela-statiki)
}
_RAVDOI: dict[str, Any] = {
    **_KOINA,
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
            **_RAVDOI,
            "ΑπόστασηΟρθοστατών": _m(1.00),
            "ΜοχλοβραχίοναςΑγκυρίων": _m(0.10),
            "ΓωνιακήΣύνδεση": "ORTHOSTATIS",
            "ΤρύπαΣτοΜάρμαρο": False,
            "Θερμοδιακοπή": True,  # το στήριγμα περνά την ETICS (έλεγχος στο #90)
            "Υλικό": "Χάλυβας S235, γαλβάνισμα εν θερμώ και βαφή",
        },
        "S235",
    ),
    Typos(
        "KAG_RAVDOI_PANW",
        "Κάγκελο με κάθετες ράβδους, ορθοστάτες από πάνω με πλάκα στήριξης κάτω από το μάρμαρο (top / base plate)",
        "GUARDRAIL",
        1.00,
        {
            "ΤρόποςΣτήριξης": "PANW",
            "ΕίδοςΠλήρωσης": "RAVDOI",
            **_RAVDOI,
            "ΑπόστασηΟρθοστατών": _m(1.00),
            "ΜοχλοβραχίοναςΑγκυρίων": _m(0.10),
            "ΓωνιακήΣύνδεση": "ORTHOSTATIS",
            "ΤρύπαΣτοΜάρμαρο": True,
            "ΠλάκαΣτήριξηςΚάτωΑπόΜάρμαρο": True,
            "Σφράγιση": True,
            "Θερμοδιακοπή": False,
            "Υλικό": "Χάλυβας S235, γαλβάνισμα εν θερμώ και βαφή",
        },
        "S235",
    ),
    Typos(
        "KAG_GYALI_U",
        "Γυάλινο κάγκελο σε προφίλ U από πάνω, με κουπαστή",
        "BALUSTRADE",
        1.00,
        {
            "ΤρόποςΣτήριξης": "GYALI_U",
            "ΕίδοςΠλήρωσης": "GYALI",
            **_KOINA,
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
        return f.create_entity(_MIKOS, x[1] / klimaka)
    return x


def _times_pset(ontotita: Any, onoma: str) -> dict[str, Any]:
    """{όνομα: NominalValue (οντότητα με τύπο)} του pset ``onoma`` της ίδιας της οντότητας."""
    for ps in getattr(ontotita, "HasPropertySets", None) or ():
        if ps.is_a("IfcPropertySet") and ps.Name == onoma:
            return {p.Name: p.NominalValue for p in ps.HasProperties or () if p.is_a("IfcPropertySingleValue")}
    return {}


def _isa(palia: Any, nea: Any, klimaka: float) -> bool:
    """Ίδια τιμή ΚΑΙ ίδιος τύπος: μήκος μόνο ως IfcPositiveLengthMeasure (IfcReal / κείμενο ξαναγράφονται)."""
    if palia is None:
        return False
    if isinstance(nea, tuple):
        return bool(palia.is_a(_MIKOS) and abs(float(palia.wrappedValue) * klimaka - float(nea[1])) < 1e-6)
    timi = palia.wrappedValue
    return type(timi) is type(nea) and bool(timi == nea)


def _perigrafi_palias(palia: Any, nea: Any, klimaka: float) -> str:
    """Η παλιά τιμή για την αναφορά: μήκος σε m, αλλιώς η τιμή με τον τύπο της όταν ο τύπος δεν ταιριάζει."""
    if palia is None:
        return "—"
    timi = palia.wrappedValue
    if isinstance(nea, tuple) and palia.is_a("IfcLengthMeasure") and isinstance(timi, (int, float)):
        return f"{round(float(timi) * klimaka, 4) + 0.0}" + ("" if palia.is_a(_MIKOS) else f" ({palia.is_a()})")
    if isinstance(nea, tuple) or type(timi) is not type(nea):
        return f"{timi!r} ({palia.is_a()})"
    return str(timi)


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
    for onoma, times in (
        (PSET_COMMON, {"Height": _m(t.ypsos_m), "IsExternal": True}),
        (PSET, {"ΚωδικόςΤύπου": t.kodikos, **t.idiotites}),
    ):
        yparxousa = _times_pset(rt, onoma)
        diafores = {k: v for k, v in sorted(times.items()) if not _isa(yparxousa.get(k), v, klimaka)}
        if not diafores:
            continue
        for k, v in diafores.items():
            palia = _perigrafi_palias(yparxousa.get(k), v, klimaka)
            allages.append(f"{onoma}.{k}: {palia} → {_ekfr(v)}" + (" m" if isinstance(v, tuple) else ""))
        ifcopenshell.api.pset.edit_pset(
            f,
            pset=_pset(f, rt, onoma),
            properties={k: _timi_ifc(f, v, klimaka) for k, v in diafores.items()},
        )
    return allages


def _yliko(f: Any, rt: Any, t: Typos) -> tuple[list[str], list[str]]:
    """IfcMaterial του τύπου (αν δεν έχει ήδη υλικό): (αλλαγές, προειδοποιήσεις)."""
    if t.yliko is None:
        return [], []
    yparxon: Any = uel.get_material(rt, should_inherit=False)
    if yparxon is not None:
        onoma = getattr(yparxon, "Name", None)
        if onoma == t.yliko:
            return [], []
        return [], [f"{t.kodikos}: έχει ήδη υλικό «{onoma}» ({yparxon.is_a()})· δεν άλλαξε σε {t.yliko}"]
    idia = sorted((m for m in f.by_type("IfcMaterial") if m.Name == t.yliko), key=lambda e: e.id())
    yliko = idia[0] if idia else ifcopenshell.api.material.add_material(f, name=t.yliko, category="steel")
    ifcopenshell.api.material.assign_material(f, products=[rt], type="IfcMaterial", material=yliko)
    return [f"IfcMaterial: — → {t.yliko}"], []


def _taxinomise_synola(f: Any, megisto_prin: int) -> None:
    """Τα σύνολα (SET) των σχέσεων με νέα μέλη ταξινομούνται κατά id: το api τα γράφει με σειρά που αλλάζει."""
    for klasi, pedio in (
        ("IfcRelDeclares", "RelatedDefinitions"),
        ("IfcRelDefinesByType", "RelatedObjects"),
        ("IfcRelAssociatesMaterial", "RelatedObjects"),
    ):
        for r in f.by_type(klasi):
            meli = getattr(r, pedio)
            if meli and (r.id() > megisto_prin or any(m.id() > megisto_prin for m in meli)):
                setattr(r, pedio, sorted(meli, key=lambda m: m.id()))


def arxeio_anaforas(exodos: Path) -> Path:
    """Η αναφορά γράφεται δίπλα στο νέο IFC: ``<όνομα>.vivliothiki.json``."""
    return exodos.with_name(exodos.name + ".vivliothiki.json")


def _elegxos_exodou(eisodos: Path, exodos: Path, antikatastasi: bool) -> None:
    pliris = exodos.resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in pliris.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {pliris}")
    if eisodos.resolve() == pliris or (exodos.exists() and eisodos.samefile(exodos)):
        raise ValueError("η έξοδος δεν μπορεί να είναι το ίδιο αρχείο με την είσοδο (η είσοδος δεν αλλάζει ποτέ)")
    if not antikatastasi:
        for p in (exodos, arxeio_anaforas(exodos)):
            if p.exists():
                raise ValueError(f"υπάρχει ήδη: {p} (για αντικατάσταση: --force)")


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


def vivliothiki(
    eisodos: Path, exodos: Path, anatheseis: dict[str, str] | None = None, antikatastasi: bool = False
) -> Apotelesma:
    """Γράφει στο ``exodos`` αντίγραφο του ``eisodos`` με τους τύπους της βιβλιοθήκης (και τις αναθέσεις)."""
    _elegxos_exodou(eisodos, exodos, antikatastasi)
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
    erga: list[Any] = sorted(f.by_type("IfcProject"), key=lambda e: e.id())
    if len(erga) != 1:
        raise ValueError(f"το IFC πρέπει να έχει ένα IfcProject (βρέθηκαν {len(erga)})")
    for t in TYPOI:
        idioi = sorted((rt for rt in f.by_type("IfcRailingType") if rt.Name == t.kodikos), key=lambda e: e.id())
        if len(idioi) > 1:
            anafora["proeidopoiiseis"].append(
                f"{t.kodikos}: {len(idioi)} IfcRailingType με το ίδιο όνομα· ενημερώθηκε ο πρώτος ({idioi[0].GlobalId})"
            )
        rt: Any
        if idioi:
            rt, energeia = idioi[0], "yparxei"
        else:
            rt = ifcopenshell.api.root.create_entity(
                f, ifc_class="IfcRailingType", name=t.kodikos, predefined_type=t.predefined
            )
            rt.GlobalId = _guid(f"typos/{t.kodikos}")
            energeia = "neos"
        allages = _efarmogi(f, rt, t, klimaka)
        if not any(rel.is_a("IfcRelDeclares") for rel in getattr(rt, "HasContext", None) or ()):
            ifcopenshell.api.project.assign_declaration(f, definitions=[rt], relating_context=erga[0])
            allages.append(f"IfcRelDeclares → IfcProject «{erga[0].Name}»")
        allages_yl, proeid = _yliko(f, rt, t)
        allages += allages_yl
        anafora["proeidopoiiseis"] += proeid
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
    _taxinomise_synola(f, teleytaio)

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
