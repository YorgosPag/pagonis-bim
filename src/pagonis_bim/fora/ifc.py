"""ΦΟΡΑ-01 στο IFC: έλεγχος και διόρθωση της φοράς των τριγώνων σε κάθε ``IfcTriangulatedFaceSet`` του Body.

* Έλεγχος: για κάθε στοιχείο (κατά GlobalId) και κάθε τριγωνικό στερεό του Body (και μέσα από ``IfcMappedItem``),
  διάγνωση με το :func:`~pagonis_bim.fora.plegma.prosanatolismos`. Κοινό στερεό (ίδιο ``IfcTriangulatedFaceSet`` σε
  πολλά στοιχεία) ελέγχεται μία φορά.
* Διόρθωση: σε ΑΝΤΙΓΡΑΦΟ του IFC (ποτέ η είσοδος) αλλάζει μόνο η σειρά (a, b, c) → (a, c, b) στο ``CoordIndex`` των
  τριγώνων που πρέπει να αντιστραφούν. Σημεία, GlobalId, ιδιότητες, στυλ, όλα μένουν ίδια.
* Στερεό με δικές του κάθετες (``Normals``) δεν αλλάζει (οι κάθετες θα έπρεπε να αλλάξουν μαζί): γράφεται στην αναφορά.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.unit as uun
import numpy as np

from ..dedomena3d.stathmes import orofos_tou
from .plegma import Diagnosi, prosanatolismos

PROSARMOGEAS = "pagonis_bim.fora 1.0"
KOLLIMA_M = 1e-5  # ανοχή ταύτισης κορυφών, σε μέτρα


@dataclass(frozen=True)
class Apotelesma:
    anafora: dict[str, Any]
    arxeio: Path | None  # το νέο IFC (μόνο με διόρθωση)

    @property
    def periexomeno(self) -> bytes:
        return (json.dumps(self.anafora, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8")

    @property
    def lathos(self) -> bool:
        """Μένει πρόβλημα στο αρχείο που βγαίνει (είσοδος στον έλεγχο, νέο IFC στη διόρθωση)."""
        return bool(self.anafora["synopsi"]["apomenoun"])


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _stoixeia_soma(item: Any, ores: int = 0) -> list[Any]:
    """Τα ``IfcTriangulatedFaceSet`` ενός αντικειμένου αναπαράστασης (και μέσα από ``IfcMappedItem``)."""
    if item.is_a("IfcTriangulatedFaceSet"):
        return [item]
    if item.is_a("IfcMappedItem") and ores < 8:
        return [fs for i in item.MappingSource.MappedRepresentation.Items for fs in _stoixeia_soma(i, ores + 1)]
    return []


def _facesets(el: Any) -> list[Any]:
    if getattr(el, "Representation", None) is None:
        return []
    return [
        fs
        for r in el.Representation.Representations
        if r.RepresentationIdentifier == "Body"
        for i in r.Items
        for fs in _stoixeia_soma(i)
    ]


def _trigona(fs: Any) -> tuple[np.ndarray[Any, np.dtype[np.float64]], np.ndarray[Any, np.dtype[np.int64]]]:
    simeia = np.asarray(fs.Coordinates.CoordList, dtype=np.float64).reshape(-1, 3)
    tri = np.asarray(fs.CoordIndex, dtype=np.int64).reshape(-1, 3) - 1
    pn = getattr(fs, "PnIndex", None)
    if pn:
        tri = np.asarray(pn, dtype=np.int64)[tri] - 1
    return simeia, tri


def _eggrafi(el: Any, fs: Any, d: Diagnosi, klimaka: float) -> dict[str, Any]:
    orofos = orofos_tou(el)
    eggrafi: dict[str, Any] = {
        "global_id": el.GlobalId,
        "onoma": el.Name,
        "klasi": el.is_a(),
        "orofos": orofos.Name if orofos is not None else None,
        "faceset": int(fs.id()),
    }
    for k, v in asdict(d).items():
        eggrafi[k] = round(v * klimaka**3, 6) if k.startswith("ogkos") else v
    return eggrafi


def elegxos(eisodos: Path, diorthosi: Path | None = None) -> Apotelesma:
    """Έλεγχος του ``eisodos``· με ``diorthosi`` γράφεται εκεί νέο IFC με συνεπή φορά και κάθετες προς τα έξω."""
    if not eisodos.is_file():
        raise ValueError(f"δεν υπάρχει το {eisodos}")
    if diorthosi is not None and diorthosi.resolve() == eisodos.resolve():
        raise ValueError("η διόρθωση γράφεται σε ΝΕΟ αρχείο, ποτέ πάνω στην είσοδο")
    f = ifcopenshell.open(str(eisodos))
    klimaka = float(uun.calculate_unit_scale(f))
    kollima = KOLLIMA_M / klimaka
    eidame: set[int] = set()
    stoixeia: list[dict[str, Any]] = []
    me_kathetes: list[dict[str, Any]] = []
    synolo = {"facesets": 0, "trigona": 0, "antistrofes": 0, "sygkrouseis": 0, "pollaples_akmes": 0}
    apomenoun = 0
    proionta = sorted((p for p in f.by_type("IfcProduct") if p.Representation is not None), key=lambda p: p.GlobalId)
    for el in proionta:
        for fs in _facesets(el):
            if fs.id() in eidame:
                continue
            eidame.add(fs.id())
            simeia, tri = _trigona(fs)
            nea, d = prosanatolismos(simeia, tri, kollima)
            synolo["facesets"] += 1
            synolo["trigona"] += d.trigona
            synolo["pollaples_akmes"] += d.pollaples_akmes
            synolo["sygkrouseis"] += d.sygkrouseis
            if not d.lathos and not d.pollaples_akmes:
                continue
            eggrafi = _eggrafi(el, fs, d, klimaka)
            stoixeia.append(eggrafi)
            if d.antistrofes and getattr(fs, "Normals", None):
                me_kathetes.append(eggrafi)
                apomenoun += 1
                continue
            synolo["antistrofes"] += d.antistrofes
            if diorthosi is None:
                apomenoun += int(d.lathos)
                continue
            apomenoun += int(d.sygkrouseis > 0)
            if d.antistrofes:
                anapoda = (nea != tri).any(axis=1)
                ci = np.asarray(fs.CoordIndex, dtype=np.int64).reshape(-1, 3)
                ci[anapoda] = ci[anapoda][:, [0, 2, 1]]
                fs.CoordIndex = [tuple(int(i) for i in t) for t in ci]
    anafora: dict[str, Any] = {
        "ergaleio": PROSARMOGEAS,
        "eisodos": {"arxeio": eisodos.name, "sha256": _sha(eisodos)},
        "exodos": None,
        "kollima_m": KOLLIMA_M,
        "synopsi": {**synolo, "me_provlima": len(stoixeia), "me_kathetes": len(me_kathetes), "apomenoun": apomenoun},
        "stoixeia": stoixeia,
        "me_kathetes": [e["global_id"] for e in me_kathetes],
    }
    if diorthosi is not None:
        diorthosi.parent.mkdir(parents=True, exist_ok=True)
        f.write(str(diorthosi))
        anafora["exodos"] = {"arxeio": diorthosi.name, "sha256": _sha(diorthosi)}
    return Apotelesma(anafora, diorthosi)
