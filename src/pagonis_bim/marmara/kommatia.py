# mypy: disallow-untyped-calls=False
"""ΚΑΤ-01 σημ. 2: μάρμαρο ποδιάς εξώστη σε κομμάτια κοπής, με αρμούς και φαλτσογωνία στις γωνίες (νέο IFC).

Σήμερα το μάρμαρο της ποδιάς είναι ένα ``IfcCovering`` (``COPING``, Κ-077) με ένα τριγωνικό mesh: μία λωρίδα που
γυρίζει στις γωνίες του εξώστη. Για την παραγγελία στον μαρμαρά χρειάζονται κομμάτια με πραγματικές διαστάσεις.
Εδώ, σε ΑΝΤΙΓΡΑΦΟ του IFC, γίνεται ό,τι κάνουν τα Revit / ArchiCAD όταν ένα στοιχείο «σπάει» σε μέρη:

* το μάρμαρο μένει ως **σύνολο** (ίδιο GlobalId, όνομα, ιδιότητες, όροφος) και αποτελείται από **κομμάτια**
  ``IfcCovering`` ``COPING`` μέσω ``IfcRelAggregates``· υλικό, χρώμα και layer ακολουθούν τα κομμάτια·
* κάθε συνεκτικό σώμα του mesh πρέπει να είναι **πρίσμα** (επίπεδη κάτω και πάνω όψη) με κάτοψη **ανοιχτή λωρίδα**:
  ευθύγραμμα σκέλη με σταθερό πλάτος, που ενώνονται υπό γωνία· κάθε σκέλος γίνεται ξεχωριστό κομμάτι·
* στις **γωνίες** τα σκέλη κόβονται **φάλτσα** στη διχοτόμο (η γραμμή από την εσωτερική στην εξωτερική κορυφή της
  γωνίας: 45° για ορθή γωνία), όπως οι γωνίες στις ποδιές και στα κουφώματα·
* σκέλος μακρύτερο από το ``megisto_mikos`` (παράμετρος του προμηθευτή) χωρίζεται σε **ίσα** κομμάτια με κάθετες
  τομές·
* κάθε τομή (ίσια ή φάλτσα) αφήνει **αρμό** ``armos``: κάθε πλευρά υποχωρεί κατά τον μισό αρμό· οι ελεύθερες άκρες
  δεν αλλάζουν·
* παράκαμψη (με αιτία στην αναφορά), χωρίς καμία αλλαγή: ήδη σε κομμάτια (``MERI``), χωρίς γεωμετρία, όχι ένα
  ``IfcTriangulatedFaceSet`` (ή ``IfcMappedItem``), τοποθέτηση όχι κατακόρυφη, σώμα όχι πρίσμα, κάτοψη με τρύπα ή
  κλειστό δαχτυλίδι, κάτοψη που δεν είναι λωρίδα.

Ποια επιλέγονται: μόνο ``IfcCovering`` με ``PredefinedType`` ``COPING`` (το μάρμαρο της ποδιάς). Όσα μάρμαρα δεν
έχουν αυτή την κατάταξη στο IFC δεν αγγίζονται (το λέει ο έλεγχος IDS).

Η αναφορά γράφει ανά μάρμαρο GlobalId, όροφο, σκέλη, γωνίες φαλτσογωνίας και τα κομμάτια με GlobalId, μήκος,
πλάτος, πάχος και το είδος κάθε άκρης.
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.geometry
import ifcopenshell.util.placement as upl
import ifcopenshell.util.unit as uun
import numpy as np
from numpy.typing import NDArray

from ..dedomena3d.stathmes import orofos_tou
from ..toixoi.xorismos import Apotelesma, _guid, _sha
from ..toixoi.xorismos import kommatia as syndeta

PROSARMOGEAS = "pagonis_bim.marmara.kommatia 1.0"
MEGISTO_MIKOS_M = 1.50  # μέγιστο μήκος κομματιού (παράμετρος προμηθευτή)
MEGISTO_MIKOS_ORIA_M = (0.30, 3.50)
ARMOS_M = 0.003  # αρμός μεταξύ κομματιών
ARMOS_ORIA_M = (0.0, 0.010)
_SYGKOLLISI_M = 1e-4
_ANOXI_M = 1e-4  # ανοχή επιπεδότητας / ευθυγράμμισης
_PARALLILA = 1e-6  # |ημίτονο| γωνίας για παράλληλες πλευρές

Simeia = NDArray[np.float64]


@dataclass
class _Kommati:
    poly: Simeia  # κάτοψη (τοπικές συντεταγμένες, μονάδες αρχείου), αριστερόστροφη
    skelos: int
    seira: int
    mikos_m: float
    platos_m: float
    akri_arxis: str
    akri_telous: str


def _faceset(r: Any) -> tuple[Any, Any] | str:
    """(αναπαράσταση Body, IfcTriangulatedFaceSet), αλλιώς η αιτία της παράκαμψης."""
    if r.Representation is None:
        return "XORIS-GEOMETRIA"
    body = [x for x in r.Representation.Representations if x.RepresentationIdentifier == "Body"]
    if len(body) != 1 or len(body[0].Items) != 1:
        return "OXI-FACESET"
    item = body[0].Items[0]
    if item.is_a("IfcMappedItem"):
        return "MAPPED"
    if not item.is_a("IfcTriangulatedFaceSet") or getattr(item, "PnIndex", None):
        return "OXI-FACESET"
    return body[0], item


def _katakoryfo(r: Any) -> bool:
    m = np.asarray(upl.get_local_placement(r.ObjectPlacement), dtype=np.float64)
    return bool(np.allclose(m[:3, 2], (0.0, 0.0, 1.0), atol=1e-9) and np.allclose(m[2, :3], (0.0, 0.0, 1.0), atol=1e-9))


def _emvado(p: Simeia) -> float:
    x, y = p[:, 0], p[:, 1]
    return float(np.dot(x, np.roll(y, -1)) - np.dot(np.roll(x, -1), y)) / 2


def _cross(a: Simeia, b: Simeia) -> float:
    return float(a[0] * b[1] - a[1] * b[0])


def _perigramma(simeia: Simeia, tri: NDArray[np.int64], z1: float, anoxi: float) -> Simeia | str:
    """Κάτοψη της πάνω όψης ως ένα κλειστό πολύγωνο (αριστερόστροφο, χωρίς συνευθειακές κορυφές)."""
    pano = tri[np.all(np.abs(simeia[tri, 2] - z1) <= anoxi, axis=1)]
    if len(pano) == 0:
        return "OXI-PRISMA"
    kleidia = np.round(simeia[:, :2] / anoxi).astype(np.int64)
    _, ena = np.unique(kleidia, axis=0, return_inverse=True)
    ena = ena.reshape(-1)
    metrisi: dict[tuple[int, int], int] = defaultdict(int)
    for t in pano:
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            ka, kb = int(ena[a]), int(ena[b])
            if ka != kb:
                metrisi[(min(ka, kb), max(ka, kb))] += 1
    geitones: dict[int, list[int]] = defaultdict(list)
    for (a, b), n in metrisi.items():
        if n == 1:
            geitones[a].append(b)
            geitones[b].append(a)
    if not geitones or any(len(v) != 2 for v in geitones.values()):
        return "OXI-PRISMA"
    xy: dict[int, Simeia] = {int(ena[i]): simeia[i, :2] for i in range(len(simeia))}
    arxi = min(geitones)
    vroxos = [arxi]
    prin, tora = arxi, min(geitones[arxi])
    while tora != arxi:
        vroxos.append(tora)
        a, b = geitones[tora]
        prin, tora = tora, (b if a == prin else a)
    if len(vroxos) != len(geitones):
        return "KLEISTO-PERIGRAMMA"  # περισσότεροι βρόχοι: τρύπα ή δαχτυλίδι
    p = np.asarray([xy[i] for i in vroxos], dtype=np.float64)
    if _emvado(p) < 0:
        p = p[::-1]
    # συνευθειακές κορυφές έξω
    allagi = True
    while allagi and len(p) > 3:
        allagi = False
        for i in range(len(p)):
            a, b, c = p[i - 1], p[i], p[(i + 1) % len(p)]
            ac = c - a
            if abs(_cross(ac, b - a)) / max(float(np.linalg.norm(ac)), 1e-30) <= anoxi:
                p = np.delete(p, i, axis=0)
                allagi = True
                break
    return p


def _lorida(p: Simeia) -> tuple[list[Simeia], list[Simeia]] | None:
    """Ανοιχτή λωρίδα: δύο αλυσίδες πλευρών A, B (ίδιο πλήθος κορυφών), με παράλληλα ζευγάρια πλευρών."""
    m = len(p)
    if m < 4 or m % 2:
        return None
    h = m // 2
    kalytero: tuple[float, int] | None = None
    for i in range(h):
        A = [p[(i + 1 + k) % m] for k in range(h)]
        B = [p[(i - k) % m] for k in range(h)]
        kalo = True
        for k in range(h - 1):
            a, b = A[k + 1] - A[k], B[k + 1] - B[k]
            na, nb = float(np.linalg.norm(a)), float(np.linalg.norm(b))
            if na == 0 or nb == 0 or abs(_cross(a, b)) / (na * nb) > _PARALLILA or float(np.dot(a, b)) <= 0:
                kalo = False
                break
        if not kalo:
            continue
        akres = float(np.linalg.norm(A[0] - B[0]) + np.linalg.norm(A[-1] - B[-1]))
        if kalytero is None or akres < kalytero[0] - 1e-12:
            kalytero = (akres, i)
    if kalytero is None:
        return None
    i = kalytero[1]
    A, B = [p[(i + 1 + k) % m] for k in range(h)], [p[(i - k) % m] for k in range(h)]
    # σειρά σκελών: από την ελεύθερη άκρη με το μικρότερο (x, y) μέσο
    if tuple(np.round((A[-1] + B[-1]) / 2, 6)) < tuple(np.round((A[0] + B[0]) / 2, 6)):
        A, B = A[::-1], B[::-1]
    return A, B


def _kopsimo(poly: Simeia, n: Simeia, c: float) -> Simeia:
    """Sutherland–Hodgman: το μέρος του κυρτού πολυγώνου με n·p ≥ c."""
    out: list[Simeia] = []
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        da, db = float(np.dot(n, a)) - c, float(np.dot(n, b)) - c
        if da >= 0:
            out.append(a)
        if (da >= 0) != (db >= 0):
            out.append(a + (b - a) * (da / (da - db)))
    return np.asarray(out, dtype=np.float64).reshape(-1, 2)


def _gonia_deg(gramma: Simeia, d: Simeia) -> float:
    """Γωνία φαλτσογωνίας: πόσο αποκλίνει η γραμμή τομής από την κάθετη στον άξονα του σκέλους."""
    g = gramma / np.linalg.norm(gramma)
    return round(math.degrees(math.asin(min(1.0, abs(float(np.dot(g, d)))))), 1) + 0.0


def _skeli(A: list[Simeia], B: list[Simeia], megisto: float, armos: float, kl_m: float) -> list[_Kommati]:
    """Κομμάτια κοπής όλων των σκελών μιας λωρίδας (μονάδες αρχείου· μήκη αναφοράς σε μέτρα)."""
    h = len(A)
    out: list[_Kommati] = []
    for k in range(h - 1):
        quad = np.asarray([B[k], B[k + 1], A[k + 1], A[k]], dtype=np.float64)
        if _emvado(quad) < 0:
            quad = quad[::-1]
        d = (A[k + 1] - A[k]) / np.linalg.norm(A[k + 1] - A[k])
        kentro = quad.mean(axis=0)
        akres = ["elefthero", "elefthero"]
        for pleura, (a, b) in enumerate(((A[k], B[k]), (A[k + 1], B[k + 1]))):
            if (pleura == 0 and k == 0) or (pleura == 1 and k == h - 2):
                continue
            t = b - a
            n = np.asarray((-t[1], t[0])) / np.linalg.norm(t)
            if float(np.dot(n, kentro - a)) < 0:
                n = -n
            quad = _kopsimo(quad, n, float(np.dot(n, a)) + armos / 2)
            akres[pleura] = f"falts {_gonia_deg(t, d):.1f}°"
        s = quad @ d
        smin, smax = float(s.min()), float(s.max())
        plithos = max(1, math.ceil((smax - smin + armos) / (megisto + armos) - 1e-9))
        mikos = (smax - smin - (plithos - 1) * armos) / plithos  # ίσα κομμάτια, αρμοί ανάμεσα
        for j in range(plithos):
            poly = quad
            if j > 0:
                poly = _kopsimo(poly, d, smin + j * (mikos + armos))
            if j < plithos - 1:
                poly = _kopsimo(poly, -d, -(smin + j * (mikos + armos) + mikos))
            sp = poly @ d
            kp = poly @ np.asarray((-d[1], d[0]))
            out.append(
                _Kommati(
                    poly=poly,
                    skelos=k + 1,
                    seira=j + 1,
                    mikos_m=round(float(sp.max() - sp.min()) * kl_m, 4) + 0.0,
                    platos_m=round(float(kp.max() - kp.min()) * kl_m, 4) + 0.0,
                    akri_arxis=akres[0] if j == 0 else "armos",
                    akri_telous=akres[1] if j == plithos - 1 else "armos",
                )
            )
    return out


def _prisma(poly: Simeia, z0: float, z1: float) -> tuple[list[tuple[float, float, float]], list[tuple[int, int, int]]]:
    """Κλειστό πρίσμα από κυρτό αριστερόστροφο πολύγωνο: κορυφές και τρίγωνα (δείκτες από 1)."""
    n = len(poly)
    v = [(float(x), float(y), z0) for x, y in poly] + [(float(x), float(y), z1) for x, y in poly]
    tri: list[tuple[int, int, int]] = []
    for i in range(1, n - 1):
        tri.append((1, i + 2, i + 1))  # κάτω (κοιτά προς τα κάτω)
        tri.append((n + 1, n + i + 1, n + i + 2))  # πάνω
    for i in range(n):
        j = (i + 1) % n
        tri.append((i + 1, j + 1, n + j + 1))
        tri.append((i + 1, n + j + 1, n + i + 1))
    return v, tri


def _marmaro(r: Any, kl_m: float, megisto: float, armos: float) -> tuple[dict[str, Any], list[Any] | None]:
    orofos = orofos_tou(r)
    g: dict[str, Any] = {
        "global_id": r.GlobalId,
        "onoma": r.Name,
        "orofos": orofos.Name if orofos is not None else None,
        "energeia": "paraleipsi",
        "aitia": None,
        "somata": 0,
        "gonies_deg": [],
        "kommatia": [],
    }
    if r.IsDecomposedBy:
        g["aitia"] = "MERI"
        return g, None
    fs = _faceset(r)
    if isinstance(fs, str):
        g["aitia"] = fs
        return g, None
    if not _katakoryfo(r):
        g["aitia"] = "OXI-KATAKORYFO"
        return g, None
    simeia = np.asarray(fs[1].Coordinates.CoordList, dtype=np.float64)
    tri = np.asarray(fs[1].CoordIndex, dtype=np.int64) - 1
    anoxi = _ANOXI_M / kl_m
    somata: list[tuple[float, float, list[_Kommati], list[float]]] = []
    for om in syndeta(tri, np.round(simeia * kl_m / _SYGKOLLISI_M)):
        t = tri[om]
        z = simeia[np.unique(t), 2]
        z0, z1 = float(z.min()), float(z.max())
        if z1 - z0 <= anoxi or not np.all((np.abs(z - z0) <= anoxi) | (np.abs(z - z1) <= anoxi)):
            g["aitia"] = "OXI-PRISMA"
            return g, None
        p = _perigramma(simeia, t, z1, anoxi)
        if isinstance(p, str):
            g["aitia"] = p
            return g, None
        lor = _lorida(p)
        if lor is None:
            g["aitia"] = "OXI-LORIDA"
            return g, None
        A, B = lor
        gonies = [
            round(180.0 - math.degrees(math.acos(max(-1.0, min(1.0, _sin_cos(A[k] - A[k - 1], A[k + 1] - A[k]))))), 1)
            + 0.0
            for k in range(1, len(A) - 1)
        ]
        somata.append((z0, z1, _skeli(A, B, megisto / kl_m, armos / kl_m, kl_m), gonies))
    # σειρά σωμάτων: κατά το κέντρο της κάτοψης (ντετερμινιστική)
    somata.sort(key=lambda s: tuple(np.round(np.concatenate([k.poly for k in s[2]]).mean(axis=0) * kl_m, 3)))
    g["somata"] = len(somata)
    g["gonies_deg"] = [x for s in somata for x in s[3]]
    return g, [*somata]


def _sin_cos(a: Simeia, b: Simeia) -> float:
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


def _grapse(f: Any, r: Any, g: dict[str, Any], somata: list[Any], kl_m: float) -> None:
    fsr = _faceset(r)
    assert not isinstance(fsr, str)  # ήδη ελεγμένο στο _marmaro
    sr, fs = fsr
    styl = [s for s in f.get_inverse(fs) if s.is_a("IfcStyledItem")]
    layers = [ly for ly in f.get_inverse(sr) if ly.is_a("IfcPresentationLayerAssignment")]
    nea: list[Any] = []
    xrisi: dict[str, int] = {}
    ar = 0
    for z0, z1, kom, _ in somata:
        for km in kom:
            ar += 1
            v, tri = _prisma(km.poly, z0, z1)
            nfs = f.create_entity(
                "IfcTriangulatedFaceSet",
                Coordinates=f.create_entity("IfcCartesianPointList3D", CoordList=v),
                Closed=True,
                CoordIndex=tri,
            )
            for s in styl:
                f.create_entity("IfcStyledItem", Item=nfs, Styles=s.Styles, Name=s.Name)
            nsr = f.create_entity(
                "IfcShapeRepresentation",
                ContextOfItems=sr.ContextOfItems,
                RepresentationIdentifier="Body",
                RepresentationType="Tessellation",
                Items=[nfs],
            )
            for ly in layers:
                ly.AssignedItems = [*ly.AssignedItems, nsr]
            c = km.poly.mean(axis=0) * kl_m
            kleidi = f"{round(float(c[0]) * 100)},{round(float(c[1]) * 100)},{round((z0 + z1) / 2 * kl_m * 100)}"
            xrisi[kleidi] = xrisi.get(kleidi, 0) + 1
            if xrisi[kleidi] > 1:
                kleidi += f"#{xrisi[kleidi]}"
            thesi = f.create_entity(
                "IfcLocalPlacement",
                PlacementRelTo=r.ObjectPlacement,
                RelativePlacement=f.create_entity(
                    "IfcAxis2Placement3D", Location=f.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0))
                ),
            )
            paxos = round((z1 - z0) * kl_m, 4) + 0.0
            mm = f"{km.mikos_m * 1000:.0f}×{km.platos_m * 1000:.0f}×{paxos * 1000:.0f} χιλ."
            meros = f.create_entity(
                "IfcCovering",
                GlobalId=_guid(r.GlobalId, f"marm/{kleidi}"),
                OwnerHistory=r.OwnerHistory,
                Name=f"{r.Name or r.GlobalId}_{ar:02d}",
                Description=mm,
                ObjectType=r.ObjectType,
                ObjectPlacement=thesi,
                Representation=f.create_entity("IfcProductDefinitionShape", Representations=[nsr]),
                Tag=r.Tag,
                PredefinedType="COPING",
            )
            nea.append(meros)
            g["kommatia"].append(
                {
                    "global_id": meros.GlobalId,
                    "onoma": meros.Name,
                    "skelos": km.skelos,
                    "seira": km.seira,
                    "mikos_m": km.mikos_m,
                    "platos_m": km.platos_m,
                    "paxos_m": paxos,
                    "akri_arxis": km.akri_arxis,
                    "akri_telous": km.akri_telous,
                }
            )
    for rel in f.get_inverse(r):
        if rel.is_a("IfcRelAssociatesMaterial") or rel.is_a("IfcRelAssignsToGroup"):
            rel.RelatedObjects = [*rel.RelatedObjects, *nea]
    f.create_entity(
        "IfcRelAggregates",
        GlobalId=_guid(r.GlobalId, "marm/omada"),
        OwnerHistory=r.OwnerHistory,
        Name="ΚΑΤ-01",
        RelatingObject=r,
        RelatedObjects=nea,
    )
    ifcopenshell.api.geometry.unassign_representation(f, product=r, representation=sr)
    ifcopenshell.api.geometry.remove_representation(f, representation=sr)
    g["energeia"] = "kommatia"


def kommatia(eisodos: Path, exodos: Path, megisto_mikos: float = MEGISTO_MIKOS_M, armos: float = ARMOS_M) -> Apotelesma:
    """Διαβάζει το IFC (μόνο ανάγνωση), κόβει τα μάρμαρα ποδιάς σε κομμάτια και γράφει ΝΕΟ αρχείο."""
    eisodos, exodos = Path(eisodos), Path(exodos)
    if not eisodos.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {eisodos}")
    if exodos.resolve() == eisodos.resolve():
        raise ValueError("η έξοδος πρέπει να είναι νέο αρχείο: το IFC εισόδου μόνο διαβάζεται")
    lo, hi = MEGISTO_MIKOS_ORIA_M
    if not lo <= megisto_mikos <= hi:
        raise ValueError(f"το μέγιστο μήκος πρέπει να είναι {lo:.2f}–{hi:.2f} μ. (δόθηκε {megisto_mikos})")
    lo, hi = ARMOS_ORIA_M
    if not lo <= armos <= hi:
        raise ValueError(f"ο αρμός πρέπει να είναι {lo:.3f}–{hi:.3f} μ. (δόθηκε {armos})")
    f = ifcopenshell.open(str(eisodos))
    kl_m = float(uun.calculate_unit_scale(f, "LENGTHUNIT"))
    marmara = sorted(
        (
            e
            for e in f.by_type("IfcCovering")
            if e.PredefinedType == "COPING"
            and not any(rel.RelatingObject.is_a("IfcCovering") for rel in getattr(e, "Decomposes", ()) or ())
        ),
        key=lambda e: str(e.GlobalId),
    )
    lista: list[dict[str, Any]] = []
    for r in marmara:
        g, somata = _marmaro(r, kl_m, megisto_mikos, armos)
        if somata is not None:
            _grapse(f, r, g, somata, kl_m)
        lista.append(g)
    exodos.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(exodos))
    lista.sort(key=lambda g: (str(g["orofos"]), str(g["onoma"]), g["global_id"]))
    aities: dict[str, int] = defaultdict(int)
    for g in lista:
        if g["energeia"] == "paraleipsi":
            aities[str(g["aitia"])] += 1
    anafora: dict[str, Any] = {
        "prosarmogeas": PROSARMOGEAS,
        "eisodos": {"arxeio": eisodos.name, "sha256": _sha(eisodos)},
        "exodos": {"arxeio": exodos.name, "sha256": _sha(exodos)},
        "parametroi": {"megisto_mikos_m": megisto_mikos, "armos_m": armos},
        "synopsi": {
            "marmara": len(lista),
            "kopikan": sum(1 for g in lista if g["energeia"] == "kommatia"),
            "kommatia": sum(len(g["kommatia"]) for g in lista),
            "paraleipsi": dict(sorted(aities.items())),
        },
        "marmara": lista,
    }
    return Apotelesma(arxeio=exodos, anafora=anafora)
