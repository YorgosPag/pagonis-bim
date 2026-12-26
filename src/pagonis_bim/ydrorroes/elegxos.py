# mypy: disallow-untyped-calls=False
"""ΔΙΚ-01: έλεγχος υδρορροών και σχαρών εξώστη στο IFC — μόνο ανάγνωση και αναφορά (#85, σχόλιο 20/12/2026).

Για κάθε ``IfcWasteTerminal`` (σχάρα / σιφώνι): όροφος, πλησιέστερη κατακόρυφη υδρορροή (``IfcPipeSegment``), απόσταση
σε κάτοψη, αν ακουμπά σωλήνας και αν είναι **συνδεδεμένη** με θύρες (``IfcRelConnectsPorts``) ως κατακόρυφη υδρορροή,
και σε ποιο ``IfcDistributionSystem`` STORMWATER ανήκει. Ευρήματα:

* ``DIK-ASYNDETO`` (σφάλμα): σχάρα χωρίς αλυσίδα θυρών ως κατακόρυφη υδρορροή.
* ``DIK-SYSTIMA`` (προειδοποίηση): συνδεδεμένη σχάρα εκτός συστήματος ομβρίων.
* ``DIK-GONIA`` (σφάλμα): δύο κομμάτια σωλήνα που ακουμπούν σε αλλαγή διεύθυνσης χωρίς ``IfcPipeFitting`` ανάμεσα.
* ``DIK-ENOSI`` (προειδοποίηση): συνεχόμενα κομμάτια ίδιας διεύθυνσης που ακουμπούν χωρίς εξάρτημα (μούφα).
* ``DIK-KLISI`` (σφάλμα): οριζόντιο κομμάτι με κλίση κάτω από το ελάχιστο ή με κλίση μακριά από την κατακόρυφη.
* ``DIK-PLAKA`` (σφάλμα): κατακόρυφο κομμάτι που περνά μέσα από πλάκα χωρίς άνοιγμα στο περίγραμμά του.
* ``DIK-DIASTOLI`` (προειδοποίηση): όροφος με κατακόρυφη υδρορροή PVC χωρίς μούφα διαστολής (Εγχειρίδιο κτιρίου).
* ``DIK-LOUKI-STILI`` (προειδοποίηση, ΥΔΡ-02 #186): η στήλη είναι πλατύτερη από το λούκι / κουτί που τη συναντά.
* ``DIK-ANOIGMA`` (προειδοποίηση, ΥΔΡ-02 #186): κατακόρυφη υδρορροή που περνά μπροστά από ``IfcDoor`` / ``IfcWindow``.
* ``DIK-KOILADA`` (προειδοποίηση, ΥΔΡ-02 #186): στέγη / δώμα με κλίση, της οποίας η κοιλάδα (χαμηλό σημείο) δεν
  καταλήγει σε υδρορροή ή σχάρα (``koilades``).

Τα όρια (κλίση, ανοχές) είναι τα ίδια με τη διόρθωση (``diorthosi``) και γράφονται στην αναφορά με την πηγή τους.
Η είσοδος δεν αλλάζει· η αναφορά είναι ντετερμινιστική (ταξινόμηση κατά GlobalId).
"""

from __future__ import annotations

import hashlib
import itertools
import json
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element
import ifcopenshell.util.placement
import ifcopenshell.util.system
import ifcopenshell.util.unit as uun
import jsonschema
import numpy as np
from numpy.typing import NDArray

from ..keluphos.elegxos import einai_monosi
from ..plegma import plegmata as plegmata_ifc
from .diorthosi import (
    _PARALLHLA,
    ANOXI_EPAFIS,
    ELAXISTI_KLISI,
    PIGI_KLISIS,
    Tmima,
    _aggizoun,
    _analysi,
    _diatrisi,
    _komvos,
    kykliko_profil,
    logos_koilou,
)
from .koilades import (
    AKTINA_EXODOU_M,
    ANOXI_KOILADAS_Z_M,
    ELAXISTI_KLISI_STEGIS,
    KATO_ORIO_Z_M,
    PANO_ORIO_Z_M,
    elegxos_koiladon,
)
from .loukia import ANOXI_PLATOUS_M, stili_platyteri, typos_louk

PROSARMOGEAS = "pagonis_bim.ydrorroes.elegxos 1.0"
ARXEIO = "ydrorroes_elegxos.json"
SXHMA = "ydrorroes_elegxos.schema.json"
ESOXI_GONIAS = 0.001  # οι γωνίες της διατομής δοκιμάζονται 1 χιλ. προς τα μέσα (ανοχή ανοίγματος)
LEXEIS_DIASTOLIS = ("διαστολ", "expansion")
PIGI_DIASTOLIS = (
    "Εγχειρίδιο κτιρίου: υδρορροή PVC, μούφα διαστολής ανά όροφο (#85, σχόλιο 20/12/2026)· όροφος = χωρική ένταξη"
    " + αναφορές IfcRelReferencedInSpatialStructure (#519)"
)
_APAGOREYMENOS_FAKELOS = "public"

SFALMATA = ("DIK-ASYNDETO", "DIK-GONIA", "DIK-KLISI", "DIK-PLAKA")


@dataclass(frozen=True)
class Apotelesma:
    dedomena: dict[str, Any]

    @property
    def json_bytes(self) -> bytes:
        return (json.dumps(self.dedomena, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8")


def _r(x: float, psifia: int = 4) -> float:
    return round(float(x), psifia) + 0.0


def _md(p: Path, alg: str) -> str:
    h = hashlib.new(alg)
    h.update(p.read_bytes())
    return h.hexdigest()


def _orofos(e: Any) -> str:
    c = ifcopenshell.util.element.get_container(e)
    return str(c.Name) if c is not None and c.Name else "—"


def _orofoi_xorou(e: Any) -> set[str]:
    """Ο όροφος του στοιχείου μαζί με όσους το αναφέρουν (IfcRelReferencedInSpatialStructure, #519)."""
    return {_orofos(e)} | {
        str(r.RelatingStructure.Name)
        for r in getattr(e, "ReferencedInStructures", ()) or ()
        if r.RelatingStructure.is_a("IfcBuildingStorey") and r.RelatingStructure.Name
    }


def _ylika(e: Any) -> list[str]:
    ylika = ifcopenshell.util.element.get_materials(e, should_inherit=True)
    return sorted({str(m.Name) for m in ylika if getattr(m, "Name", None)})


def _geitones(e: Any) -> list[Any]:
    """Στοιχεία συνδεδεμένα με θύρες (``IfcRelConnectsPorts``), προς οποιαδήποτε κατεύθυνση."""
    ap = []
    for t in ifcopenshell.util.system.get_ports(e):
        for rel in (*t.ConnectedTo, *t.ConnectedFrom):
            for allo in (rel.RelatingPort, rel.RelatedPort):
                if allo != t:
                    o = ifcopenshell.util.system.get_port_element(allo)
                    if o is not None:
                        ap.append(o)
    return ap


def _systimata(e: Any) -> list[Any]:
    return [
        r.RelatingGroup
        for r in getattr(e, "HasAssignments", None) or []
        if r.is_a("IfcRelAssignsToGroup") and r.RelatingGroup.is_a("IfcDistributionSystem")
    ]


def _sxara(
    s: Any,
    v: NDArray[np.float64] | None,
    katakoryfa: list[Tmima],
    korifes: dict[int, NDArray[np.float64]],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    euremata: list[dict[str, Any]] = []
    grammi: dict[str, Any] = {
        "global_id": str(s.GlobalId),
        "onoma": s.Name,
        "orofos": _orofos(s),
        "ydrorroi": None,
        "apostasi_katopsi_m": None,
        "epafi_me_solina": False,
        "syndedemeni": False,
        "diadromi": [],
        "systima": None,
    }
    if v is not None and katakoryfa:
        kentro = (v.min(axis=0) + v.max(axis=0)) / 2
        plisiesteri = min(
            katakoryfa,
            key=lambda t: (_r(float(np.linalg.norm(kentro[:2] - t.arxi[:2]))), str(t.stoixeio.GlobalId)),
        )
        grammi["ydrorroi"] = str(plisiesteri.stoixeio.GlobalId)
        grammi["apostasi_katopsi_m"] = _r(float(np.linalg.norm(kentro[:2] - plisiesteri.arxi[:2])), 3)
    if v is not None:
        grammi["epafi_me_solina"] = any(_aggizoun(v, k) for k in korifes.values())

    # διάσχιση θυρών ως κατακόρυφο σωλήνα (BFS, σταθερή σειρά)
    katakoryfa_id = {t.stoixeio.id() for t in katakoryfa}
    goneas: dict[int, Any] = {s.id(): None}
    oura: deque[Any] = deque([s])
    stoxos = None
    while oura:
        e = oura.popleft()
        if e.id() in katakoryfa_id:
            stoxos = e
            break
        for o in sorted(_geitones(e), key=lambda x: str(x.GlobalId)):
            if o.id() not in goneas:
                goneas[o.id()] = e
                oura.append(o)
    if stoxos is not None:
        diadromi: list[Any] = []
        e = stoxos
        while e is not None:
            diadromi.append(e)
            e = goneas[e.id()]
        grammi["diadromi"] = [str(x.GlobalId) for x in reversed(diadromi)]
        grammi["syndedemeni"] = True
        systimata = sorted(
            {
                str(x.Name or x.GlobalId)
                for stoixeio in diadromi
                for x in _systimata(stoixeio)
                if x.PredefinedType == "STORMWATER"
            }
        )
        grammi["systima"] = systimata[0] if systimata else None
        if not systimata:
            euremata.append(
                _eurima("DIK-SYSTIMA", "proeidopoiisi", [s], "συνδεδεμένη σχάρα εκτός IfcDistributionSystem STORMWATER")
            )
    else:
        aitia = "χωρίς θύρες ως κατακόρυφη υδρορροή"
        if not grammi["epafi_me_solina"]:
            aitia += "· κανένας σωλήνας δεν ακουμπά τη σχάρα"
        euremata.append(_eurima("DIK-ASYNDETO", "sfalma", [s], aitia))
    return grammi, euremata


def _eurima(kodikos: str, varytita: str, stoixeia: list[Any], perigrafi: str, **timi: Any) -> dict[str, Any]:
    return {
        "kodikos": kodikos,
        "varytita": varytita,
        "stoixeia": [str(e.GlobalId) for e in stoixeia],
        "onomata": [str(e.Name or "") for e in stoixeia],
        "perigrafi": perigrafi,
        **timi,
    }


def _exartima_anamesa(a: Any, b: Any, exartimata: list[tuple[Any, NDArray[np.float64]]], va: Any, vb: Any) -> bool:
    """Υπάρχει ``IfcPipeFitting`` ανάμεσα: συνδεδεμένο με θύρες και στα δύο ή ακουμπά γεωμετρικά και τα δύο."""
    ga = {o.id() for o in _geitones(a) if o.is_a("IfcPipeFitting")}
    gb = {o.id() for o in _geitones(b) if o.is_a("IfcPipeFitting")}
    if ga & gb:
        return True
    return any(_aggizoun(v, va) and _aggizoun(v, vb) for _, v in exartimata)


def _klisi(t: Tmima, katakoryfa: list[Tmima], korifes: dict[int, NDArray[np.float64]], orio: float) -> dict[str, Any]:
    """Κλίση οριζοντίου: |Δz| / οριζόντιο μήκος, και αν πέφτει προς την κατακόρυφη που ακουμπά."""
    d = t.telos - t.arxi
    L = float(np.linalg.norm(d[:2]))
    klisi = abs(float(d[2])) / L if L > 0 else 0.0
    kato = t.arxi if t.arxi[2] < t.telos[2] else t.telos
    pros = None
    for k in katakoryfa:
        if _aggizoun(korifes[t.stoixeio.id()], korifes[k.stoixeio.id()]):
            j = _komvos(t, k)
            kontino = t.arxi if np.linalg.norm(t.arxi[:2] - j[:2]) < np.linalg.norm(t.telos[:2] - j[:2]) else t.telos
            pros = bool(klisi >= 1e-6 and np.allclose(kontino, kato))
            break
    entos = klisi >= orio - 1e-9
    return {"klisi_pct": _r(100 * klisi, 3), "pros_katakoryfi": pros, "mikos_m": _r(L, 3), "entos": entos}


def _plaka(t: Tmima, plakes: list[tuple[Any, NDArray[np.float64], NDArray[np.int64]]]) -> list[tuple[Any, list[float]]]:
    """Πλάκες που κόβει η διατομή του κατακόρυφου (γωνίες 1 χιλ. προς τα μέσα), μέσα στο ύψος του κομματιού."""
    zmin, zmax = sorted((float(t.arxi[2]), float(t.telos[2])))
    n = np.cross(np.array([0.0, 0.0, 1.0]), t.w)
    mb, mh = t.b / 2 - ESOXI_GONIAS, t.h / 2 - ESOXI_GONIAS
    gonies = [t.arxi[:2] + sw * mb * t.w[:2] + sn * mh * n[:2] for sw in (-1, 1) for sn in (-1, 1)]
    ap = []
    for p, v, tri in plakes:
        z = sorted(
            {
                q
                for x, y in [t.arxi[:2], *gonies]
                for q in _diatrisi(float(x), float(y), v, tri)
                if zmin + ANOXI_EPAFIS < q < zmax - ANOXI_EPAFIS
            }
        )
        if z:
            ap.append((p, z))
    return ap


def _stiles(
    katakoryfa: list[Tmima],
    tmimata: list[Tmima],
    korifes: dict[int, NDArray[np.float64]],
    exartimata: list[tuple[Any, NDArray[np.float64]]],
    sxares: list[NDArray[np.float64]],
    z_edafous: float,
) -> list[dict[str, Any]]:
    """Κάθε στήλη (κατακόρυφα κομμάτια στην ίδια κάτοψη): κενό ανάμεσα σε διαδοχικά κομμάτια χωρίς εξάρτημα
    και ελεύθερο κάτω άκρο (δεν ακουμπά οριζόντιο κομμάτι, εξάρτημα ή σχάρα)."""
    stiles: list[list[Tmima]] = []
    for t in sorted(katakoryfa, key=lambda x: min(float(x.arxi[2]), float(x.telos[2]))):
        for st in stiles:
            r = max(t.b, t.h) / 2 + 0.02
            if any(float(np.linalg.norm(t.arxi[:2] - o.arxi[:2])) <= r for o in st):
                st.append(t)
                break
        else:
            stiles.append([t])
    ev: list[dict[str, Any]] = []
    for st in stiles:
        st.sort(key=lambda x: min(float(x.arxi[2]), float(x.telos[2])))
        for a, b in itertools.pairwise(st):
            ztop = max(float(a.arxi[2]), float(a.telos[2]))
            kenos = min(float(b.arxi[2]), float(b.telos[2])) - ztop
            if kenos <= ANOXI_EPAFIS or _exartima_anamesa(
                a.stoixeio, b.stoixeio, exartimata, korifes[a.stoixeio.id()], korifes[b.stoixeio.id()]
            ):
                continue
            ev.append(
                _eurima(
                    "DIK-STILI-KENO",
                    "sfalma",
                    [a.stoixeio, b.stoixeio],
                    "κενό ανάμεσα σε διαδοχικά κομμάτια της ίδιας στήλης χωρίς εξάρτημα",
                    kenos_m=_r(kenos, 3),
                )
            )
        kato = st[0]
        zkato = min(float(kato.arxi[2]), float(kato.telos[2]))
        akro = kato.arxi if float(kato.arxi[2]) <= float(kato.telos[2]) else kato.telos
        r = max(kato.b, kato.h) / 2 + ANOXI_EPAFIS
        alla = [korifes[o.stoixeio.id()] for o in tmimata if o.stoixeio.id() != kato.stoixeio.id() and o not in st]
        geitonas = [*alla, *[x for _, x in exartimata], *sxares]
        if zkato <= z_edafous + 0.5:
            continue  # καταλήγει στο έδαφος (η έξοδος προς φρεάτιο / αύλακα δεν είναι εξάρτημα του IFC)
        if not any(
            bool(np.all(w.min(axis=0)[:2] - r <= akro[:2]) and np.all(akro[:2] <= w.max(axis=0)[:2] + r))
            and w.min(axis=0)[2] - ANOXI_EPAFIS <= zkato <= w.max(axis=0)[2] + ANOXI_EPAFIS
            for w in geitonas
        ):
            ev.append(
                _eurima(
                    "DIK-STILI-AKRO",
                    "proeidopoiisi",
                    [kato.stoixeio],
                    "το κάτω άκρο της στήλης δεν ακουμπά οριζόντιο κομμάτι, εξάρτημα ή σχάρα",
                    kato_z_m=_r(zkato, 3),
                )
            )
    return ev


# Επιλογή του γραφείου, όχι όριο προτύπου: κανένα πρότυπο (ούτε το EN 12056-3) δεν ορίζει απόσταση σωλήνα από μόνωση
# ETICS. Στηρίγματα μέσα από τη μόνωση: οδηγίες του συστήματος ETICS (ETAG 004 / EAD 040083-00-0404).
ELAXISTI_APOSTASI_ETICS = 0.03
_YPSI_TOMIS = 5  # οριζόντιες τομές της μόνωσης στο ύψος κάθε κατακόρυφου κομματιού


def _tomi_z(tri: NDArray[np.float64], z: float) -> NDArray[np.float64]:
    """Τμήματα (n, 2, 2) της οριζόντιας τομής ενός πλέγματος (n, 3, 3) στο ύψος z."""
    dz = tri[:, :, 2] - z
    kovei = (dz.min(axis=1) < 0) & (dz.max(axis=1) > 0)
    tri, dz = tri[kovei], dz[kovei]
    simeia = []
    for i, j in ((0, 1), (1, 2), (2, 0)):
        a, b = tri[:, i], tri[:, j]
        da, db = dz[:, i], dz[:, j]
        allazei = (da < 0) != (db < 0)
        t = np.where(allazei, da / np.where(da == db, 1.0, da - db), np.nan)
        simeia.append(a[:, :2] + t[:, None] * (b[:, :2] - a[:, :2]))
    s3 = np.stack(simeia, axis=1)  # (n, 3, 2): ακριβώς δύο έγκυρα σημεία ανά τρίγωνο που κόβεται
    egkyra = ~np.isnan(s3[:, :, 0])
    ap = [s3[k][egkyra[k]][:2] for k in range(len(s3)) if egkyra[k].sum() >= 2]
    return np.asarray(ap, dtype=np.float64).reshape(-1, 2, 2)


def _apostasi_tomis(kentro: NDArray[np.float64], tm: NDArray[np.float64]) -> float:
    """Προσημασμένη απόσταση του σημείου από την τομή: αρνητική όταν είναι μέσα (ισοτιμία τομών ακτίνας προς +x)."""
    a, b = tm[:, 0], tm[:, 1]
    ab = b - a
    t = np.clip(np.einsum("ij,ij->i", kentro - a, ab) / np.maximum(np.einsum("ij,ij->i", ab, ab), 1e-18), 0.0, 1.0)
    d = float(np.min(np.linalg.norm(a + t[:, None] * ab - kentro, axis=1)))
    pernaei = (a[:, 1] > kentro[1]) != (b[:, 1] > kentro[1])
    x = a[:, 0] + (kentro[1] - a[:, 1]) * ab[:, 0] / np.where(ab[:, 1] == 0, 1.0, ab[:, 1])
    mesa = int(np.count_nonzero(pernaei & (x > kentro[0]))) % 2 == 1
    return -d if mesa else d


def _etics(
    katakoryfa: list[Tmima], korifes: dict[int, NDArray[np.float64]], monoseis: list[Any], pl: dict[int, Any]
) -> list[dict[str, Any]]:
    """ΥΔΡ-02 (#186): κατακόρυφο κομμάτι μέσα στη μόνωση (σφάλμα) ή πιο κοντά από 3 εκ. (προειδοποίηση).

    Η απόσταση μετριέται από το πραγματικό πλέγμα της μόνωσης, σε οριζόντιες τομές στο ύψος του κομματιού, όχι από
    το περιβάλλον κουτί: μόνωση σε λοξό τοίχο ή σε γωνία Γ μετρά κανονικά."""
    ev: list[dict[str, Any]] = []
    plegmata = []
    for m in monoseis:
        if m.id() not in pl:
            continue
        v, tr = pl[m.id()]
        tri = np.asarray(v, dtype=np.float64)[np.asarray(tr)]
        plegmata.append((tri.reshape(-1, 3).min(axis=0), tri.reshape(-1, 3).max(axis=0), tri))
    for t in katakoryfa:
        w = korifes[t.stoixeio.id()]
        lo, hi = w.min(axis=0), w.max(axis=0)
        kentro = (lo[:2] + hi[:2]) / 2
        r = max(t.b, t.h) / 2
        orio = r + ELAXISTI_APOSTASI_ETICS
        xamilo = None
        for mlo, mhi, tri in plegmata:
            z0, z1 = max(lo[2], mlo[2]), min(hi[2], mhi[2])
            if z1 <= z0 or np.any(mlo[:2] - orio > kentro) or np.any(mhi[:2] + orio < kentro):
                continue
            for z in z0 + (np.arange(_YPSI_TOMIS) + 0.5) * (z1 - z0) / _YPSI_TOMIS:
                tm = _tomi_z(tri, float(z))
                if not len(tm):
                    continue
                apostasi = _apostasi_tomis(kentro, tm) - r
                if xamilo is None or apostasi < xamilo:
                    xamilo = apostasi
        if xamilo is None or xamilo >= ELAXISTI_APOSTASI_ETICS:
            continue
        mesa = xamilo < 0
        ev.append(
            _eurima(
                "DIK-ETICS-MESA" if mesa else "DIK-ETICS-APOSTASI",
                "sfalma" if mesa else "proeidopoiisi",
                [t.stoixeio],
                "η υδρορροή μπαίνει μέσα στη μόνωση"
                if mesa
                else "η υδρορροή απέχει λιγότερο από 3 εκ. (επιλογή γραφείου) από τη μόνωση",
                apostasi_m=_r(xamilo, 3),
            )
        )
    return ev


# Επιλογή του γραφείου, όχι όριο προτύπου: ως «μπροστά από το άνοιγμα» μετρά σωλήνας έως 0,50 μ. από το επίπεδο του
# κουφώματος (κάλυψη τοίχου + ETICS + απόσταση στήριξης)· πιο μακριά δεν είναι πάνω στην όψη.
BATHOS_MPROSTA_M = 0.50
# Κούφωμα με βάθος σε κάτοψη πάνω από 1 μ. δεν είναι ένα άνοιγμα (π.χ. όλες οι πόρτες ενός ορόφου σε ένα πλέγμα):
# παρακάμπτεται με αιτία ``KOUFOMA-POLLAPLO`` αντί να δώσει ψεύτικο «μπροστά».
MEGISTO_BATHOS_KOUFOMATOS_M = 1.0


# Τα μέρη ενός σύνθετου κουφώματος (κάσα, φύλλο, ρολό, εξαρτήματα) έχουν πλέγμα έως ~1,6 μ. από την αρχή της
# τοποθέτησής τους (μετρημένο στο P04). Σύνθετο κούφωμα που κανένα μέρος του δεν έχει αρχή τόσο κοντά σε κατακόρυφη
# υδρορροή δεν πλεγματοποιείται.
EMVELEIA_MEROUS_M = 2.0
# Από τα μέρη πλεγματοποιούνται κατά σειρά: υαλοπίνακες, αλλιώς πλαίσια, αλλιώς όλα. Στο P04 τα μέρη είναι ~1.900
# (1.020 IfcShadingDevice — φύλλα ρολού) με 1,75 εκ. τρίγωνα (5 λεπτά)· οι υαλοπίνακες ~10 δευτ.
PROTEREOTITA_MERON = ("IfcPlate", "IfcMember")
# Όταν μετρά ο υαλοπίνακας, το πλάτος του μεγαλώνει ανά πλευρά κατά την κάσα (επιλογή γραφείου· P04: 8,4 εκ.).
PLATOS_KASAS_M = 0.10


def _meli_koufomatos(e: Any, kentra: NDArray[np.float64], klimaka: float) -> list[Any] | None:
    """Τι πλεγματοποιείται για το κούφωμα: το ίδιο αν έχει γεωμετρία, αλλιώς τα μέρη του (``IfcRelAggregates``,
    αναδρομικά) κατά ``PROTEREOTITA_MERON``, εφόσον έστω ένα μέρος έχει αρχή τοποθέτησης κοντά σε κατακόρυφη
    υδρορροή (κάτοψη)· ``None`` όταν όλα είναι μακριά."""
    if e.Representation is not None:
        return [e]
    meri = sorted(
        (m for m in ifcopenshell.util.element.get_decomposition(e) if getattr(m, "Representation", None) is not None),
        key=lambda m: str(m.GlobalId),
    )
    if not meri:
        return []
    if not len(kentra):
        return None
    orio = BATHOS_MPROSTA_M + EMVELEIA_MEROUS_M
    for m in meri:
        if m.ObjectPlacement is not None:
            arxi = ifcopenshell.util.placement.get_local_placement(m.ObjectPlacement)[:2, 3] * klimaka
            if float(np.min(np.linalg.norm(kentra - arxi, axis=1))) > orio:
                continue
        for klasi in PROTEREOTITA_MERON:
            epilogi = [x for x in meri if x.is_a(klasi)]
            if epilogi:
                return epilogi
        return meri
    return None


def _plaisio_anoigmatos(
    v: NDArray[np.float64],
) -> tuple[NDArray[np.float64], NDArray[np.float64], float, float, float, float]:
    """Το κούφωμα σε κάτοψη: (κέντρο, άξονας πλάτους, μισό πλάτος, μισό βάθος, z κάτω, z πάνω).

    Ο άξονας πλάτους είναι η κύρια διεύθυνση των κορυφών σε κάτοψη (το κούφωμα είναι πολύ πιο φαρδύ από όσο βαθύ),
    άρα μετρά και σε λοξό τοίχο."""
    p = v[:, :2]
    lo, hi = p.min(axis=0), p.max(axis=0)
    kentro = (lo + hi) / 2
    _, idiodianysmata = np.linalg.eigh(np.cov((p - kentro).T) if len(p) > 2 else np.eye(2))
    u = idiodianysmata[:, -1]
    n = np.array([-u[1], u[0]])
    s, q = (p - kentro) @ u, (p - kentro) @ n
    kentro = kentro + u * (s.max() + s.min()) / 2 + n * (q.max() + q.min()) / 2
    w, d = float(s.max() - s.min()) / 2, float(q.max() - q.min()) / 2
    return kentro, u, w, d, float(v[:, 2].min()), float(v[:, 2].max())


def _mprosta_se_anoigma(
    katakoryfa: list[Tmima],
    korifes: dict[int, NDArray[np.float64]],
    koufomata: list[tuple[Any, NDArray[np.float64], float]],
) -> list[dict[str, Any]]:
    """ΥΔΡ-02 (#186): κατακόρυφο κομμάτι μπροστά από πόρτα / παράθυρο.

    Μπροστά = σε κάτοψη η διατομή του σωλήνα επικαλύπτει το πλάτος του κουφώματος, απέχει έως ``BATHOS_MPROSTA_M`` από
    το επίπεδό του (από όποια πλευρά) και σε ύψος επικαλύπτεται με το κούφωμα. Μόνο αναφορά."""
    plaisia = []
    for e, v, kasa in koufomata:
        c, u, w, d, z0, z1 = _plaisio_anoigmatos(v)
        plaisia.append((e, (c, u, w + kasa, d, z0, z1)))
    ev: list[dict[str, Any]] = []
    for t in katakoryfa:
        w_s = korifes[t.stoixeio.id()]
        for e, (c, u, w, d, z0, z1) in plaisia:
            n = np.array([-u[1], u[0]])
            s, q = (w_s[:, :2] - c) @ u, (w_s[:, :2] - c) @ n
            epikalyptei = min(float(s.max()), w) - max(float(s.min()), -w) > ANOXI_EPAFIS
            apostasi = max(float(q.min()) - d, -d - float(q.max()), 0.0)
            ypsos = min(float(w_s[:, 2].max()), z1) - max(float(w_s[:, 2].min()), z0)
            if epikalyptei and apostasi <= BATHOS_MPROSTA_M and ypsos > ANOXI_EPAFIS:
                ev.append(
                    _eurima(
                        "DIK-ANOIGMA",
                        "proeidopoiisi",
                        [t.stoixeio, e],
                        f"η υδρορροή περνά μπροστά από {'πόρτα' if e.is_a('IfcDoor') else 'παράθυρο'}",
                        apostasi_m=_r(apostasi, 3),
                    )
                )
    return ev


def _z_edafous(f: Any) -> float:
    """Στάθμη εδάφους (μέτρα): ο όροφος με Elevation πιο κοντά στο 0 (το υπόγειο δεν μετράει ως έδαφος)."""
    ypsometra = [float(o.Elevation or 0.0) for o in f.by_type("IfcBuildingStorey")]
    return min(ypsometra, key=abs, default=0.0) * float(uun.calculate_unit_scale(f))


def elegxos(ifc: Path, klisi: float = ELAXISTI_KLISI, anatheorisi: str | None = None) -> Apotelesma:
    """Έλεγχος υδρορροών / σχαρών του IFC· η είσοδος μόνο διαβάζεται."""
    if not 0 < klisi < 0.2:
        raise ValueError(f"κλίση εκτός ορίων (0–20 %): {klisi}")
    f = ifcopenshell.open(str(ifc))
    sola: list[Any] = sorted(f.by_type("IfcPipeSegment"), key=lambda e: str(e.GlobalId))
    exartimata_ifc: list[Any] = sorted(f.by_type("IfcPipeFitting"), key=lambda e: str(e.GlobalId))
    sxares_ifc: list[Any] = sorted(f.by_type("IfcWasteTerminal"), key=lambda e: str(e.GlobalId))
    plakes_ifc: list[Any] = sorted(f.by_type("IfcSlab"), key=lambda e: str(e.GlobalId))
    koufomata_ifc: list[Any] = sorted([*f.by_type("IfcDoor"), *f.by_type("IfcWindow")], key=lambda e: str(e.GlobalId))
    monoseis_ifc: list[Any] = sorted(
        (
            e
            for k in ("IfcCovering", "IfcBuildingElementProxy", "IfcPlate", "IfcWall", "IfcMember")
            for e in f.by_type(k)
            if einai_monosi(e)
        ),
        key=lambda e: str(e.GlobalId),
    )
    pl = plegmata_ifc(
        f,
        [
            *sola,
            *exartimata_ifc,
            *sxares_ifc,
            *plakes_ifc,
            *monoseis_ifc,
            *(k for k in koufomata_ifc if k.Representation),
        ],
    )

    euremata: list[dict[str, Any]] = []
    parakampsi: list[dict[str, Any]] = []
    tmimata: list[Tmima] = []
    for e in sola:
        if e.id() not in pl:
            parakampsi.append({"global_id": str(e.GlobalId), "onoma": e.Name, "aitia": "XORIS-GEOMETRIA"})
            continue
        profil = kykliko_profil(e)
        a = _analysi(e, *pl[e.id()], kykliko=profil is not None, koilo=0.0 if profil is None else logos_koilou(profil))
        if isinstance(a, str):
            parakampsi.append({"global_id": str(e.GlobalId), "onoma": e.Name, "aitia": a})
            continue
        tmimata.append(a)
    korifes = {t.stoixeio.id(): pl[t.stoixeio.id()][0] for t in tmimata}
    katakoryfa = [t for t in tmimata if t.katakoryfo]
    exartimata = [(x, pl[x.id()][0]) for x in exartimata_ifc if x.id() in pl]

    # σχάρες
    sxares = []
    for s in sxares_ifc:
        grammi, ev = _sxara(s, pl[s.id()][0] if s.id() in pl else None, katakoryfa, korifes)
        sxares.append(grammi)
        euremata.extend(ev)

    # ενώσεις κομματιών
    for i, a in enumerate(tmimata):
        for b in tmimata[i + 1 :]:
            va, vb = korifes[a.stoixeio.id()], korifes[b.stoixeio.id()]
            if not _aggizoun(va, vb) or _exartima_anamesa(a.stoixeio, b.stoixeio, exartimata, va, vb):
                continue
            syn = abs(float(a.u @ b.u))
            if syn >= _PARALLHLA:
                euremata.append(
                    _eurima("DIK-ENOSI", "proeidopoiisi", [a.stoixeio, b.stoixeio], "συνεχόμενα κομμάτια χωρίς μούφα")
                )
            else:
                moires = _r(float(np.degrees(np.arccos(min(1.0, syn)))), 1)
                euremata.append(
                    _eurima(
                        "DIK-GONIA",
                        "sfalma",
                        [a.stoixeio, b.stoixeio],
                        "αλλαγή διεύθυνσης χωρίς IfcPipeFitting (γωνία με μούφες)",
                        gonia_moires=moires,
                    )
                )

    # κλίσεις οριζοντίων
    orizontia = []
    for t in tmimata:
        if t.katakoryfo:
            continue
        k = _klisi(t, katakoryfa, korifes, klisi)
        v_t, tr_t = pl[t.stoixeio.id()]
        typos = typos_louk(v_t, tr_t, t.arxi, t.telos)
        orizontia.append({"global_id": str(t.stoixeio.GlobalId), "onoma": t.stoixeio.Name, **k, "typos": typos})
        for kat in katakoryfa:
            if _aggizoun(korifes[t.stoixeio.id()], korifes[kat.stoixeio.id()]):
                pl_ = stili_platyteri(v_t, korifes[kat.stoixeio.id()], t.w)
                if pl_ is not None:
                    euremata.append(
                        _eurima(
                            "DIK-LOUKI-STILI",
                            "proeidopoiisi",
                            [t.stoixeio, kat.stoixeio],
                            f"η στήλη είναι {_r(1000 * pl_, 0):g} χιλ. πλατύτερη από το "
                            + ("ανοιχτό λούκι" if typos == "anoixto" else "κλειστό κουτί"),
                            typos=typos,
                            platos_perissotero_m=_r(pl_, 4),
                        )
                    )
        if not k["entos"] or k["pros_katakoryfi"] is False:
            aitia = (
                f"κλίση {k['klisi_pct']} % < {_r(100 * klisi, 3)} %"
                if not k["entos"]
                else "η κλίση πέφτει μακριά από την κατακόρυφη"
            )
            euremata.append(_eurima("DIK-KLISI", "sfalma", [t.stoixeio], aitia, klisi_pct=k["klisi_pct"]))

    z_edafous = _z_edafous(f)
    # στήλες: κενά ανάμεσα σε διαδοχικά κατακόρυφα κομμάτια και ελεύθερο κάτω άκρο (ΥΔΡ-02, #186)
    euremata.extend(
        _stiles(
            katakoryfa, tmimata, korifes, exartimata, [pl[x.id()][0] for x in sxares_ifc if x.id() in pl], z_edafous
        )
    )

    euremata.extend(_etics(katakoryfa, korifes, monoseis_ifc, pl))
    kentra = np.asarray(
        [(korifes[t.stoixeio.id()].min(axis=0)[:2] + korifes[t.stoixeio.id()].max(axis=0)[:2]) / 2 for t in katakoryfa],
        dtype=np.float64,
    ).reshape(-1, 2)
    klimaka = float(uun.calculate_unit_scale(f))
    meli = {e.id(): _meli_koufomatos(e, kentra, klimaka) for e in koufomata_ifc}
    pl.update(plegmata_ifc(f, [m for e in koufomata_ifc if e.Representation is None for m in meli[e.id()] or []]))
    koufomata = []
    for e in koufomata_ifc:
        ms = meli[e.id()]
        if ms is None:
            continue  # σύνθετο κούφωμα μακριά από κάθε κατακόρυφη (EMVELEIA_MEROUS_M)
        v = [pl[m.id()][0] for m in ms if m.id() in pl]
        if not v:
            parakampsi.append({"global_id": str(e.GlobalId), "onoma": e.Name, "aitia": "KOUFOMA-XORIS-GEOMETRIA"})
        elif 2 * _plaisio_anoigmatos(np.concatenate(v))[3] > MEGISTO_BATHOS_KOUFOMATOS_M:
            parakampsi.append({"global_id": str(e.GlobalId), "onoma": e.Name, "aitia": "KOUFOMA-POLLAPLO"})
        else:
            tzami = e.Representation is None and all(m.is_a("IfcPlate") for m in ms)
            koufomata.append((e, np.concatenate(v), PLATOS_KASAS_M if tzami else 0.0))
    euremata.extend(_mprosta_se_anoigma(katakoryfa, korifes, koufomata))

    # διέλευση πλακών
    plakes = [(p, *pl[p.id()]) for p in plakes_ifc if p.id() in pl]
    for t in katakoryfa:
        for p, z in _plaka(t, plakes):
            euremata.append(
                _eurima(
                    "DIK-PLAKA",
                    "sfalma",
                    [t.stoixeio, p],
                    "η υδρορροή περνά μέσα από την πλάκα χωρίς άνοιγμα στο περίγραμμά της",
                    z_m=[_r(q, 3) for q in z],
                )
            )

    # κοιλάδες στεγών / δωμάτων: έξοδος (ΥΔΡ-02, #186)
    stegi = [(p, *pl[p.id()]) for p in plakes_ifc if p.PredefinedType == "ROOF" and p.id() in pl]
    exodoi = [pl[e.id()][0] for e in [*sola, *sxares_ifc] if e.id() in pl]
    for p, klisi_stegis, z_koilados, apostasi in elegxos_koiladon(stegi, exodoi):
        timi: dict[str, Any] = {"klisi_pct": _r(100 * klisi_stegis, 2), "z_m": [_r(z_koilados, 3)]}
        if apostasi is not None:
            timi["apostasi_m"] = _r(apostasi, 3)
        euremata.append(
            _eurima(
                "DIK-KOILADA",
                "proeidopoiisi",
                [p],
                "η κοιλάδα της στέγης δεν καταλήγει σε υδρορροή ή σχάρα"
                + ("" if apostasi is None else f" (πλησιέστερη έξοδος {_r(apostasi, 2)} μ.)"),
                **timi,
            )
        )

    # μούφα διαστολής ανά όροφο (PVC)
    orofoi_pvc = sorted(
        {
            o
            for t in katakoryfa
            if any("pvc" in y.casefold() for y in _ylika(t.stoixeio))
            for o in _orofoi_xorou(t.stoixeio)
        }
    )
    for orofos in orofoi_pvc:
        if not any(
            orofos in _orofoi_xorou(x)
            and any(
                lexi in " ".join(str(getattr(x, a, "") or "") for a in ("Name", "ObjectType", "Description")).casefold()
                for lexi in LEXEIS_DIASTOLIS
            )
            for x in exartimata_ifc
        ):
            euremata.append(
                {
                    "kodikos": "DIK-DIASTOLI",
                    "varytita": "proeidopoiisi",
                    "stoixeia": [],
                    "onomata": [],
                    "perigrafi": f"όροφος {orofos}: κατακόρυφη υδρορροή PVC χωρίς μούφα διαστολής",
                    "orofos": orofos,
                }
            )

    euremata.sort(key=lambda x: (x["kodikos"], x["stoixeia"], x.get("orofos", "")))
    kodikoi = sorted({x["kodikos"] for x in euremata})
    dedomena: dict[str, Any] = {
        "ekdosi_sxhmatos": 1,
        "prosarmogeas": PROSARMOGEAS,
        "pigi_ifc": {
            "arxeio": ifc.name,
            "bytes": ifc.stat().st_size,
            "md5": _md(ifc, "md5"),
            "sha256": _md(ifc, "sha256"),
            "sxhma": str(f.schema),
            "anatheorisi": anatheorisi,
        },
        "parametroi": {
            "anoxi_platous_louki_stilis_m": ANOXI_PLATOUS_M,
            "elaxisti_klisi": klisi,
            "pigi_klisis": PIGI_KLISIS,
            "anoxi_epafis_m": ANOXI_EPAFIS,
            "esoxi_gonias_m": ESOXI_GONIAS,
            "pigi_diastolis": PIGI_DIASTOLIS,
            "bathos_mprosta_anoigmatos_m": BATHOS_MPROSTA_M,
            "megisto_bathos_koufomatos_m": MEGISTO_BATHOS_KOUFOMATOS_M,
            "emveleia_merous_m": EMVELEIA_MEROUS_M,
            "protereotita_meron": list(PROTEREOTITA_MERON),
            "platos_kasas_m": PLATOS_KASAS_M,
            "elaxisti_klisi_stegis": ELAXISTI_KLISI_STEGIS,
            "anoxi_koilados_z_m": ANOXI_KOILADAS_Z_M,
            "aktina_exodou_koilados_m": AKTINA_EXODOU_M,
            "kato_orio_exodou_z_m": KATO_ORIO_Z_M,
            "pano_orio_exodou_z_m": PANO_ORIO_Z_M,
        },
        "sxares": sxares,
        "orizontia": orizontia,
        "euremata": euremata,
        "parakampsi": parakampsi,
        "synolo": {
            "sxares": len(sxares),
            "syndedemenes": sum(1 for s in sxares if s["syndedemeni"]),
            "tmimata": len(tmimata),
            "exartimata": len(exartimata_ifc),
            "sfalmata": sum(1 for x in euremata if x["varytita"] == "sfalma"),
            "proeidopoiiseis": sum(1 for x in euremata if x["varytita"] == "proeidopoiisi"),
            "ana_kodiko": {k: sum(1 for x in euremata if x["kodikos"] == k) for k in kodikoi},
            "apotelesma": "OXI" if any(x["varytita"] == "sfalma" for x in euremata) else "NAI",
        },
    }
    epikyrosi(dedomena)
    return Apotelesma(dedomena)


def epikyrosi(dedomena: dict[str, Any]) -> None:
    sxhma = json.loads((Path(__file__).parent / "sxhmata" / SXHMA).read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator(sxhma).validate(dedomena)


def md_bytes(a: Apotelesma) -> bytes:
    d = a.dedomena
    s = d["synolo"]
    p = d["pigi_ifc"]
    gr = [
        "# Υδρορροές και σχάρες εξώστη: έλεγχος (ΔΙΚ-01)",
        "",
        f"Πηγή: `{p['arxeio']}` · sha256 `{p['sha256']}` · αναθεώρηση {p['anatheorisi'] or '—'}",
        "",
        f"**Αποτέλεσμα: {'ΝΑΙ' if s['apotelesma'] == 'NAI' else 'ΟΧΙ'}** · σφάλματα {s['sfalmata']} · "
        f"προειδοποιήσεις {s['proeidopoiiseis']} · σχάρες {s['syndedemenes']}/{s['sxares']} συνδεδεμένες",
        "",
        "## Σχάρες",
        "",
        "| Σχάρα | Όροφος | Πλησιέστερη υδρορροή | Απόσταση (μ) | Ακουμπά σωλήνας | Συνδεδεμένη | Σύστημα |",
        "|---|---|---|---:|---|---|---|",
    ]
    for x in d["sxares"]:
        apo = "—" if x["apostasi_katopsi_m"] is None else f"{x['apostasi_katopsi_m']:.3f}"
        gr.append(
            f"| {x['onoma'] or x['global_id']} | {x['orofos']} | {x['ydrorroi'] or '—'} | {apo} | "
            f"{'ναι' if x['epafi_me_solina'] else 'όχι'} | {'ναι' if x['syndedemeni'] else 'όχι'} | "
            f"{x['systima'] or '—'} |"
        )
    gr += ["", "## Ευρήματα", ""]
    if not d["euremata"]:
        gr.append("Κανένα.")
    for x in d["euremata"]:
        stoixeia = ", ".join(f"`{g}` {o}".rstrip() for g, o in zip(x["stoixeia"], x["onomata"], strict=True))
        gr.append(f"- **{x['kodikos']}** ({x['varytita']}): {x['perigrafi']}" + (f" — {stoixeia}" if stoixeia else ""))
    if d["parakampsi"]:
        gr += ["", "## Δεν ελέγχθηκαν", ""]
        gr += [f"- `{x['global_id']}` {x['onoma'] or ''}: {x['aitia']}" for x in d["parakampsi"]]
    return ("\n".join(gr) + "\n").encode("utf-8")


def grapse(a: Apotelesma, fakelos: Path) -> list[Path]:
    """Γράφει JSON, Markdown και το .sha256 του JSON (τελευταίο). Αρνείται φάκελο «public»."""
    if _APAGOREYMENOS_FAKELOS in {x.casefold() for x in fakelos.resolve().parts}:
        raise ValueError("η αναφορά δεν γράφεται σε φάκελο «public»")
    fakelos.mkdir(parents=True, exist_ok=True)
    ap = []
    for onoma, periexomeno in ((ARXEIO, a.json_bytes), ("ydrorroes_elegxos.md", md_bytes(a))):
        p = fakelos / onoma
        p.write_bytes(periexomeno)
        ap.append(p)
    athroisma = fakelos / f"{ARXEIO}.sha256"
    athroisma.write_text(f"{hashlib.sha256(a.json_bytes).hexdigest()}  {ARXEIO}\n", encoding="utf-8")
    ap.append(athroisma)
    return ap
