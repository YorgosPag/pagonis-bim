"""ΣΥΓ-Δ: δεδομένα του IFC για το 3D της σελίδας, ανά όροφο, με sha256 όπως τα GLB.

Έξοδος (ορίζεται ΜΙΑ φορά, στα σχήματα `sxhmata/dedomena_3d_*.schema.json`):
  dedomena_3d_<όροφος>.json   ιδιότητες (Pset / Qto) και έγγραφα ανά GlobalId· ίδια κλειδιά ορόφων με τα GLB (0…6, st)
  dedomena_3d_index.json      πηγή (md5 / sha256 του IFC), όροφοι με bytes / sha256, κάναβος (IfcGrid), έγγραφα
                              (IfcDocumentReference / IfcDocumentInformation), βορράς (TrueNorth), γεωαναφορά, οικόπεδο

Συντεταγμένες: της σελίδας, σε μέτρα, όπως στα GLB (x = x_ifc, y = z_ifc, z = −y_ifc).
Ίδιο IFC ⇒ ίδια bytes ⇒ ίδιο sha256 (καμία ώρα εκτέλεσης μέσα στα αρχεία, σταθερή σειρά κλειδιών).
Ό,τι λείπει από το IFC βγαίνει ρητά ως κενή λίστα ή null, ποτέ ως σφάλμα.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import ifcopenshell.util.unit as uun
from jsonschema import Draft202012Validator

from . import stathmes as stathmes_m
from . import ylika as ylika_m
from .stathmes import orofos_tou as _orofos_tou

EKDOSI_SXHMATOS = 1
PROSARMOGEAS = "pagonis_bim.dedomena3d 1.0"
INDEX = "dedomena_3d_index.json"
SYNOLO = "ylika_synolo.json"
XORIS_OROFO = "xo"  # στοιχεία που δεν ανήκουν σε κανέναν όροφο (αρχείο μόνο αν υπάρχουν)
SYNTETAGMENES = "σελίδα, m: x = x_ifc · y = z_ifc · z = −y_ifc (όπως στα GLB)"
SXHMATA = {
    "orofos": "dedomena_3d_orofos.schema.json",
    "index": "dedomena_3d_index.schema.json",
    "synolo": "ylika_synolo.schema.json",
}
_APAGOREYMENOS_FAKELOS = "public"  # προδιαγραφή: τα αρχεία πηγαίνουν στη βάση, όχι στο public/


@dataclass(frozen=True)
class Apotelesma:
    """Το index και τα bytes κάθε αρχείου (όνομα → περιεχόμενο), έτοιμα για εγγραφή."""

    index: dict[str, Any]
    arxeia: dict[str, bytes]


@cache
def sxhma(eidos: str) -> dict[str, Any]:
    """Το σχήμα για «orofos» ή «index» (KeyError για άλλο όνομα)."""
    keimeno = resources.files(__package__).joinpath("sxhmata", SXHMATA[eidos]).read_text(encoding="utf-8")
    dedomena: dict[str, Any] = json.loads(keimeno)
    return dedomena


def epikyrosi(eidos: str, dedomena: object) -> list[str]:
    """Τα ευρήματα του σχήματος (κενή λίστα = έγκυρο), ταξινομημένα."""
    elegktis = Draft202012Validator(sxhma(eidos))
    return sorted(f"{e.json_path}: {e.message}" for e in elegktis.iter_errors(dedomena))


def kleidi_orofou(onoma: str | None, thesi: int) -> str:
    """Το κλειδί ορόφου των GLB: «00» → 0 … «06» → 6, «RF» → st· για άλλο όνομα, o<θέση κατά στάθμη>."""
    o = (onoma or "").strip()
    if o.upper() == "RF":
        return "st"
    if o.isascii() and o.isdigit():
        return str(int(o))
    return f"o{thesi}"


def _se_bytes(dedomena: object, *, eswoxi: int | None = None) -> bytes:
    diaxoristika = (",", ":") if eswoxi is None else None
    keimeno = json.dumps(
        dedomena, ensure_ascii=False, sort_keys=True, indent=eswoxi, separators=diaxoristika, allow_nan=False
    )
    return (keimeno + "\n").encode("utf-8")


def _str(x: float) -> float:
    """Στρογγύλευση στο μικρόμετρο, χωρίς «−0.0» (σταθερά bytes)."""
    return round(float(x), 6) + 0.0


def _timi(t: Any) -> Any:
    """Τιμή ιδιότητας σε καθαρό JSON (μη πεπερασμένος αριθμός → null, οντότητα IFC → κείμενο)."""
    if t is None or isinstance(t, (bool, int, str)):
        return t
    if isinstance(t, float):
        return t if math.isfinite(t) else None
    if isinstance(t, dict):
        return {str(k): _timi(v) for k, v in t.items()}
    if isinstance(t, (list, tuple)):
        return [_timi(x) for x in t]
    return str(t)


def _omades(el: Any, *, posotites: bool) -> dict[str, dict[str, Any]]:
    """Τα Pset (ή τα Qto) ενός στοιχείου, μαζί με όσα κληρονομεί από τον τύπο του· χωρίς το τεχνικό κλειδί «id»."""
    omades = uel.get_psets(el, psets_only=not posotites, qtos_only=posotites)
    return {
        str(onoma): {str(k): _timi(v) for k, v in idiotites.items() if k != "id"} for onoma, idiotites in omades.items()
    }


def _pedio(e: Any, *onomata: str) -> Any:
    """Το πρώτο χαρακτηριστικό που υπάρχει (τα ονόματα αλλάζουν από IFC2X3 σε IFC4)."""
    for onoma in onomata:
        timi = getattr(e, onoma, None)
        if timi is not None:
            return timi
    return None


def _eggrafo(e: Any) -> dict[str, Any]:
    eggrafo: dict[str, Any] = {
        "eidos": e.is_a(),
        "tautotita": _pedio(e, "Identification", "ItemReference", "DocumentId"),
        "onoma": _pedio(e, "Name"),
        "perigrafi": _pedio(e, "Description"),
        "topothesia": _pedio(e, "Location"),
        "skopos": _pedio(e, "Purpose"),
    }
    plires = _pedio(e, "ReferencedDocument") if e.is_a("IfcDocumentReference") else None
    eggrafo["eggrafo"] = None if plires is None else _eggrafo(plires)
    return eggrafo


def _eggrafa(f: Any) -> tuple[list[dict[str, Any]], dict[str, list[str]]]:
    """Όλα τα IfcDocumentReference και όσα IfcDocumentInformation συνδέονται άμεσα (π.χ. με το έργο)·
    μαζί, τα κλειδιά τους ανά GlobalId."""
    syndeseis: dict[int, set[str]] = {}
    ontotites: dict[int, Any] = {e.id(): e for e in f.by_type("IfcDocumentReference")}
    for sxesi in f.by_type("IfcRelAssociatesDocument"):
        e = sxesi.RelatingDocument
        ontotites[e.id()] = e
        syndeseis.setdefault(e.id(), set()).update(o.GlobalId for o in sxesi.RelatedObjects or ())
    seira = sorted(
        ontotites.values(),
        key=lambda e: (
            str(_pedio(e, "Identification", "ItemReference", "DocumentId") or ""),
            str(_pedio(e, "Name") or ""),
            str(_pedio(e, "Location") or ""),
            e.id(),
        ),
    )
    eggrafa: list[dict[str, Any]] = []
    ana_gid: dict[str, list[str]] = {}
    for i, e in enumerate(seira, start=1):
        kleidi = f"E{i:03d}"
        gids = sorted(syndeseis.get(e.id(), ()))
        eggrafa.append({"kleidi": kleidi} | _eggrafo(e) | {"stoixeia": gids})
        for gid in gids:
            ana_gid.setdefault(gid, []).append(kleidi)
    return eggrafa, ana_gid


def _selida(pinakas: Any, simeio: Sequence[float], klimaka: float) -> list[float]:
    """Σημείο του IFC (τοπικό, μονάδες αρχείου) → συντεταγμένες σελίδας σε μέτρα."""
    x, y, z = (*(float(v) for v in simeio), 0.0, 0.0)[:3]
    p = pinakas @ [x, y, z, 1.0]
    return [_str(p[0] * klimaka), _str(p[2] * klimaka), _str(-p[1] * klimaka)]


def _akra(kampyli: Any) -> tuple[Sequence[float], Sequence[float]] | None:
    """Τα δύο άκρα ενός άξονα: IfcPolyline (πρώτο / τελευταίο σημείο) ή IfcLine (σημείο + διάνυσμα)· αλλιώς None."""
    if kampyli.is_a("IfcPolyline"):
        return kampyli.Points[0].Coordinates, kampyli.Points[-1].Coordinates
    if kampyli.is_a("IfcLine"):
        arxi = (*kampyli.Pnt.Coordinates, 0.0, 0.0)[:3]
        d = (*kampyli.Dir.Orientation.DirectionRatios, 0.0, 0.0)[:3]
        n = math.sqrt(sum(v * v for v in d)) or 1.0
        return arxi, [a + v / n * kampyli.Dir.Magnitude for a, v in zip(arxi, d, strict=True)]
    return None


def _kanavos(f: Any, klimaka: float, kleidia: dict[int, str]) -> list[dict[str, Any]]:
    kanavoi: list[dict[str, Any]] = []
    for g in sorted(f.by_type("IfcGrid"), key=lambda g: g.GlobalId):
        pinakas = upl.get_local_placement(g.ObjectPlacement)
        axones: list[dict[str, Any]] = []
        for omada, lista in (("U", g.UAxes), ("V", g.VAxes), ("W", g.WAxes)):
            for axonas in lista or ():
                akra = _akra(axonas.AxisCurve)
                if akra is not None and axonas.SameSense is False:
                    akra = (akra[1], akra[0])
                axones.append(
                    {
                        "etiketa": axonas.AxisTag,
                        "omada": omada,
                        "kampyli": axonas.AxisCurve.is_a(),
                        "arxi": None if akra is None else _selida(pinakas, akra[0], klimaka),
                        "telos": None if akra is None else _selida(pinakas, akra[1], klimaka),
                    }
                )
        orofos = _orofos_tou(g)
        kanavoi.append(
            {
                "global_id": g.GlobalId,
                "onoma": g.Name,
                "orofos": None if orofos is None else kleidia[orofos.id()],
                "axones": axones,
            }
        )
    return kanavoi


def geoanafora_ifc(f: Any) -> dict[str, Any] | None:
    """IfcMapConversion (IFC4 και μετά): θέση και στροφή του μοντέλου στο σύστημα του χάρτη."""
    metatropes = f.by_type("IfcMapConversion") if f.schema != "IFC2X3" else []
    if not metatropes:
        return None
    m = metatropes[0]
    tetmimeni = 1.0 if m.XAxisAbscissa is None else float(m.XAxisAbscissa)
    tetagmeni = 0.0 if m.XAxisOrdinate is None else float(m.XAxisOrdinate)
    return {
        "crs": m.TargetCRS.Name,
        "anatolika": float(m.Eastings),
        "voreia": float(m.Northings),
        "ypsometro": float(m.OrthogonalHeight),
        "x_tetmimeni": tetmimeni,
        "x_tetagmeni": tetagmeni,
        "klimaka": None if m.Scale is None else float(m.Scale),
        "strofi_moires": _str(math.degrees(math.atan2(tetagmeni, tetmimeni))),
    }


def _true_north(f: Any) -> list[float] | None:
    """Το TrueNorth του πλαισίου «Model» (αλλιώς του πρώτου πλαισίου που το έχει), ως (x, y) του IFC. Διάνυσμα
    μηδενικού μήκους λογίζεται σαν να λείπει (#555, IfcDirection.MagnitudeGreaterZero): συνεχίζει στο επόμενο
    πλαίσιο που το έχει."""
    plaisia = [
        p for p in f.by_type("IfcGeometricRepresentationContext", include_subtypes=False) if p.TrueNorth is not None
    ]
    plaisia.sort(key=lambda p: (p.ContextType != "Model", p.id()))
    for p in plaisia:
        x, y = (*p.TrueNorth.DirectionRatios, 0.0)[:2]
        if x or y:
            return [float(x), float(y)]
    return None


def voras(f: Any, geoanafora: dict[str, Any] | None) -> dict[str, Any]:
    """Ο βορράς στο επίπεδο της κάτοψης. Πηγή, με σειρά: TrueNorth · IfcMapConversion (βορράς ΚΑΝΑΒΟΥ του χάρτη, χωρίς
    τη σύγκλιση των μεσημβρινών) · άξονας +Y του IFC (η προεπιλογή του προτύπου όταν δεν δίνεται τίποτα)."""
    true_north = _true_north(f)
    if true_north is not None:
        pigi, (x, y) = "TrueNorth", true_north
    elif geoanafora is not None:
        # ο άξονας X του μοντέλου έχει κατεύθυνση (τετμημένη, τεταγμένη) στον χάρτη ⇒ ο βορράς του χάρτη στο μοντέλο:
        pigi, x, y = "MapConversion", geoanafora["x_tetagmeni"], geoanafora["x_tetmimeni"]
    else:
        pigi, x, y = "axonas_Y", 0.0, 1.0
    metro = math.hypot(x, y) or 1.0
    x, y = x / metro, y / metro
    return {
        "pigi": pigi,
        "true_north": true_north,
        "dianysma_ifc": [_str(x), _str(y)],
        "dianysma_selidas": [_str(x), _str(-y)],  # (x, z) της σελίδας
        "gonia_moires": _str(math.degrees(math.atan2(-x, y))),  # από τον +Y του IFC, θετική αριστερόστροφα
    }


def _moires(gonia: Sequence[int] | None) -> float | None:
    """IfcCompoundPlaneAngleMeasure (μοίρες, λεπτά, δεύτερα, εκατομμυριοστά του δευτέρου) → δεκαδικές μοίρες."""
    if not gonia:
        return None
    moires, lepta, deftera, ekat = (*gonia, 0, 0, 0)[:4]
    return round(moires + lepta / 60 + deftera / 3600 + ekat / 3.6e9, 9)


def _oikopedo(f: Any, klimaka: float) -> dict[str, Any] | None:
    oikopeda = sorted(f.by_type("IfcSite"), key=lambda s: s.GlobalId)
    if not oikopeda:
        return None
    s = oikopeda[0]
    return {
        "global_id": s.GlobalId,
        "onoma": s.Name,
        "ref_elevation_m": None if s.RefElevation is None else _str(s.RefElevation * klimaka),
        "geo_platos": _moires(s.RefLatitude),
        "geo_mikos": _moires(s.RefLongitude),
    }


def _monada(f: Any, eidos: str) -> str | None:
    monada = uun.get_project_unit(f, eidos)
    if monada is None:
        return None
    return f"{getattr(monada, 'Prefix', None) or ''}{monada.Name}"


def _orofoi(f: Any, klimaka: float) -> list[dict[str, Any]]:
    """Οι όροφοι κατά στάθμη, με το κλειδί των GLB (ValueError αν δύο όροφοι παίρνουν το ίδιο κλειδί)."""
    seira = sorted(f.by_type("IfcBuildingStorey"), key=lambda o: (upl.get_storey_elevation(o), o.GlobalId))
    orofoi = [
        {
            "id": kleidi_orofou(o.Name, thesi),
            "onoma": o.Name,
            "perigrafi": o.LongName,
            "global_id": o.GlobalId,
            "stathmi_m": _str(upl.get_storey_elevation(o) * klimaka),
            "_step": o.id(),
        }
        for thesi, o in enumerate(seira)
    ]
    kleidia = [o["id"] for o in orofoi]
    dipla = sorted({k for k in kleidia if kleidia.count(k) > 1})
    if dipla:
        raise ValueError(f"όροφοι με το ίδιο κλειδί: {dipla}")
    return orofoi


def _md(arxeio: Path, algorithmos: str) -> str:
    h = hashlib.new(algorithmos)
    with arxeio.open("rb") as roi:
        for kommati in iter(lambda: roi.read(1 << 20), b""):
            h.update(kommati)
    return h.hexdigest()


def _stoixeia(f: Any) -> Iterable[Any]:
    yield from f.by_type("IfcElement")
    yield from f.by_type("IfcSpace")


def exagogi(ifc: Path, anatheorisi: str | None = None) -> Apotelesma:
    """Διαβάζει το IFC και ετοιμάζει index + ένα αρχείο ανά όροφο. Τίποτα δεν γράφεται εδώ."""
    ifc = Path(ifc)
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    f = ifcopenshell.open(str(ifc))
    klimaka = float(uun.calculate_unit_scale(f))
    md5 = _md(ifc, "md5")
    orofoi = _orofoi(f, klimaka)
    kleidia = {o.pop("_step"): o["id"] for o in orofoi}
    eggrafa, eggrafa_ana_gid = _eggrafa(f)

    ana_orofo: dict[str, dict[str, Any]] = {o["id"]: {} for o in orofoi}
    stoixeia = list(_stoixeia(f))
    kl_posotiton = ylika_m.klimakes(f)
    geometries = ylika_m.geometries(f, [e for e in stoixeia if ylika_m.klasi_qto(e) is not None])
    anafores_ylikon: list[str] = []
    ola: dict[str, dict[str, Any]] = {}
    for el in stoixeia:
        orofos = _orofos_tou(el)
        kleidi = XORIS_OROFO if orofos is None else kleidia[orofos.id()]
        yliko, posotites, taxinomisi, anafores = ylika_m.stoixeio(el, geometries.get(el.id()), klimaka, kl_posotiton)
        anafores_ylikon += anafores
        ana_orofo.setdefault(kleidi, {})[el.GlobalId] = {
            "klasi": el.is_a(),
            "onoma": el.Name,
            "typos": uel.get_predefined_type(el),
            "psets": _omades(el, posotites=False),
            "qtos": _omades(el, posotites=True),
            "eggrafa": eggrafa_ana_gid.get(el.GlobalId, []),
            "ylika": yliko,
            "posotites": posotites,
            "taxinomisi": taxinomisi,
        }
        ola[el.GlobalId] = ana_orofo[kleidi][el.GlobalId]
    if XORIS_OROFO in ana_orofo:
        orofoi.append({"id": XORIS_OROFO, "onoma": None, "perigrafi": None, "global_id": None, "stathmi_m": None})

    arxeia: dict[str, bytes] = {}
    for o in orofoi:
        onoma = f"dedomena_3d_{o['id']}.json"
        periexomeno = _se_bytes(
            {
                "ekdosi_sxhmatos": EKDOSI_SXHMATOS,
                "ekdosi_ylikon": ylika_m.SEMVER,
                "pigi_ifc_md5": md5,
                "orofos": dict(o),
                "stoixeia": ana_orofo[o["id"]],
            }
        )
        arxeia[onoma] = periexomeno
        o |= {
            "arxeio": onoma,
            "stoixeia": len(ana_orofo[o["id"]]),
            "bytes": len(periexomeno),
            "sha256": hashlib.sha256(periexomeno).hexdigest(),
        }

    synolo_keimeno = _se_bytes(
        {
            "ekdosi_sxhmatos": EKDOSI_SXHMATOS,
            "ekdosi_ylikon": ylika_m.SEMVER,
            "pigi_ifc_md5": md5,
            "monades": "SI: m, m2, m3, kg",
        }
        | ylika_m.synolo(ola),
        eswoxi=1,
    )
    arxeia[SYNOLO] = synolo_keimeno

    geoanafora = geoanafora_ifc(f)
    index: dict[str, Any] = {
        "ekdosi_sxhmatos": EKDOSI_SXHMATOS,
        "pigi_ifc": {
            "arxeio": ifc.name,
            "anatheorisi": anatheorisi,
            "md5": md5,
            "sha256": _md(ifc, "sha256"),
            "bytes": ifc.stat().st_size,
            "schema": f.schema_identifier,
            "prosarmogeas": PROSARMOGEAS,
        },
        "syntetagmenes": SYNTETAGMENES,
        "monades": {
            "mikos_se_m": klimaka,
            "mikos": _monada(f, "LENGTHUNIT"),
            "emvado": _monada(f, "AREAUNIT"),
            "ogkos": _monada(f, "VOLUMEUNIT"),
        },
        "voras": voras(f, geoanafora),
        "geoanafora": geoanafora,
        "oikopedo": _oikopedo(f, klimaka),
        "kanavos": _kanavos(f, klimaka, kleidia),
        "eggrafa": eggrafa,
        "orofoi": orofoi,
        "stathmes": stathmes_m.stathmes(f),
        "ekdosi_ylikon": ylika_m.SEMVER,
        "ylika_synolo": {
            "arxeio": SYNOLO,
            "bytes": len(synolo_keimeno),
            "sha256": hashlib.sha256(synolo_keimeno).hexdigest(),
        },
        "anafores_ylikon": sorted(anafores_ylikon),
    }
    arxeia[INDEX] = _se_bytes(index, eswoxi=1)

    evrimata = [f"{INDEX} · {e}" for e in epikyrosi("index", index)]
    evrimata += [f"{SYNOLO} · {e}" for e in epikyrosi("synolo", json.loads(arxeia[SYNOLO]))]
    for onoma, periexomeno in arxeia.items():
        if onoma not in (INDEX, SYNOLO):
            evrimata += [f"{onoma} · {e}" for e in epikyrosi("orofos", json.loads(periexomeno))]
    if evrimata:
        raise ValueError("η έξοδος δεν ταιριάζει με το σχήμα: " + " | ".join(evrimata[:10]))
    return Apotelesma(index=index, arxeia=arxeia)


def grapse(apotelesma: Apotelesma, fakelos: Path) -> list[Path]:
    """Γράφει τα αρχεία (το index τελευταίο). Αρνείται φάκελο «public»: τα δεδομένα πηγαίνουν στη βάση."""
    fakelos = Path(fakelos).resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in fakelos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {fakelos}")
    fakelos.mkdir(parents=True, exist_ok=True)
    grammena: list[Path] = []
    for onoma in [*sorted(o for o in apotelesma.arxeia if o != INDEX), INDEX]:
        (fakelos / onoma).write_bytes(apotelesma.arxeia[onoma])
        grammena.append(fakelos / onoma)
    return grammena
