"""ΦΩΤ-ΧΩΝ-01 (#106) βήμα 6: πίνακας ξυλοτύπου — ΕΝΣΩΜΑΤΩΜΕΝΑ (Κ-064, NK_PLAN 91), μόνο ανάγνωση του IFC.

Για κάθε πλάκα (``IfcSlab``) βγάζει μία γραμμή ανά ενσωματωμένο στοιχείο, με θέση χάραξης (κέντρο σε κάτοψη),
διαστάσεις και στάθμες κάτω / πάνω (Κ-064: «θέση, διαστάσεις, στάθμη» για κάθε γραμμή):

* ``thiki_spot``: θήκη (``IfcJunctionBox`` / ``IfcDiscreteAccessory``) μέσα στην πλάκα, πάνω από χωνευτό φωτιστικό
  (``LightFixtureMountingType = RECESSED``). Χωνευτό φωτιστικό χωρίς θήκη γράφεται ως γραμμή ``leipei`` στη θέση του
  φωτιστικού — «ΛΕΙΠΕΙ — από Η/Μ μελέτη»: δεν παραλείπεται (Κ-064).
* ``kouti_orofis``: κάθε άλλη θήκη / κουτί μέσα στην πλάκα (κουτιά οροφής χώρων).
* ``solinas``: σωλήνας / σχάρα (``IfcCableCarrierSegment``, ``IfcCableSegment``, ``IfcPipeSegment``) μέσα στην πλάκα.

«Μέσα στην πλάκα» = επικάλυψη των ορθογώνιων κουτιών (AABB, συντεταγμένες κόσμου) πάνω από την ανοχή σε κάθε άξονα·
φορέας είναι η πλάκα με τη μεγαλύτερη επικάλυψη. Κάθε γραμμή ελέγχεται για σύγκρουση με ``IfcBeam`` (ίδιος κανόνας με
το ``THIKI_SYGKROUSI_DOKARI`` της ``xoneuta``, Κ-090): κριτήριο αποδοχής του #106 «0 συγκρούσεις με δοκάρια».
Ο οπλισμός δεν υπάρχει στο μοντέλο· ο έλεγχος με τον οπλισμό μένει στη στατική μελέτη (σημείωση στο JSON).
Είδος χωρίς καμία γραμμή γράφεται στο ``leipousa_eidi`` («ΛΕΙΠΕΙ — από Η/Μ / στατική μελέτη», Κ-064).
Ίδιο IFC ⇒ ίδια bytes (Κ-099).
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import numpy as np

from ..dedomena3d.stathmes import orofos_tou
from .xoneuta import _THIKES, ANOXI_SYGKROUSIS_M, Kouti, _dokaria, _foreas, _koutia, _m, _md, _onoma, _thiki

EKDOSI_SXHMATOS = 1
PROSARMOGEAS = "pagonis_bim.fotistika.xylotypos 1.0"
ARXEIO = "xylotypos_ensomatomena.json"
ARXEIO_CSV = "xylotypos_ensomatomena.csv"
KANONAS = "Κ-064 (NK_PLAN 91)"
PIGI_ANOXIS = "χωρίς πηγή (ίδια με την anoxi_sygkrousis_m της xoneuta)"
EIDI = ("thiki_spot", "kouti_orofis", "solinas")
_SOLINES = ("IfcCableCarrierSegment", "IfcCableSegment", "IfcPipeSegment")
_APAGOREYMENOS_FAKELOS = "public"
_LEIPEI = "ΛΕΙΠΕΙ — από Η/Μ / στατική μελέτη"
_LEIPEI_THIKI = "ΛΕΙΠΕΙ — θήκη σκυροδέτησης από Η/Μ μελέτη"
_OPLISMOS = "ο οπλισμός δεν είναι στο μοντέλο: ο έλεγχος σύγκρουσης με οπλισμό μένει στη στατική μελέτη (Κ-090)"
_KEFALIDA = (
    "Α/Α",
    "Όροφος",
    "Φορέας",
    "Είδος",
    "Κλάση",
    "Όνομα",
    "GlobalId",
    "X (μ)",
    "Y (μ)",
    "Διαστάσεις X×Y×Z (μ)",
    "Στάθμη κάτω (μ)",
    "Στάθμη πάνω (μ)",
    "Κατάσταση",
    "Δοκάρια",
    "Σημείωση",
)


@dataclass(frozen=True)
class Apotelesma:
    dedomena: dict[str, Any]
    periexomeno: bytes
    csv: bytes

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.periexomeno).hexdigest()


def _epikalypsi(a: Kouti, b: Kouti) -> Any:
    return np.minimum(a[1], b[1]) - np.maximum(a[0], b[0])


def _foreas_mesa(k: Kouti, plakes: list[tuple[Any, Kouti]], anoxi_m: float) -> tuple[Any, Kouti] | None:
    """Η πλάκα μέσα στην οποία βρίσκεται το στοιχείο (επικάλυψη > ανοχή σε κάθε άξονα, η μεγαλύτερη σε όγκο)."""
    ypopsifioi = [
        (-float(np.prod(e)), str(p.GlobalId), p, pk) for p, pk in plakes if ((e := _epikalypsi(k, pk)) > anoxi_m).all()
    ]
    if not ypopsifioi:
        return None
    _, _, p, pk = min(ypopsifioi, key=lambda x: (x[0], x[1]))
    return p, pk


def _xoneuto(fot: Any) -> bool:
    typos = uel.get_psets(fot).get("Pset_LightFixtureTypeCommon", {}).get("LightFixtureMountingType")
    return str(typos).upper() == "RECESSED" if typos else False


def _grammi(
    el: Any, eidos: str, k: Kouti, plaka: Any, dokaria: list[tuple[Any, Kouti]], anoxi_m: float, leipei: bool
) -> dict[str, Any]:
    sygkrouseis = [] if leipei else _dokaria(k, dokaria, anoxi_m)
    katastasi = "leipei" if leipei else ("sygkrousi_dokari" if sygkrouseis else "ok")
    return {
        "global_id": str(el.GlobalId),
        "klasi": el.is_a(),
        "onoma": _onoma(el),
        "eidos": eidos,
        "orofos": _onoma(orofos_tou(el)),
        "foreas": {"global_id": str(plaka.GlobalId), "onoma": _onoma(plaka)},
        "thesi_m": [_m((k[0][0] + k[1][0]) / 2), _m((k[0][1] + k[1][1]) / 2)],
        "diastaseis_m": None if leipei else [_m(k[1][i] - k[0][i]) for i in range(3)],
        "stathmi_kato_m": _m(k[1][2]) if leipei else _m(k[0][2]),
        "stathmi_pano_m": None if leipei else _m(k[1][2]),
        "katastasi": katastasi,
        "dokaria": [str(d.GlobalId) for d in sygkrouseis],
        "simeiosi": _LEIPEI_THIKI if leipei else None,
    }


def exagogi(ifc: Path, anatheorisi: str | None = None, anoxi_sygkrousis_m: float = ANOXI_SYGKROUSIS_M) -> Apotelesma:
    """Διαβάζει το IFC και ετοιμάζει τον πίνακα ΕΝΣΩΜΑΤΩΜΕΝΩΝ. Τίποτα δεν γράφεται εδώ."""
    if anoxi_sygkrousis_m < 0:
        raise ValueError(f"anoxi_sygkrousis_m < 0: {anoxi_sygkrousis_m}")
    ifc = Path(ifc)
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    f = ifcopenshell.open(str(ifc))

    def taxinomimena(*klaseis: str) -> list[Any]:
        return sorted((e for kl in klaseis for e in f.by_type(kl)), key=lambda e: str(e.GlobalId))

    plakes_el = taxinomimena("IfcSlab")
    thikes_el = taxinomimena(*_THIKES)
    solines_el = taxinomimena(*_SOLINES)
    dokaria_el = taxinomimena("IfcBeam")
    fotistika = [fot for fot in taxinomimena("IfcLightFixture") if _xoneuto(fot)]
    koutia = _koutia(f, [*plakes_el, *thikes_el, *solines_el, *dokaria_el, *fotistika])

    def me_kouti(lista: list[Any]) -> list[tuple[Any, Kouti]]:
        return [(e, koutia[e.id()]) for e in lista if e.id() in koutia]

    plakes, thikes, dokaria = me_kouti(plakes_el), me_kouti(thikes_el), me_kouti(dokaria_el)
    grammes: list[dict[str, Any]] = []
    thikes_spot: set[int] = set()
    for fot, k in me_kouti(fotistika):
        foreas = _foreas(k, plakes)
        if foreas is None:
            continue
        t = _thiki(k, foreas[1], thikes)
        if t is None:
            grammes.append(_grammi(fot, "thiki_spot", k, foreas[0], dokaria, anoxi_sygkrousis_m, leipei=True))
        else:
            thikes_spot.add(t[0].id())
    for el, k in [*thikes, *me_kouti(solines_el)]:
        mesa = _foreas_mesa(k, plakes, anoxi_sygkrousis_m)
        if mesa is None:
            continue
        eidos = "solinas" if el.is_a() in _SOLINES else ("thiki_spot" if el.id() in thikes_spot else "kouti_orofis")
        grammes.append(_grammi(el, eidos, k, mesa[0], dokaria, anoxi_sygkrousis_m, leipei=False))
    grammes.sort(
        key=lambda g: (
            str(g["orofos"]),
            str(g["foreas"]["onoma"]),
            EIDI.index(g["eidos"]),
            str(g["onoma"]),
            g["global_id"],
        )
    )
    for aa, g in enumerate(grammes, start=1):
        g["aa"] = aa
    ana_eidos = {e: sum(1 for g in grammes if g["eidos"] == e) for e in EIDI}
    dedomena: dict[str, Any] = {
        "ekdosi_sxhmatos": EKDOSI_SXHMATOS,
        "prosarmogeas": PROSARMOGEAS,
        "pigi_ifc": {
            "arxeio": ifc.name,
            "bytes": ifc.stat().st_size,
            "md5": _md(ifc, "md5"),
            "sha256": _md(ifc, "sha256"),
            "sxhma": str(f.schema_identifier),
            "anatheorisi": anatheorisi,
        },
        "parametroi": {
            "kanonas": KANONAS,
            "anoxi_sygkrousis_m": anoxi_sygkrousis_m,
            "pigi_anoxis": PIGI_ANOXIS,
            "klaseis_thikon": list(_THIKES),
            "klaseis_solinon": list(_SOLINES),
        },
        "synopsi": {
            "grammes": len(grammes),
            "ana_eidos": dict(sorted(ana_eidos.items())),
            "sygkrouseis": sum(1 for g in grammes if g["katastasi"] == "sygkrousi_dokari"),
            "leipoun": sum(1 for g in grammes if g["katastasi"] == "leipei"),
        },
        "grammes": grammes,
        "leipousa_eidi": [{"eidos": e, "simeiosi": _LEIPEI} for e in EIDI if not ana_eidos[e]],
        "simeioseis": [_OPLISMOS],
    }
    periexomeno = (json.dumps(dedomena, ensure_ascii=False, sort_keys=True, indent=1, allow_nan=False) + "\n").encode(
        "utf-8"
    )
    return Apotelesma(dedomena=dedomena, periexomeno=periexomeno, csv=se_csv(dedomena).encode("utf-8-sig"))


def _arithmos(x: float | None) -> str:
    return "" if x is None else f"{x:.3f}".replace(".", ",")


def se_csv(d: dict[str, Any]) -> str:
    """Ο πίνακας για το εργοτάξιο (Excel: UTF-8 με BOM, «;» ως διαχωριστικό, κόμμα δεκαδικών)."""
    roi = io.StringIO()
    w = csv.writer(roi, delimiter=";", lineterminator="\n")
    w.writerow(_KEFALIDA)
    for g in d["grammes"]:
        diastaseis = "" if g["diastaseis_m"] is None else "×".join(_arithmos(x) for x in g["diastaseis_m"])
        w.writerow(
            (
                g["aa"],
                g["orofos"] or "",
                g["foreas"]["onoma"] or g["foreas"]["global_id"],
                g["eidos"],
                g["klasi"],
                g["onoma"] or "",
                g["global_id"],
                _arithmos(g["thesi_m"][0]),
                _arithmos(g["thesi_m"][1]),
                diastaseis,
                _arithmos(g["stathmi_kato_m"]),
                _arithmos(g["stathmi_pano_m"]),
                g["katastasi"],
                " ".join(g["dokaria"]),
                g["simeiosi"] or "",
            )
        )
    return roi.getvalue()


def grapse(a: Apotelesma, fakelos: Path) -> list[Path]:
    """Γράφει JSON, CSV και το .sha256 του JSON (τελευταίο). Αρνείται φάκελο «public»."""
    fakelos = Path(fakelos).resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in fakelos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {fakelos}")
    fakelos.mkdir(parents=True, exist_ok=True)
    p = fakelos / ARXEIO
    p.write_bytes(a.periexomeno)
    c = fakelos / ARXEIO_CSV
    c.write_bytes(a.csv)
    athroisma = fakelos / f"{ARXEIO}.sha256"
    athroisma.write_bytes(f"{a.sha256}  {ARXEIO}\n".encode("ascii"))
    return [p, c, athroisma]
