"""ΘΚΕ-03 (#345): μετατόπιση των διακοσμητικών προφίλ προς τα έξω, ώστε η πίσω πλευρά τους να ακουμπά στην
τελική επιφάνεια της ETICS (IfcCovering.CLADDING). Η ETICS δεν αλλάζει ποτέ (μένει συνεχής, χωρίς θερμογέφυρα).

Βήμα πάνω στο IFC, όπως το ΤΟΙΧ-02: νέο αρχείο, ίδια GlobalId, μετακινούνται ΜΟΝΟ τα διακοσμητικά που τέμνουν ETICS.
Η γεωμετρία / διατομή του προφίλ δεν αλλάζει· αλλάζει μόνο η τοποθέτηση (μεταφορά κατά διάνυσμα).

Μέθοδος (αξονικά ευθυγραμμισμένες όψεις, bounding box σε παγκόσμιες συντεταγμένες, μέτρα):
- κάθετος άξονας κάθε ETICS = ο οριζόντιος άξονας με το μικρότερο μέγεθος (πρέπει να είναι λεπτό πλακίδιο)·
- «έξω» = από τον τοίχο που φέρει την ETICS προς την ETICS (ο τοίχος που ακουμπά στην ETICS με τη μεγαλύτερη επικάλυψη
  κατά μήκος της όψης)· όχι από το κέντρο του κτιρίου, που αποτυγχάνει σε εσοχές, αίθρια, κάτοψη Γ / Π·
- όψη του προφίλ = η ETICS που τέμνει με τη μεγαλύτερη επικάλυψη κατά μήκος της· μετρά ΜΟΝΟ η ETICS της ίδιας όψης
  (ίδιος άξονας, ίδια φορά): η ETICS της κάθετης όψης στη γωνία δεν δίνει μετατόπιση κατά μήκος·
- μετατόπιση = (εξωτερική όψη της ETICS − εσωτερική όψη του προφίλ) + παράμετρος απόστασης (προεπιλογή 0, ΠΑΡ-01),
  μόνο στον κάθετο άξονα της όψης του·
- «ΑΔΥΝΑΤΟ» (τίποτα δεν αλλάζει): λοξή ή χοντρή ETICS, χωρίς τοίχο πίσω της, μετατόπιση πάνω από το όριο
  (`megisti_metatopisi_m`), ή τομή με ETICS / τοίχο μετά τη μετατόπιση.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.geom
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as uplace
import ifcopenshell.util.unit as uunit
import numpy as np

from ..entoles_koina.aitima import fortose_parametrous
from ..entoles_koina.anatheorisi import elegxos_diaforon, guids, sha256

Kouti = tuple[np.ndarray, np.ndarray]
AXONES = "xyz"


def parametroi() -> dict[str, Any]:
    return fortose_parametrous(Path(__file__).parent / "parametroi.json")


@dataclass
class Apotelesma:
    ifc_sha256: str
    metakinithikan: list[dict[str, Any]] = field(default_factory=list)
    adynata: list[dict[str, str]] = field(default_factory=list)
    anagnoristikan: int = 0
    eurimata: list[str] = field(default_factory=list)
    apostasi_m: float = 0.0
    pigi: str = ""

    def synopsi(self) -> list[dict[str, Any]]:
        """Πόσα προφίλ μετακινήθηκαν και πόσο, ανά όψη και όροφο."""
        omades: dict[tuple[str, str], list[float]] = {}
        for m in self.metakinithikan:
            omades.setdefault((str(m["opsi"]), str(m["orofos"])), []).append(float(m["metatopisi_m"]))
        return [
            {
                "opsi": o,
                "orofos": r,
                "plithos": len(v),
                "synolo_m": round(sum(v), 4),
                "megisti_m": round(max(v), 4),
            }
            for (o, r), v in sorted(omades.items())
        ]

    def anafora(self) -> dict[str, Any]:
        return {
            "ifc_sha256": self.ifc_sha256,
            "apostasi_m": self.apostasi_m,
            "pigi": self.pigi,
            "diakosmitika_synolo": self.anagnoristikan,
            "metakinithikan": self.metakinithikan,
            "ana_opsi_kai_orofo": self.synopsi(),
            "adynata": self.adynata,
            "eurimata": self.eurimata,
        }


def _kouti(el: Any, rythmiseis: Any) -> Kouti | None:
    """Bounding box σε παγκόσμιες συντεταγμένες (μέτρα)· None αν δεν έχει γεωμετρία."""
    if getattr(el, "Representation", None) is None:
        return None
    try:
        shape: Any = ifcopenshell.geom.create_shape(rythmiseis, el)
    except RuntimeError:
        return None
    v = np.array(shape.geometry.verts, dtype=float).reshape(-1, 3)
    if v.size == 0:
        return None
    return v.min(axis=0), v.max(axis=0)


def _tomi(a: Kouti, b: Kouti, anoxi: float) -> bool:
    """Κοινός όγκος bounding box: θετική επικάλυψη (> ανοχή) και στους τρεις άξονες."""
    return bool(np.all(np.minimum(a[1], b[1]) - np.maximum(a[0], b[0]) > anoxi))


def _epikalypsi(a: Kouti, b: Kouti, axonas: int) -> float:
    return float(min(a[1][axonas], b[1][axonas]) - max(a[0][axonas], b[0][axonas]))


def _orofos(el: Any) -> str:
    c = uel.get_container(el)
    return str(c.Name) if c is not None and getattr(c, "Name", None) else "—"


def _pinakas_si(f: Any, el: Any) -> np.ndarray:
    m = np.array(uplace.get_local_placement(el.ObjectPlacement), dtype=float)
    m[:3, 3] *= uunit.calculate_unit_scale(f)
    return m


def _lista(f: Any, par: dict[str, Any]) -> list[Any]:
    lexi = str(par["lexi_diakosmitikou"])
    return [e for e in f.by_type(str(par["klasi_diakosmitikou"])) if lexi in (e.Name or "")]


def _etics(f: Any) -> list[Any]:
    return [c for c in f.by_type("IfcCovering") if c.PredefinedType == "CLADDING"]


def _rythmiseis() -> Any:
    s = ifcopenshell.geom.settings()  # type: ignore[no-untyped-call]
    s.set("use-world-coords", True)
    return s


@dataclass
class Opsi:
    """Μία ETICS με τον κάθετο άξονα και τη φορά «έξω» της, ή το πρόβλημα που τα εμποδίζει."""

    gid: str
    kouti: Kouti
    axonas: int = 0
    fora: int = 0
    provlima: str = ""


def _opsi(gid: str, e: Kouti, toixoi: list[Kouti], par: dict[str, Any]) -> Opsi:
    anoxi = float(par["anoxi_m"])
    meg = e[1] - e[0]
    a = int(np.argmin(meg[:2]))
    if meg[a] > float(par["megisto_pachos_etics_m"]) or meg[a] > 0.5 * max(meg[1 - a], 1e-9):
        return Opsi(gid, e, provlima=f"η ETICS δεν είναι λεπτό αξονικό πλακίδιο (πάχος {meg[a]:.3f} m)")
    t = 1 - a
    kalyteros: tuple[float, int] | None = None
    for w in toixoi:
        keno = max(w[0][a] - e[1][a], e[0][a] - w[1][a])
        if keno > float(par["megisto_keno_toixou_etics_m"]):
            continue
        ep = _epikalypsi(w, e, t)
        if ep <= anoxi or _epikalypsi(w, e, 2) <= anoxi:
            continue
        dc = (e[0][a] + e[1][a]) / 2 - (w[0][a] + w[1][a]) / 2
        if abs(dc) <= anoxi:
            continue
        if kalyteros is None or ep > kalyteros[0]:
            kalyteros = (ep, 1 if dc > 0 else -1)
    if kalyteros is None:
        return Opsi(gid, e, a, provlima="δεν βρέθηκε τοίχος πίσω από την ETICS (η φορά «έξω» δεν ορίζεται)")
    return Opsi(gid, e, a, kalyteros[1])


def _metatopisi(d: Kouti, opseis: list[Opsi], toixoi: list[Kouti], par: dict[str, Any]) -> tuple[np.ndarray, str] | str:
    """Διάνυσμα μετατόπισης (μέτρα) και όψη, ή κείμενο «ΑΔΥΝΑΤΟ: λόγος»."""
    anoxi = float(par["anoxi_m"])
    temnei = [o for o in opseis if _tomi(d, o.kouti, anoxi)]
    if not temnei:
        return "ΑΔΥΝΑΤΟ: δεν τέμνει ETICS"
    # όψη του προφίλ: η ETICS με τη μεγαλύτερη επικάλυψη κατά μήκος της (στη γωνία η κάθετη ETICS πιάνει μόνο την άκρη)
    host = max(temnei, key=lambda o: _epikalypsi(d, o.kouti, 1 - o.axonas))
    if host.provlima:
        return f"ΑΔΥΝΑΤΟ: {host.provlima}"
    a, s = host.axonas, host.fora
    idia = [o for o in temnei if not o.provlima and (o.axonas, o.fora) == (a, s)]
    m = max((o.kouti[1][a] - d[0][a]) if s > 0 else (d[1][a] - o.kouti[0][a]) for o in idia)
    m += float(par["apostasi_apo_epifaneia_m"])
    orio = float(par["megisti_metatopisi_m"])
    if m > orio:
        return f"ΑΔΥΝΑΤΟ: μετατόπιση {m:.3f} m πάνω από το όριο {orio:.3f} m"
    v = np.zeros(3)
    v[a] = s * m
    neo = (d[0] + v, d[1] + v)
    for o in opseis:
        if _tomi(neo, o.kouti, anoxi):
            return f"ΑΔΥΝΑΤΟ: μετά τη μετατόπιση τέμνει ακόμη ETICS {o.gid} (γωνία ή εσοχή)"
    if any(_tomi(neo, w, anoxi) for w in toixoi):
        return "ΑΔΥΝΑΤΟ: μετά τη μετατόπιση τέμνει τοίχο"
    return v, f"{'+' if s > 0 else '−'}{AXONES[a].upper()}"


def efarmose(
    ifc: Path,
    ifc_exodos: Path,
    ekdosi: str,
    anafora: Path | None = None,
    allages: dict[str, Any] | None = None,
) -> Apotelesma:
    """Νέο IFC με τα διακοσμητικά που τέμνουν ETICS μετατοπισμένα προς τα έξω. Ποτέ πάνω σε υπάρχον αρχείο.
    `allages`: τιμές παραμέτρων αντί των προεπιλογών του `parametroi.json` (ΠΑΡ-01)."""
    ifc = Path(ifc)
    ifc_exodos = Path(ifc_exodos)
    if not ifc.is_file():
        raise ValueError(f"δεν βρέθηκε το IFC: {ifc}")
    if not ekdosi.strip():
        raise ValueError("λείπει η ετικέτα της νέας έκδοσης (π.χ. v17)")
    for p in (ifc_exodos, anafora):
        if p is not None and (Path(p).exists() or Path(p).resolve() == ifc.resolve()):
            raise ValueError(f"δεν γράφεται πάνω σε υπάρχον αρχείο: {p}")
    par = parametroi()
    agnostes = set(allages or {}) - set(par)
    if agnostes:
        raise ValueError(f"άγνωστες παράμετροι: {', '.join(sorted(agnostes))}")
    par.update(allages or {})
    f = ifcopenshell.open(str(ifc))
    rythmiseis = _rythmiseis()
    ap = Apotelesma(
        ifc_sha256=sha256(ifc),
        apostasi_m=float(par["apostasi_apo_epifaneia_m"]),
        pigi=str(par["pigi_apostasis"]),
    )

    diakosmitika = _lista(f, par)
    ap.anagnoristikan = len(diakosmitika)
    etics_ifc = _etics(f)
    kouta: dict[str, Kouti] = {}
    for e in [*diakosmitika, *etics_ifc, *f.by_type("IfcWall")]:
        kt = _kouti(e, rythmiseis)
        if kt is not None:
            kouta[e.GlobalId] = kt
    toixoi = [kouta[w.GlobalId] for w in f.by_type("IfcWall") if w.GlobalId in kouta]
    opseis = [_opsi(c.GlobalId, kouta[c.GlobalId], toixoi, par) for c in etics_ifc if c.GlobalId in kouta]
    prin = guids(f)
    etics_prin = {o.gid: (o.kouti[0].copy(), o.kouti[1].copy()) for o in opseis}

    for d in diakosmitika:
        kd = kouta.get(d.GlobalId)
        if kd is None:
            continue
        if not any(_tomi(kd, o.kouti, float(par["anoxi_m"])) for o in opseis):
            continue
        r = _metatopisi(kd, opseis, toixoi, par)
        if isinstance(r, str):
            ap.adynata.append({"globalid": d.GlobalId, "onoma": d.Name or "", "logos": r})
            continue
        v, opsi = r
        m = _pinakas_si(f, d)
        m[:3, 3] += v
        ifcopenshell.api.run("geometry.edit_object_placement", f, product=d, matrix=m, is_si=True)
        pset = ifcopenshell.api.run("pset.add_pset", f, product=d, name=str(par["pset"]))
        ifcopenshell.api.run(
            "pset.edit_pset",
            f,
            pset=pset,
            properties={
                "Apostasi_m": float(par["apostasi_apo_epifaneia_m"]),
                "Metatopisi_m": round(float(np.linalg.norm(v)), 6),
                "Pigi": str(par["pigi_apostasis"]),
                "Ekdosi": ekdosi,
            },
        )
        ap.metakinithikan.append(
            {
                "globalid": d.GlobalId,
                "onoma": d.Name or "",
                "orofos": _orofos(d),
                "opsi": opsi,
                "metatopisi_m": round(float(np.linalg.norm(v)), 4),
                "dianysma_m": [round(float(x), 4) for x in v],
            }
        )
    elegxos_diaforon(prin, guids(f), set(), set())
    f.write(str(ifc_exodos))
    _epalitheusi(ifc_exodos, par, etics_prin, {m["globalid"] for m in ap.metakinithikan}, ap)
    if anafora is not None:
        Path(anafora).write_text(json.dumps(ap.anafora(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return ap


def _epalitheusi(
    ifc_exodos: Path,
    par: dict[str, Any],
    etics_prin: dict[str, Kouti],
    metakinithikan: set[str],
    ap: Apotelesma,
) -> None:
    """Στο IFC εξόδου: κανένα μετακινημένο προφίλ δεν τέμνει ETICS ή τοίχο, καμία μετατόπιση πάνω από το όριο, και η
    ETICS έμεινε ακριβώς ίδια."""
    g = ifcopenshell.open(str(ifc_exodos))
    rythmiseis = _rythmiseis()
    anoxi = float(par["anoxi_m"])
    etics_meta: list[tuple[Any, Kouti]] = []
    for c in _etics(g):
        kt = _kouti(c, rythmiseis)
        if kt is None:
            continue
        etics_meta.append((c, kt))
        p = etics_prin.get(c.GlobalId)
        if p is not None and not (np.allclose(p[0], kt[0], atol=1e-6) and np.allclose(p[1], kt[1], atol=1e-6)):
            ap.eurimata.append(f"ΑΛΛΑΞΕ Η ETICS {c.GlobalId}")
    toixoi = [kt for w in g.by_type("IfcWall") if (kt := _kouti(w, rythmiseis)) is not None]
    for e in _lista(g, par):
        if e.GlobalId not in metakinithikan:
            continue
        kd = _kouti(e, rythmiseis)
        if kd is not None and any(_tomi(kd, kc, anoxi) for _, kc in etics_meta):
            ap.eurimata.append(f"ΞΑΝΑΤΕΜΝΕΙ ETICS {e.GlobalId} ({e.Name or ''})")
        if kd is not None and any(_tomi(kd, kw, anoxi) for kw in toixoi):
            ap.eurimata.append(f"ΤΕΜΝΕΙ ΤΟΙΧΟ {e.GlobalId} ({e.Name or ''})")
    orio = float(par["megisti_metatopisi_m"])
    for m in ap.metakinithikan:
        if float(m["metatopisi_m"]) > orio + anoxi:
            ap.eurimata.append(f"ΜΕΤΑΤΟΠΙΣΗ ΠΑΝΩ ΑΠΟ ΤΟ ΟΡΙΟ {m['globalid']} ({m['metatopisi_m']} m)")
