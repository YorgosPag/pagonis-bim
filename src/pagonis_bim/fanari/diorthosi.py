# mypy: disallow-untyped-calls=False
"""ΦΑΝ-01: το φανάρι της σκάλας της μεζονέτας είναι κάγκελο (``IfcRailing``), όχι ``ΜΕΣΟΤΟΙΧΟΣ`` (``IfcWall``).

Ο Γιώργος: «δεν είναι τοιχίο, είναι το φανάρι» (K-075). Σήμερα το στοιχείο με ``PGH_ID`` ``41D88547D382`` είναι
``IfcWall`` με όνομα ΜΕΣΟΤΟΙΧΟΣ· μετράει ως τοίχος (δόμηση, φέρων, ποσότητες) ενώ είναι άνοιγμα με προστασία πτώσης.

Η εντολή (όπως στα Revit / ArchiCAD, που αλλάζουν την κατηγορία του στοιχείου και όχι τη γεωμετρία του):

* βρίσκει τα στοιχεία με ``PGH_ID`` σε οποιοδήποτε property set (ή GlobalId / Tag ίσο με την τιμή)·
  δεν βρέθηκε → σφάλμα·
* ΜΟΝΟ ανάγνωση του IFC εισόδου· ΝΕΟ αρχείο όπου το ``IfcWall`` γίνεται ``IfcRailing`` ``BALUSTRADE``, με το
  ίδιο GlobalId, όνομα, γεωμετρία, υλικά, ιδιότητες και όροφο· οι σχέσεις (ανοίγματα, συνδέσεις, όρια χώρων) μένουν·
* ήδη κάγκελο → παράκαμψη («idi_kagkelo»)· άλλη κλάση που δεν είναι τοίχος → παράκαμψη («oxi_toixos»)·
* η αναφορά γράφει πριν / μετά (κλάση, τύπος, όροφος, διαστάσεις περιβάλλοντος κουτιού, ιδιότητες) και sha256
  εισόδου / εξόδου·
  το «μετά» διαβάζεται ξανά από το νέο αρχείο· ``mono_anafora=True``: μόνο η αναφορά «ΠΡΙΝ», χωρίς νέο IFC·
* υποψήφια: οι άλλοι ΜΕΣΟΤΟΙΧΟΣ ``IfcWall`` του μοντέλου, ΜΟΝΟ για αναφορά (καμία αλλαγή χωρίς έγκριση).

Έξοδος όπως στο ``kagkela.diorthosi``: ποτέ το αρχείο εισόδου, ποτέ κάτω από ``public``,
άρνηση αν υπάρχει ήδη εκτός ``--force``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.root
import ifcopenshell.api.type
import ifcopenshell.geom
import ifcopenshell.util.element as uel
import numpy as np

from ..dedomena3d.stathmes import orofos_tou
from ..toixoi.xorismos import Apotelesma, _sha

PROSARMOGEAS = "pagonis_bim.fanari 1.0"
PGH_ID_PROEPILOGI = "41D88547D382"
ARXEIO_ANAFORAS_PARATHEMA = ".fanari.json"
_ONOMA = "ΜΕΣΟΤΟΙΧΟΣ"
_PSET_ONOMA = "PGH_ID"


def arxeio_anaforas(exodos: Path) -> Path:
    """Η αναφορά γράφεται δίπλα στο νέο IFC: ``<όνομα>.fanari.json``."""
    return exodos.with_name(exodos.name + ARXEIO_ANAFORAS_PARATHEMA)


def _elegxos_exodou(eisodos: Path, exodos: Path, antikatastasi: bool, mono_anafora: bool) -> None:
    """Το IFC εισόδου δεν γράφεται ποτέ· όχι κάτω από ``public``· όχι πάνω σε υπάρχον χωρίς ``--force``."""
    pliris = exodos.resolve()
    if any(meros.lower() == "public" for meros in pliris.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «public»: {pliris}")
    if eisodos.resolve() == pliris or (exodos.exists() and eisodos.samefile(exodos)):
        raise ValueError("η έξοδος πρέπει να είναι νέο αρχείο: το IFC εισόδου μόνο διαβάζεται")
    if not antikatastasi:
        for p in (arxeio_anaforas(exodos),) if mono_anafora else (exodos, arxeio_anaforas(exodos)):
            if p.exists():
                raise ValueError(f"υπάρχει ήδη: {p} (για αντικατάσταση: --force)")


def _pgh_id(el: Any) -> str | None:
    for pset in uel.get_psets(el).values():
        if _PSET_ONOMA in pset and pset[_PSET_ONOMA] is not None:
            return str(pset[_PSET_ONOMA]).strip()
    return None


def _taytizetai(el: Any, timi: str) -> bool:
    return timi in {_pgh_id(el), str(el.GlobalId), str(getattr(el, "Tag", None) or "")}


def _diastaseis(el: Any) -> dict[str, float] | None:
    """Περιβάλλον κουτί σε μέτρα (x, y και ύψος z του κόσμου), αν το στοιχείο έχει γεωμετρία.

    Το ``ifcopenshell.geom`` δίνει ήδη μέτρα (SI), ανεξάρτητα από τη μονάδα του μοντέλου: καμία κλίμακα εδώ.
    """
    if el.Representation is None:
        return None
    g: Any = ifcopenshell.geom
    try:
        shape = g.create_shape(g.settings(), el)
        v = np.asarray(shape.geometry.verts, dtype=np.float64).reshape(-1, 3)
    except Exception:
        return None
    if not len(v):
        return None
    d = v.max(axis=0) - v.min(axis=0)
    return {"x_m": round(float(d[0]), 3), "y_m": round(float(d[1]), 3), "ypsos_m": round(float(d[2]), 3)}


def _katastasi(el: Any) -> dict[str, Any]:
    orofos = orofos_tou(el)
    return {
        "klasi": str(el.is_a()),
        "typos": str(getattr(el, "PredefinedType", None)),
        "onoma": str(el.Name or ""),
        "orofos": str(orofos.Name) if orofos is not None and orofos.Name else None,
        "diastaseis": _diastaseis(el),
        "pgh_id": _pgh_id(el),
        "psets": sorted(uel.get_psets(el)),
    }


def _typos(el: Any) -> dict[str, str] | None:
    """Ο τύπος (IfcTypeObject) του στοιχείου πριν από την αλλαγή, για την αναφορά."""
    t = uel.get_type(el)
    return None if t is None else {"global_id": str(t.GlobalId), "klasi": str(t.is_a()), "onoma": str(t.Name or "")}


def _klaseis(f: Any) -> dict[str, str]:
    """GlobalId → κλάση, για κάθε αντικείμενο με GlobalId (IfcRoot)."""
    return {str(x.GlobalId): str(x.is_a()) for x in f.by_type("IfcRoot")}


def _elegxos_klaseon(prin: dict[str, str], meta: dict[str, str], allagmena: set[str], exodos: Path) -> None:
    """Μετά την εγγραφή: κανένα άλλο GlobalId δεν άλλαξε κλάση και κανένα στοιχείο / τύπος δεν χάθηκε.

    Επιτρέπονται μόνο: τα στοιχεία της αλλαγής, και σχέσεις IfcRel* που άδειασαν με την αποσύνδεση από τον τύπο.
    Αλλιώς το νέο αρχείο σβήνεται και σηκώνεται σφάλμα.
    """
    lathi = [
        f"{gid}: {k} → {meta.get(gid, 'χάθηκε')}"
        for gid, k in sorted(prin.items())
        if gid not in allagmena and meta.get(gid) != k and not (gid not in meta and k.startswith("IfcRel"))
    ]
    if lathi:
        exodos.unlink(missing_ok=True)
        raise ValueError("άλλαξε κλάση και άλλο αντικείμενο εκτός από το φανάρι: " + "; ".join(lathi[:10]))


def _arxeio(p: Path) -> dict[str, str]:
    return {"arxeio": p.name, "sha256": _sha(p)}


def fanari(
    eisodos: Path,
    exodos: Path,
    pgh_id: list[str] | None = None,
    antikatastasi: bool = False,
    mono_anafora: bool = False,
) -> Apotelesma:
    """Διαβάζει το IFC (μόνο ανάγνωση) και γράφει ΝΕΟ αρχείο με το φανάρι σε ``IfcRailing`` (ή μόνο την αναφορά)."""
    eisodos, exodos = Path(eisodos), Path(exodos)
    if not eisodos.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {eisodos}")
    _elegxos_exodou(eisodos, exodos, antikatastasi, mono_anafora)
    ids = [x.strip() for x in (pgh_id or [PGH_ID_PROEPILOGI]) if x.strip()]
    f = ifcopenshell.open(str(eisodos))
    stoixeia: list[Any] = sorted(f.by_type("IfcElement"), key=lambda e: str(e.GlobalId))
    lista: list[dict[str, Any]] = []
    epilegmena: set[int] = set()
    for timi in ids:
        vrethike = [e for e in stoixeia if _taytizetai(e, timi)]
        if not vrethike:
            raise ValueError(f"δεν βρέθηκε στοιχείο με PGH_ID / GlobalId / Tag «{timi}» στο {eisodos.name}")
        for el in vrethike:
            if el.id() in epilegmena:
                continue
            epilegmena.add(int(el.id()))
            prin = _katastasi(el)
            aitia = None
            if el.is_a("IfcRailing"):
                aitia = "idi_kagkelo"
            elif not el.is_a("IfcWall"):
                aitia = "oxi_toixos"
            lista.append(
                {
                    "pgh_id": timi,
                    "global_id": str(el.GlobalId),
                    "energeia": "paraleipsi" if aitia else ("anafora" if mono_anafora else "allagi"),
                    "aitia": aitia,
                    "prin": prin,
                    "meta": None,
                }
            )
    ypopsifia = [
        {"global_id": str(w.GlobalId), "pgh_id": _pgh_id(w), "orofos": _katastasi(w)["orofos"]}
        for w in stoixeia
        if w.is_a("IfcWall") and str(w.Name or "").upper().startswith(_ONOMA) and w.id() not in epilegmena
    ]
    anafora: dict[str, Any] = {
        "prosarmogeas": PROSARMOGEAS,
        "eisodos": _arxeio(eisodos),
        "exodos": None,
        "mono_anafora": mono_anafora,
        "stoixeia": lista,
        "ypopsifia_mesotoixoi": ypopsifia,
    }
    if not mono_anafora:
        klaseis_prin = _klaseis(f)
        allagmena = {g["global_id"] for g in lista if g["energeia"] == "allagi"}
        for g in lista:
            if g["energeia"] == "allagi":
                el = f.by_guid(g["global_id"])
                # Στο IFC4 το reassign_class αλλάζει και τον ΚΟΙΝΟ τύπο (IfcWallType → IfcRailingType), άρα και
                # κάθε άλλο τοίχο του ίδιου τύπου. Πρώτα αποσύνδεση από τον τύπο: αλλάζει μόνο αυτό το στοιχείο.
                g["typos_prin"] = _typos(el)
                ifcopenshell.api.type.unassign_type(f, related_objects=[el])
                ifcopenshell.api.root.reassign_class(
                    f, product=el, ifc_class="IfcRailing", predefined_type="BALUSTRADE"
                )
        exodos.parent.mkdir(parents=True, exist_ok=True)
        f.write(str(exodos))
        nea = ifcopenshell.open(str(exodos))
        _elegxos_klaseon(klaseis_prin, _klaseis(nea), allagmena, exodos)
        for g in lista:
            if g["energeia"] == "allagi":
                g["meta"] = _katastasi(nea.by_guid(g["global_id"]))
        anafora["exodos"] = _arxeio(exodos)
    # Τα Pset_Wall* μένουν πάνω στο IfcRailing (ιδιότητες τοίχου σε κάγκελο): εύρημα, όχι σιωπηλή μεταφορά.
    anafora["evrimata"] = [
        {
            "global_id": g["global_id"],
            "eidos": "pset_toixou_se_kagkelo",
            "psets": [p for p in g["prin"]["psets"] if p.startswith("Pset_Wall")],
            "minima": "μένουν ιδιότητες τοίχου (Pset_Wall*) στο IfcRailing· έλεγχος / μεταφορά σε Pset_RailingCommon",
        }
        for g in lista
        if g["energeia"] in ("allagi", "anafora") and any(p.startswith("Pset_Wall") for p in g["prin"]["psets"])
    ]
    anafora["synopsi"] = {
        "stoixeia": len(lista),
        "allagi": sum(1 for g in lista if g["energeia"] == "allagi"),
        "paraleipsi": sum(1 for g in lista if g["energeia"] == "paraleipsi"),
        "ypopsifia_mesotoixoi": len(ypopsifia),
        "evrimata": len(anafora["evrimata"]),
    }
    return Apotelesma(arxeio=exodos, anafora=anafora)
