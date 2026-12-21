"""Εντοπισμός θραυσμάτων και μικρών κομματιών στο IFC (ΘΡΑΥ-01, #189).

Ελέγχονται τα δομικά στοιχεία (``IfcElement``) με γεωμετρία, όχι τα ``IfcFeatureElement`` (ανοίγματα,
διελεύσεις, προεξοχές) ούτε τα ``IfcVirtualElement``· χώροι, οικόπεδο και σχόλια δεν είναι ``IfcElement``.
Συντεταγμένες κόσμου, μέτρα:

* **θραύσμα**: όγκος < 0,005 m³ **ή** μεγαλύτερη διάσταση του περιβάλλοντος κουτιού < 0,15 m·
* **μικρό κομμάτι**: δεν είναι θραύσμα, αλλά η **διατομή** του < 0,05 m². Διατομή είναι το γινόμενο των δύο
  μικρότερων διαστάσεων του κουτιού: για όρθιο στοιχείο είναι η κάτοψή του, για οριζόντιο η τομή του. Παράδειγμα:
  τοιχάκι 0,2×0,2×3 m (όγκος 0,12 m³, διατομή 0,04 m²).

Κάθε γραμμή γράφει και τον γονέα του στοιχείου (``IfcRelAggregates``), ώστε να ξεχωρίζουν τα νόμιμα μικρά μέρη
συναρμολογήσεων (π.χ. το χερούλι ενός κουφώματος).

Μόνο ανάγνωση: το IFC δεν αλλάζει. Η πρόταση («έλεγχος και διαγραφή / συγχώνευση») είναι για τον άνθρωπο· ό,τι
διορθωθεί γράφεται από άλλη εντολή σε νέο IFC. Η έξοδος έχει sha256 της πηγής (Κ-099) και αρνείται φάκελο «public».
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ifcopenshell
import numpy as np

from ..dedomena3d.stathmes import orofos_tou
from ..plegma import plegmata as plegmata_ifc

OGKOS_M3 = 0.005
STOIXEIO_M = 0.15
EMBADO_M2 = 0.05
ARXEIO = "thrausmata.json"
EXAIROUNTAI = ("IfcFeatureElement", "IfcVirtualElement")


@dataclass(frozen=True)
class Apotelesma:
    anafora: dict[str, Any]
    ifc: Path | None = None  # η είσοδος: η έξοδος δεν γράφεται ποτέ πάνω της

    @property
    def periexomeno(self) -> bytes:
        return (json.dumps(self.anafora, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8")


def _metra(simeia: np.ndarray[Any, Any], tri: np.ndarray[Any, Any]) -> tuple[float, float, float, float]:
    """(όγκος m³, εμβαδόν m², μεγαλύτερη διάσταση κουτιού m, διατομή m²) ενός πλέγματος σε μέτρα."""
    a, b, c = simeia[tri[:, 0]], simeia[tri[:, 1]], simeia[tri[:, 2]]
    ogkos = abs(float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum()) / 6.0)
    embado = float(np.linalg.norm(np.cross(b - a, c - a), axis=1).sum()) / 2.0
    d = np.sort(simeia.max(axis=0) - simeia.min(axis=0))
    return ogkos, embado, float(d[2]), float(d[0] * d[1])


def _elegxetai(p: Any) -> bool:
    return bool(p.is_a("IfcElement")) and not any(p.is_a(k) for k in EXAIROUNTAI)


def _goneas(p: Any) -> dict[str, Any] | None:
    for rel in getattr(p, "Decomposes", None) or ():
        if rel.is_a("IfcRelAggregates"):
            g = rel.RelatingObject
            return {"global_id": g.GlobalId, "onoma": g.Name, "klasi": str(g.is_a())}
    return None


def _plegmata(f: Any, stoixeia: list[Any]) -> dict[int, tuple[Any, Any]]:
    """Πλέγματα (και κενά) ανά step id από τον κοινό τριγωνισμό· όσα αποτυγχάνουν λείπουν."""
    return dict(plegmata_ifc(f, stoixeia, kai_kena=True))


def anichnefse(ifc: Path) -> Apotelesma:
    """Αναφορά θραυσμάτων / μικρών κομματιών του ``ifc`` (χωρίς να το αλλάξει)."""
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το {ifc}")
    f = ifcopenshell.open(str(ifc))
    ypopsifia = [p for p in f.by_type("IfcElement") if _elegxetai(p) and getattr(p, "Representation", None) is not None]
    stoixeia: list[dict[str, Any]] = []
    xoris_geometria = 0
    elegxthikan = 0
    plegmata = _plegmata(f, ypopsifia)
    for p in sorted(ypopsifia, key=lambda x: x.GlobalId):
        if p.id() not in plegmata:  # αδύνατη τριγωνοποίηση: μετριέται, δεν σταματά τον έλεγχο
            xoris_geometria += 1
            continue
        simeia, tri = plegmata[p.id()]
        if len(tri) == 0:
            xoris_geometria += 1
            continue
        elegxthikan += 1
        ogkos, embado, megisti, diatomi = _metra(simeia, tri)
        thrausma = ogkos < OGKOS_M3 or megisti < STOIXEIO_M
        mikro = not thrausma and diatomi < EMBADO_M2
        if not (thrausma or mikro):
            continue
        o = orofos_tou(p)
        stoixeia.append(
            {
                "global_id": p.GlobalId,
                "onoma": p.Name,
                "klasi": str(p.is_a()),  # type: ignore[no-untyped-call]
                "orofos": o.Name if o is not None else None,
                "ogkos_m3": round(ogkos, 6),
                "embado_m2": round(embado, 6),
                "megisti_diastasi_m": round(megisti, 4),
                "diatomi_m2": round(diatomi, 6),
                "goneas": _goneas(p),
                "eidos": "thrausma" if thrausma else "mikro_kommati",
                "protasi": "έλεγχος από τον μελετητή: διαγραφή ή συγχώνευση με το γειτονικό στοιχείο",
            }
        )
    anafora = {
        "ergaleio": "pagonis_bim.thrausmata 1.0",
        "pigi": {"arxeio": ifc.name, "sha256": hashlib.sha256(ifc.read_bytes()).hexdigest()},
        "oria": {"ogkos_m3": OGKOS_M3, "diastasi_m": STOIXEIO_M, "diatomi_m2": EMBADO_M2},
        "klaseis": {"elegxontai": "IfcElement", "exairountai": list(EXAIROUNTAI)},
        "synopsi": {
            "stoixeia_ifc": len(ypopsifia),
            "elegxthikan": elegxthikan,
            "xoris_geometria": xoris_geometria,
            "thrausmata": sum(e["eidos"] == "thrausma" for e in stoixeia),
            "mikra_kommatia": sum(e["eidos"] == "mikro_kommati" for e in stoixeia),
        },
        "stoixeia": stoixeia,
    }
    return Apotelesma(anafora, ifc)


def grapse(apotelesma: Apotelesma, fakelos: Path, *, antikatastasi: bool = False) -> Path:
    """Γράφει ``thrausmata.json`` και ``.sha256``.

    Αρνείται φάκελο «public» και, χωρίς ``antikatastasi``, αναφορά που υπάρχει ήδη.
    """
    if "public" in {p.lower() for p in fakelos.resolve().parts}:
        raise ValueError("ο φάκελος εξόδου δεν μπορεί να είναι μέσα σε «public»")
    p = fakelos / ARXEIO
    sha = fakelos / f"{ARXEIO}.sha256"
    if apotelesma.ifc is not None and apotelesma.ifc.exists():
        for x in (p, sha):  # ούτε με --force: η είσοδος δεν αλλάζει ποτέ
            if x.resolve() == apotelesma.ifc.resolve() or (x.exists() and x.samefile(apotelesma.ifc)):
                raise ValueError(f"η έξοδος {x} είναι το ίδιο αρχείο με την είσοδο (η είσοδος δεν αλλάζει ποτέ)")
    if not antikatastasi:
        yparxoun = [x for x in (p, fakelos / f"{ARXEIO}.sha256") if x.exists()]
        if yparxoun:
            raise FileExistsError(f"υπάρχει ήδη {yparxoun[0]} (--force για αντικατάσταση)")
    fakelos.mkdir(parents=True, exist_ok=True)
    p.write_bytes(apotelesma.periexomeno)
    (fakelos / f"{ARXEIO}.sha256").write_text(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {ARXEIO}\n", "utf-8")
    return p
