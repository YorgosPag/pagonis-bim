"""ΤΟΜ-02.1: τομή IFC σε DXF — γεωμετρία από το ifcopenshell.geom (συντεταγμένες κόσμου, αφαίρεση ανοιγμάτων),
τομή τριγώνων με numpy, κλειστά πολύγωνα με shapely, layers Κ-036, γέμισμα από την κατηγορία υλικού, στάθμες ορόφων.
ΤΟΜ-02.2: ό,τι φαίνεται πίσω από την τομή, μέσα στο βάθος, με αφαίρεση κρυμμένων γραμμών (`piso`, A-SECT-MBND).

Έξοδος (σχήμα `sxhmata/tomi_apotelesma.schema.json`): tomi_<όνομα>.dxf · .svg · .json · .json.sha256.
Ίδιο IFC + ίδιος ορισμός ⇒ ίδια bytes (σταθερή σειρά, καμία ώρα εκτέλεσης).
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from collections.abc import Callable
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.geom
import numpy as np
from jsonschema import Draft202012Validator

from ..dedomena3d.stathmes import mideniki_stathmi, orofoi_kosmou
from ..plegma import plegmata as plegmata_ifc
from . import etiketes_koufomaton as ek
from . import geometria as geo
from . import kanavos as kn
from . import pinakas as pk
from . import piso
from .diastaseis import APOSTASI_APO_SXEDIO_MM, katheti_alysida, titlos
from .ekdosi import NARROW, Zichnos, dxf_bytes, pachos, svg_bytes
from .orismos import Orismos, pigi_bytes, se_bytes

EKDOSI_SXHMATOS = 2
PROSARMOGEAS = "pagonis_bim.tomi 2.0"
SXHMA = "tomi_apotelesma.schema.json"
LAYER_STAXMIS = "A-ANNO-ELEV"
APOSTASI_TITLOU_MM = 12.0  # κάτω από το σχέδιο· χωρίς πηγή (πρακτική γραφείων)
LAYER_AGNOSTOU = "A-ANNO-UNKN-"
_APAGOREYMENOS_FAKELOS = "public"
ANATHEORISI_PROEPILOGI = "P01"
KATASTASI = "S0"  # ISO 19650: εργασίας· αλλάζει μόνο με έγκριση του Γιώργου (όχι από αυτή την εντολή)
_ANATHEORISI = re.compile(r"P[0-9]{2}")


@cache
def sxhma() -> dict[str, Any]:
    keimeno = resources.files(__package__).joinpath("sxhmata", SXHMA).read_text(encoding="utf-8")
    dedomena: dict[str, Any] = json.loads(keimeno)
    return dedomena


def epikyrosi(dedomena: object) -> list[str]:
    return sorted(f"{e.json_path}: {e.message}" for e in Draft202012Validator(sxhma()).iter_errors(dedomena))


class Apotelesma:
    """Τα δεδομένα και τα bytes των τεσσάρων αρχείων, έτοιμα για εγγραφή."""

    def __init__(self, onoma: str, dedomena: dict[str, Any], dxf: bytes, svg: bytes) -> None:
        self.onoma = onoma
        self.dedomena = dedomena
        self.dxf = dxf
        self.svg = svg
        self.json = se_bytes(dedomena)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.json).hexdigest()

    @property
    def basi(self) -> str:
        return f"tomi_{_ekatharisi(self.onoma)}"


def _ekatharisi(onoma: str) -> str:
    return "".join(c if c.isalnum() or c in "-_" else "_" for c in onoma) or "tomi"


def _kimeno_staxmis(sxetiko: float) -> str:
    if abs(sxetiko) < 0.005:
        return "±0,00"
    return f"{sxetiko:+.2f}".replace(".", ",")


def _staxmes(f: Any, ymin: float, ymax: float) -> list[tuple[Any, float]]:
    orofoi = orofoi_kosmou(f)
    return [t for t in orofoi if ymin - 1e-6 <= t[1] <= ymax + 1e-6] if orofoi else []


def _pigi_ifc(ifc: Path) -> dict[str, Any]:
    return pigi_bytes(ifc.read_bytes(), ifc.name)


def tome(
    ifc: Path,
    orismos: Orismos,
    pigi_orismou: dict[str, Any] | None = None,
    anatheorisi: str = ANATHEORISI_PROEPILOGI,
    *,
    simeioseis: Callable[[Zichnos], None] | None = None,
    plaisio: bool = True,
    etiketes: ek.Parametroi | None = None,
) -> Apotelesma:
    """Κάνει την τομή. FileNotFoundError / ValueError για λάθη εισόδου.

    `simeioseis`: προσθέτει διαστάσεις / κείμενα / γραμμές στο σχέδιο πριν από την έξοδο (π.χ. αναπτύγματα ΣΧΕ-01).
    `plaisio`: τίτλος «ΤΟΜΗ <όνομα> · 1:<κλίμακα>», κατακόρυφη αλυσίδα διαστάσεων ανάμεσα στις στάθμες (ISO 129-1) και
    κάναβος από το `IfcGrid` (ΤΟΜ-02.3)· τα αναπτύγματα το κλείνουν γιατί βάζουν δικές τους διαστάσεις.
    `etiketes`: θέση, απόσταση και ύψος κειμένου των ετικετών κουφωμάτων (προεπιλογή `Parametroi()`).
    """
    etiketes = etiketes or ek.Parametroi()
    pachos(NARROW, orismos.klimaka)  # κλίμακα χωρίς πάχη γραμμών ⇒ ValueError πριν από κάθε δουλειά
    if not _ANATHEORISI.fullmatch(anatheorisi):
        raise ValueError(f"αναθεώρηση «{anatheorisi}»: δεκτή μόνο P01 … P99 (κατάσταση {KATASTASI}, ISO 19650)")
    ifc = Path(ifc)
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    try:
        f = ifcopenshell.open(str(ifc))
    except (RuntimeError, ifcopenshell.Error) as ex:
        raise ValueError(f"το IFC δεν διαβάζεται: {ifc} ({ex})") from ex

    n = orismos.direction
    loc = orismos.location
    plithos_montelou: Counter[str] = Counter()
    paraleipseis: dict[str, dict[str, Any]] = {}
    agnosta_montelo: Counter[str] = Counter()
    stoixeia_proc: list[Any] = []
    taxinomiseis: dict[int, pk.Katigoria] = {}
    stoixeia_ifc: list[Any] = sorted(
        (x for x in f.by_type("IfcElement") if not x.is_a("IfcFeatureElement")),
        key=lambda x: x.GlobalId,
    )
    for e in stoixeia_ifc:
        k = pk.taxinomisi(e)
        taxinomiseis[e.id()] = k
        if k.paraleipsi is not None:
            d = paraleipseis.setdefault(e.is_a(), {"plithos": 0, "aitia": k.paraleipsi})
            d["plithos"] += 1
        elif k.agnosto is not None:
            agnosta_montelo[k.agnosto] += 1
        plithos_montelou[e.is_a()] += 1
        if k.paraleipsi is None and e.Representation is not None:
            stoixeia_proc.append(e)

    rows: dict[str, tuple[Any, Any, np.ndarray[Any, Any]]] = {}
    epestrafisan: set[str] = set()
    for step_id, (koryfes, trigona) in plegmata_ifc(f, stoixeia_proc, kai_kena=True).items():
        el: Any = f.by_id(step_id)
        epestrafisan.add(el.GlobalId)
        if len(koryfes) and len(trigona):
            tm = geo.tmimata_tomis(koryfes, trigona, loc, n)
            g = geo.polygona_apo_tmimata(tm)
            if g is not None:
                g2 = geo.kopi_oriou(g, orismos.oria)
                if g2 is not None:
                    rows[el.GlobalId] = (el, g2, koryfes)

    xoris_geometria = len({s.GlobalId for s in stoixeia_proc} - epestrafisan)
    z = Zichnos(klimaka=orismos.klimaka)
    stoixeia: dict[str, dict[str, Any]] = {}
    elleipei_isexternal = 0
    agnosta_tememena: Counter[str] = Counter()
    xoris_ylika: Counter[str] = Counter()
    for guid in sorted(rows):
        e, g, koryfes = rows[guid]
        k = taxinomiseis[e.id()]
        layer = k.layer
        if k.agnosto is not None:
            layer = LAYER_AGNOSTOU + k.agnosto
            agnosta_tememena[k.agnosto] += 1
        elif layer == pk.TOIXOS:
            layer, elleipei = pk.ekfrasi_toixou(e, geo.pachos_kataskevis(koryfes))
            elleipei_isexternal += int(elleipei)
        elif layer == pk.MONOSI:
            if pk.einai_monosi(e):
                layer = "A-WALL-INSL"
            else:
                layer = LAYER_AGNOSTOU + e.is_a()
                agnosta_tememena[e.is_a()] += 1
                agnosta_montelo[e.is_a()] += 0
        assert layer is not None
        eidos = pk.GEMISMA_XORIS
        if k.agnosto is None and pk.thelei_gemisma(layer):
            eidos = pk.gemisma(e)
            if eidos == pk.GEMISMA_AGNOSTO:
                xoris_ylika[e.is_a()] += 1
        emvado = 0.0
        for p in geo.polygona(g):
            z.grammes.append((layer, guid, p))
            emvado += p.area
            lg = pk.layer_gemismatos(layer, eidos)
            if lg is not None:
                z.gemismata.append((lg, guid, p, eidos))
        stoixeia[guid] = {
            "klasi": e.is_a(),
            "onoma": e.Name,
            "layer": layer,
            "gemisma": eidos,
            "emvado_tomis_m2": round(emvado, 6),
        }

    akmes = piso.grammes_piso(f, stoixeia_proc, loc, n, orismos.vathos, [p for _l, _g, p in z.grammes], orismos.oria)
    z.akmes.extend((piso.LAYER, g) for g in akmes)

    staxmes_dedomena: list[dict[str, Any]] = []
    plaisio_dedomena: dict[str, Any] | None = None
    anafores_kanavou: list[dict[str, Any]] = []
    if z.grammes:
        bs = [p.bounds for _, _, p in z.grammes]
        ymin, ymax = min(b[1] for b in bs), max(b[3] for b in bs)
        xmin = min(b[0] for b in bs)
        miden = mideniki_stathmi(f)
        for o, y in _staxmes(f, ymin, ymax):
            keimeno = _kimeno_staxmis(y - miden)
            z.sumvola.append((LAYER_STAXMIS, xmin - 1.0, y))
            z.keimena.append((LAYER_STAXMIS, xmin - 0.8, y + 0.05, keimeno))
            staxmes_dedomena.append(
                {"onoma": o.Name, "ypsometro_m": round(y, 6), "sxetiko_m": round(y - miden, 6), "keimeno": keimeno}
            )
        if plaisio:
            xmax = max(b[2] for b in bs)
            ypsometra = [d["ypsometro_m"] for d in staxmes_dedomena]
            alysida = katheti_alysida(z, round(xmax + APOSTASI_APO_SXEDIO_MM / 1000 * orismos.klimaka, 6), ypsometra)
            keimeno_titlou = titlos(z, orismos.onoma, xmin, ymin - APOSTASI_TITLOU_MM / 1000 * orismos.klimaka)
            axones, plithos_kanavon, agnostoi = kn.axones_kosmou(f)
            tomes = kn.tomes_kanavou(axones, loc, n, orismos.oria)
            kn.sxediase(z, tomes, ymin, ymax)
            koufomata = ek.sxediase(z, ek.omadopoiisi(rows), etiketes)
            xoris_typo = sum(1 for k in koufomata if k["pigi"] != ek.PIGI_TYPOS)
            xoris_diastaseis = sum(1 for k in koufomata if k["platos_mm"] is None or k["ypsos_mm"] is None)
            if xoris_typo:
                anafores_kanavou.append(
                    {
                        "kodikos": "XORIS-TYPO-KOUFOMATOS",
                        "plithos": xoris_typo,
                        "keimeno": "Κούφωμα της τομής χωρίς IfcWindowType / IfcDoorType με όνομα: η ετικέτα "
                        "βγήκε από το Tag ή το Name του στοιχείου, ή λείπει· ο τύπος μπαίνει στο IFC (Κ-099).",
                    }
                )
            if xoris_diastaseis:
                anafores_kanavou.append(
                    {
                        "kodikos": "XORIS-DIASTASEIS-KOUFOMATOS",
                        "plithos": xoris_diastaseis,
                        "keimeno": "Κούφωμα της τομής χωρίς OverallWidth ή OverallHeight: η ετικέτα βγαίνει χωρίς "
                        "διαστάσεις· οι διαστάσεις μπαίνουν στο IFC (Κ-099).",
                    }
                )
            plaisio_dedomena = {
                "titlos": keimeno_titlou,
                **alysida,
                "kanavos": [{"etiketa": e, "x_m": x} for e, x in tomes],
                "koufomata": koufomata,
                "etiketes_koufomaton": etiketes.se_dict(),
            }
            if plithos_kanavon == 0:
                anafores_kanavou.append(
                    {
                        "kodikos": "XORIS-KANAVO",
                        "plithos": 0,
                        "keimeno": "Το μοντέλο δεν έχει IfcGrid: η τομή βγαίνει χωρίς κάναβο· ο κάναβος μπαίνει στο "
                        "IFC (Κ-099), όχι στο σχέδιο.",
                    }
                )
            elif not tomes:
                anafores_kanavou.append(
                    {
                        "kodikos": "KANAVOS-XORIS-DIASTAVROSI",
                        "plithos": len(axones),
                        "keimeno": "Κανένας άξονας του IfcGrid δεν διασταυρώνει το επίπεδο της τομής.",
                    }
                )
            for etiketa in kn.etiketes_se_diafores_theseis(tomes):
                anafores_kanavou.append(
                    {
                        "kodikos": "KANAVOS-ETIKETA-DIAFORETIKI-THESI",
                        "plithos": sum(1 for e, _ in tomes if e == etiketa),
                        "keimeno": f"Η ετικέτα «{etiketa}» του IfcGrid βρίσκεται σε πάνω από μία θέσεις.",
                    }
                )
            if agnostoi:
                anafores_kanavou.append(
                    {
                        "kodikos": "KANAVOS-AXONAS-AGNOSTOS",
                        "plithos": agnostoi,
                        "keimeno": "Άξονες IfcGrid με καμπύλη που δεν είναι IfcPolyline / IfcLine (δεν σχεδιάζονται).",
                    }
                )

    if simeioseis is not None:
        simeioseis(z)

    anafores: list[dict[str, Any]] = []
    if elleipei_isexternal:
        anafores.append(
            {
                "kodikos": "ELLEIPEI-ISEXTERNAL",
                "plithos": elleipei_isexternal,
                "keimeno": "Τοίχοι χωρίς Pset_WallCommon.IsExternal: το layer βγήκε από το πάχος "
                "(≤ 0,15 μ. = A-WALL-INTR, "
                "αλλιώς A-WALL-PRTY)· ο εξωτερικός τοίχος δεν αναγνωρίζεται χωρίς IsExternal.",
            }
        )
    if xoris_ylika:
        anafores.append(
            {
                "kodikos": "AGNOSTO-YLIKO",
                "plithos": sum(xoris_ylika.values()),
                "keimeno": "Στοιχεία που θέλουν γέμισμα αλλά το υλικό τους (Category) λείπει ή δεν είναι στον πίνακα: "
                + ", ".join(f"{k} ×{v}" for k, v in sorted(xoris_ylika.items())),
            }
        )
    if xoris_geometria:
        anafores.append(
            {
                "kodikos": "XORIS-GEOMETRIA",
                "plithos": xoris_geometria,
                "keimeno": (
                    "Στοιχεία με αναπαράσταση από την οποία το ifcopenshell δεν έδωσε γεωμετρία (δεν σχεδιάζονται)."
                ),
            }
        )
    anafores.extend(anafores_kanavou)
    anafores.append(
        {
            "kodikos": "A-FLOR-BALC",
            "plithos": 0,
            "keimeno": "Το A-FLOR-BALC δεν έχει πηγή στο IFC 4.3: δεν δημιουργείται (δεν υπάρχει αντίστοιχη κλάση).",
        }
    )

    layers: dict[str, dict[str, int]] = {}
    for layer, _g, _p in z.grammes:
        layers.setdefault(layer, {"grammes": 0, "gemismata": 0, "keimena": 0})["grammes"] += 1
    for layer, _g, _p, _e in z.gemismata:
        layers.setdefault(layer, {"grammes": 0, "gemismata": 0, "keimena": 0})["gemismata"] += 1
    for layer, _x, _y, _t in z.keimena:
        layers.setdefault(layer, {"grammes": 0, "gemismata": 0, "keimena": 0})["keimena"] += 1
    for layer, _a in z.akmes:
        layers.setdefault(layer, {"grammes": 0, "gemismata": 0, "keimena": 0})["grammes"] += 1
    agnosta = {
        k: {"sto_montelo": agnosta_montelo[k], "tememena": agnosta_tememena.get(k, 0)} for k in sorted(agnosta_montelo)
    }

    dxf = dxf_bytes(z)
    svg = svg_bytes(z, f"Τομή {orismos.onoma}")
    basi = f"tomi_{_ekatharisi(orismos.onoma)}"
    dedomena: dict[str, Any] = {
        "ekdosi_sxhmatos": EKDOSI_SXHMATOS,
        "prosarmogeas": PROSARMOGEAS,
        "pigi_ifc": _pigi_ifc(ifc),
        "pigi_orismou": pigi_orismou or pigi_bytes(orismos.bytes(), None),
        "orismos": orismos.se_dict(),
        "katastasi": {"kodikos": KATASTASI, "anatheorisi": anatheorisi},
        "piso": {
            "layer": piso.LAYER,
            "vathos_m": orismos.vathos,
            "grammes": len(akmes),
            "mikos_m": round(sum(g.length for g in akmes), 6),
        },
        "exodos": {
            "dxf": {"onoma": basi + ".dxf", "bytes": len(dxf), "sha256": hashlib.sha256(dxf).hexdigest()},
            "svg": {"onoma": basi + ".svg", "bytes": len(svg), "sha256": hashlib.sha256(svg).hexdigest()},
        },
        "layers": {k: layers[k] for k in sorted(layers)},
        "stoixeia": stoixeia,
        "staxmes": staxmes_dedomena,
        "agnosta": agnosta,
        "paraleipseis": {k: paraleipseis[k] for k in sorted(paraleipseis)},
        "anafores": anafores,
    }
    if plaisio_dedomena is not None:
        dedomena["plaisio"] = plaisio_dedomena
    evrimata = epikyrosi(dedomena)
    if evrimata:
        raise ValueError("το αποτέλεσμα δεν ταιριάζει στο σχήμα: " + "; ".join(evrimata[:5]))
    return Apotelesma(orismos.onoma, dedomena, dxf, svg)


def grapse(ap: Apotelesma, fakelos: Path) -> list[Path]:
    """Γράφει DXF, SVG, JSON και .sha256 (τελευταίο). Αρνείται φάκελο «public»."""
    fakelos = Path(fakelos).resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in fakelos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {fakelos}")
    fakelos.mkdir(parents=True, exist_ok=True)
    arxeio_json = fakelos / f"{ap.basi}.json"
    grammena = [fakelos / f"{ap.basi}.dxf", fakelos / f"{ap.basi}.svg", arxeio_json]
    grammena[0].write_bytes(ap.dxf)
    grammena[1].write_bytes(ap.svg)
    arxeio_json.write_bytes(ap.json)
    sha = fakelos / f"{ap.basi}.json.sha256"
    sha.write_bytes(f"{ap.sha256}  {arxeio_json.name}\n".encode("ascii"))
    return [*grammena, sha]
