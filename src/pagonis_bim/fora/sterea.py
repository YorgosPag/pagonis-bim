"""ΦΟΡΑ-01, πύλη έκδοσης: κάθε στερεό του IFC κλειστό, με κάθετες προς τα έξω, και κανένα πάνω σε κούφωμα.

* Διαβάζονται τα τρίγωνα όπως είναι ΓΡΑΜΜΕΝΑ στο αρχείο: η μηχανή γεωμετρίας μπορεί να διορθώνει σιωπηλά τη φορά.
* ``anoixto``: λείπει όψη ή κάποια κοιτά ανάποδα. Σε κλειστό στερεό (θεώρημα απόκλισης) το άθροισμα των εμβαδών με
  φορά είναι 0 και οι ροπές τους Σ x_i·n_j είναι ο όγκος στη διαγώνιο και 0 αλλού. Το άθροισμα μόνο του δεν φτάνει:
  μηδενίζεται και όταν λείπουν δύο απέναντι ίσες όψεις. Οι ροπές δεν πειράζονται από κορυφές T ούτε από διπλές όψεις.
* ``anapodo``: κλειστό, αλλά ο όγκος με πρόσημο είναι αρνητικός.
* ``skepazei``: όψη τοίχου, επένδυσης ή πλάκας περνά μπροστά ή μέσα από κούφωμα. Τα ``IfcOpeningElement`` του
  στοιχείου αφαιρούνται πρώτα, γιατί το γραμμένο πλέγμα δεν δείχνει τα ανοίγματά του.
* Ό,τι δεν μπορεί να ελεγχθεί μετριέται στη σύνοψη ως ``den_elegxthikan``, ποτέ σιωπηλά σωστό.
* Δηλωμένες εξαιρέσεις: προαιρετικό αρχείο του έργου. Δεν κρύβονται, μετριούνται πάντα.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.geom as geom
import ifcopenshell.util.placement as upl
import ifcopenshell.util.unit as uun
import numpy as np
import shapely

from .ifc import PROSARMOGEAS, Apotelesma, _facesets, _sha, _trigona

Pinakas = np.ndarray[Any, np.dtype[np.float64]]

ANOIXTO_M2 = 1e-4  # χωρίς πηγή: τα κλειστά στερεά μετρήθηκαν κάτω από 1 τ.εκ. Όχι ποσοστό, κρύβει στενές όψεις
OGKOS_M3 = 1e-5
SKEPASMA_M2 = 0.05  # χωρίς πηγή: μικρότερη επαφή είναι το πάτημα του πλαισίου στον τοίχο
PERITHORIO_M = 0.12  # το πλαίσιο πατά ως τόσο στον τοίχο, δεν μετρά ως σκέπασμα
LOGOS_STRAMMENOU = 0.8  # χωρίς πηγή: κάτω από αυτό το κούφωμα είναι στραμμένο στους άξονες
PERITHORIO_YPSOS_M = 0.35  # το ίδιο πάνω και κάτω, όπου μπορεί να υπάρχει κουτί ρολού
SKEPAZOUN = ("IfcWall", "IfcCovering", "IfcSlab")
EIDI = ("anoixto", "anapodo", "skepazei")
EKTOS = ("IfcSpace", "IfcOpeningElement", "IfcVirtualElement", "IfcAnnotation")


@dataclass(frozen=True)
class Metra:
    epifaneia: float
    anoixti_opsi: float  # τ.μ. όψης που λείπουν ή κοιτούν ανάποδα (κάτω όριο)
    ogkos: float  # έχει νόημα μόνο σε κλειστό στερεό

    @property
    def eidos(self) -> str | None:
        if self.anoixti_opsi > ANOIXTO_M2:
            return "anoixto"
        return "anapodo" if self.ogkos < -OGKOS_M3 else None


def metra(trigona: Pinakas) -> Metra:
    """Επιφάνεια, ανοιχτή όψη και όγκος με πρόσημο για τρίγωνα (n, 3, 3) σε μέτρα."""
    q = trigona - trigona.reshape(-1, 3).mean(axis=0)
    n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]) / 2
    ropes = q.mean(axis=1).T @ n
    ogkos = float(np.median(np.diag(ropes)))
    diastaseis = np.maximum(np.ptp(q.reshape(-1, 3), axis=0), 1e-3)
    leipei = float((np.abs(ropes - ogkos * np.eye(3)) / diastaseis[:, None]).max())
    return Metra(float(np.linalg.norm(n, axis=1).sum()), max(float(np.linalg.norm(n.sum(axis=0))), leipei), ogkos)


def _trigona_kosmou(el: Any, klimaka: float) -> Pinakas | None:
    m = upl.get_local_placement(el.ObjectPlacement) if el.ObjectPlacement else np.eye(4)
    o = []
    for fs in _facesets(el):
        s, t = _trigona(fs)
        o.append(((np.c_[s, np.ones(len(s))] @ m.T)[:, :3] * klimaka)[t])
    return np.concatenate(o) if o else None


def _alla_sterea(el: Any) -> bool:
    """Σώμα (και) από στερεά που δεν είναι γραμμένα τρίγωνα, π.χ. εξώθηση."""

    def trigonika(i: Any) -> bool:
        if i.is_a("IfcMappedItem"):
            return all(trigonika(x) for x in i.MappingSource.MappedRepresentation.Items)
        return bool(i.is_a("IfcTriangulatedFaceSet"))

    anaparastasi = getattr(el, "Representation", None)
    somata = [r for r in anaparastasi.Representations if r.RepresentationIdentifier == "Body"] if anaparastasi else []
    return any(not trigonika(i) for r in somata for i in r.Items)


def _strammeno(simeia: Pinakas) -> bool:
    """Κούφωμα που δεν είναι παράλληλο στους άξονες: το περίγραμμά του πιάνει μικρό μέρος του ορθογωνίου του."""
    k = shapely.MultiPoint(simeia[:, :2]).convex_hull
    o = shapely.box(*k.bounds)
    return bool(o.area > 0 and shapely.oriented_envelope(k).area < LOGOS_STRAMMENOU * o.area)


def diavase_eksaireseis(p: Path) -> dict[tuple[str, str], str]:
    """``{"eksaireseis": [{"global_id", "eidos", "aitia"}]}`` → (GlobalId, είδος): αιτία. Όλα υποχρεωτικά."""
    try:
        grammes = json.loads(p.read_text(encoding="utf-8"))["eksaireseis"]
        o = {(str(g["global_id"]), str(g["eidos"])): str(g["aitia"]).strip() for g in grammes}
    except (OSError, KeyError, TypeError, json.JSONDecodeError) as e:
        raise ValueError(f"{p.name}: κάθε εξαίρεση θέλει global_id, eidos, aitia ({e})") from e
    if len(o) != len(grammes):
        raise ValueError(f"{p.name}: η ίδια εξαίρεση γράφεται δύο φορές")
    for (g, eidos), aitia in o.items():
        if eidos not in EIDI or not aitia:
            raise ValueError(f"{p.name}: {g}: άγνωστο είδος «{eidos}» ή κενή αιτία")
    return o


def _meri(el: Any) -> list[Any]:
    return [el, *(m for r in el.IsDecomposedBy for x in r.RelatedObjects for m in _meri(x))]


def _anoigmata(el: Any, j: int) -> list[Any]:
    """Τα ανοίγματα του στοιχείου ως ορθογώνια στην όψη (άξονας ``j``, ύψος)."""
    o = []
    rythmiseis = geom.settings()  # type: ignore[no-untyped-call]
    rythmiseis.set("use-world-coords", True)
    for r in getattr(el, "HasOpenings", ()) or ():
        g: Any = geom.create_shape(rythmiseis, r.RelatedOpeningElement)
        v = np.asarray(g.geometry.verts, dtype=np.float64).reshape(-1, 3)
        o.append(shapely.box(v[:, j].min(), v[:, 2].min(), v[:, j].max(), v[:, 2].max()))
    return o


def _skepasma(el: Any, p: Pinakas, lo: Any, hi: Any) -> float:
    """Εμβαδό του στοιχείου μπροστά στο καθαρό μέρος ενός κουφώματος με όρια ``lo``, ``hi``."""
    i = 0 if hi[0] - lo[0] < hi[1] - lo[1] else 1
    j = 1 - i
    if hi[j] - lo[j] <= 2 * PERITHORIO_M or hi[2] - lo[2] <= 2 * PERITHORIO_YPSOS_M:
        return 0.0
    katharo = shapely.box(
        lo[j] + PERITHORIO_M, lo[2] + PERITHORIO_YPSOS_M, hi[j] - PERITHORIO_M, hi[2] - PERITHORIO_YPSOS_M
    )
    konta = (
        (np.ptp(p[:, :, i], axis=1) < 1e-3) & (p[:, 0, i] > lo[i] - PERITHORIO_M) & (p[:, 0, i] < hi[i] + PERITHORIO_M)
    )
    tri = shapely.polygons(p[konta][:, :, [j, 2]])
    tri = tri[shapely.area(tri) > 1e-7]
    if not len(tri):
        return 0.0
    opsi = shapely.union_all(tri).intersection(katharo)
    if opsi.area <= SKEPASMA_M2:
        return 0.0
    return float(opsi.difference(shapely.union_all(_anoigmata(el, j))).area)


def elegxos_stereon(eisodos: Path, eksaireseis: Path | None = None, eksaireseis_prin: Path | None = None) -> Apotelesma:
    """Πύλη έκδοσης. Σταματά σε εύρημα έξω από τις ``eksaireseis`` και σε εξαίρεση που δεν υπήρχε στις ``prin``."""
    if not eisodos.is_file():
        raise ValueError(f"δεν υπάρχει το {eisodos}")
    if eksaireseis_prin is not None and eksaireseis is None:
        raise ValueError("η προηγούμενη λίστα εξαιρέσεων θέλει και τη σημερινή")
    dilomenes = diavase_eksaireseis(eksaireseis) if eksaireseis is not None else {}
    prin = diavase_eksaireseis(eksaireseis_prin) if eksaireseis_prin is not None else dilomenes
    f = ifcopenshell.open(str(eisodos))
    klimaka = float(uun.calculate_unit_scale(f))
    somata: dict[int, tuple[Any, Pinakas]] = {}
    evrimata: list[dict[str, Any]] = []
    den_elegxthikan: list[dict[str, Any]] = []

    def grapse(el: Any, eidos: str, m2: float, **alla: Any) -> None:
        evrimata.append(
            {
                "global_id": el.GlobalId,
                "onoma": el.Name,
                "klasi": el.is_a(),
                "eidos": eidos,
                "m2": round(m2, 4),
                "aitia_eksairesis": dilomenes.get((el.GlobalId, eidos)),
                **alla,
            }
        )

    def xoris_elegxo(el: Any, giati: str) -> None:
        den_elegxthikan.append({"global_id": el.GlobalId, "onoma": el.Name, "klasi": el.is_a(), "giati": giati})

    stoixeia: list[Any] = sorted(f.by_type("IfcElement"), key=lambda e: e.GlobalId)
    for el in stoixeia:
        if any(el.is_a(k) for k in EKTOS):
            continue
        alla = _alla_sterea(el)
        if alla:
            xoris_elegxo(el, "stereo_xoris_grammena_trigona")
        p = _trigona_kosmou(el, klimaka)
        if p is None:
            if not any(_facesets(m) or _alla_sterea(m) for m in _meri(el)):
                xoris_elegxo(el, "xoris_geometria")
            continue
        somata[el.id()] = (el, p)
        m = metra(p)
        if m.eidos:
            ogkos = {"ogkos_m3": round(m.ogkos, 5)} if m.eidos == "anapodo" else {}
            grapse(el, m.eidos, m.anoixti_opsi, **ogkos)
    skepazoun = [
        (el, p, p.min(axis=(0, 1)), p.max(axis=(0, 1)))
        for el, p in somata.values()
        if any(el.is_a(k) for k in SKEPAZOUN)
    ]
    for k in sorted((*f.by_type("IfcWindow"), *f.by_type("IfcDoor")), key=lambda e: e.GlobalId):
        meri = [somata[m.id()][1] for m in _meri(k) if m.id() in somata]
        if not meri:
            if any(_alla_sterea(m) for m in _meri(k)):
                xoris_elegxo(k, "koufoma_xoris_grammena_trigona")
            continue
        simeia = np.concatenate(meri).reshape(-1, 3)
        if _strammeno(simeia):
            xoris_elegxo(k, "koufoma_strammeno")
            continue
        lo, hi = simeia.min(axis=0), simeia.max(axis=0)
        for el, p, a, b in skepazoun:
            if (a > hi + PERITHORIO_M).any() or (b < lo - PERITHORIO_M).any():
                continue
            m2 = _skepasma(el, p, lo, hi)
            if m2 > SKEPASMA_M2:
                grapse(el, "skepazei", m2, koufoma=k.GlobalId, koufoma_onoma=k.Name)
    ektos_listas = sum(x["aitia_eksairesis"] is None for x in evrimata)
    nees = sorted(set(dilomenes) - set(prin))
    lythikan = sorted(set(dilomenes) - {(x["global_id"], x["eidos"]) for x in evrimata})
    synopsi = {
        "sterea": len(somata),
        **{e: sum(x["eidos"] == e for x in evrimata) for e in EIDI},
        "den_elegxthikan": len(den_elegxthikan),
        "eksaireseis": len(dilomenes),
        "eksaireseis_pou_lythikan": len(lythikan),
        "nees_eksaireseis": len(nees),
        "ektos_listas": ektos_listas,
        "apomenoun": ektos_listas + len(nees),
    }
    return Apotelesma(
        {
            "ergaleio": PROSARMOGEAS,
            "eisodos": {"arxeio": eisodos.name, "sha256": _sha(eisodos)},
            "eksaireseis": {"arxeio": eksaireseis.name, "sha256": _sha(eksaireseis)} if eksaireseis else None,
            "eksaireseis_prin": (
                {"arxeio": eksaireseis_prin.name, "sha256": _sha(eksaireseis_prin)} if eksaireseis_prin else None
            ),
            "synopsi": synopsi,
            "stoixeia": evrimata,
            "den_elegxthikan": den_elegxthikan,
            "eksaireseis_pou_lythikan": [{"global_id": g, "eidos": e} for g, e in lythikan],
            "nees_eksaireseis": [{"global_id": g, "eidos": e} for g, e in nees],
        },
        None,
    )
