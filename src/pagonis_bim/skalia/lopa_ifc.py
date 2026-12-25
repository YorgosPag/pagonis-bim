# mypy: disallow-untyped-calls=False
"""Ανακατασκευή σκάλας με λοξά σκαλιά σε ΝΕΟ IFC (pagonis-elegxoi#215, ΠΗΓΗ-01: ποτέ με το χέρι στο αρχείο).

Διαβάζει το IFC (μόνο ανάγνωση) και γράφει νέο αρχείο:

* σβήνει τα παλιά κομμάτια της σκάλας (στοιχεία με όνομα που αρχίζει από τα ``afairesi``)·
* φτιάχνει ``IfcStair`` (``HALF_WINDING_STAIR`` / ``QUARTER_WINDING_STAIR`` / ``STRAIGHT_RUN_STAIR`` από τη
  στροφή της εσωτερικής γραμμής) με ένα ``IfcStairFlight`` ``WINDER``· σε αυτό ανήκουν τα σώματα των σκαλιών
  (``IfcBuildingElementPart`` ``ΣΚΑΛΙ_<κωδ>_nn``)·
* τα τελειώματα ``ΠΑΤΗΜΑ_<κωδ>_nn`` (``IfcCovering`` ``FLOORING``) και ``ΡΙΧΤΙ_<κωδ>_nn`` (``IfcCovering``
  ``CLADDING``) μένουν στον όροφο και δένονται με το σκέλος (``IfcRelCoversBldgElements``)·
* γράφει τις τιμές που χρησιμοποιήθηκαν (ΠΑΡ-01) στο ``Pset_StairFlightCommon`` και στο ``PGH_Σκάλα``.

Σύμβαση (όπως στο μοντέλο από το C4D): η ακμή ``k`` είναι η μύτη του πατήματος. Η πρόσοψη του ρίχτι είναι
``proexoxi`` πιο μέσα, με πάχος ``paxos_richti``. Το πάτημα φτάνει ως την πίσω πλευρά του ρίχτι, και το σώμα
του σκαλιού κάθεται κάτω από το πάτημα.
"""

from __future__ import annotations

import json
import math
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.geometry
import ifcopenshell.api.material
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.util.representation
import ifcopenshell.util.shape_builder
import ifcopenshell.util.unit
import numpy as np
from shapely.geometry import LineString, Point, Polygon

from ..ifc_koina import guid_apo, sha256_arxeiou
from ..toixoi.xorismos import Apotelesma
from .kanonismos import KANONES, PIGI, Kanones
from .lopa_diadromi import Diataxi, Geometria, Lysi, lyse

PROSARMOGEAS = "pagonis_bim.skalia.lopa_ifc 1.0"
ARXEIO_ANAFORAS_PARATHEMA = ".skala.json"
APOFASI = "pagonis-elegxoi#792 (Γιώργος 25/12/2026): όσα περισσότερα σκαλιά χωράνε, πάντα μέσα στον κανονισμό"
_NS = uuid.UUID("0d6c1f0e-2f5b-4c8e-9a1e-5ca1a0215000")
_XORIS_PIGI = "χωρίς πηγή (ΠΑΡ-01): σύμβαση του μοντέλου, αλλάζει από το αρχείο ρυθμίσεων"


@dataclass(frozen=True)
class Teleioma:
    """Στρώση με πάχος (μέτρα) και υλικό (όνομα ``IfcMaterial``· βρίσκεται ή φτιάχνεται)."""

    paxos: float
    yliko: str


@dataclass(frozen=True)
class Rythmiseis:
    """Όλες οι παράμετροι της σκάλας (ΠΑΡ-01). Οι προεπιλογές είναι οι συμβάσεις του μοντέλου, χωρίς πηγή."""

    orofos: str
    onoma: str
    kodikos: str
    diataxi: Diataxi
    afairesi: tuple[str, ...] = ()
    patima: Teleioma = Teleioma(0.03, "ΛΙΘ_ΜΑΡΜΑΡΟ")
    proexoxi: float = 0.02
    richti: Teleioma = Teleioma(0.02, "ΛΙΘ_ΜΑΡΜΑΡΟ")
    soma: Teleioma = Teleioma(0.37, "ΦΕΡ_ΣΚΥΡΟΔΕΜΑ")
    paxos_dapedou_pano: float = 0.02
    piges: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for onoma, timi in (
            ("patima.paxos", self.patima.paxos),
            ("richti.paxos", self.richti.paxos),
            ("soma.paxos", self.soma.paxos),
            ("proexoxi", self.proexoxi),
            ("paxos_dapedou_pano", self.paxos_dapedou_pano),
        ):
            if timi < 0 or not math.isfinite(timi):
                raise ValueError(f"{onoma} = {timi}: θέλει μη αρνητικό αριθμό")
        if not self.kodikos or not self.onoma or not self.orofos:
            raise ValueError("θέλει orofos, onoma και kodikos")


def _teleioma(d: dict[str, Any] | None, proepilogi: Teleioma) -> Teleioma:
    if d is None:
        return proepilogi
    return Teleioma(float(d.get("paxos", proepilogi.paxos)), str(d.get("yliko", proepilogi.yliko)))


def diavase_rythmiseis(p: Path) -> Rythmiseis:
    """Το αρχείο ρυθμίσεων (JSON) του έργου· μένει έξω από το git, μαζί με τα δεδομένα του έργου."""
    r = json.loads(Path(p).read_text(encoding="utf-8"))
    di = r["diataxi"]
    diataxi = Diataxi(
        perigramma=tuple((float(x), float(y)) for x, y in di["perigramma"]),
        esoteriki=tuple((float(x), float(y)) for x, y in di["esoteriki"]),
        z_kato=float(di["z_kato"]),
        z_pano=float(di["z_pano"]),
        eutheia_akra=int(di.get("eutheia_akra", 1)),
        richtia=None if di.get("richtia") is None else int(di["richtia"]),
    )
    pro = Rythmiseis(orofos="-", onoma="-", kodikos="-", diataxi=diataxi)
    return Rythmiseis(
        orofos=str(r["orofos"]),
        onoma=str(r["onoma"]),
        kodikos=str(r["kodikos"]),
        diataxi=diataxi,
        afairesi=tuple(str(x) for x in r.get("afairesi", [])),
        patima=_teleioma(r.get("patima"), pro.patima),
        proexoxi=float(r.get("proexoxi", pro.proexoxi)),
        richti=_teleioma(r.get("richti"), pro.richti),
        soma=_teleioma(r.get("soma"), pro.soma),
        paxos_dapedou_pano=float(r.get("paxos_dapedou_pano", pro.paxos_dapedou_pano)),
        piges={str(k): str(v) for k, v in r.get("piges", {}).items()},
    )


@dataclass(frozen=True)
class Kommati:
    """Ένα στοιχείο της νέας σκάλας: κάτοψη (πολύγωνο), στάθμη κάτω και πάνω (μέτρα)."""

    eidos: str  # ΣΚΑΛΙ / ΠΑΤΗΜΑ / ΡΙΧΤΙ
    arithmos: int
    kato: Polygon
    z0: float
    z1: float


def kommatia(r: Rythmiseis, geo: Geometria, lysi: Lysi) -> list[Kommati]:
    """Σώματα, πατήματα και ρίχτια της λύσης, σε σειρά από κάτω προς τα πάνω."""
    n = lysi.richtia
    akmes, s = lysi.akmes, lysi.s
    z = [r.diataxi.z_kato + k * lysi.ypsos for k in range(n + 1)]

    def pano(k: int) -> Point:
        """Ένα σημείο της γραμμής βάδισης προς τα πάνω από την ακμή ``k``."""
        d = min(0.01, geo.vadisi.length / (4 * n))
        if k < n - 1:
            return geo.vadisi.interpolate(s[k] + d)
        a, b = geo.vadisi.interpolate(s[k]), geo.vadisi.interpolate(s[k] - d)
        return Point(2 * a.x - b.x, 2 * a.y - b.y)

    def metatopismeni(k: int, apostasi: float) -> LineString:
        return geo.metatopisi(akmes[k], apostasi, pano(k))

    prosopsi = [metatopismeni(k, r.proexoxi) for k in range(n)]
    piso = [metatopismeni(k, r.proexoxi + r.richti.paxos) for k in range(n)]
    lista: list[Kommati] = []
    for k in range(n):
        z_pano = z[k + 1] - (r.paxos_dapedou_pano if k == n - 1 else r.patima.paxos)
        if r.richti.paxos > 0 and z_pano > z[k]:
            lista.append(Kommati("ΡΙΧΤΙ", k, geo.anamesa(prosopsi[k], piso[k]), z[k], z_pano))
    for i in range(1, n):
        if r.patima.paxos > 0:
            lista.append(Kommati("ΠΑΤΗΜΑ", i, geo.anamesa(akmes[i - 1], piso[i]), z[i] - r.patima.paxos, z[i]))
        if r.soma.paxos > 0:
            korifi = z[i] - r.patima.paxos
            lista.append(Kommati("ΣΚΑΛΙ", i, geo.anamesa(piso[i - 1], piso[i]), korifi - r.soma.paxos, korifi))
    return lista


def _typos_skalas(esoteriki: LineString) -> str:
    """Από τη συνολική στροφή της εσωτερικής γραμμής: 0° ευθεία, ~90° Γ, ~180° Π."""
    c = list(esoteriki.coords)
    strofi = 0.0
    for (x0, y0), (x1, y1), (x2, y2) in zip(c, c[1:], c[2:], strict=False):
        a = math.atan2(y1 - y0, x1 - x0)
        b = math.atan2(y2 - y1, x2 - x1)
        strofi += (b - a + math.pi) % (2 * math.pi) - math.pi
    moires = abs(math.degrees(strofi))
    if moires < 45:
        return "STRAIGHT_RUN_STAIR"
    return "QUARTER_WINDING_STAIR" if moires < 135 else "HALF_WINDING_STAIR"


def _elegxos_exodou(eisodos: Path, exodos: Path, antikatastasi: bool) -> None:
    pliris = exodos.resolve()
    if any(meros.lower() == "public" for meros in pliris.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «public»: {pliris}")
    if eisodos.resolve() == pliris or (exodos.exists() and eisodos.samefile(exodos)):
        raise ValueError("η έξοδος πρέπει να είναι νέο αρχείο: το IFC εισόδου μόνο διαβάζεται")
    if not antikatastasi:
        for p in (exodos, arxeio_anaforas(exodos)):
            if p.exists():
                raise ValueError(f"υπάρχει ήδη: {p} (για αντικατάσταση: --force)")


def arxeio_anaforas(exodos: Path) -> Path:
    """Η αναφορά γράφεται δίπλα στο νέο IFC: ``<όνομα>.skala.json``."""
    return exodos.with_name(exodos.name + ARXEIO_ANAFORAS_PARATHEMA)


def _yliko(f: Any, onoma: str, cache: dict[str, Any]) -> Any:
    if onoma not in cache:
        yparxei = [m for m in f.by_type("IfcMaterial") if m.Name == onoma]
        cache[onoma] = yparxei[0] if yparxei else ifcopenshell.api.material.add_material(f, name=onoma)
    return cache[onoma]


class _Grafeas:
    """Γράφει στοιχεία με γεωμετρία πρίσματος (κάτοψη × ύψος) στη μονάδα του μοντέλου."""

    def __init__(self, f: Any, onoma: str) -> None:
        self.f = f
        self.onoma = onoma
        self.mon = float(ifcopenshell.util.unit.calculate_unit_scale(f))
        ctx = ifcopenshell.util.representation.get_context(f, "Model", "Body", "MODEL_VIEW")
        ctx = ctx or ifcopenshell.util.representation.get_context(f, "Model", "Body")
        if ctx is None:
            raise ValueError("το IFC δεν έχει πλαίσιο αναπαράστασης Model / Body")
        self.ctx: Any = ctx
        self.sb = ifcopenshell.util.shape_builder.ShapeBuilder(f)
        self.ylika: dict[str, Any] = {}

    def neo(self, klasi: str, onoma: str, typos: str | None = None, antikeimeno: str | None = None) -> Any:
        e = ifcopenshell.api.root.create_entity(self.f, ifc_class=klasi, name=onoma, predefined_type=typos)
        e.GlobalId = guid_apo(_NS, self.onoma, onoma)
        if antikeimeno is not None:
            e.ObjectType = antikeimeno
        ifcopenshell.api.geometry.edit_object_placement(self.f, product=e, matrix=np.eye(4))
        return e

    def prisma(self, e: Any, k: Kommati, yliko: str) -> None:
        m = self.mon
        simeia = [(x / m, y / m) for x, y in list(k.kato.exterior.coords)[:-1]]
        if Polygon(simeia).exterior.is_ccw is False:
            simeia.reverse()
        profil = self.sb.profile(self.sb.polyline(simeia, closed=True))
        stereo = self.sb.extrude(profil, magnitude=(k.z1 - k.z0) / m, position=(0.0, 0.0, k.z0 / m))
        rep = self.sb.get_representation(self.ctx, [stereo])
        ifcopenshell.api.geometry.assign_representation(self.f, product=e, representation=rep)
        ifcopenshell.api.material.assign_material(self.f, products=[e], material=_yliko(self.f, yliko, self.ylika))


def _orofos(f: Any, onoma: str) -> Any:
    o = [s for s in f.by_type("IfcBuildingStorey") if s.Name == onoma]
    if len(o) != 1:
        raise ValueError(f"όροφος «{onoma}»: βρέθηκαν {len(o)} (θέλει ακριβώς έναν)")
    return o[0]


def _pinakas(lysi: Lysi) -> list[dict[str, Any]]:
    return [
        {
            "patima_ar": i + 1,
            "ypsos": round(x.ypsos, 4),
            "patima_060": round(x.patima, 4),
            "esoteriko": round(x.esoteriko or 0.0, 4),
            "2Y+P": round(2 * x.ypsos + x.patima, 4),
        }
        for i, x in enumerate(lysi.skalopatia)
    ]


def skala_lopa(
    eisodos: Path,
    exodos: Path,
    r: Rythmiseis,
    kanones: Kanones = KANONES,
    antikatastasi: bool = False,
    mono_anafora: bool = False,
) -> Apotelesma:
    """Διαβάζει το IFC και γράφει ΝΕΟ με τη σκάλα ξαναχτισμένη (ή μόνο την αναφορά, χωρίς νέο IFC)."""
    eisodos, exodos = Path(eisodos), Path(exodos)
    if not eisodos.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {eisodos}")
    _elegxos_exodou(eisodos, exodos, antikatastasi)
    lysi, oles = lyse(r.diataxi, kanones)
    geo = Geometria(r.diataxi, kanones)
    lista = kommatia(r, geo, lysi)

    f: Any = ifcopenshell.open(str(eisodos))
    orofos = _orofos(f, r.orofos)
    palia = sorted(
        (e for e in f.by_type("IfcProduct") if r.afairesi and str(e.Name or "").startswith(r.afairesi)),
        key=lambda e: str(e.Name),
    )
    anafora: dict[str, Any] = {
        "prosarmogeas": PROSARMOGEAS,
        "eisodos": {"arxeio": eisodos.name, "sha256": sha256_arxeiou(eisodos)},
        "exodos": None,
        "mono_anafora": mono_anafora,
        "kanonismos": PIGI,
        "apofasi": APOFASI,
        "parametroi": {
            "rythmiseis": _se_json(r),
            "piges": {"kanones": PIGI, **{k: v for k, v in r.piges.items()}},
            "xoris_pigi": _XORIS_PIGI,
        },
        "dokimes": [
            {"richtia": x.richtia, "ypsos": round(x.ypsos, 4), "evrimata": [e.minima for e in x.evrimata]} for x in oles
        ],
        "lysi": {
            "richtia": lysi.richtia,
            "patimata": lysi.richtia - 1,
            "ypsos": round(lysi.ypsos, 4),
            "patima_060_min": round(min(x.patima for x in lysi.skalopatia), 4),
            "esoteriko_min": round(min(x.esoteriko or 0.0 for x in lysi.skalopatia), 4),
            "grammi_vadisis_m": round(geo.vadisi.length, 4),
            "esoteriki_m": round(geo.esoteriki.length, 4),
            "typos": _typos_skalas(geo.esoteriki),
            "eleftheros_ypsos": "δεν μετριέται εδώ: έλεγχος χωριστά, με τα στοιχεία πάνω από τη σκάλα",
        },
        "pinakas": _pinakas(lysi),
        "afairesi": [{"global_id": str(e.GlobalId), "onoma": str(e.Name), "klasi": str(e.is_a())} for e in palia],
        "nea": [],
    }
    if mono_anafora:
        return Apotelesma(arxeio=exodos, anafora=anafora)

    for e in palia:
        ifcopenshell.api.root.remove_product(f, product=e)
    g = _Grafeas(f, r.onoma)
    skala = g.neo("IfcStair", r.onoma, anafora["lysi"]["typos"])
    skelos = g.neo("IfcStairFlight", f"{r.onoma}_ΣΚΕΛΟΣ", "WINDER")
    skelos.NumberOfRisers = lysi.richtia
    skelos.NumberOfTreads = lysi.richtia - 1
    skelos.RiserHeight = lysi.ypsos / g.mon
    skelos.TreadLength = min(x.patima for x in lysi.skalopatia) / g.mon
    ifcopenshell.api.spatial.assign_container(f, products=[skala], relating_structure=orofos)
    ifcopenshell.api.aggregate.assign_object(f, products=[skelos], relating_object=skala)

    somata: list[Any] = []
    epikalypseis: list[Any] = []
    for k in lista:
        onoma = f"{k.eidos}_{r.kodikos}_{k.arithmos:02d}"
        if k.eidos == "ΣΚΑΛΙ":
            e = g.neo("IfcBuildingElementPart", onoma, "USERDEFINED", "ΣΚΑΛΙ")
            g.prisma(e, k, r.soma.yliko)
            somata.append(e)
        else:
            typos = "FLOORING" if k.eidos == "ΠΑΤΗΜΑ" else "CLADDING"
            e = g.neo("IfcCovering", onoma, typos)
            g.prisma(e, k, r.patima.yliko if k.eidos == "ΠΑΤΗΜΑ" else r.richti.yliko)
            epikalypseis.append(e)
        anafora["nea"].append(
            {
                "global_id": str(e.GlobalId),
                "onoma": onoma,
                "klasi": str(e.is_a()),
                "z": [round(k.z0, 4), round(k.z1, 4)],
                "embado_m2": round(k.kato.area, 4),
            }
        )
    if somata:
        ifcopenshell.api.aggregate.assign_object(f, products=somata, relating_object=skelos)
    if epikalypseis:
        ifcopenshell.api.spatial.assign_container(f, products=epikalypseis, relating_structure=orofos)
        f.create_entity(
            "IfcRelCoversBldgElements",
            GlobalId=guid_apo(_NS, r.onoma, "IfcRelCoversBldgElements"),
            RelatingBuildingElement=skelos,
            RelatedCoverings=epikalypseis,
        )
    _psets(f, skala, skelos, r, lysi, geo)

    exodos.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(exodos))
    anafora["exodos"] = {"arxeio": exodos.name, "sha256": sha256_arxeiou(exodos)}
    anafora["nea"].insert(0, {"global_id": str(skelos.GlobalId), "onoma": skelos.Name, "klasi": "IfcStairFlight"})
    anafora["nea"].insert(0, {"global_id": str(skala.GlobalId), "onoma": skala.Name, "klasi": "IfcStair"})
    return Apotelesma(arxeio=exodos, anafora=anafora)


def _psets(f: Any, skala: Any, skelos: Any, r: Rythmiseis, lysi: Lysi, geo: Geometria) -> None:
    """ΠΑΡ-01: οι τιμές που χρησιμοποιήθηκαν, στο IFC (μέτρα στο PGH_Σκάλα, μονάδα μοντέλου στο Pset_)."""
    mon = float(ifcopenshell.util.unit.calculate_unit_scale(f))
    koino = ifcopenshell.api.pset.add_pset(f, product=skelos, name="Pset_StairFlightCommon")
    ifcopenshell.api.pset.edit_pset(
        f,
        pset=koino,
        properties={
            "NumberOfRiser": lysi.richtia,
            "NumberOfTreads": lysi.richtia - 1,
            "RiserHeight": lysi.ypsos / mon,
            "TreadLength": min(x.patima for x in lysi.skalopatia) / mon,
            "TreadLengthAtInnerSide": min(x.esoteriko or 0.0 for x in lysi.skalopatia) / mon,
            "WalkingLineOffset": KANONES.patima_apo_esoterikh / mon,
            "NosingLength": r.proexoxi / mon,
        },
    )
    pgh = ifcopenshell.api.pset.add_pset(f, product=skala, name="PGH_Σκάλα")
    ifcopenshell.api.pset.edit_pset(
        f,
        pset=pgh,
        properties={
            "Ριχτια": lysi.richtia,
            "ΥψοςΡιχτιου_m": round(lysi.ypsos, 5),
            "ΠατημαΣτα060_min_m": round(min(x.patima for x in lysi.skalopatia), 5),
            "ΕσωτερικοΠατημα_min_m": round(min(x.esoteriko or 0.0 for x in lysi.skalopatia), 5),
            "ΓραμμηΒαδισης_m": round(geo.vadisi.length, 5),
            "ΕυθεαΑκρα": r.diataxi.eutheia_akra,
            "ΠαχοςΠατηματος_m": r.patima.paxos,
            "Προεξοχη_m": r.proexoxi,
            "ΠαχοςΡιχτιου_m": r.richti.paxos,
            "ΠαχοςΣωματος_m": r.soma.paxos,
            "ΠαχοςΔαπεδουΑφιξης_m": r.paxos_dapedou_pano,
            "Κανονισμος": PIGI,
            "Αποφαση": APOFASI,
            "Πηγη_παραμετρων": "; ".join(f"{k}: {v}" for k, v in sorted(r.piges.items())) or _XORIS_PIGI,
        },
    )


def _se_json(r: Rythmiseis) -> dict[str, Any]:
    d = asdict(r)
    d["afairesi"] = list(r.afairesi)
    d["diataxi"]["perigramma"] = [list(p) for p in r.diataxi.perigramma]
    d["diataxi"]["esoteriki"] = [list(p) for p in r.diataxi.esoteriki]
    return d
