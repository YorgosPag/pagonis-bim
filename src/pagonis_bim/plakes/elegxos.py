"""ΠΛΑΚ-01: κάθε δάπεδο-φινίρισμα πρέπει να έχει φέρουσα πλάκα σκυροδέματος από κάτω (#139).

Φινίρισμα δαπέδου = ``IfcCovering`` ``FLOORING`` ή ``IfcSlab`` που ΟΛΑ τα υλικά του αρχίζουν από «ΔΑΠ».
Φέρουσα πλάκα = ``IfcSlab`` με υλικό σκυροδέματος (σκυρ / concrete / C25/30…) που δεν είναι φινίρισμα.
Ένα φινίρισμα «στηρίζεται» όταν υπάρχει φέρουσα πλάκα με επικάλυψη σε κάτοψη ≥ 80 % του φινιρίσματος και
κατακόρυφη απόσταση (κάτω παρειά φινιρίσματος − άνω παρειά πλάκας) από −0,05 έως +0,30 μ.
Μόνο αναφορά: καμία αλλαγή στο μοντέλο. Ίδιο IFC ⇒ ίδια bytes.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element as uel
import numpy as np
from numpy.typing import NDArray
from shapely import Polygon
from shapely.ops import unary_union

from ..dedomena3d.stathmes import orofos_tou

EKDOSI_SXHMATOS = 1
PROSARMOGEAS = "pagonis_bim.plakes 1.0"
ARXEIO = "plakes.json"
_APAGOREYMENOS_FAKELOS = "public"

EPIKALYPSI_MIN = 0.80
APOSTASI_M = (-0.05, 0.30)  # κάτω παρειά φινιρίσματος − άνω παρειά πλάκας
_SKYRODEMA = re.compile(r"σκυρ|concrete|beton|\bC\d{2}/\d{2}", re.IGNORECASE)
_FINIRISMA = re.compile(r"^\s*ΔΑΠ", re.IGNORECASE)


@dataclass(frozen=True)
class Apotelesma:
    dedomena: dict[str, Any]
    periexomeno: bytes

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.periexomeno).hexdigest()


@dataclass(frozen=True)
class _Sxhma:
    kalyma: Any  # shapely σε κάτοψη
    zmin: float
    zmax: float


def _se_bytes(dedomena: object) -> bytes:
    return (json.dumps(dedomena, ensure_ascii=False, sort_keys=True, indent=1, allow_nan=False) + "\n").encode("utf-8")


def _hash(arxeio: Path, algorithmos: str) -> str:
    h = hashlib.new(algorithmos)
    with arxeio.open("rb") as roi:
        for kommati in iter(lambda: roi.read(1 << 20), b""):
            h.update(kommati)
    return h.hexdigest()


def _onomata_ylikon(el: Any) -> list[str]:
    ylika = uel.get_materials(el)
    onomata: list[str] = []
    for y in ylika:
        stoixeia = list(getattr(y, "MaterialLayers", None) or [])
        if stoixeia:
            onomata.extend(str(s.Material.Name) for s in stoixeia if s.Material is not None and s.Material.Name)
        elif getattr(y, "Name", None):
            onomata.append(str(y.Name))
    return onomata


def _einai_finirisma(el: Any) -> bool:
    if el.is_a("IfcCovering"):
        return str(el.PredefinedType) == "FLOORING"
    if el.is_a("IfcSlab"):
        onomata = _onomata_ylikon(el)
        return bool(onomata) and all(_FINIRISMA.match(n) for n in onomata)
    return False


def _einai_feron(el: Any) -> bool:
    return el.is_a("IfcSlab") and not _einai_finirisma(el) and any(_SKYRODEMA.search(n) for n in _onomata_ylikon(el))


def _sxhmata(f: Any, stoixeia: list[Any]) -> dict[int, _Sxhma]:
    lista = [e for e in stoixeia if getattr(e, "Representation", None) is not None]
    ap: dict[int, _Sxhma] = {}
    if not lista:
        return ap
    ry = ifcopenshell.geom.settings()
    ry.set("use-world-coords", True)
    it = ifcopenshell.geom.iterator(ry, f, max(1, os.cpu_count() or 1), include=lista)
    if it.initialize():
        while True:
            forma = it.get()
            g = forma.geometry
            v = np.asarray(g.verts, dtype=np.float64).reshape(-1, 3)
            t = np.asarray(g.faces, dtype=np.int64).reshape(-1, 3)
            kalyma = _kalyma(v, t)
            if len(t) and kalyma is not None:
                ap[forma.id] = _Sxhma(kalyma, float(v[:, 2].min()), float(v[:, 2].max()))
            if not it.next():
                break
    return ap


def _kalyma(v: NDArray[np.float64], t: NDArray[np.int64]) -> Any | None:
    polygona = []
    for tr in t:
        p = v[tr][:, :2]
        pol = Polygon(p)
        if pol.area > 1e-8:
            polygona.append(pol)
    if not polygona:
        return None
    return unary_union(polygona).buffer(0)


def _m(x: float) -> float:
    return round(float(x), 3) + 0.0


def _elegxos_finirismatos(el: Any, sx: _Sxhma | None, ferouses: list[tuple[Any, _Sxhma]]) -> dict[str, Any]:
    orofos = orofos_tou(el)
    eggrafi: dict[str, Any] = {
        "global_id": str(el.GlobalId),
        "klasi": str(el.is_a()),
        "onoma": str(el.Name or ""),
        "orofos": str(orofos.Name) if orofos is not None and orofos.Name else "",
        "ylika": _onomata_ylikon(el),
        "emvadon_m2": None,
        "epikalypsi": None,
        "plaka": None,
        "plakes": [],
        "apostasi_m": None,
        "katastasi": "agnosti",
    }
    if sx is None or sx.kalyma.is_empty or sx.kalyma.area <= 0:
        return eggrafi
    emvadon = float(sx.kalyma.area)
    eggrafi["emvadon_m2"] = _m(emvadon)
    kalyteri: tuple[float, float, str] | None = None
    entos: list[tuple[str, Any]] = []
    for p, ps in ferouses:
        apostasi = sx.zmin - ps.zmax
        if not (APOSTASI_M[0] <= apostasi <= APOSTASI_M[1]):
            continue
        epik = float(sx.kalyma.intersection(ps.kalyma).area) / emvadon
        if epik <= 0:
            continue
        entos.append((str(p.GlobalId), ps.kalyma))
        if kalyteri is None or epik > kalyteri[0]:
            kalyteri = (epik, apostasi, str(p.GlobalId))
    if kalyteri is None:
        eggrafi["epikalypsi"] = 0.0
        eggrafi["katastasi"] = "xoris_plaka"
        return eggrafi
    # Επικάλυψη με την ΕΝΩΣΗ όλων των φερουσών πλακών μέσα στο εύρος απόστασης.
    enosi = unary_union([k for _, k in entos])
    epik_enosis = float(sx.kalyma.intersection(enosi).area) / emvadon
    eggrafi["epikalypsi"] = _m(min(epik_enosis, 1.0))
    eggrafi["plaka"] = kalyteri[2]
    eggrafi["plakes"] = sorted(g for g, _ in entos)
    eggrafi["apostasi_m"] = _m(kalyteri[1])
    eggrafi["katastasi"] = "ok" if epik_enosis >= EPIKALYPSI_MIN else "xoris_plaka"
    return eggrafi


def elegxos(ifc: Path, anatheorisi: str | None = None) -> Apotelesma:
    """Διαβάζει το IFC και ελέγχει κάθε δάπεδο-φινίρισμα. Τίποτα δεν γράφεται εδώ."""
    ifc = Path(ifc)
    if not ifc.is_file():
        raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
    f = ifcopenshell.open(str(ifc))
    # Το ifcopenshell.geom δίνει ήδη μέτρα, άρα δεν χρειάζεται κλίμακα μονάδων.
    anafores: list[str] = []
    ola = sorted([*f.by_type("IfcCovering"), *f.by_type("IfcSlab")], key=lambda e: str(e.GlobalId))
    finirismata = [e for e in ola if _einai_finirisma(e)]
    ferouses_el = [e for e in ola if _einai_feron(e)]
    sxhmata = _sxhmata(f, [*finirismata, *ferouses_el])
    ferouses = [(e, sxhmata[e.id()]) for e in ferouses_el if e.id() in sxhmata]
    if not finirismata:
        anafores.append("PLAK-XORIS: το IFC δεν έχει δάπεδα-φινιρίσματα (ΔΑΠ_…)")
    if not ferouses:
        anafores.append("PLAK-XORIS-PLAKA: το IFC δεν έχει φέρουσες πλάκες σκυροδέματος")
    for e in finirismata:
        if e.id() not in sxhmata:
            anafores.append(f"PLAK-XORIS-GEOM {e.GlobalId}: χωρίς γεωμετρία, δεν ελέγχθηκε")
    lista = [_elegxos_finirismatos(e, sxhmata.get(e.id()), ferouses) for e in finirismata]
    lista.sort(key=lambda g: (g["orofos"], g["onoma"], g["global_id"]))
    synopsi = {
        "finirismata": len(lista),
        "xoris_plaka": sum(1 for g in lista if g["katastasi"] == "xoris_plaka"),
        "agnosta": sum(1 for g in lista if g["katastasi"] == "agnosti"),
        "emvadon_xoris_plaka_m2": _m(sum(g["emvadon_m2"] or 0.0 for g in lista if g["katastasi"] == "xoris_plaka")),
    }
    dedomena: dict[str, Any] = {
        "ekdosi_sxhmatos": EKDOSI_SXHMATOS,
        "prosarmogeas": PROSARMOGEAS,
        "pigi_ifc": {
            "arxeio": ifc.name,
            "bytes": ifc.stat().st_size,
            "sha256": _hash(ifc, "sha256"),
            "sxhma": str(f.schema_identifier),
            "anatheorisi": anatheorisi,
        },
        "oria": {"epikalypsi_min": EPIKALYPSI_MIN, "apostasi_m": list(APOSTASI_M)},
        "synopsi": synopsi,
        "finirismata": lista,
        "anafores": sorted(set(anafores)),
    }
    return Apotelesma(dedomena=dedomena, periexomeno=_se_bytes(dedomena))


def _ekfr(s: Any) -> str:
    return str(s).replace("|", "\\|")


def md_bytes(a: Apotelesma) -> bytes:
    d = a.dedomena
    s = d["synopsi"]
    g = [
        "# ΠΛΑΚ-01 — δάπεδα χωρίς φέρουσα πλάκα",
        "",
        f"IFC: `{d['pigi_ifc']['arxeio']}` · sha256 `{d['pigi_ifc']['sha256']}`",
        "",
        f"Φινιρίσματα {s['finirismata']} · **χωρίς πλάκα {s['xoris_plaka']}** "
        f"({s['emvadon_xoris_plaka_m2']} m²) · αδιευκρίνιστα {s['agnosta']}",
        "",
        "| Όροφος | Όνομα | GlobalId | Εμβαδό m² | Επικάλυψη | Κατάσταση |",
        "|---|---|---|---|---|---|",
    ]
    for e in d["finirismata"]:
        if e["katastasi"] == "ok":
            continue
        g.append(
            f"| {_ekfr(e['orofos'])} | {_ekfr(e['onoma'])} | `{e['global_id']}` | {e['emvadon_m2']} "
            f"| {e['epikalypsi']} | {e['katastasi']} |"
        )
    if d["anafores"]:
        g += ["", "## Αναφορές", *[f"- {x}" for x in d["anafores"]]]
    return ("\n".join(g) + "\n").encode("utf-8")


def grapse(a: Apotelesma, fakelos: Path) -> list[Path]:
    """Γράφει JSON, Markdown και το .sha256 του JSON. Αρνείται φάκελο «public»."""
    fakelos = Path(fakelos).resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in fakelos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {fakelos}")
    fakelos.mkdir(parents=True, exist_ok=True)
    grammena = []
    for onoma, periexomeno in ((ARXEIO, a.periexomeno), ("plakes.md", md_bytes(a))):
        p = fakelos / onoma
        p.write_bytes(periexomeno)
        grammena.append(p)
    athroisma = fakelos / f"{ARXEIO}.sha256"
    athroisma.write_bytes(f"{a.sha256}  {ARXEIO}\n".encode("ascii"))
    return [*grammena, athroisma]
