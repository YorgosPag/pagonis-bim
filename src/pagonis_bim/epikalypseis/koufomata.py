"""Έλεγχος κουφωμάτων (ΚΟΥΦ-3D-01, pagonis-elegxoi#467)· μόνο ανάγνωση, στην ίδια αναφορά με τις επικαλύψεις.

Για κάθε κούφωμα (IfcWindow / IfcDoor που δεν είναι μέρος άλλου κουφώματος) και τα μέρη του (IfcRelAggregates):

* **ρολό**: δύο μέρη του ρολού (ρολό, κουτί, οδηγός, άξονας, φυλλαράκια, κουρτίνα) που είναι διπλά ή έχουν κοινό
  όγκο. Οι εμφωλεύσεις που λέει η παράμετρος (π.χ. τυλιγμένο ρολό μέσα στο κουτί) μετριούνται χωριστά, όχι ως εύρημα.
* **υαλοπίνακας**: μέρος με όνομα / ObjectType υαλοπίνακα που δεν έχει διαφανές υλικό (Transparency κάτω από όριο ή
  κανένα στυλ). Στην οθόνη φαίνεται σαν σκούρο «πέπλο» πίσω από το ρολό.
* **όροφος**: ο όροφος που δηλώνει το IFC (IfcRelContainedInSpatialStructure) δεν είναι ο όροφος της στάθμης του
  στοιχείου (ο ψηλότερος όροφος με στάθμη ≤ κάτω άκρη του στοιχείου + ανοχή).

Δίνει επίσης, χωρίς να το κάνει εύρημα, πόσο ύψος του υαλοπίνακα καλύπτει το ρολό. Το IFC δεν αλλάζει.
"""

from __future__ import annotations

import itertools
import uuid
from collections import Counter
from typing import Any

import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import ifcopenshell.util.unit as uun
import numpy as np

from .elegxos import Parametroi, Stoixeio, _diplo, koinos_ogkos

EIDI = {
    "rolo_diplo": "διπλό μέρος ρολού",
    "rolo_epikalypsi": "επικαλυπτόμενα μέρη ρολού",
    "yalos_adiafanis": "υαλοπίνακας χωρίς διαφανές υλικό",
    "orofos": "όροφος στοιχείου ≠ όροφος στάθμης",
}


def _keimeno(e: Any) -> str:
    return f"{e.Name or ''} {getattr(e, 'ObjectType', None) or ''}".upper()


def _tairiazei(e: Any, onomata: tuple[str, ...]) -> bool:
    k = _keimeno(e)
    return any(o.upper() in k for o in onomata)


def _onoma_merous(e: Any, onomata: tuple[str, ...]) -> str:
    """Το πρώτο ταίριασμα της λίστας (π.χ. «ΚΟΥΤΙ_ΡΟΛΟΥ» πριν από «ΡΟΛΟ»): η σειρά της παραμέτρου μετρά."""
    k = _keimeno(e)
    return next((o for o in onomata if o.upper() in k), "")


# ---------------------------------------------------------------- διαφάνεια


def _diafaneies_styl(styled: Any) -> list[float]:
    ap: list[float] = []
    for si in styled or ():
        for s in si.Styles or ():
            for x in s.Styles if s.is_a("IfcPresentationStyleAssignment") else (s,):
                if not x.is_a("IfcSurfaceStyle"):
                    continue
                for y in x.Styles or ():
                    if y.is_a("IfcSurfaceStyleShading"):
                        ap.append(float(getattr(y, "Transparency", None) or 0.0))
    return ap


def _stoixeia_anaparastasis(items: Any, vathos: int = 0) -> list[float]:
    ap: list[float] = []
    for it in items or ():
        ap += _diafaneies_styl(getattr(it, "StyledByItem", None))
        if it.is_a("IfcMappedItem") and vathos < 5:
            ap += _stoixeia_anaparastasis(it.MappingSource.MappedRepresentation.Items, vathos + 1)
    return ap


def diafaneia(e: Any) -> tuple[float | None, str]:
    """Η διαφάνεια που βλέπει ο renderer: στυλ του γεωμετρικού στοιχείου, αλλιώς του υλικού· (None, "") αν δεν έχει."""
    if e.Representation is not None:
        t = []
        for r in e.Representation.Representations:
            t += _stoixeia_anaparastasis(r.Items)
        if t:
            return max(t), "γεωμετρία"
    t = []
    onomata = []
    for m in uel.get_materials(e) or ():
        onomata.append(str(getattr(m, "Name", "") or ""))
        for dr in getattr(m, "HasRepresentation", None) or ():
            for r in dr.Representations:
                t += _diafaneies_styl([i for i in r.Items if i.is_a("IfcStyledItem")])
    if t:
        return max(t), "υλικό " + ", ".join(sorted(set(onomata)))
    return None, "υλικό " + ", ".join(sorted(set(onomata))) if onomata else ""


# ---------------------------------------------------------------- όροφοι


def stathmes_orofon(f: Any) -> list[tuple[float, str]]:
    """(στάθμη σε μέτρα στον κόσμο, όνομα) για κάθε IfcBuildingStorey, από το placement (αλλιώς το Elevation)."""
    kl = uun.calculate_unit_scale(f)
    ap = []
    for o in f.by_type("IfcBuildingStorey"):
        if o.ObjectPlacement is not None:
            z = float(upl.get_local_placement(o.ObjectPlacement)[2, 3]) * kl
        else:
            z = float(o.Elevation or 0.0) * kl
        ap.append((z, str(o.Name or o.GlobalId)))
    return sorted(ap)


def orofos_stathmis(stathmes: list[tuple[float, str]], zmin: float, anoxi: float) -> str:
    onoma = stathmes[0][1] if stathmes else "—"
    for z, o in stathmes:
        if z <= zmin + anoxi:
            onoma = o
    return onoma


def _amesos_orofos(e: Any) -> str | None:
    c = uel.get_container(e)
    return None if c is None else str(c.Name or c.GlobalId)


# ---------------------------------------------------------------- έλεγχος


def _perigrafi(e: Any) -> dict[str, Any]:
    return {"global_id": str(e.GlobalId), "klasi": e.is_a(), "onoma": e.Name or ""}


def _evrima(
    eidos: str, kouf: Any, orofos: str, stoixeia: list[Any], thesi: list[float], **metra: Any
) -> dict[str, Any]:
    gids = sorted(str(x.GlobalId) for x in stoixeia)
    kleidi = "/".join(["pagonis-bim/koufomata", eidos, str(kouf.GlobalId), *gids])
    return {
        "katigoria": "k",
        "eidos": eidos,
        "koufoma": _perigrafi(kouf),
        "orofos": orofos,
        "stoixeia": [_perigrafi(x) for x in stoixeia],
        "thesi": [round(float(x), 3) for x in thesi],
        **{k: round(x, 4) if isinstance(x, float) else x for k, x in metra.items()},
        "bcf_guid": str(uuid.uuid5(uuid.NAMESPACE_URL, kleidi)),
    }


def _kentro(*st: Stoixeio) -> list[float]:
    k = np.array([s.kouti for s in st])
    return list((k[:, :3].min(axis=0) + k[:, 3:].max(axis=0)) / 2)


def _riza(e: Any, klaseis: tuple[str, ...]) -> bool:
    gon = uel.get_aggregate(e)
    return gon is None or not any(bool(gon.is_a(k)) for k in klaseis)  # type: ignore[no-untyped-call]


def elegxos_koufomaton(f: Any, st: list[Stoixeio], par: Parametroi) -> dict[str, Any]:
    """Όλα τα ευρήματα ΚΟΥΦ-3D-01 και μια γραμμή ανά κούφωμα με τα μέρη και την κάλυψη του υαλοπίνακα."""
    ana_id = {s.e.id(): s for s in st}
    stathmes = stathmes_orofon(f)
    emfolefseis = {frozenset(z) for z in par.kouf_nomimes_emfolefseis}
    ev: list[dict[str, Any]] = []
    grammes: list[dict[str, Any]] = []
    metr = Counter({"koufomata": 0, "nomimes_emfolefseis": 0, "yalopinakes": 0, "rola": 0})
    koufomata = [
        e
        for k in par.kouf_klaseis
        for e in f.by_type(k)
        if _riza(e, par.kouf_klaseis) and not any(e.is_a(x) for x in par.exairoumenes_klaseis)
    ]
    for kouf in sorted(koufomata, key=lambda x: str(x.GlobalId)):
        mere = [kouf, *uel.get_decomposition(kouf)]
        geom = [ana_id[x.id()] for x in mere if x.id() in ana_id]
        if not geom:
            continue
        metr["koufomata"] += 1
        zmin = min(float(s.kouti[2]) for s in geom)
        dilomenos = _amesos_orofos(kouf) or next((o for o in map(_amesos_orofos, mere) if o), "—")
        # 1. όροφος: κάθε στοιχείο με δικό του container (και το ίδιο το κούφωμα) ↔ στάθμη
        lathos = []
        for x in mere:
            o = _amesos_orofos(x)
            if o is None:
                continue
            zx = float(ana_id[x.id()].kouti[2]) if x.id() in ana_id else zmin
            if x is kouf:
                zx = zmin
            sosto = orofos_stathmis(stathmes, zx, par.kouf_anoxi_orofou_m)
            if o != sosto:
                lathos.append((x, o, sosto))
        if lathos:
            ev.append(
                _evrima(
                    "orofos",
                    kouf,
                    dilomenos,
                    [x for x, _, _ in lathos],
                    _kentro(*geom),
                    dilomenos_orofos=sorted({o for _, o, _ in lathos}),
                    orofos_stathmis=sorted({s for _, _, s in lathos}),
                    zmin_m=zmin,
                )
            )
        # 2. υαλοπίνακες χωρίς διαφανές υλικό
        yaloi = [s for s in geom if s.e is not kouf and _tairiazei(s.e, par.kouf_onomata_yalou)]
        metr["yalopinakes"] += len(yaloi)
        for s in yaloi:
            t, pigi = diafaneia(s.e)
            if t is None or t < par.kouf_diafaneia_min:
                ev.append(
                    _evrima(
                        "yalos_adiafanis",
                        kouf,
                        dilomenos,
                        [s.e],
                        _kentro(s),
                        diafaneia=t,
                        pigi_diafaneias=pigi or "κανένα στυλ",
                    )
                )
        # 3. μέρη του ρολού: διπλά ή με κοινό όγκο
        rolo = [s for s in geom if s.e is not kouf and _tairiazei(s.e, par.kouf_onomata_rolou)]
        metr["rola"] += bool(rolo)
        for a, b in itertools.combinations(rolo, 2):
            koino = np.minimum(a.kouti[3:], b.kouti[3:]) - np.maximum(a.kouti[:3], b.kouti[:3])
            if (koino < -par.anoxi_epipedou_m).any():
                continue
            na, nb = _onoma_merous(a.e, par.kouf_onomata_rolou), _onoma_merous(b.e, par.kouf_onomata_rolou)
            if _diplo(a, b, par):
                ev.append(_evrima("rolo_diplo", kouf, dilomenos, [a.e, b.e], _kentro(a, b), ogkos_m3=a.ogkos))
                continue
            if float(np.prod(np.clip(koino, 0, None))) < par.ogkos_min_m3:
                continue
            ogkos, kentro, vathos = koinos_ogkos(a, b, par)
            if ogkos < par.ogkos_min_m3:
                continue
            if frozenset((na, nb)) in emfolefseis:
                metr["nomimes_emfolefseis"] += 1
                continue
            ev.append(_evrima("rolo_epikalypsi", kouf, dilomenos, [a.e, b.e], kentro, ogkos_m3=ogkos, vathos_m=vathos))
        # κάλυψη του υαλοπίνακα από το ρολό (πληροφορία, όχι εύρημα)
        fylla = [s for s in rolo if _tairiazei(s.e, par.kouf_onomata_kourtinas)]
        kalypsi = None
        if yaloi and fylla:
            y0 = min(float(s.kouti[2]) for s in yaloi)
            y1 = max(float(s.kouti[5]) for s in yaloi)
            kato = min(float(s.kouti[2]) for s in fylla)
            kalypsi = round(max(0.0, min(1.0, (y1 - max(kato, y0)) / max(y1 - y0, 1e-9))), 3)
        grammes.append(
            {
                "koufoma": _perigrafi(kouf),
                "orofos": dilomenos,
                "zmin_m": round(zmin, 3),
                "mere": len(geom),
                "mere_rolou": dict(sorted(Counter(_onoma_merous(s.e, par.kouf_onomata_rolou) for s in rolo).items())),
                "yalopinakes": len(yaloi),
                "kalypsi_yalou_apo_rolo": kalypsi,
            }
        )
    seira = {k: n for n, k in enumerate(EIDI)}
    ev.sort(key=lambda e: (seira[e["eidos"]], e["koufoma"]["onoma"], e["bcf_guid"]))
    for n, e in enumerate(ev, 1):
        e["id"] = f"KF-{n:05d}"
    plithos = Counter(e["eidos"] for e in ev)
    return {
        "synolo": {**dict(metr), **{k: plithos.get(k, 0) for k in EIDI}, "evrimata": len(ev)},
        "stathmes_orofon": [{"stathmi_m": round(z, 3), "orofos": o} for z, o in stathmes],
        "koufomata": grammes,
        "evrimata": ev,
    }
