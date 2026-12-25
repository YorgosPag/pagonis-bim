"""ΘΠ-01 βήμα 3 (#91): νεροσταλάκτης στην ελεύθερη κάτω ακμή κάθε εξώστη / προβόλου, από τη γεωμετρία του IFC.

Μητρώο Κ-024: σταλαγμοί (προφίλ νεροσταλάκτη ETICS) σε όλες τις οριζόντιες κάτω ακμές, μεταξύ άλλων στις κάτω
πλευρές των προεξοχών, μετρημένοι σε τρέχοντα μέτρα από τη γεωμετρία. Κ-064: νεροσταλάκτες κάτω από κάθε πρόβολο.

- **Ελεύθερη ακμή**: το περίγραμμα της κάτω όψης της πλάκας (κάτοψη) χωρίζεται σε δείγματα ανά ``VIMA_M``· ένα δείγμα
  είναι ελεύθερο όταν κανένα από τρία σημεία ελέγχου (``EXO_M`` έξω από την ακμή λίγο πάνω και λίγο κάτω από την κάτω
  παρειά, ``EXO_M`` μέσα λίγο κάτω) δεν πέφτει μέσα σε άλλο στερεό (τοίχο, πλάκα, δοκό, κολόνα). Μόνωση και
  επενδύσεις δεν μετρούν: ντύνουν την ίδια την πλάκα.
- **Νεροσταλάκτης**: στοιχείο με «ΝΕΡΟΣΤΑΛΑΚΤ», «ΣΤΑΛΑΓΜ» ή «DRIP» στο όνομα / ObjectType / υλικό / layer (προφίλ ETICS
  ή αυλάκι στο σκυρόδεμα), με ύψος από ``KATO_APO_PLAKA_M`` κάτω από την κάτω παρειά ως την πάνω παρειά της πλάκας. Ένα
  ελεύθερο δείγμα καλύπτεται όταν το αποτύπωμά του σε κάτοψη απέχει ≤ ``apostasi_m`` από την ακμή.
- **THP-NEROSTALAKTIS (προειδοποίηση)**: ελεύθερη ακμή χωρίς νεροσταλάκτη πάνω από ``ANOXI_MIKOUS_M``. Προειδοποίηση,
  όχι σφάλμα: το Κ-024 δέχεται και μέτρηση από τη γεωμετρία χωρίς χωριστό στοιχείο· το μήκος της ελεύθερης ακμής
  είναι πάντως η ποσότητα για την προμέτρηση.

Όλες οι τιμές είναι «χωρίς πηγή» (ΠΑΡ-01): ανοχές του ελέγχου, όχι σχεδιαστικές τιμές.
"""

from __future__ import annotations

import itertools
import math
import re
import unicodedata
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import numpy as np
import shapely
from shapely.geometry import Point, Polygon

from ..dedomena3d.stathmes import orofos_tou
from .ektheti import einai_exostis
from .elegxos import (
    _STEREA,
    Pinakas,
    Stoixeio,
    _kathetoi,
    _keli,
    _md,
    _se_bytes,
    _trigona,
    einai_monosi,
    mesa_se,
)

PROSARMOGEAS = "pagonis_bim.keluphos.nerostalaktis 1.0"
ARXEIO = "nerostalaktis.json"
ARXEIO_MD = "nerostalaktis.md"
KODIKOS = "THP-NEROSTALAKTIS"

VIMA_M = 0.10  # δείγματα κατά μήκος της ακμής
EXO_M = 0.05  # σημείο ελέγχου «ελεύθερη» έξω από την ακμή
APOSTASI_M = 0.10  # νεροσταλάκτης ως τόσο μακριά από την ακμή (κάτοψη)
KATO_APO_PLAKA_M = 0.30  # νεροσταλάκτης ως τόσο κάτω από την κάτω παρειά (μόνωση + σοβάς από κάτω)
ANOXI_MIKOUS_M = 0.10  # ακάλυπτο μήκος που δεν γράφεται προειδοποίηση
PIGI = "χωρίς πηγή (ανοχές ελέγχου, ΠΑΡ-01)"
LEXEIS = ("ΝΕΡΟΣΤΑΛΑΚΤ", "ΣΤΑΛΑΓΜ", "DRIP")
_LEXEIS = re.compile("|".join(LEXEIS))


def _xoris_tonous(keimeno: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", keimeno) if not unicodedata.combining(c)).upper()


def einai_nerostalaktis(el: Any) -> bool:
    """Στοιχείο νεροσταλάκτη από το όνομα, το ObjectType, το υλικό ή το layer."""
    keimena = [getattr(el, "Name", None), getattr(el, "ObjectType", None)]
    keimena += [getattr(m, "Name", None) for m in uel.get_materials(el)]
    layer = uel.get_pset(el, "PGH_C4D", "Layer_C4D")
    keimena.append(layer if isinstance(layer, str) else None)
    return any(_LEXEIS.search(_xoris_tonous(k)) is not None for k in keimena if k)


def _katopsi(tri: Pinakas) -> Any:
    """Ένωση των προβολών των τριγώνων σε κάτοψη (εκφυλισμένα τρίγωνα, π.χ. κατακόρυφα, φεύγουν)."""
    poly = [Polygon(t[:, :2]) for t in tri]
    return shapely.union_all([p for p in poly if p.is_valid and p.area > 1e-9])


def _deigmata_akmis(kato: Any) -> list[tuple[Pinakas, Pinakas, float]]:
    """(σημείο, μοναδιαία κάθετη προς τα έξω, μήκος) ανά δείγμα του εξωτερικού περιγράμματος."""
    polys = list(getattr(kato, "geoms", [kato]))
    res: list[tuple[Pinakas, Pinakas, float]] = []
    for poly in sorted(polys, key=lambda p: (round(p.bounds[0], 6), round(p.bounds[1], 6))):
        if poly.is_empty or not isinstance(poly, Polygon):
            continue
        c = np.asarray(poly.exterior.coords, dtype=np.float64)
        for a, b in itertools.pairwise(c):
            mikos = float(np.hypot(*(b - a)))
            if mikos < 1e-6:
                continue
            t = (b - a) / mikos
            n = np.array([t[1], -t[0]])
            mesi = (a + b) / 2
            if poly.contains(Point(*(mesi + n * 1e-3))):
                n = -n
            k = max(1, math.ceil(mikos / VIMA_M - 1e-9))
            for i in range(k):
                res.append((a + (b - a) * (i + 0.5) / k, n, mikos / k))
    return res


def elegxos(
    plakes: list[Stoixeio], sterea: list[Stoixeio], stalagmoi: list[Stoixeio], apostasi_m: float = APOSTASI_M
) -> dict[str, dict[str, Any]]:
    """Ανά πλάκα: μήκος ελεύθερης κάτω ακμής, μήκος με νεροσταλάκτη, νεροσταλάκτης ναι/όχι (μέτρα)."""
    res: dict[str, dict[str, Any]] = {}
    for s in sorted(plakes, key=lambda x: x.kleidi):
        n, _ = _kathetoi(s.tri)
        kato_tri = s.tri[n[:, 2] < -0.5]
        if not len(kato_tri):
            res[s.kleidi] = {"akmi_eleftheri_m": 0.0, "nerostalaktis_m": 0.0, "nerostalaktis": True, "kenes": []}
            continue
        z0, z1 = float(kato_tri[:, :, 2].min()), float(s.pano[2])
        deigmata = _deigmata_akmis(_katopsi(kato_tri))
        alla = [x for x in sterea if x.kleidi != s.kleidi]
        if deigmata:
            p = np.array([d[0] for d in deigmata])
            nn = np.array([d[1] for d in deigmata])
            exo, mesa = p + nn * EXO_M, p - nn * EXO_M
            zp, zk = np.full(len(p), z0 + min(EXO_M, (z1 - z0) / 2)), np.full(len(p), z0 - EXO_M)
            # πλάκα / τοίχος συνεχίζει δίπλα · τοίχος / δοκός από κάτω, πιο φαρδύς ή στο ίδιο μέτωπο
            simeia = (np.c_[exo, zp], np.c_[exo, zk], np.c_[mesa, zk])
            eleftheri = np.logical_and.reduce([mesa_se(q, alla) < 0 for q in simeia])
        else:
            eleftheri = np.zeros(0, dtype=bool)
        dipla = [x for x in stalagmoi if x.kato[2] >= z0 - KATO_APO_PLAKA_M - 1e-6 and x.pano[2] <= z1 + 1e-6]
        apotypoma = _katopsi(np.concatenate([x.tri for x in dipla])) if dipla else None
        mikos_el = mikos_st = 0.0
        kenes: list[list[float]] = []
        for (pt, _n, m), el in zip(deigmata, eleftheri, strict=True):
            if not el:
                continue
            mikos_el += m
            if apotypoma is not None and not apotypoma.is_empty and apotypoma.distance(Point(*pt)) <= apostasi_m:
                mikos_st += m
            else:
                kenes.append([round(float(pt[0]), 3), round(float(pt[1]), 3), round(z0, 3)])
        res[s.kleidi] = {
            "akmi_eleftheri_m": round(mikos_el, 3),
            "nerostalaktis_m": round(mikos_st, 3),
            "nerostalaktis": mikos_el - mikos_st <= ANOXI_MIKOUS_M,
            "kenes": kenes,
        }
    return res


def exagogi(ifc: Path, anatheorisi: str | None = None) -> tuple[dict[str, Any], bytes, bytes]:
    """(δεδομένα, JSON bytes, Markdown bytes). Το IFC μόνο διαβάζεται· τίποτα δεν γράφεται εδώ."""
    ifc = Path(ifc)
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    f: Any = ifcopenshell.open(str(ifc))
    lista = sorted(
        (
            e
            for e in f.by_type("IfcElement")
            if not e.is_a("IfcFeatureElement") and getattr(e, "GlobalId", None) and e.Representation is not None
        ),
        key=lambda e: str(e.GlobalId),
    )
    geometria = _trigona(f, lista)
    ana_kleidi = {str(e.GlobalId): e for e in lista if e.id() in geometria}

    def st(k: str) -> Stoixeio:
        return Stoixeio(kleidi=k, tri=geometria[ana_kleidi[k].id()])

    stalagmoi = {k for k, e in ana_kleidi.items() if einai_nerostalaktis(e)}
    plakes = [st(k) for k, e in ana_kleidi.items() if k not in stalagmoi and einai_exostis(e)]
    sterea = [
        st(k)
        for k, e in ana_kleidi.items()
        if k not in stalagmoi and not einai_monosi(e) and any(e.is_a(c) for c in _STEREA)
    ]
    ana_plaka = elegxos(plakes, sterea, [st(k) for k in sorted(stalagmoi)])
    exostes: list[dict[str, Any]] = []
    for k, x in ana_plaka.items():
        el = ana_kleidi[k]
        orofos = orofos_tou(el)
        exostes.append(
            {
                "global_id": k,
                "onoma": str(el.Name) if el.Name else None,
                "orofos": str(orofos.Name) if orofos is not None and orofos.Name else None,
                **{kl: v for kl, v in x.items() if kl != "kenes"},
                "akalypto_m": round(x["akmi_eleftheri_m"] - x["nerostalaktis_m"], 3),
            }
        )
    evrimata = [
        {
            "kodikos": KODIKOS,
            "global_id": x["global_id"],
            "onoma": x["onoma"],
            "orofos": x["orofos"],
            "akalypto_m": x["akalypto_m"],
            "thesi_m": ana_plaka[x["global_id"]]["kenes"][0],
            "varytita": "proeidopoiisi",
            "keimeno": f"ελεύθερη κάτω ακμή {x['akalypto_m']:.2f} m χωρίς νεροσταλάκτη (Κ-024)",
        }
        for x in exostes
        if not x["nerostalaktis"]
    ]
    dedomena: dict[str, Any] = {
        "prosarmogeas": PROSARMOGEAS,
        "pigi_ifc": {"arxeio": ifc.name, "sha256": _md(ifc, "sha256"), "anatheorisi": anatheorisi},
        "parametroi": {
            "vima_m": VIMA_M,
            "exo_m": EXO_M,
            "apostasi_m": APOSTASI_M,
            "kato_apo_plaka_m": KATO_APO_PLAKA_M,
            "anoxi_mikous_m": ANOXI_MIKOUS_M,
            "pigi": PIGI,
        },
        "synopsi": {
            "exostes": len(exostes),
            "stoixeia_nerostalakti": len(stalagmoi),
            "akmi_eleftheri_m": round(sum(x["akmi_eleftheri_m"] for x in exostes), 3),
            "nerostalaktis_m": round(sum(x["nerostalaktis_m"] for x in exostes), 3),
            "xoris_nerostalakti": len(evrimata),
        },
        "evrimata": evrimata,
        "exostes": exostes,
    }
    return dedomena, _se_bytes(dedomena), se_md(dedomena).encode("utf-8")


def se_md(d: dict[str, Any]) -> str:
    pigi, s = d["pigi_ifc"], d["synopsi"]
    gr = [
        "# Νεροσταλάκτης εξωστών / προβόλων (ΘΠ-01, Κ-024)",
        "",
        f"Πηγή: `{pigi['arxeio']}` · αναθεώρηση {_keli(pigi['anatheorisi'])} · sha256 `{pigi['sha256']}`",
        "",
        f"Εξώστες {s['exostes']} · ελεύθερη κάτω ακμή {s['akmi_eleftheri_m']:.2f} m (τρέχοντα μέτρα νεροσταλάκτη) · "
        f"με νεροσταλάκτη {s['nerostalaktis_m']:.2f} m · χωρίς {s['xoris_nerostalakti']}",
        "",
    ]
    if d["exostes"]:
        gr += [
            "| Όροφος | Πλάκα | GlobalId | Ελεύθερη ακμή m | Με νεροσταλάκτη m | Ακάλυπτο m | Νεροσταλάκτης |",
            "|---|---|---|---|---|---|---|",
        ]
        for x in d["exostes"]:
            gr.append(
                f"| {_keli(x['orofos'])} | {_keli(x['onoma'])} | {x['global_id']} | {x['akmi_eleftheri_m']:.2f} | "
                f"{x['nerostalaktis_m']:.2f} | {x['akalypto_m']:.2f} | {'ναι' if x['nerostalaktis'] else 'ΟΧΙ'} |"
            )
    else:
        gr.append("Κανένας εξώστης / πρόβολος.")
    return "\n".join(gr) + "\n"
