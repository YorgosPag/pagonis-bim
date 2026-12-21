"""Συνέχεια μόνωσης (πετροβάμβακα) γύρω από δοκάρια, κολόνες και φέροντα τοιχία (ΘΚΕ-02, #188) — μόνο ανάγνωση.

Κομμάτια μόνωσης = προϊόντα (``IfcCovering`` κ.ά.) με το ``lexi`` στο όνομα (προεπιλογή «ΠΕΤΡΟΒΑΜΒΑΚ»).
Όλες οι μετρήσεις γίνονται στα περιβάλλοντα κουτιά (AABB) σε συντεταγμένες κόσμου, σε μέτρα· είναι προσεγγιστικές
για πλάγια στοιχεία και γι' αυτό η αναφορά τις ονομάζει «aabb».

Ανά δοκάρι: ποια κομμάτια το ντύνουν (GlobalId, πάχος), επικαλύψεις όγκου μεταξύ τους (διπλή στρώση), πιθανή αιτία
(διπλό δοκάρι στην ίδια θέση, ίδιο κομμάτι δύο φορές, πολλαπλές αναπαραστάσεις) και ασυνέχειες κατά μήκος του
(διάστημα χωρίς κομμάτι, μήκος). Ανά κολόνα και φέρον τοιχίο: «γυμνό» όταν κανένα κομμάτι δεν ντύνει
κατακόρυφη παρειά του σε ZONI_M κάτω από την κάτω παρειά του δοκαριού / της πλάκας που το συναντά (αλλιώς
κάτω από την κορυφή του) (ΤΟΤΕΕ 20701-2), με πρόταση περιμετρικής μόνωσης.
Λίστα όλων των κομματιών, και των ορφανών. Το IFC δεν αλλάζει (Κ-099)· η έξοδος έχει sha256 της πηγής και αρνείται
φάκελο «public».
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import ifcopenshell
import ifcopenshell.util.element as uel
import numpy as np

from ..dedomena3d.stathmes import orofos_tou

ARXEIO = "thke.json"
LEXI_MONOSIS = "ΠΕΤΡΟΒΑΜΒΑΚ"
ANOCHI_M = 0.01  # κενό έως 1 cm μετράει ως επαφή
MIN_TOMI_M3 = 1e-6  # επικάλυψη κάτω από 1 cm³ αγνοείται
MIN_KENO_M = 0.01  # διακοπή μικρότερη από 1 cm αγνοείται
PROTASI_MIKOS_M = 0.60  # προτεινόμενο ύψος περιμετρικής μόνωσης κολόνας από την πλάκα
# ΤΟΤΕΕ 20701-2 (θερμογέφυρες / flanking): κολόνα ή φέρον τοιχίο λογίζεται μονωμένο μόνο αν κομμάτι μόνωσης ντύνει
# ΚΑΤΑΚΟΡΥΦΗ παρειά του σε ύψος τουλάχιστον ZONI_M κάτω από την πλάκα / το δοκάρι (από την κορυφή του προς τα κάτω).
ZONI_M = 0.50
KONTA_KORYFI_M = 1.0  # δοκάρι / πλάκα με κάτω παρειά τόσο κοντά στην κορυφή της κολόνας «την ακουμπά»
Kouti = tuple[np.ndarray[Any, Any], np.ndarray[Any, Any]]


@dataclass(frozen=True)
class Apotelesma:
    anafora: dict[str, Any]

    @property
    def periexomeno(self) -> bytes:
        return (json.dumps(self.anafora, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8")


def _kouti(p: Any) -> Kouti | None:
    import ifcopenshell.geom as geom  # untyped

    g: Any = geom
    if getattr(p, "Representation", None) is None:
        return None
    s = g.settings()
    s.set("use-world-coords", True)
    try:
        sh = g.create_shape(s, p)
    except Exception:  # αδύνατη τριγωνοποίηση: το στοιχείο μετριέται ως «χωρίς γεωμετρία»
        return None
    k = np.asarray(sh.geometry.verts, dtype=float).reshape(-1, 3)
    return (k.min(axis=0), k.max(axis=0)) if len(k) else None


def _tomi(a: Kouti, b: Kouti) -> float:
    d = np.minimum(a[1], b[1]) - np.maximum(a[0], b[0])
    return float(np.prod(d)) if bool(np.all(d > 0)) else 0.0


def _arpazei(a: Kouti, b: Kouti) -> bool:
    return bool(np.all(a[0] - ANOCHI_M <= b[1]) and np.all(b[0] - ANOCHI_M <= a[1]))


def _paxos(k: Kouti) -> float:
    return float((k[1] - k[0]).min())


def _epikalyptei(a: Kouti, b: Kouti, axonas: int) -> bool:
    """Τα δύο κουτιά επικαλύπτονται (θετικό μήκος) στον άξονα ``axonas``."""
    return bool(min(a[1][axonas], b[1][axonas]) - max(a[0][axonas], b[0][axonas]) > ANOCHI_M)


def _efaptetai(a: Kouti, b: Kouti, axonas: int) -> bool:
    """Το ``b`` ακουμπά απ' έξω μία από τις δύο παρειές του ``a`` κάθετες στον ``axonas`` (κενό έως ANOCHI_M)."""
    return bool(abs(b[1][axonas] - a[0][axonas]) <= ANOCHI_M or abs(b[0][axonas] - a[1][axonas]) <= ANOCHI_M)


def _thesi_os_pros_doukari(kd: Kouti, k: Kouti, axonas: int) -> str:
    """Πού ακουμπά το κομμάτι το δοκάρι: «plagia», «kato», «pano», «akro» (άκρο κατά μήκος) ή «allo»."""
    plagios = 1 - axonas if axonas < 2 else 0
    if _efaptetai(kd, k, plagios) and _epikalyptei(kd, k, axonas) and _epikalyptei(kd, k, 2):
        return "plagia"
    if _epikalyptei(kd, k, axonas) and _epikalyptei(kd, k, plagios):
        if abs(k[1][2] - kd[0][2]) <= ANOCHI_M:
            return "kato"
        if abs(k[0][2] - kd[1][2]) <= ANOCHI_M:
            return "pano"
    if _efaptetai(kd, k, axonas):
        return "akro"
    return "allo"


def _anotato_orio(ke: Kouti, orizontia: list[Kouti]) -> float:
    """Από πού «κρέμεται» η ζώνη ZONI_M: την κορυφή της κολόνας ή, αν νωρίτερα, την κάτω παρειά δοκαριού / πλάκας.

    Μετρούν δοκάρια και πλάκες με την κάτω παρειά τους μέσα στο ανώτερο KONTA_KORYFI_M της κολόνας που
    * τέμνουν την κολόνα σε κάτοψη (π.χ. κολόνα που διαπερνά το δοκάρι ως την πάνω πλευρά του, πλάκα από πάνω), ή
    * ακουμπούν απ' έξω μια κατακόρυφη παρειά της και επικαλύπτουν το πλάτος της και το ύψος της (δοκάρι κομμένο
      στην παρειά της κολόνας, όπως το βγάζει το Revit).
    """
    korifi = float(ke[1][2])

    def akoumpa(o: Kouti) -> bool:
        if _epikalyptei(ke, o, 0) and _epikalyptei(ke, o, 1):
            return True
        return any(_efaptetai(ke, o, a) and _epikalyptei(ke, o, 1 - a) and _epikalyptei(ke, o, 2) for a in (0, 1))

    kato = [
        float(o[0][2])
        for o in orizontia
        if korifi - KONTA_KORYFI_M <= o[0][2] <= korifi + ANOCHI_M and o[1][2] > o[0][2] and akoumpa(o)
    ]
    return min([korifi, *kato])


def _dynei_pareia(ke: Kouti, kommatia: list[Kouti], anotato: float) -> bool:
    """Κάποια παρειά του ``ke`` (κολόνα / τοιχίο) είναι ντυμένη στη ζώνη [anotato − ZONI_M, anotato].

    Μετρούν μόνο κομμάτια που ακουμπούν απ' έξω παρειά κάθετη στο x ή στο y και καλύπτουν το πλάτος της (επικάλυψη
    στον άλλο οριζόντιο άξονα). Τα ύψη των κομματιών της ίδιας παρειάς ενώνονται (στοιβαγμένα κομμάτια). Μόνωση κάτω
    από δοκάρι ή πλάκα που απλώς αγγίζει την κορυφή της κολόνας ΔΕΝ μετρά.
    """
    for a in (0, 1):
        for plevra in (0, 1):  # 0 = παρειά στο min, 1 = στο max του άξονα a
            ypsi = sorted(
                (float(k[0][2]), float(k[1][2]))
                for k in kommatia
                if _epikalyptei(ke, k, 1 - a)
                and abs((k[1][a] - ke[0][a]) if plevra == 0 else (k[0][a] - ke[1][a])) <= ANOCHI_M
            )
            thesi = anotato - ZONI_M + ANOCHI_M  # η ζώνη καλύπτεται από κάτω προς τα πάνω χωρίς κενό
            for z0, z1 in ypsi:
                if z0 > thesi:
                    break
                thesi = max(thesi, z1)
            if ypsi and thesi >= anotato - ANOCHI_M:
                return True
    return False


def _somata(p: Any) -> int:
    """Πόσες αναπαραστάσεις «Body» έχει το προϊόν (οι Axis / Box / FootPrint κ.λπ. δεν μετρούν)."""
    if getattr(p, "Representation", None) is None:
        return 0
    return sum(1 for r in p.Representation.Representations if r.RepresentationIdentifier == "Body")


def _onoma_orofou(el: Any) -> str | None:
    o = orofos_tou(el)
    return None if o is None else str(o.Name or "")


def _fereon_toixio(w: Any) -> bool:
    for ps in uel.get_psets(w).values():
        v = ps.get("LoadBearing")
        if isinstance(v, bool) and v:
            return True
    return "ΦΕΡΩΝ" in str(w.Name or "").upper()


def _diastima_xoris(mikos: tuple[float, float], diastimata: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Τα υποδιαστήματα του ``mikos`` που δεν καλύπτονται από ``diastimata`` (μήκος ≥ MIN_KENO_M)."""
    keno: list[tuple[float, float]] = []
    thesi = mikos[0]
    for a, b in sorted(diastimata):
        if a - thesi >= MIN_KENO_M:
            keno.append((thesi, min(a, mikos[1])))
        thesi = max(thesi, b)
    if mikos[1] - thesi >= MIN_KENO_M:
        keno.append((thesi, mikos[1]))
    return keno


def _doukari(d: Any, kd: Kouti, kommatia: list[tuple[Any, Kouti]], doukaria: list[tuple[Any, Kouti]]) -> dict[str, Any]:
    gyro = [(c, k) for c, k in kommatia if _arpazei(kd, k)]
    axonas = int(np.argmax(kd[1] - kd[0]))
    theseis = [_thesi_os_pros_doukari(kd, k, axonas) for _, k in gyro]
    # κάλυψη κατά μήκος: μόνο κομμάτια στα πλάγια ή στην κάτω παρειά (όχι πάνω, όχι στο άκρο από κολόνα)
    diastimata = [
        (float(k[0][axonas]), float(k[1][axonas]))
        for (_, k), t in zip(gyro, theseis, strict=True)
        if t in ("plagia", "kato")
    ]
    keno = _diastima_xoris((float(kd[0][axonas]), float(kd[1][axonas])), diastimata)
    epikalupseis = []
    for i, (ca, ka) in enumerate(gyro):
        for cb, kb in gyro[i + 1 :]:
            t = _tomi(ka, kb)
            if t > MIN_TOMI_M3:
                epikalupseis.append(
                    {"a": ca.GlobalId, "b": cb.GlobalId, "tomi_m3": round(t, 6), "tautisi": bool(_tautisi(ka, kb))}
                )
    aities = []
    if any(e["tautisi"] for e in epikalupseis):
        aities.append("idio_kommati_dyo_fores")
    if any(o is not d and _tomi(kd, ko) > 0.9 * float(np.prod(kd[1] - kd[0])) for o, ko in doukaria):
        aities.append("diplo_doukari_idia_thesi")
    # το #188 ρωτά για το ΚΟΜΜΑΤΙ μόνωσης: δύο σώματα «Body» στο ίδιο κομμάτι = διπλή στρώση (Axis + Body δεν μετρά)
    if any(_somata(c) > 1 for c, _ in gyro):
        aities.append("pollaples_anaparastaseis")
    return {
        "global_id": d.GlobalId,
        "onoma": d.Name or "",
        "orofos": _onoma_orofou(d),
        "mikos_m": round(float(kd[1][axonas] - kd[0][axonas]), 3),
        "kommatia": [
            {"global_id": c.GlobalId, "onoma": c.Name or "", "paxos_m": round(_paxos(k), 3), "thesi": t}
            for (c, k), t in zip(gyro, theseis, strict=True)
        ],
        "epikalupseis": epikalupseis,
        "pithanes_aities": aities,
        "asyneches": [{"apo_m": round(a, 3), "mikos_m": round(b - a, 3)} for a, b in keno],
        "metro": "aabb",
    }


def _tautisi(a: Kouti, b: Kouti) -> bool:
    return bool(np.allclose(a[0], b[0], atol=ANOCHI_M) and np.allclose(a[1], b[1], atol=ANOCHI_M))


def anichnefse(ifc: Path, lexi: str = LEXI_MONOSIS) -> Apotelesma:
    """Αναφορά συνέχειας μόνωσης για το ``ifc`` (μόνο ανάγνωση)."""
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    f = ifcopenshell.open(str(ifc))
    lexi_kefalaia = lexi.upper()
    kommatia: list[tuple[Any, Kouti]] = []
    for p in sorted(f.by_type("IfcProduct"), key=lambda x: str(x.GlobalId)):
        if lexi_kefalaia in str(getattr(p, "Name", None) or "").upper():
            k = _kouti(p)
            if k is not None:
                kommatia.append((p, k))
    doukaria: list[tuple[Any, Kouti]] = [
        (d, k) for d in sorted(f.by_type("IfcBeam"), key=lambda x: str(x.GlobalId)) if (k := _kouti(d))
    ]
    stoixeia: list[tuple[Any, Kouti | None]] = [
        (d, _kouti(d)) for d in sorted(f.by_type("IfcColumn"), key=lambda x: str(x.GlobalId))
    ]
    stoixeia += [
        (w, _kouti(w)) for w in sorted(f.by_type("IfcWall"), key=lambda x: str(x.GlobalId)) if _fereon_toixio(w)
    ]
    plakes = [k for p in sorted(f.by_type("IfcSlab"), key=lambda x: str(x.GlobalId)) if (k := _kouti(p))]
    orizontia = [k for _, k in doukaria] + plakes
    kouta_monosis = [k for _, k in kommatia]
    gymna = []
    for el, k in stoixeia:
        el = cast(Any, el)
        if k is None or _dynei_pareia(k, kouta_monosis, _anotato_orio(k, orizontia)):
            continue
        gymna.append(
            {
                "global_id": el.GlobalId,
                "onoma": el.Name or "",
                "klasi": str(el.is_a()),
                "orofos": _onoma_orofou(el),
                "protasi": f"περιμετρική μόνωση ≥ {PROTASI_MIKOS_M:.2f} m από την πλάκα, ίδιο πάχος με τα γειτονικά",
            }
        )
    lista = [_doukari(d, k, kommatia, doukaria) for d, k in doukaria]
    # όλα τα κομμάτια: GlobalId, πάχος, ποια δοκάρια / φέροντα ακουμπούν· «orfano» = κανένα
    fereonta = [(el, k) for el, k in stoixeia if k is not None]
    lista_kommation = []
    for c, k in kommatia:
        dk = [str(db.GlobalId) for db, kd in doukaria if _arpazei(kd, k)]
        fr = [str(el.GlobalId) for el, ke in fereonta if _arpazei(ke, k)]
        lista_kommation.append(
            {
                "global_id": c.GlobalId,
                "onoma": c.Name or "",
                "paxos_m": round(_paxos(k), 3),
                "doukaria": dk,
                "fereonta": fr,
                "orfano": not dk and not fr,
            }
        )
    anafora = {
        "pigi": {"arxeio": ifc.name, "sha256": hashlib.sha256(ifc.read_bytes()).hexdigest()},
        "lexi_monosis": lexi,
        "synopsi": {
            "kommatia_monosis": len(kommatia),
            "doukaria": len(lista),
            "doukaria_me_epikalupsi": sum(1 for d in lista if d["epikalupseis"]),
            "doukaria_me_asynecheia": sum(1 for d in lista if d["asyneches"]),
            "gymna_fereonta": len(gymna),
            "orfana_kommatia": sum(1 for x in lista_kommation if x["orfano"]),
        },
        "kommatia": lista_kommation,
        "doukaria": lista,
        "gymna_fereonta": gymna,
    }
    return Apotelesma(anafora)


def grapse(apotelesma: Apotelesma, fakelos: Path) -> Path:
    """Γράφει ``thke.json`` και ``.sha256``· αρνείται φάκελο «public»."""
    if "public" in {p.lower() for p in fakelos.resolve().parts}:
        raise ValueError("ο φάκελος εξόδου δεν μπορεί να είναι μέσα σε «public»")
    fakelos.mkdir(parents=True, exist_ok=True)
    p = fakelos / ARXEIO
    p.write_bytes(apotelesma.periexomeno)
    (fakelos / f"{ARXEIO}.sha256").write_text(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {ARXEIO}\n", "utf-8")
    return p
