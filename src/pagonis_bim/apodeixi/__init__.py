"""Απόδειξη εισαγωγής: η κάτοψη του IFC πάνω στο σχέδιο του αρχιτέκτονα, με κάθε απόκλιση σημειωμένη (ΡΟΗ-3D-04).

Οι τομές και η ομαδοποίηση είναι της `symfiliosi`: τοίχοι και κολόνες όσα κόβονται και στο +1,10 και στο +1,70 από τη
στάθμη του ορόφου, χωρίς λωρίδες κάτω από 2 εκ. Μόνο διαβάζει και μόνο ενημερώνει."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from shapely.geometry import Polygon, box

from ..dxf3d.eisodos import ROLOI
from ..symfiliosi.dxf import KatopsiDxf
from ..symfiliosi.eikona import epikalypsi
from ..symfiliosi.geometria import enosi, stroggylo
from ..symfiliosi.ifc import METATOPISI_TOMIS, YPSI_TOMIS, ModeloIfc
from ..symfiliosi.ifc import diavase as diavase_ifc
from ..symfiliosi.sygkrisi import KAT_ANOIGMA, KAT_FERON, KAT_TOIXOS, Orofos, _gid, _montelo, _tomi_orofou
from .sxedio import Sxedio, Sxima, diavase

ARXEIO_JSON, ARXEIO_KEIMENOU = "apodeixi_eisagogis.json", "apodeixi_eisagogis.txt"
# Σε επίπεδη κάτοψη τομή είναι η γραμμοσκίαση, όπως στη `symfiliosi`: το περίγραμμα A-WALL έχει και όσα φαίνονται κάτω
# από την τομή, το A-WALL-INSU είναι η μόνωση. Το A-FLOR-BALC δεν δείχνει τις οπές της πλάκας, άρα οι πλάκες
# συγκρίνονται μόνο αν δοθεί δικό τους layer.
ROLOI_APODEIXIS = {k: ROLOI[k] for k in ("πόρτες", "παράθυρα")} | {
    "τοίχοι": ("IfcWall*", "A-WALL-PATT*"),
    "κολόνες": ("IfcColumn*", "S-COLS-PATT*"),
    "πλάκες": ("IfcSlab*",),
    "ανοίγματα": ("IfcOpeningElement*",),
}
STATHMI_PLAKAS = 0.45  # m: πλάκα του ορόφου αν η πάνω όψη απέχει ως τόσο από τη στάθμη, όπως στη `symfiliosi`
ONOMATA = {KAT_TOIXOS: "τοίχος", KAT_FERON: "κολόνα ή τοιχίο", KAT_ANOIGMA: "άνοιγμα"}


def _sximata_orofou(sxedia: list[Sxedio], orofos: str) -> list[Sxima]:
    """Όλα τα τρισδιάστατα, γιατί κρίνει το ύψος, και οι επίπεδες κατόψεις αυτού του ορόφου."""
    return [s for x in sxedia for s in x.sximata if x.trisdiastato or x.orofos == orofos]


def _tomes(sximata: list[Sxima], roloi: tuple[str, ...], h: float) -> list[tuple[Sxima, Any]]:
    q = [(s, s.katopsi() if s.epipedo else s.tomi(h)) for s in sximata if s.rolos in roloi]
    return [(s, g) for s, g in q if not g.is_empty]


def _tou_sxediou(sximata: list[Sxima], z: float) -> tuple[dict[str, Any], Any, list[tuple[Sxima, Any]]]:
    """Τα σύνολα της `symfiliosi` από το σχέδιο, η κάτοψη των πλακών, και όσα στοιχεία τα έφτιαξαν."""
    h, u = (z + YPSI_TOMIS[k] + METATOPISI_TOMIS for k in ("H", "U"))
    katheta = _tomes(sximata, ("τοίχοι", "κολόνες"), h)
    # στο πάνω ύψος μετρούν μόνο όσα κόβονται και στο κάτω, όπως στο μοντέλο: το στηθαίο δεν προεκτείνει την κολόνα
    idia = [s for s, _ in katheta]
    kato, pano = (
        enosi(g for _, g in _tomes(idia, ("τοίχοι", "κολόνες"), y)).difference(
            enosi(g for _, g in _tomes(sximata, ("ανοίγματα",), y))
        )
        for y in (h, u)
    )
    kena = enosi(g for y in (h, u) for _, g in _tomes(sximata, ("ανοίγματα",), y))
    d = {
        "DW": kato.intersection(pano.buffer(0.001)).buffer(0),
        "DC": enosi(g for s, g in katheta if s.rolos == "κολόνες"),
        "OPN": kena,
    }
    plakes = [
        (s, s.katopsi()) for s in sximata if s.rolos == "πλάκες" and (s.epipedo or abs(s.zmax - z) <= STATHMI_PLAKAS)
    ]
    for i, (s, g) in enumerate(plakes):
        opes = enosi(a.katopsi() for a in sximata if a.rolos == "ανοίγματα" and a.gonios and a.gonios == s.gid)
        plakes[i] = s, g.difference(opes)
    return d, enosi(g for _, g in plakes), [*katheta, *plakes]


def _apoklisi(o: Any, ti: str, sximata: list[tuple[Sxima, Any]], toixoi: list[Any]) -> dict[str, Any]:
    eidos = "se_alli_thesi" if o.aD > 0 and o.aM > 0 else "leipei_apo_montelo" if o.aD > 0 else "leipei_apo_sxedio"
    b = o.g.bounds
    p = o.g.representative_point()
    konta = o.g.buffer(0.005)
    return {
        "ti": ti,
        "eidos": eidos,
        "embado_sxedio": round(o.aD, 3),
        "embado_montelo": round(o.aM, 3),
        "mikos": stroggylo(max(k.mikos for k in o.kom)),
        "metatopisi": None if o.metatopisi is None else round(o.metatopisi, 3),
        "x": stroggylo(p.x),
        "y": stroggylo(p.y),
        "oria": [stroggylo(x) for x in b],
        "sto_sxedio": sorted({s.onoma or s.gid or "" for s, g in sximata if g.intersection(konta).area > 0.002} - {""}),
        "sto_montelo": [x["onoma"] or x["gid"] for x in toixoi],
    }


def _orofos(o: Orofos, m: ModeloIfc, sxedia: list[Sxedio], fakelos: Path) -> dict[str, Any]:
    sximata = _sximata_orofou(sxedia, o.ifc_onoma)
    d, plaka_d, me_tomi = _tou_sxediou(sximata, o.z)
    mm = _montelo(m, o, None)
    xoris = {r: n for x in sxedia if x.trisdiastato or x.orofos == o.ifc_onoma for r, n in x.xoris_perigramma.items()}
    r: dict[str, Any] = {"orofos": o.ifc_onoma, "stathmi": round(o.z, 3), "den_sygkrithikan": [], "apokliseis": []}
    omades: list[tuple[Any, dict[str, Any]]] = []
    for ti, sx, mo, exei in (
        ("τοίχοι", d["DW"], mm["MW"], {"τοίχοι", "κολόνες"}),
        ("πλάκες", plaka_d, mm["plaka"], {"πλάκες"}),
    ):
        # τρισδιάστατο σχέδιο χωρίς το είδος: λείπει στ' αλήθεια· επίπεδο: μάλλον το έχει σε layer που δεν ξέρουμε
        epipeda = all(s.epipedo for s in sximata)
        if not any(s.rolos in exei for s in sximata) and (epipeda or mo.is_empty or exei & xoris.keys()):
            if not mo.is_empty:
                logos = (
                    "στο σχέδιο δεν κλείνουν περίγραμμα"
                    if exei & xoris.keys()
                    else "δεν βρέθηκε το layer τους στο σχέδιο, δώσε το με --roloi"
                    if sximata or any(s.orofos == o.ifc_onoma for s in sxedia)
                    else "δεν υπάρχει σχέδιο"
                )
                r["den_sygkrithikan"].append(f"{ti}: {logos}")
            continue
        if ti == "πλάκες":
            q = _tomi_orofou(o.n, {"DW": sx, "OPN": Polygon(), "DC": Polygon()}, _mono(mo), Polygon())
        else:
            q = _tomi_orofou(o.n, d, mm, Polygon())
        for x in q:
            onoma = "πλάκα" if ti == "πλάκες" else ONOMATA[x.kat]
            st = (
                [{"onoma": s.onoma, "gid": s.gid} for s in m.plakes if s.kato is not None and _akoumpa(s, x.g, o.z)]
                if ti == "πλάκες"
                else _gid(mm["toixoi"], x.g, "M" if x.aM >= x.aD else "D")
            )
            omades.append((x.g, _apoklisi(x, onoma, me_tomi, st)))
    omades += _koufomata(sximata, m, o)
    omades.sort(key=lambda t: (-t[1]["embado_sxedio"] - t[1]["embado_montelo"], t[1]["x"], t[1]["y"]))
    r["apokliseis"] = [{"n": i} | a for i, (_, a) in enumerate(omades, 1)]
    g = enosi([d["DW"], mm["MW"], plaka_d, mm["plaka"]])
    if not g.is_empty and sximata:
        p = fakelos / f"epikalypsi_{o.n:02d}.png"
        etiketes = [(str(i), x) for i, (x, _) in enumerate(omades, 1)]
        epikalypsi(d["DW"], mm["MW"], [k.exterior for k in _poligona(plaka_d)], mm["plaka"], etiketes, g.bounds, p)
        r["eikona"] = p.name
    return r


def _poligona(g: Any) -> list[Any]:
    return [q for q in getattr(g, "geoms", [g]) if q.geom_type == "Polygon" and not q.is_empty]


def _mono(g: Any) -> dict[str, Any]:
    return {"MW": g, "MC": Polygon(), "MOP": Polygon()}


def _akoumpa(s: Any, g: Any, z: float) -> bool:
    return abs(s.zmax - z) <= STATHMI_PLAKAS and bool(s.kato.intersection(g.buffer(0.005)).area > 0.002)


def _koufomata(sximata: list[Sxima], m: ModeloIfc, o: Orofos) -> list[tuple[Any, dict[str, Any]]]:
    """Πόρτες και παράθυρα που υπάρχουν μόνο στη μία πλευρά. Μόνο με τρισδιάστατο σχέδιο: στην επίπεδη κάτοψη το κούφωμα
    είναι σύμβολο, και φαίνεται από το άνοιγμα στον τοίχο."""
    h0, h1 = o.z + 0.2, o.z_epomenou - 0.2
    sx = [
        (s, enosi(g for g, _, _ in s.stroseis) if s.stroseis else s.katopsi())
        for s in sximata
        if s.rolos in ("πόρτες", "παράθυρα") and not s.epipedo and _mesi(s, h0, h1)
    ]
    if not any(not s.epipedo for s in sximata):
        return []
    mo = [(s, box(*s.bbox)) for s in m.koufomata if h0 <= (s.zmin + s.zmax) / 2 < h1]
    r = []
    for s, g in sx:
        if not any(g.intersects(b) for _, b in mo):
            r.append((g, _koufoma(g, "leipei_apo_montelo", s.onoma or s.gid, None)))
    for t, b in mo:
        if not any(g.intersects(b) for _, g in sx):
            r.append((b, _koufoma(b, "leipei_apo_sxedio", None, t.onoma or t.gid)))
    return r


def _mesi(s: Sxima, h0: float, h1: float) -> bool:
    z = [x for _, a, b in s.stroseis for x in (a, b)] or s.plegma[0][:, 2].tolist()  # type: ignore[index]
    return bool(h0 <= (min(z) + max(z)) / 2 < h1)


def _koufoma(g: Any, eidos: str, sx: str | None, mo: str | None) -> dict[str, Any]:
    c = g.centroid
    return {
        "ti": "κούφωμα",
        "eidos": eidos,
        "embado_sxedio": round(g.area, 3) if sx else 0.0,
        "embado_montelo": round(g.area, 3) if mo else 0.0,
        "mikos": stroggylo(max(g.bounds[2] - g.bounds[0], g.bounds[3] - g.bounds[1])),
        "metatopisi": None,
        "x": stroggylo(c.x),
        "y": stroggylo(c.y),
        "oria": [stroggylo(x) for x in g.bounds],
        "sto_sxedio": [sx] if sx else [],
        "sto_montelo": [mo] if mo else [],
    }


def apodeixe(
    arxeia: Sequence[Path],
    ifc: Path,
    fakelos: Path,
    *,
    roloi: Mapping[str, Sequence[str]] = ROLOI_APODEIXIS,
    orofoi: Mapping[str, str] | None = None,
    nimata: int | None = None,
) -> dict[str, Any]:
    """Γράφει JSON, απλό κείμενο και μία εικόνα ανά όροφο στο `fakelos`. Επιστρέφει την αναφορά."""
    if len({p.name for p in arxeia}) != len(arxeia):
        raise ValueError("δύο αρχεία έχουν το ίδιο όνομα")
    if x := sorted((orofoi or {}).keys() - {p.name for p in arxeia}):
        raise ValueError(f"δόθηκε όροφος για αρχείο που δεν ελέγχεται: {', '.join(x)}")
    sxedia = [diavase(p, roloi, (orofoi or {}).get(p.name)) for p in arxeia]
    for s in sxedia:
        if not s.trisdiastato and s.orofos is None:
            raise ValueError(f"{s.arxeio}: επίπεδη κάτοψη, δώσε τον όροφό της με --orofos")
    m = diavase_ifc(ifc, nimata)
    if x := sorted({s.orofos for s in sxedia if s.orofos is not None} - m.orofoi.keys()):
        raise ValueError(f"δεν υπάρχει στο μοντέλο όροφος: {', '.join(x)} (υπάρχουν: {', '.join(m.orofoi)})")
    fakelos.mkdir(parents=True, exist_ok=True)
    seira = sorted(m.orofoi.items(), key=lambda t: (t[1], t[0]))
    ap = []
    for i, (onoma, z) in enumerate(seira):
        epomeno = next((b for _, b in seira if b > z + 0.5), z + 3.0)
        ap.append(_orofos(Orofos(i, onoma, z, epomeno, KatopsiDxf(Path(), "")), m, sxedia, fakelos))
    r = {
        "ekdosi": 1,
        "ifc": {"arxeio": m.arxeio.name, "sha256": m.sha256},
        "sxedia": [{"arxeio": s.arxeio, "sha256": s.sha256, "orofos": s.orofos} for s in sxedia],
        "synolo": sum(len(o["apokliseis"]) for o in ap),
        "orofoi": ap,
    }
    (fakelos / ARXEIO_JSON).write_text(
        json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    (fakelos / ARXEIO_KEIMENOU).write_text(keimeno(r), encoding="utf-8", newline="\n")
    return r


def _ar(x: float) -> str:
    return f"{x:.2f}".replace(".", ",")


def _grammi(a: dict[str, Any]) -> str:
    onomata = a["sto_montelo"] if a["eidos"] == "leipei_apo_sxedio" else a["sto_sxedio"] or a["sto_montelo"]
    ti = f"{a['ti']}{' «' + '», «'.join(onomata[:3]) + '»' if onomata else ''}"
    logos = {
        "leipei_apo_montelo": "υπάρχει στο σχέδιο, λείπει από το μοντέλο",
        "leipei_apo_sxedio": "υπάρχει στο μοντέλο, λείπει από το σχέδιο",
        "se_alli_thesi": "άλλη θέση ή μέγεθος",
    }[a["eidos"]]
    if a["metatopisi"] is not None:
        logos += f", απέχουν {_ar(a['metatopisi'])} m"
    return f"{a['n']}. {ti}: {logos}. Μήκος {_ar(a['mikos'])} m, στο x {_ar(a['x'])}, y {_ar(a['y'])}"


def keimeno(r: dict[str, Any]) -> str:
    g = [
        "Απόδειξη εισαγωγής: το μοντέλο πάνω στο σχέδιο",
        f"  μοντέλο: {r['ifc']['arxeio']} (sha256 {r['ifc']['sha256'][:12]})",
        *(f"  σχέδιο: {s['arxeio']} (sha256 {s['sha256'][:12]})" for s in r["sxedia"]),
        f"Αποκλίσεις: {r['synolo']}",
        "Συγκρίνονται σε κάτοψη τοίχοι, κολόνες, ανοίγματα, κουφώματα και πλάκες. Διαφορές κάτω από 2 εκ. δεν μετρούν.",
    ]
    for o in r["orofoi"]:
        g += ["", f"Όροφος {o['orofos']}" + (f" ({o['eikona']})" if "eikona" in o else "")]
        g += [f"  Δεν συγκρίθηκαν {x}" for x in o["den_sygkrithikan"]]
        g += [f"  {_grammi(a)}" for a in o["apokliseis"]]
        if not o["apokliseis"]:
            g.append("  Καμία απόκλιση" + (" στα υπόλοιπα" if o["den_sygkrithikan"] else ""))
    return "\n".join(g) + "\n"
