"""ΚΟΥΖ-01 μέρος 1 (#530): οι κουζίνες της προμελέτης (σκέτες γραμμές DXF) ως ``IfcFurniture`` σε ΝΕΟ IFC.

Το DXF και το IFC εισόδου μόνο διαβάζονται. Κάθε κομμάτι πάγκου γίνεται ένα ``IfcFurniture`` (``USERDEFINED``,
``ObjectType`` «Κουζίνα»). Η θέση και τα κομμάτια είναι αυτά του μηχανικού (``kouzina_geometria``).

Κάθε κομμάτι έχει:

- ``PGN_Meleti.Katastasi`` = ``PROTASI`` και ``Proelefsi`` = ``PROMELETI``,
- ``Pigi`` με το όνομα και το sha256 του DXF,
- χώρο (το ``IfcSpace`` του ορόφου που περιέχει το κέντρο της κουζίνας) και σταθερό GlobalId.

Ο ρόλος (νεροχύτης, εστίες …) γράφεται μόνο ως πρόταση με τον κανόνα της, αλλιώς «ΑΓΝΩΣΤΟ — προς έλεγχο».
Η αναφορά είναι ανά διαμέρισμα (``IfcZone`` ακινήτου) και βάζει «προσοχή» όπου δεν αναγνωρίστηκε κουζίνα.
"""

from __future__ import annotations

import fnmatch
import json
from collections import defaultdict
from dataclasses import dataclass
from importlib import resources
from itertools import pairwise
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.util.unit as uun
from ezdxf.entities.circle import Circle
from ezdxf.entities.line import Line
from ezdxf.entities.lwpolyline import LWPolyline
from ezdxf.entities.mtext import MText
from ezdxf.entities.text import Text
from ezdxf.filemanagement import readfile
from ezdxf.lldxf.const import DXFError
from jsonschema import Draft202012Validator
from shapely import Point, unary_union

from ..emvada.exagogi import zoni_idioktisias
from .ektelesi import (
    PROTASI,
    PSET,
    _epilogi_orofou,
    _guid,
    _kato,
    _monada,
    _orofoi,
    _sha,
    _statheres_sxeseis,
    _stereo,
    _sxhma_ifc,
    _topothetisi,
)
from .kouzina_geometria import Kouzina, Parametroi, anagnorisi

PROSARMOGEAS = "pagonis_bim.epipla.kouzina 1.0"
EKDOSI_SXHMATOS = 1
SXHMA = "kouzines.schema.json"
OBJECT_TYPE = "Κουζίνα"
PROELEFSI = "PROMELETI"
AGNOSTO = "ΑΓΝΩΣΤΟ — προς έλεγχο"

ONOMATA_KATALOGOU: dict[str, str] = {
    "ΝΕΡΟΧΥΤΗΣ": "ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ",
    "ΕΣΤΙΕΣ": "ΚΟΥΖ_ΕΣΤΙΕΣ_ΦΟΥΡΝΟΣ",
    "ΦΟΥΡΝΟΣ": "ΚΟΥΖ_ΕΣΤΙΕΣ_ΦΟΥΡΝΟΣ",
    "ΠΛΥΝΤΗΡΙΟ": "ΚΟΥΖ_ΠΛΥΝΤΗΡΙΟ_ΠΙΑΤΩΝ",
    "ΨΥΓΕΙΟ": "ΨΥΓΕΙΟ",
}
"""Ρόλος → όνομα του καταλόγου (``kanones_domation.json``, typoi.ΚΟΥΖΙΝΑ.stasi), ώστε ο έλεγχος κουζίνας (#538) να
αναγνωρίζει το κομμάτι από το όνομα (πρόθεμα ``ΚΟΥΖ_`` / ``ΨΥΓΕΙΟ``) και να μη βάζει δεύτερη αυτόματη κουζίνα."""
ONOMA_GONIAS = "ΚΟΥΖ_ΠΑΓΚΟΣ_ΓΩΝΙΑΣ"
"""Το γωνιακό κομμάτι της διάταξης Γ (``onoma_gwnias`` του καταλόγου)."""
ONOMA_AGNOSTOU = "ΚΟΥΖ_ΑΓΝΩΣΤΟ"
"""Κομμάτι χωρίς ρόλο: κρατά το πρόθεμα ``ΚΟΥΖ_`` για να μετρά ως κουζίνα, χωρίς κέντρο εργασίας."""


def onoma_katalogou(rolos: str | None, gonia: bool, platos_m: float) -> str:
    """Όνομα του καταλόγου με το πλάτος σε εκ. (π.χ. ``ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ_60``)."""
    vasi = ONOMATA_KATALOGOU.get(rolos or "", ONOMA_GONIAS if gonia else ONOMA_AGNOSTOU)
    return f"{vasi}_{round(platos_m * 100)}"


Tmima = tuple[tuple[float, float], tuple[float, float]]


@dataclass(frozen=True)
class Apotelesma:
    arxeio: Path
    anafora: dict[str, Any]

    @property
    def periexomeno(self) -> bytes:
        return (json.dumps(self.anafora, ensure_ascii=False, indent=1) + "\n").encode("utf-8")


def sxhma() -> dict[str, Any]:
    keimeno = resources.files("pagonis_bim.epipla").joinpath("sxhmata", SXHMA).read_text(encoding="utf-8")
    d: dict[str, Any] = json.loads(keimeno)
    return d


def tairiazei(layer: str, protypa: tuple[str, ...]) -> bool:
    """Όνομα layer ⇔ λίστα προτύπων (χωρίς διάκριση πεζών· ``*`` / ``?`` όπως στο fnmatch)."""
    lu = layer.upper()
    return any(fnmatch.fnmatchcase(lu, p.upper()) for p in protypa)


def _tmimata(msp: Any, protypa: tuple[str, ...], k: float) -> list[Tmima]:
    out: list[Tmima] = []
    for e in msp:
        if not tairiazei(str(e.dxf.get("layer", "0")), protypa):
            continue
        if isinstance(e, Line):
            a, b = e.dxf.start, e.dxf.end
            out.append(((a.x * k, a.y * k), (b.x * k, b.y * k)))
        elif isinstance(e, LWPolyline):
            pts = [(float(p[0]) * k, float(p[1]) * k) for p in e.get_points("xy")]
            if e.closed and len(pts) > 2:
                pts.append(pts[0])
            out.extend(pairwise(pts))
    return out


def _keimena(msp: Any, k: float) -> list[tuple[tuple[float, float], str]]:
    out: list[tuple[tuple[float, float], str]] = []
    for e in msp:
        if isinstance(e, Text):
            p = e.dxf.insert
            out.append(((p.x * k, p.y * k), str(e.dxf.text)))
        elif isinstance(e, MText):
            p = e.dxf.insert
            out.append(((p.x * k, p.y * k), str(e.plain_text())))
    return out


def _kykloi(msp: Any, protypa: tuple[str, ...], k: float) -> list[tuple[float, float]]:
    return [
        (e.dxf.center.x * k, e.dxf.center.y * k)
        for e in msp
        if isinstance(e, Circle) and tairiazei(str(e.dxf.layer), protypa)
    ]


def _akinita(xoros: Any) -> list[str]:
    return sorted(
        {
            str(r.RelatingGroup.Name)
            for r in getattr(xoros, "HasAssignments", ()) or ()
            if r.is_a("IfcRelAssignsToGroup")
            and r.RelatingGroup.is_a("IfcZone")
            and r.RelatingGroup.Name
            and zoni_idioktisias(r.RelatingGroup)
        }
    )


def kouzines(
    dxf: Path,
    eisodos: Path,
    fakelos: Path,
    *,
    orofos: str | None = None,
    monada_dxf: str | None = None,
    p: Parametroi | None = None,
) -> Apotelesma:
    """Διαβάζει DXF και IFC (μόνο ανάγνωση) και γράφει ΝΕΟ IFC ``<stem>_kouzines.ifc`` στον φάκελο εξόδου."""
    p = p or Parametroi()
    dxf, eisodos, fakelos = Path(dxf), Path(eisodos), Path(fakelos)
    for arxeio in (dxf, eisodos):
        if not arxeio.is_file():
            raise FileNotFoundError(f"δεν υπάρχει το αρχείο: {arxeio}")
    if any(meros.lower() == "public" for meros in fakelos.resolve().parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «public»: {fakelos}")
    exodos = fakelos / f"{eisodos.stem}_kouzines.ifc"
    if exodos.resolve() == eisodos.resolve():
        raise ValueError("η έξοδος πρέπει να είναι νέο αρχείο: το IFC εισόδου μόνο διαβάζεται")
    try:
        doc = readfile(str(dxf))
    except (OSError, DXFError) as e:
        raise ValueError(f"το DXF δεν διαβάζεται: {dxf} ({e})") from e
    sha_dxf = _sha(dxf)
    pigi = f"προμελέτη · {dxf.name} · sha256:{sha_dxf}"
    k_dxf = _monada(doc, monada_dxf)
    msp = doc.modelspace()
    kz_list, apokleismenes = anagnorisi(
        _tmimata(msp, p.stroseis_kouzinas, k_dxf),
        _tmimata(msp, p.stroseis_toixon, k_dxf),
        p,
        keimena=_keimena(msp, k_dxf),
        kykloi=_kykloi(msp, p.stroseis_kouzinas, k_dxf),
    )

    f = ifcopenshell.open(str(eisodos))
    n0 = max((e.id() for e in f), default=0)
    kl_m = float(uun.calculate_unit_scale(f, "LENGTHUNIT"))
    orofoi = _orofoi(f, kl_m)
    if not orofoi:
        raise ValueError("το IFC δεν έχει ορόφους (IfcBuildingStorey)")
    st, z_st = orofoi[_epilogi_orofou(orofoi, orofos)]
    ctx, kato = _sxhma_ifc(f)
    xoroi: list[tuple[Any, Any]] = []
    xoroi_ifc: list[Any] = sorted(f.by_type("IfcSpace"), key=lambda e: str(e.GlobalId))
    for sp in xoroi_ifc:
        if sp.Decomposes and sp.Decomposes[0].RelatingObject == st and (kp := _kato(sp)) is not None:
            xoroi.append((sp, kp))

    eggrafes: list[dict[str, Any]] = []
    ana_akinito: dict[str, list[str]] = defaultdict(list)
    prosoxi: list[dict[str, Any]] = []
    for ar, kz in enumerate(kz_list, start=1):
        kodikos = f"K{ar:02d}"
        cx, cy = kz.kentro
        # χώροι μέσα σε χώρους (διαμέρισμα → δωμάτια): container ο μικρότερος (το δωμάτιο), ακίνητα από όλους
        periexoun = sorted(
            ((kp.area, str(sp.GlobalId), sp) for sp, kp in xoroi if kp.buffer(1e-6).contains(Point(cx, cy))),
            key=lambda t: (t[0], t[1]),
        )
        if not periexoun:
            # το κέντρο έξω από χώρο (π.χ. σκέλος του Γ μέσα σε έρκερ που ο χώρος δεν περιέχει): ο χώρος με τη
            # μεγαλύτερη επικάλυψη με τα κομμάτια· η κουζίνα μένει ολόκληρη όπως στο σχέδιο
            ixnos = unary_union([km.polygono for km in kz.kommatia])
            koina = [(kp.intersection(ixnos).area, str(sp.GlobalId), sp) for sp, kp in xoroi]
            koina = [t for t in koina if t[0] > 1e-9]
            if koina:
                megisto = max(t[0] for t in koina)
                kp_tou = {str(sp.GlobalId): kp for sp, kp in xoroi}
                periexoun = sorted(
                    ((kp_tou[g].area, g, sp) for a, g, sp in koina if a >= megisto - 1e-9),
                    key=lambda t: (t[0], t[1]),
                )
                # και όσοι χώροι περιέχουν τον νικητή (διαμέρισμα → δωμάτιο), για το ακίνητο
                nikitis = kp_tou[periexoun[0][1]]
                periexoun += [
                    (kp.area, str(sp.GlobalId), sp)
                    for sp, kp in xoroi
                    if str(sp.GlobalId) != periexoun[0][1] and kp.buffer(1e-6).contains(nikitis.representative_point())
                ]
        xoros = periexoun[0][2] if periexoun else None
        akinita = sorted({a for _, _, sp in periexoun for a in _akinita(sp)})
        onoma_xorou = str(xoros.Name or xoros.GlobalId) if xoros is not None else None
        if xoros is None:
            prosoxi.append(
                {
                    "kodikos": "KOUZ-XORIS-XORO",
                    "kouzina": kodikos,
                    "keimeno": "η κουζίνα δεν είναι μέσα σε χώρο του IFC",
                }
            )
        elif not akinita:
            prosoxi.append(
                {
                    "kodikos": "KOUZ-XORIS-AKINITO",
                    "kouzina": kodikos,
                    "keimeno": f"ο χώρος «{onoma_xorou}» (και όσοι τον περιέχουν) δεν ανήκει σε ακίνητο",
                }
            )
        for a in akinita:
            ana_akinito[a].append(kodikos)
        kommatia = _grapse(f, ctx, kato, kz, kodikos, st, z_st, kl_m, xoros, pigi, p)
        eggrafes.append(
            {
                "kodikos": kodikos,
                "morfi": kz.morfi,
                "mikos_m": round(kz.mikos_m, 3) + 0.0,
                "xoros": onoma_xorou,
                "akinita": akinita,
                "kentro_m": [round(cx, 3) + 0.0, round(cy, 3) + 0.0],
                "kommatia": kommatia,
            }
        )

    # όλα τα ακίνητα που έχουν χώρο σε αυτόν τον όροφο
    akinita_orofou = sorted({a for sp, _ in xoroi for a in _akinita(sp)})
    diamerismata = []
    for a in akinita_orofou:
        lista = ana_akinito.get(a, [])
        d: dict[str, Any] = {"akinito": a, "kouzines": lista, "katastasi": "ok"}
        if not lista:
            d["katastasi"] = "prosoxi"
            d["keimeno"] = "δεν αναγνωρίστηκε κουζίνα στο DXF· έλεγχος με το σχέδιο"
        elif len(lista) > 1:
            d["katastasi"] = "prosoxi"
            d["keimeno"] = f"{len(lista)} κουζίνες στο ίδιο ακίνητο· έλεγχος με το σχέδιο"
        diamerismata.append(d)

    _statheres_sxeseis(f, n0, sha_dxf)
    fakelos.mkdir(parents=True, exist_ok=True)
    f.write(str(exodos))
    anafora: dict[str, Any] = {
        "ekdosi_sxhmatos": EKDOSI_SXHMATOS,
        "prosarmogeas": PROSARMOGEAS,
        "dxf": {"arxeio": dxf.name, "sha256": sha_dxf, "monada_m": k_dxf},
        "eisodos": {"arxeio": eisodos.name, "sha256": _sha(eisodos)},
        "orofos": str(st.Name or st.GlobalId),
        "parametroi": _parametroi(p),
        "kouzines": eggrafes,
        "diamerismata": diamerismata,
        "prosoxi": prosoxi,
        "pros_elegxo": [
            {"kentro_m": list(a.kentro), "mikos_m": a.mikos_m, "kommatia": a.kommatia, "logos": a.logos}
            for a in apokleismenes
        ],
        "exodos": {"arxeio": exodos.name, "sha256": _sha(exodos)},
    }
    lathi = sorted(str(e.message) for e in Draft202012Validator(sxhma()).iter_errors(anafora))
    if lathi:
        raise ValueError("η αναφορά δεν περνά το σχήμα: " + "; ".join(lathi))
    return Apotelesma(arxeio=exodos, anafora=anafora)


def _parametroi(p: Parametroi) -> dict[str, Any]:
    return {k: list(v) if isinstance(v, tuple) else v for k, v in p.__dict__.items()}


def _grapse(
    f: Any,
    ctx: Any,
    kato: Any,
    kz: Kouzina,
    kodikos: str,
    st: Any,
    z_st: float,
    kl_m: float,
    xoros: Any,
    pigi: str,
    p: Parametroi,
) -> list[dict[str, Any]]:
    out = []
    for i, km in enumerate(kz.kommatia, start=1):
        kleidi = ("kouzina", st.GlobalId, *(f"{x:.2f},{y:.2f}" for x, y in sorted(km.simeia)))
        onoma = onoma_katalogou(km.rolos, km.gonia, km.platos_m)
        el = ifcopenshell.api.root.create_entity(f, ifc_class="IfcFurniture", name=onoma, predefined_type="USERDEFINED")
        el.Description = f"Κουζίνα {kodikos} · κομμάτι {i}"
        el.GlobalId = _guid(*kleidi)
        el.ObjectType = OBJECT_TYPE
        el.ObjectPlacement = _topothetisi(f, 0.0, 0.0, z_st / kl_m)
        el.Representation = _stereo(f, ctx, kato, [(x / kl_m, y / kl_m) for x, y in km.simeia], 0.0, p.ypsos_m / kl_m)
        ifcopenshell.api.spatial.assign_container(f, products=[el], relating_structure=xoros or st)
        rolos = km.rolos or AGNOSTO
        ps = ifcopenshell.api.pset.add_pset(f, product=el, name=PSET)
        ifcopenshell.api.pset.edit_pset(
            f,
            pset=ps,
            properties={
                "Katastasi": PROTASI,
                "Proelefsi": PROELEFSI,
                "Pigi": pigi,
                "Kouzina": kodikos,
                "Morfi": kz.morfi,
                "Kommati": i,
                "Kwdikos": onoma,
                "Platos_m": km.platos_m,
                "Vathos_m": km.vathos_m,
                "Ypsos_m": p.ypsos_m,
                "Gonia": km.gonia,
                "Rolos": rolos,
                "KanonasRolou": km.kanonas_rolou or "κανένας: το σχέδιο δεν λέει τι είναι το κομμάτι",
            },
        )
        out.append(
            {
                "global_id": el.GlobalId,
                "kommati": i,
                "onoma": onoma,
                "platos_m": km.platos_m,
                "vathos_m": km.vathos_m,
                "gonia": km.gonia,
                "rolos": rolos,
                "kanonas_rolou": km.kanonas_rolou,
                "gonies_m": [[x, y] for x, y in km.simeia],
            }
        )
    return out
