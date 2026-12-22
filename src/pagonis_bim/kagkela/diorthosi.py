# mypy: disallow-untyped-calls=False
"""ΚΑΓ-01 διόρθωση: κάτω ράβδος κάγκελου με καθαρό κενό 2–3 εκ. από την επιφάνεια που πατά (νέο IFC).

Σήμερα κάθε κάγκελο είναι ένα ``IfcRailing`` με ένα τριγωνικό mesh (μετατροπή από το C4D) και η κάτω ράβδος
κάθεται πάνω στο μάρμαρο της ποδιάς. Εδώ, σε ΑΝΤΙΓΡΑΦΟ του IFC, γίνεται ό,τι κάνουν τα Revit / ArchiCAD με το
«ύψος κάτω ράβδου» του τύπου κάγκελου:

* το mesh χωρίζεται σε συνεκτικά κομμάτια και το κάγκελο γίνεται **ομάδα** (``IfcRelAggregates``) από μέρη
  ``IfcMember`` (κουπαστή, κάτω ράβδος, ενδιάμεσες ράβδοι, κάγκελα / ορθοστάτες) και ``IfcPlate`` (πλήρωση):
  ίδιο GlobalId, όνομα, ιδιότητες και όροφος για το ``IfcRailing``· GlobalId των μερών ντετερμινιστικό από το
  κάγκελο και το κέντρο του αρχικού κομματιού (στο εκατοστό)·
* η κάτω ράβδος μετακινείται κατακόρυφα ώστε το καθαρό κενό να γίνει ``keno`` (προεπιλογή 2,5 εκ.)· τα κομμάτια
  που πατούν πάνω της (κάγκελα) ή τη στηρίζουν από κάτω αλλάζουν μόνο στην άκρη που την ακουμπά (κονταίνουν ή
  μακραίνουν), όπως τα κάγκελα όταν αλλάζει το ύψος της κάτω ράβδου στον τύπο. Κουπαστή και ύψος δεν αλλάζουν
  (Κ-060)·
* **γωνία** (ΚΑΤ-01 #151): δύο κάγκελα που οι οριζόντιες ράβδοι τους (κουπαστή, κάτω ράβδος, ενδιάμεσες) συναντιούνται
  υπό γωνία (30°–150°) κόβονται **φάλτσα** στο κατακόρυφο επίπεδο της διχοτόμου, από το σημείο τομής των αξόνων:
  καμία επικάλυψη, κανένα κενό, όπως η «mitre» ένωση των Revit / ArchiCAD· ορθοστάτες που πέφτουν ο ένας πάνω στον
  άλλο γίνονται **ένας κοινός** (κρατιέται του πρώτου κάγκελου κατά GlobalId). Κάγκελο ήδη με σωστό κενό χωρίζεται σε
  μέρη μόνο αν έχει τέτοια γωνία. Σκαλοπάτι ύψους μεταξύ ζευγαριών ράβδων μόνο γράφεται (Κ-060: το ύψος δεν αλλάζει)·
* παράκαμψη (με αιτία στην αναφορά), χωρίς καμία αλλαγή: κουπαστή σκάλας (HANDRAIL), κάγκελο ήδη σε μέρη, όχι ένα
  ``IfcTriangulatedFaceSet``, τοποθέτηση όχι κατακόρυφη, ενιαίο σώμα, χωρίς επιφάνεια από κάτω, κενό ήδη μέσα στα
  όρια, ή σύγκρουση με άλλο μέρος μετά τη μετακίνηση.

Η αναφορά γράφει ανά κάγκελο GlobalId, κενό πριν / μετά (μετρημένο ξανά στο νέο αρχείο με τον έλεγχο ΚΑΓ-01),
μετακίνηση και τα μέρη με τα GlobalId τους· και ανά γωνία τα δύο κάγκελα, σημείο, γωνία και τα ζευγάρια ράβδων.

Έξοδος (όπως στο ``kagkela.vivliothiki``): ποτέ το ίδιο αρχείο με την είσοδο (``samefile``), ποτέ κάτω από
φάκελο ``public``, και άρνηση αν το αρχείο εξόδου ή η αναφορά του (``<όνομα>.kagkela_keno.json``) υπάρχει ήδη, εκτός
με ``antikatastasi=True`` (``--force``).
"""

from __future__ import annotations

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
from shapely import Polygon, constrained_delaunay_triangles, unary_union
from shapely.geometry.polygon import orient

from ..dedomena3d.stathmes import orofos_tou
from ..plegma import plegmata as plegmata_ifc
from ..toixoi.xorismos import Apotelesma, _guid, _sha, kommatia
from .elegxos import (
    _ORTHOSTATIS_MIN,
    KATO_SYSTASI_M,
    KENO_KATO_STOXOS_M,
    _Aktines,
    _domika,
    _epifaneies,
    _katataxi,
    _Kommati,
    _meri,
)
from .elegxos import elegxos as kagkela_elegxos

PROSARMOGEAS = "pagonis_bim.kagkela.diorthosi 1.2"
KENO_STOXOS_M = KENO_KATO_STOXOS_M  # ΚΑΓ-01: ενιαία τιμή στόχος 4 εκ. (απόφαση συντονιστή 21/12/2026)
KENO_ORIA_M = KATO_SYSTASI_M
_EPAFI_M = 0.002  # κομμάτια σε απόσταση έως 2 χιλ. ακουμπούν
_ELAXISTO_M = 0.01  # κανένα κομμάτι δεν κονταίνει κάτω από 1 εκ.
_SYGKOLLISI_M = 1e-4
_GONIA_ANOXI_M = 0.10  # η άκρη της ράβδου έως 10 εκ. από το σημείο τομής των αξόνων
_GONIA_SIN_MIN = 0.5  # γωνία μεταξύ των ράβδων 30°–150°
_KOINO_EMBADO_M2 = 1e-6  # ορθοστάτες που επικαλύπτονται σε κάτοψη
_APAGOREYMENOS_FAKELOS = "public"
_KAMPTI_PLATOS_M = 0.10  # ΚΑΤ-01 Κ2α: οριζόντια ράβδος με πλάτος κάτοψης > 10 εκ. είναι καμπτή (Γ, Π, τόξο)
_PRISMA_M = 1e-5  # ΚΑΤ-01 Κ2β: οι κορυφές της ράβδου μόνο στο κάτω ή το πάνω επίπεδο (πρίσμα)
_ZEYGOS_M = 0.002  # τα δύο σκέλη της ίδιας διατομής: απόσταση = πλάτος ±2 χιλ.
_PARALLILES_COS = 0.99985  # cos 1°: παράλληλες πλευρές ±1°
_KODIKOI_KAMPTI = {
    "KAMPTI": "KAG-RAVDOS-KAMPTI",
    "KAMPYLI": "KAG-RAVDOS-KAMPYLI",
    "GONIA-EKTOS": "KAG-GONIA-EKTOS",
    "GONIA-SYGKROUSI": "GONIA-SYGKROUSI",
}
_PEDIO = {"IfcQuantityLength": "LengthValue", "IfcQuantityArea": "AreaValue", "IfcQuantityVolume": "VolumeValue"}


@dataclass
class _Meros:
    simeia: NDArray[np.float64]  # τοπικές συντεταγμένες (μονάδες αρχείου)
    tri: NDArray[np.int64]  # δείκτες από 0
    k: _Kommati  # μετρήσεις σε συντεταγμένες κόσμου (μέτρα)
    eidos: str = "MEMBER"
    object_type: str | None = None
    allagi: str | None = None
    omada: int | None = None  # σκέλη της ίδιας καμπτής ράβδου (ΚΑΤ-01 Κ2β): ίδιος αριθμός


@dataclass
class _Sxedio:
    """Κάγκελο έτοιμο να γίνει μέρη (η εγγραφή γίνεται αφού λυθούν οι γωνίες)."""

    r: Any
    g: dict[str, Any]
    sr: Any
    fs: Any
    m: NDArray[np.float64]
    meri: list[_Meros]
    entos: bool
    gonies: int = 0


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


def _pinakas(r: Any) -> NDArray[np.float64] | None:
    """Πίνακας τοποθέτησης 4×4 (μονάδες αρχείου), μόνο αν ο τοπικός άξονας z είναι ο κατακόρυφος του κόσμου."""
    m = np.asarray(upl.get_local_placement(r.ObjectPlacement), dtype=np.float64)
    if not np.allclose(m[:3, 2], (0.0, 0.0, 1.0), atol=1e-9) or not np.allclose(m[2, :3], (0.0, 0.0, 1.0), atol=1e-9):
        return None
    return m


def _kosmos(simeia: NDArray[np.float64], m: NDArray[np.float64], kl_m: float) -> NDArray[np.float64]:
    return (simeia @ m[:3, :3].T + m[:3, 3]) * kl_m


def _xorise(fs: Any, m: NDArray[np.float64], kl_m: float) -> list[_Meros]:
    simeia = np.asarray(fs.Coordinates.CoordList, dtype=np.float64)
    tri = np.asarray(fs.CoordIndex, dtype=np.int64) - 1
    kleidia = np.round(simeia * kl_m / _SYGKOLLISI_M)
    meri: list[_Meros] = []
    for om in kommatia(tri, kleidia):
        t = tri[om]
        idx = np.unique(t)
        neos = np.full(len(simeia), -1, dtype=np.int64)
        neos[idx] = np.arange(len(idx))
        p = simeia[idx].copy()
        meri.append(_Meros(simeia=p, tri=neos[t], k=_katataxi(_kosmos(p, m, kl_m))))
    return meri


def _imiepipedo(v: NDArray[np.float64], n: NDArray[np.float64], pros: float, megethos: float) -> Polygon:
    """Μεγάλο ημιεπίπεδο {x : n·(x−v) · pros ≥ 0} ως πολύγωνο (για κοπή στη διχοτόμο)."""
    t = np.array([-n[1], n[0]])
    a, b = v + t * megethos, v - t * megethos
    return Polygon([a, a + pros * n * megethos, b + pros * n * megethos, b])


def _trigona_kapakiou(poly: Polygon) -> list[tuple[tuple[float, float], ...]] | None:
    try:
        return [
            tuple(map(tuple, np.asarray(t.exterior.coords)[:3])) for t in constrained_delaunay_triangles(poly).geoms
        ]
    except Exception:  # pragma: no cover - εκφυλισμένο πολύγωνο
        return None


def _stereo(poly: Polygon, zmin: float, zmax: float) -> tuple[NDArray[np.float64], NDArray[np.int64]] | None:
    """Κλειστό πρίσμα από πολύγωνο κάτοψης (CCW): κάτω / πάνω βάση με constrained Delaunay και πλευρικά τρίγωνα."""
    p = np.asarray(poly.exterior.coords)[:-1]
    m = len(p)
    fk = {(round(float(x), 9), round(float(y), 9)): i for i, (x, y) in enumerate(p)}
    kap = _trigona_kapakiou(poly)
    if kap is None or len(fk) != m:  # pragma: no cover
        return None
    tri: list[tuple[int, int, int]] = []
    for t in kap:
        try:
            a, b, c = (fk[(round(x, 9), round(y, 9))] for x, y in t)
        except KeyError:  # pragma: no cover - κορυφή που δεν ανήκει στο περίγραμμα
            return None
        ar = (t[1][0] - t[0][0]) * (t[2][1] - t[0][1]) - (t[1][1] - t[0][1]) * (t[2][0] - t[0][0])
        if ar < 0:  # pragma: no cover - CCW
            b, c = c, b
        tri.append((m + a, m + b, m + c))  # πάνω, κάθετο προς τα πάνω
        tri.append((a, c, b))  # κάτω
    for i in range(m):
        j = (i + 1) % m
        tri.append((i, j, m + j))
        tri.append((i, m + j, m + i))
    simeia = np.vstack([np.column_stack([p, np.full(m, zmin)]), np.column_stack([p, np.full(m, zmax)])])
    return simeia, np.asarray(tri, dtype=np.int64)


def _skeli(me: _Meros, m: NDArray[np.float64], kl_m: float, omada: int) -> list[_Meros] | str:
    """ΚΑΤ-01 Κ2β: καμπτή ράβδος → σκέλη, κομμένα φάλτσα στη διχοτόμο κάθε κορυφής. Αλλιώς ο κωδικός της αιτίας.

    Κάτοψη = ένωση των προβολών των τριγώνων· σκέλος = ζεύγος παράλληλων πλευρών (±1°) σε απόσταση = πλάτος
    (±2 χιλ.), άξονας = μεσοπαράλληλη· κορυφές = τομές διαδοχικών αξόνων· κοπή με κατακόρυφο επίπεδο στο
    ``n = (a−b)/|a−b|`` όπως στο ``_gonia``. Τα μέρη ξαναχτίζονται ως κλειστά πρίσματα (άθροισμα όγκων = αρχικός)."""
    w = _kosmos(me.simeia, m, kl_m)
    zmin, zmax = me.k.zmin, me.k.zmax
    if float(np.minimum(np.abs(w[:, 2] - zmin), np.abs(w[:, 2] - zmax)).max()) > _PRISMA_M:
        return "KAMPYLI"  # όχι πρίσμα (π.χ. κεκλιμένη)
    kapakia = [Polygon(np.round(w[t, :2], 6)) for t in me.tri]
    ypsilo = unary_union([k for k in kapakia if k.area > 1e-12])
    if not isinstance(ypsilo, Polygon) or ypsilo.interiors:
        return "KAMPYLI"
    ypsilo = orient(ypsilo.simplify(1e-5), 1.0)
    if not isinstance(ypsilo, Polygon):  # pragma: no cover
        return "KAMPYLI"
    p = np.asarray(ypsilo.exterior.coords)[:-1]
    ne = len(p)
    d = np.roll(p, -1, axis=0) - p
    mikoi = np.hypot(d[:, 0], d[:, 1])
    if ne < 4 or float(mikoi.min()) <= 1e-9:
        return "KAMPYLI"
    u = d / mikoi[:, None]
    zeugaria: list[tuple[float, int, int]] = []
    for i in range(ne):
        for j in range(i + 1, ne):
            if float(u[i] @ u[j]) > -_PARALLILES_COS:
                continue
            t0 = float((p[j] - p[i]) @ u[i])
            t1 = t0 - float(mikoi[j])
            if min(float(mikoi[i]), max(t0, t1)) - max(0.0, min(t0, t1)) <= 1e-3:
                continue
            zeugaria.append((abs(float(u[i, 0] * (p[j, 1] - p[i, 1]) - u[i, 1] * (p[j, 0] - p[i, 0]))), i, j))
    if not zeugaria:
        return "KAMPYLI"
    platos = min(z[0] for z in zeugaria)
    skeli = [z for z in zeugaria if z[0] - platos <= _ZEYGOS_M]
    akmes = [e for z in skeli for e in z[1:]]
    ekto = [e for e in range(ne) if e not in akmes]
    if len(set(akmes)) != len(akmes) or len(ekto) != 2:
        return "KAMPYLI"  # καμπύλη / τόξο ή περίγραμμα που δεν είναι αλυσίδα σκελών
    if len(skeli) == 1:
        return "KAMPTI"  # πλατιά ευθεία ράβδος: δεν υπάρχει γωνία να κοπεί
    c0, c1 = ekto
    seira = [(c0 + 1 + k) % ne for k in range(ne - 1)]  # από την άκρη c0 ως την c0 (χωρίς αυτήν)
    q = seira.index(c1)
    proti, defteri = seira[:q], seira[q + 1 :]
    skeli_apo_akmi = {e: k for k, z in enumerate(skeli) for e in z[1:]}
    n = len(skeli)
    if len(proti) != n or len(defteri) != n:
        return "KAMPYLI"
    taxi = [skeli_apo_akmi[e] for e in proti]
    if len(set(taxi)) != n or [skeli_apo_akmi[e] for e in reversed(defteri)] != taxi:
        return "KAMPYLI"
    # άξονες (μεσοπαράλληλες): σημείο = μέσο των δύο πλευρών, διεύθυνση της πρώτης
    simeia_a = [(p[ei] + p[ej]) / 2 for ei, ej in zip(proti, reversed(defteri), strict=True)]
    dieuthynsi = [u[ei].copy() for ei in proti]
    m0 = (p[c0] + p[(c0 + 1) % ne]) / 2
    m1 = (p[c1] + p[(c1 + 1) % ne]) / 2
    korifes: list[NDArray[np.float64]] = []
    # τόξο = πολλές διαδοχικές μικρές στροφές (σχεδόν ευθείες): δεν αναλύεται σε σκέλη
    leptes = sum(
        1
        for k in range(n - 1)
        if abs(float(dieuthynsi[k][0] * dieuthynsi[k + 1][1] - dieuthynsi[k][1] * dieuthynsi[k + 1][0]))
        < _GONIA_SIN_MIN
        and float(dieuthynsi[k] @ dieuthynsi[k + 1]) > 0
    )
    if leptes >= 2:
        return "KAMPYLI"
    for k in range(n - 1):
        a, b = dieuthynsi[k], dieuthynsi[k + 1]
        det = float(a[0] * b[1] - a[1] * b[0])
        if abs(det) < _GONIA_SIN_MIN:
            return "GONIA-EKTOS"  # παράλληλες ή γωνία εκτός 30°–150°: δεν κόβεται φάλτσα
        t, _ = np.linalg.solve(np.column_stack([a, -b]), simeia_a[k + 1] - simeia_a[k])
        korifes.append(simeia_a[k] + t * a)
    arxi = [m0, *korifes]
    telos = [*korifes, m1]
    for k in range(n):  # φορά κατά την αλυσίδα
        if float((telos[k] - arxi[k]) @ dieuthynsi[k]) < 0:
            dieuthynsi[k] = -dieuthynsi[k]
    if any(abs(float((telos[k] - arxi[k]) @ dieuthynsi[k])) <= platos for k in range(n)):
        return "GONIA-SYGKROUSI"  # ράβδος κοντύτερη από το πλάτος της
    kath = [
        (dieuthynsi[k] + dieuthynsi[k + 1]) / np.linalg.norm(dieuthynsi[k] + dieuthynsi[k + 1]) for k in range(n - 1)
    ]
    megethos = 10.0 * (float(np.ptp(p[:, 0])) + float(np.ptp(p[:, 1])) + 1.0)
    skelh: list[_Meros] = []
    for k in range(n):
        kommati: Any = ypsilo
        if k > 0:
            kommati = kommati.intersection(_imiepipedo(korifes[k - 1], kath[k - 1], 1.0, megethos))
        if k < n - 1:
            kommati = kommati.intersection(_imiepipedo(korifes[k], kath[k], -1.0, megethos))
        if not isinstance(kommati, Polygon) or kommati.is_empty or kommati.interiors:
            return "GONIA-SYGKROUSI"
        kommati = orient(kommati.simplify(1e-9), 1.0)
        pts = np.asarray(kommati.exterior.coords)[:-1]
        mikos = float(((pts - arxi[k]) @ dieuthynsi[k]).max() - ((pts - arxi[k]) @ dieuthynsi[k]).min())
        if mikos <= platos + 1e-6:
            return "GONIA-SYGKROUSI"
        stereo = _stereo(kommati, zmin, zmax)
        if stereo is None:  # pragma: no cover
            return "KAMPYLI"
        kork, tri = stereo
        nk = _katataxi(kork)
        if nk.eidos != "orizontio":
            return "GONIA-SYGKROUSI"
        skelh.append(_Meros(simeia=_apo_kosmo(kork, m, kl_m), tri=tri, k=nk, omada=omada))
    return skelh


def _kopse_kampti(meri: list[_Meros], m: NDArray[np.float64], kl_m: float) -> tuple[list[_Meros], list[str]]:
    """Οι καμπτές οριζόντιες ράβδοι γίνονται σκέλη· όσες δεν κόβονται μένουν ίδιες και γράφονται στην αναφορά."""
    neo: list[_Meros] = []
    anafores: list[str] = []
    for i, me in enumerate(meri):
        if me.k.eidos != "orizontio" or me.k.platos <= _KAMPTI_PLATOS_M:
            neo.append(me)
            continue
        apot = _skeli(me, m, kl_m, i)
        if isinstance(apot, list):
            neo.extend(apot)
            continue
        neo.append(me)
        kodikos = _KODIKOI_KAMPTI[apot]
        anafores.append(f"{kodikos}: z={me.k.zmin:.3f} μήκος {me.k.mikos:.3f} πλάτος {me.k.platos:.3f} μ.")
    return neo, sorted(anafores)


def _idia_ravdos(me: _Meros, x: _Meros) -> bool:
    """Το ίδιο κομμάτι ή σκέλος της ίδιας καμπτής ράβδου."""
    return me is x or (x.omada is not None and me.omada == x.omada)


def _onomasia(meri: list[_Meros], kato: _Meros, koupasti: _Meros) -> None:
    for me in meri:
        if _idia_ravdos(me, koupasti):
            me.eidos, me.object_type = "USERDEFINED", "HANDRAIL"
        elif _idia_ravdos(me, kato):
            me.eidos, me.object_type = "USERDEFINED", "BOTTOMRAIL"
        elif me.k.eidos == "orizontio":
            me.eidos, me.object_type = "USERDEFINED", "RAIL"
        elif me.k.eidos == "katakoryfo":
            if me.k.platos >= _ORTHOSTATIS_MIN:
                me.eidos = "POST"
            else:
                me.eidos, me.object_type = "USERDEFINED", "BALUSTER"
        elif me.k.eidos == "plirosi":  # ΚΑΤ-01: η πλήρωση είναι IfcPlate
            me.eidos, me.object_type = "USERDEFINED", "INFILL"


def _metakinisi(meri: list[_Meros], kato: _Meros, dz_m: float, kl_m: float) -> str | None:
    """Μετακινεί την κάτω ράβδο (και όλα τα σκέλη της) κατά dz και τις άκρες όσων την ακουμπούν· αλλιώς η αιτία."""
    ravdos = [me for me in meri if _idia_ravdos(me, kato)]
    allages: list[tuple[_Meros, str]] = []
    for me in meri:
        if any(me is rv for rv in ravdos):
            continue
        q = me.k
        kontina = [rv for rv in ravdos if q.kalyma.distance(rv.k.kalyma) <= _EPAFI_M]
        if not kontina:
            continue
        kz = kontina[0].k
        if abs(q.zmin - kz.zmax) <= _EPAFI_M:  # πατά πάνω της (κάγκελο): η κάτω άκρη ακολουθεί
            if q.zmax - (q.zmin + dz_m) < _ELAXISTO_M:
                return "SYGKROUSI"
            allages.append((me, "kato_akri"))
        elif abs(q.zmax - kz.zmin) <= _EPAFI_M:  # τη στηρίζει από κάτω: η πάνω άκρη ακολουθεί
            if (q.zmax + dz_m) - q.zmin < _ELAXISTO_M:
                return "SYGKROUSI"
            allages.append((me, "pano_akri"))
        else:
            apo_pano = q.zmin >= kz.zmax and kz.zmax + dz_m > q.zmin - _EPAFI_M  # χτυπά το επόμενο μέρος από πάνω
            apo_kato = q.zmax <= kz.zmin and kz.zmin + dz_m < q.zmax + _EPAFI_M  # ή από κάτω
            if apo_pano or apo_kato:
                return "SYGKROUSI"
    dz = dz_m / kl_m
    for rv in ravdos:
        rv.simeia[:, 2] += dz
        rv.allagi = "metakinisi"
    for me, allagi in allages:
        # οι κορυφές της άκρης που ακουμπά (τοπικό z = κόσμου z, βλ. _pinakas)
        z = me.simeia[:, 2]
        akri = z <= z.min() + _EPAFI_M / kl_m if allagi == "kato_akri" else z >= z.max() - _EPAFI_M / kl_m
        me.simeia[akri, 2] += dz
        me.allagi = allagi
    return None


def _ogkos_m3(simeia_m: NDArray[np.float64], tri: NDArray[np.int64]) -> float | None:
    """Όγκος κλειστού πλέγματος (μ³)· ``None`` αν κάποια ακμή δεν μοιράζεται από ακριβώς δύο τρίγωνα."""
    akmes: dict[tuple[int, int], int] = defaultdict(int)
    for a, b, c in tri:
        for u, v in ((a, b), (b, c), (c, a)):
            akmes[(min(int(u), int(v)), max(int(u), int(v)))] += 1
    if len(tri) == 0 or any(n != 2 for n in akmes.values()):
        return None
    p = simeia_m[tri]
    return abs(float(np.einsum("ij,ij->i", p[:, 0], np.cross(p[:, 1], p[:, 2])).sum()) / 6.0)


def _posotites(me: _Meros, kl_m: float) -> dict[str, float]:
    """Ποσότητες IFC του μέρους, από το πλέγμα ΜΕΤΑ τις αλλαγές (ΚΑΤ-01 Κ3): 1 χιλ. / 1 εκ.² / 1 εκ.³."""
    p = me.simeia * kl_m
    k = _katataxi(p)
    ogkos = _ogkos_m3(p, me.tri)
    q: dict[str, float] = {}
    if me.object_type == "INFILL":
        q["Width"] = round(k.platos, 3)
        # εμβαδό όψης: όγκος / πάχος (ακριβές και για φαλτσωμένη άκρη)· χωρίς κλειστό πλέγμα, περίβλημα × ύψος
        q["GrossArea"] = round(ogkos / k.platos if ogkos and k.platos > 0 else k.mikos * (k.zmax - k.zmin), 4)
    else:
        q["Length"] = round(k.mikos if k.eidos != "katakoryfo" else k.zmax - k.zmin, 3)
    if ogkos is not None:
        q["GrossVolume"] = round(ogkos, 6)
    return {n: v + 0.0 for n, v in q.items()}


def _grapse_posotites(f: Any, r: Any, meros: Any, me: _Meros, kl_m: float) -> dict[str, float]:
    q = _posotites(me, kl_m)
    onoma = "Qto_PlateBaseQuantities" if meros.is_a("IfcPlate") else "Qto_MemberBaseQuantities"
    typoi = {"Length": "IfcQuantityLength", "Width": "IfcQuantityLength", "GrossArea": "IfcQuantityArea"}
    pos = [
        f.create_entity(typoi.get(n, "IfcQuantityVolume"), Name=n, **{_PEDIO[typoi.get(n, "IfcQuantityVolume")]: v})
        for n, v in q.items()
    ]
    eq = f.create_entity(
        "IfcElementQuantity",
        GlobalId=_guid(meros.GlobalId, "kag/qto"),
        OwnerHistory=r.OwnerHistory,
        Name=onoma,
        Quantities=pos,
    )
    f.create_entity(
        "IfcRelDefinesByProperties",
        GlobalId=_guid(meros.GlobalId, "kag/qto/rel"),
        OwnerHistory=r.OwnerHistory,
        RelatedObjects=[meros],
        RelatingPropertyDefinition=eq,
    )
    return q


def _ftiakse_meri(f: Any, r: Any, sr: Any, fs: Any, meri: list[_Meros], kl_m: float) -> list[dict[str, Any]]:
    styl = [s for s in f.get_inverse(fs) if s.is_a("IfcStyledItem")]
    layers = [ly for ly in f.get_inverse(sr) if ly.is_a("IfcPresentationLayerAssignment")]
    ek = 0.01
    seira = sorted(
        meri,
        key=lambda me: (round(me.k.zmin / ek), round(me.k.kentro[0] / ek), round(me.k.kentro[1] / ek), me.k.mikos),
    )
    nea: list[Any] = []
    lista: list[dict[str, Any]] = []
    xrisimopoiimena: dict[str, int] = {}
    for i, me in enumerate(seira, start=1):
        cl = f.create_entity("IfcCartesianPointList3D", CoordList=[tuple(map(float, x)) for x in me.simeia])
        nfs = f.create_entity(
            "IfcTriangulatedFaceSet",
            Coordinates=cl,
            Closed=fs.Closed,
            CoordIndex=[tuple(int(j) + 1 for j in tr) for tr in me.tri],
        )
        for s in styl:
            f.create_entity("IfcStyledItem", Item=nfs, Styles=s.Styles, Name=s.Name)
        nsr = f.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=sr.ContextOfItems,
            RepresentationIdentifier="Body",
            RepresentationType=sr.RepresentationType,
            Items=[nfs],
        )
        for ly in layers:
            ly.AssignedItems = [*ly.AssignedItems, nsr]
        # κλειδί από το ΑΡΧΙΚΟ κομμάτι (πριν από τη μετακίνηση): ίδια GlobalId για κάθε τιμή κενού
        kleidi = f"{round(me.k.kentro[0] / ek)},{round(me.k.kentro[1] / ek)},{round((me.k.zmin + me.k.zmax) / 2 / ek)}"
        xrisimopoiimena[kleidi] = xrisimopoiimena.get(kleidi, 0) + 1
        if xrisimopoiimena[kleidi] > 1:
            kleidi += f"#{xrisimopoiimena[kleidi]}"
        thesi = f.create_entity(
            "IfcLocalPlacement",
            PlacementRelTo=r.ObjectPlacement,
            RelativePlacement=f.create_entity(
                "IfcAxis2Placement3D", Location=f.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0))
            ),
        )
        meros = f.create_entity(
            "IfcPlate" if me.object_type == "INFILL" else "IfcMember",
            GlobalId=_guid(r.GlobalId, f"kag/{kleidi}"),
            OwnerHistory=r.OwnerHistory,
            Name=f"{r.Name or r.GlobalId}_{me.object_type or me.eidos}_{i:02d}",
            ObjectType=me.object_type,
            ObjectPlacement=thesi,
            Representation=f.create_entity("IfcProductDefinitionShape", Representations=[nsr]),
            Tag=r.Tag,
            PredefinedType=me.eidos,
        )
        nea.append(meros)
        posotites = _grapse_posotites(f, r, meros, me, kl_m)
        z = me.simeia[:, 2] * kl_m
        lista.append(
            {
                "global_id": meros.GlobalId,
                "onoma": meros.Name,
                "eidos": me.object_type or me.eidos,
                "allagi": me.allagi,
                "zmin_prin_m": round(me.k.zmin, 3) + 0.0,
                "ypsos_meta_m": round(float(z.max() - z.min()), 3) + 0.0,
                "posotites": posotites,
            }
        )
    # υλικό και ομάδες ακολουθούν τα μέρη· τύπος και ιδιότητες κάγκελου μένουν μόνο στο IfcRailing
    for rel in f.get_inverse(r):
        if rel.is_a("IfcRelAssociatesMaterial") or rel.is_a("IfcRelAssignsToGroup"):
            rel.RelatedObjects = [*rel.RelatedObjects, *nea]
    f.create_entity(
        "IfcRelAggregates",
        GlobalId=_guid(r.GlobalId, "kag/omada"),
        OwnerHistory=r.OwnerHistory,
        Name="ΚΑΓ-01",
        RelatingObject=r,
        RelatedObjects=nea,
    )
    ifcopenshell.api.geometry.unassign_representation(f, product=r, representation=sr)
    ifcopenshell.api.geometry.remove_representation(f, representation=sr)
    return lista


def _kagkelo(r: Any, aktines: _Aktines, kl_m: float, keno: float) -> tuple[dict[str, Any], _Sxedio | None]:
    orofos = orofos_tou(r)
    g: dict[str, Any] = {
        "global_id": r.GlobalId,
        "onoma": r.Name,
        "orofos": None if orofos is None else (orofos.Name or orofos.GlobalId),
        "energeia": "paraleipsi",
        "aitia": None,
        "keno_prin_m": None,
        "keno_meta_m": None,
        "dz_m": None,
        "kato_ravdos_z_prin_m": None,
        "kato_ravdos_z_meta_m": None,
        "meri": [],
    }
    if getattr(r, "PredefinedType", None) == "HANDRAIL":
        g["aitia"] = "KOUPASTI"
        return g, None
    if _meri(r):
        g["aitia"] = "MERI"
        return g, None
    fset = _faceset(r)
    if isinstance(fset, str):
        g["aitia"] = fset
        return g, None
    sr, fs = fset
    m = _pinakas(r)
    if m is None:
        g["aitia"] = "OXI-KATAKORYFO"
        return g, None
    meri = _xorise(fs, m, kl_m)
    oriz = [me for me in meri if me.k.eidos == "orizontio"]
    if len(meri) < 2 or len(oriz) < 2:
        g["aitia"] = "ENIAIO"
        return g, None
    meri, anafores = _kopse_kampti(meri, m, kl_m)  # ΚΑΤ-01 Κ2β: οι καμπτές ράβδοι γίνονται σκέλη
    if anafores:
        g["anafores"] = anafores
    oriz = [me for me in meri if me.k.eidos == "orizontio"]
    kato = min(oriz, key=lambda me: (me.k.zmin, -me.k.mikos))
    koupasti = max(oriz, key=lambda me: (me.k.zmax, me.k.mikos))
    epif = _epifaneies(aktines, kato.k)
    if not epif:
        g["aitia"] = "XORIS-EPIFANEIA"
        return g, None
    keno_prin = kato.k.zmin - max(epif)
    g["keno_prin_m"] = round(keno_prin, 3) + 0.0
    g["kato_ravdos_z_prin_m"] = round(kato.k.zmin, 3) + 0.0
    if KENO_ORIA_M[0] - 1e-6 <= keno_prin <= KENO_ORIA_M[1] + 1e-6:
        # σωστό κενό: γίνεται μέρη μόνο αν βρεθεί σε γωνία (βλ. _gonies)
        g["energeia"], g["aitia"] = "entos", "ENTOS"
        _onomasia(meri, kato, koupasti)
        return g, _Sxedio(r, g, sr, fs, m, meri, entos=True)
    dz = keno - keno_prin
    aitia = _metakinisi(meri, kato, dz, kl_m)
    if aitia is not None:
        g["aitia"] = aitia
        return g, None
    _onomasia(meri, kato, koupasti)
    g["energeia"] = "diorthothike"
    g["dz_m"] = round(dz, 3) + 0.0
    g["kato_ravdos_z_meta_m"] = round(kato.k.zmin + dz, 3) + 0.0
    return g, _Sxedio(r, g, sr, fs, m, meri, entos=False)


def _apo_kosmo(w: NDArray[np.float64], m: NDArray[np.float64], kl_m: float) -> NDArray[np.float64]:
    """Αντίστροφο του _kosmos: συντεταγμένες κόσμου (μέτρα) → τοπικές (μονάδες αρχείου)."""
    return np.asarray((w / kl_m - m[:3, 3]) @ np.linalg.inv(m[:3, :3].T), dtype=np.float64)


def _pros_gonia(
    w: NDArray[np.float64], kentro: NDArray[np.float64], axonas: NDArray[np.float64], p: NDArray[np.float64]
) -> NDArray[np.float64] | None:
    """Ο άξονας με φορά προς το σημείο p, αν η μία άκρη της ράβδου είναι κοντά στο p· αλλιώς None."""
    s = (w[:, :2] - p) @ axonas
    a = axonas if abs(float(s.max())) <= abs(float(s.min())) else -axonas
    s = (w[:, :2] - p) @ a
    return a if abs(float(s.max())) <= _GONIA_ANOXI_M else None


def _falt(
    w: NDArray[np.float64], a: NDArray[np.float64], p: NDArray[np.float64], n: NDArray[np.float64]
) -> NDArray[np.float64] | None:
    """Η άκρη της ράβδου (κορυφές με τη μεγαλύτερη αξονική θέση) προβάλλεται κατά τον άξονα στο επίπεδο (p, n)."""
    s = (w[:, :2] - p) @ a
    akri = s >= s.max() - _EPAFI_M
    t = -((w[akri, :2] - p) @ n) / float(n @ a)
    if (~akri).any() and float((s[akri] + t).min()) <= float(s[~akri].max()) + _ELAXISTO_M:  # pragma: no cover
        return None  # η φάλτσα θα «περνούσε» την άλλη άκρη: μόνο σε ράβδο πιο κοντή από το πλάτος της
    neo = w.copy()
    neo[akri, :2] += t[:, None] * a
    return neo


def _onoma(me: _Meros) -> str:
    return me.object_type or me.eidos


def _gonia(sa: _Sxedio, sb: _Sxedio, kl_m: float) -> dict[str, Any] | None:
    """Φάλτσα ένωση των οριζόντιων ράβδων δύο κάγκελων και κοινοί ορθοστάτες· None αν δεν σχηματίζουν γωνία."""
    wa = [_kosmos(me.simeia, sa.m, kl_m) for me in sa.meri]
    wb = [_kosmos(me.simeia, sb.m, kl_m) for me in sb.meri]
    ypopsifia: list[tuple[float, int, int]] = []
    lyseis: dict[tuple[int, int], tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]] = {}
    for i, ma in enumerate(sa.meri):
        if ma.k.eidos != "orizontio":
            continue
        for j, mb in enumerate(sb.meri):
            if mb.k.eidos != "orizontio" or ma.k.kalyma.distance(mb.k.kalyma) > _GONIA_ANOXI_M:
                continue
            za = (float(wa[i][:, 2].min()), float(wa[i][:, 2].max()))
            zb = (float(wb[j][:, 2].min()), float(wb[j][:, 2].max()))
            if min(za[1], zb[1]) - max(za[0], zb[0]) <= 0.0:  # όχι στο ίδιο ύψος
                continue
            a0, b0 = np.asarray(ma.k.axonas), np.asarray(mb.k.axonas)
            det = float(a0[0] * b0[1] - a0[1] * b0[0])
            if abs(det) < _GONIA_SIN_MIN:  # παράλληλες ή σχεδόν
                continue
            ca, cb = np.asarray(ma.k.kentro), np.asarray(mb.k.kentro)
            t, _ = np.linalg.solve(np.column_stack([a0, -b0]), cb - ca)
            p = ca + t * a0
            a, b = _pros_gonia(wa[i], ca, a0, p), _pros_gonia(wb[j], cb, b0, p)
            if a is None or b is None:
                continue
            ypopsifia.append((abs(sum(za) - sum(zb)) / 2, i, j))
            lyseis[(i, j)] = (p, a, b)
    if not ypopsifia:
        return None
    zeugaria: list[tuple[int, int]] = []
    piasmena_a: set[int] = set()
    piasmena_b: set[int] = set()
    for _, i, j in sorted(ypopsifia):
        if i not in piasmena_a and j not in piasmena_b:
            zeugaria.append((i, j))
            piasmena_a.add(i)
            piasmena_b.add(j)
    p0, a0, b0 = lyseis[zeugaria[0]]
    gonia: dict[str, Any] = {
        "kagkela": [sa.r.GlobalId, sb.r.GlobalId],
        "simeio_m": [round(float(x), 3) + 0.0 for x in p0],
        "gonia_deg": round(float(np.degrees(np.arccos(np.clip(a0 @ b0, -1.0, 1.0)))), 1) + 0.0,
        "energeia": "fali",
        "aitia": None,
        "ravdoi": [],
        "koinoi_orthostates": [],
    }
    nea: list[tuple[_Meros, NDArray[np.float64], _Meros, NDArray[np.float64]]] = []
    for i, j in zeugaria:
        p, a, b = lyseis[(i, j)]
        n = (a - b) / float(np.linalg.norm(a - b))  # κάθετο στη διχοτόμο: η Α μένει από την αρνητική πλευρά
        na, nb = _falt(wa[i], a, p, n), _falt(wb[j], b, p, n)
        if na is None or nb is None:  # pragma: no cover - βλ. _falt
            gonia["energeia"], gonia["aitia"] = "paraleipsi", "GONIA-SYGKROUSI"
            return gonia
        nea.append((sa.meri[i], na, sb.meri[j], nb))
        gonia["ravdoi"].append(
            {
                "a": _onoma(sa.meri[i]),
                "b": _onoma(sb.meri[j]),
                "skali_m": round(float(wa[i][:, 2].max() - wb[j][:, 2].max()), 3) + 0.0,
            }
        )
    for ma, na, mb, nb in nea:
        for me, w, sx in ((ma, na, sa), (mb, nb, sb)):
            me.simeia = _apo_kosmo(w, sx.m, kl_m)
            me.allagi = "fali" if me.allagi is None else f"{me.allagi}+fali"
    # ορθοστάτες στο ίδιο σημείο: μένει ένας, του πρώτου κάγκελου
    orth_a = [me for me in sa.meri if me.k.eidos == "katakoryfo"]
    diplo = [
        me
        for me in sb.meri
        if me.k.eidos == "katakoryfo"
        and any(ma.k.kalyma.intersection(me.k.kalyma).area > _KOINO_EMBADO_M2 for ma in orth_a)
    ]
    sb.meri = [me for me in sb.meri if all(me is not d for d in diplo)]
    gonia["koinoi_orthostates"] = [_onoma(me) for me in diplo]
    sa.gonies += 1
    sb.gonies += 1
    return gonia


def _gonies(sxedia: list[_Sxedio], kl_m: float) -> list[dict[str, Any]]:
    lista: list[dict[str, Any]] = []
    for i, sa in enumerate(sxedia):
        for sb in sxedia[i + 1 :]:
            gonia = _gonia(sa, sb, kl_m)
            if gonia is not None:
                lista.append(gonia)
    return lista


def arxeio_anaforas(exodos: Path) -> Path:
    """Η αναφορά γράφεται δίπλα στο νέο IFC: ``<όνομα>.kagkela_keno.json``."""
    return exodos.with_name(exodos.name + ".kagkela_keno.json")


def _elegxos_exodou(eisodos: Path, exodos: Path, antikatastasi: bool) -> None:
    """Ασφάλεια εξόδου, όπως στο ``kagkela.vivliothiki``: το IFC εισόδου δεν γράφεται ποτέ."""
    pliris = exodos.resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in pliris.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {pliris}")
    if eisodos.resolve() == pliris or (exodos.exists() and eisodos.samefile(exodos)):
        raise ValueError("η έξοδος πρέπει να είναι νέο αρχείο: το IFC εισόδου μόνο διαβάζεται")
    if not antikatastasi:
        for p in (exodos, arxeio_anaforas(exodos)):
            if p.exists():
                raise ValueError(f"υπάρχει ήδη: {p} (για αντικατάσταση: --force)")


def diorthosi(
    eisodos: Path,
    exodos: Path,
    keno: float = KENO_STOXOS_M,
    antikatastasi: bool = False,
    ola_se_meri: bool = False,
) -> Apotelesma:
    """Διαβάζει το IFC (μόνο ανάγνωση), διορθώνει το κάτω κενό των κάγκελων και γράφει ΝΕΟ αρχείο.

    ``ola_se_meri=True`` (ΚΑΤ-01 Κ1): και το κάγκελο με σωστό κενό χωρίς γωνία γίνεται μέρη, χωρίς μετακίνηση
    (``energeia = "meri"``, ``dz_m = 0``). Οι παρακάμψεις (κουπαστή, μέρη ήδη, ενιαίο …) μένουν ίδιες."""
    eisodos, exodos = Path(eisodos), Path(exodos)
    if not eisodos.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {eisodos}")
    _elegxos_exodou(eisodos, exodos, antikatastasi)
    if not KENO_ORIA_M[0] - 1e-9 <= keno <= KENO_ORIA_M[1] + 1e-9:
        raise ValueError(f"το κενό πρέπει να είναι {KENO_ORIA_M[0]:.2f}–{KENO_ORIA_M[1]:.2f} μ. (δόθηκε {keno})")
    f = ifcopenshell.open(str(eisodos))
    kl_m = float(uun.calculate_unit_scale(f, "LENGTHUNIT"))
    kagkela: list[Any] = sorted(f.by_type("IfcRailing"), key=lambda e: str(e.GlobalId))
    kagkela_ids = {int(e.id()) for e in kagkela} | {int(m.id()) for r in kagkela for m in _meri(r)}
    domika = _domika(f, kagkela_ids)
    plegmata = plegmata_ifc(f, domika)
    aktines = _Aktines([plegmata[e.id()] for e in domika if e.id() in plegmata])
    lista: list[dict[str, Any]] = []
    sxedia: list[_Sxedio] = []
    for r in kagkela:
        g, sx = _kagkelo(r, aktines, kl_m, keno)
        lista.append(g)
        if sx is not None:
            sxedia.append(sx)
    gonies = _gonies(sxedia, kl_m)
    for sx in sxedia:
        if sx.entos and not sx.gonies and not ola_se_meri:
            continue
        if sx.entos:
            sx.g["energeia"], sx.g["aitia"], sx.g["dz_m"] = ("gonia" if sx.gonies else "meri"), None, 0.0
            sx.g["kato_ravdos_z_meta_m"] = sx.g["kato_ravdos_z_prin_m"]
        sx.g["meri"] = _ftiakse_meri(f, sx.r, sx.sr, sx.fs, sx.meri, kl_m)
    exodos.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(exodos))
    # επαλήθευση: το νέο αρχείο μετριέται ξανά με τον έλεγχο ΚΑΓ-01
    meta = {g["global_id"]: g for g in kagkela_elegxos(exodos).dedomena["kagkela"]}
    for g in lista:
        if g["energeia"] in ("diorthothike", "gonia", "meri"):
            g["keno_meta_m"] = meta[g["global_id"]]["kato_keno_min_m"]
    lista.sort(key=lambda g: (str(g["orofos"]), str(g["onoma"]), g["global_id"]))
    aities: dict[str, int] = defaultdict(int)
    for g in lista:
        if g["energeia"] == "paraleipsi":
            aities[str(g["aitia"])] += 1
    anafora: dict[str, Any] = {
        "prosarmogeas": PROSARMOGEAS,
        "eisodos": {"arxeio": eisodos.name, "sha256": _sha(eisodos)},
        "exodos": {"arxeio": exodos.name, "sha256": _sha(exodos)},
        "oria": {"keno_stoxos_m": keno, "keno_oria_m": list(KENO_ORIA_M)},
        "synopsi": {
            "kagkela": len(lista),
            "diorthothikan": sum(1 for g in lista if g["energeia"] == "diorthothike"),
            "entos": sum(1 for g in lista if g["energeia"] == "entos"),
            "mono_gonia": sum(1 for g in lista if g["energeia"] == "gonia"),
            "gonies": sum(1 for x in gonies if x["energeia"] == "fali"),
            "paraleipsi": dict(sorted(aities.items())),
        },
        "kagkela": lista,
        "gonies": gonies,
    }
    if ola_se_meri:
        anafora["oria"]["ola_se_meri"] = True
        anafora["synopsi"]["mono_meri"] = sum(1 for g in lista if g["energeia"] == "meri")
    return Apotelesma(arxeio=exodos, anafora=anafora)
