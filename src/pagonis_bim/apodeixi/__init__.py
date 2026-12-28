"""Απόδειξη εισαγωγής: η κάτοψη του IFC πάνω στο σχέδιο του αρχιτέκτονα, με κάθε απόκλιση σημειωμένη (ΡΟΗ-3D-04).

Οι τομές και η ομαδοποίηση είναι της `symfiliosi`: τοίχοι και κολόνες όσα κόβονται και στο +1,10 και στο +1,70 από τη
στάθμη του ορόφου, χωρίς λωρίδες κάτω από 2 εκ. Μόνο διαβάζει και μόνο ενημερώνει."""

from __future__ import annotations

import json
import math
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from shapely.geometry import Polygon, box

from ..dxf3d.eisodos import ROLOI
from ..dxf3d.sxima import kouti
from ..symfiliosi.dxf import KatopsiDxf
from ..symfiliosi.eikona import epikalypsi
from ..symfiliosi.geometria import apotyposa, enosi, stroggylo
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
ANOXI_KOUFOMATOS = 0.02  # m: όπως το ελάχιστο πλάτος που μετρά και στους τοίχους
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


def _orofos(
    o: Orofos, m: ModeloIfc, sxedia: list[Sxedio], koufomata: list[tuple[Any, dict[str, Any]]], fakelos: Path
) -> dict[str, Any]:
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
    omades += koufomata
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


@dataclass
class _Koufoma:
    """Κάτοψη της κάσας και ύψος από ως, από το σχέδιο ή από το μοντέλο."""

    g: Any
    z0: float
    z1: float
    gid: str | None
    onoma: str

    def apexei(self, o: _Koufoma) -> float:
        a, b = self.g.centroid, o.g.centroid
        return math.dist((a.x, a.y, (self.z0 + self.z1) / 2), (b.x, b.y, (o.z0 + o.z1) / 2))

    def idio(self, o: _Koufoma) -> bool:
        d = self.g.exterior.hausdorff_distance(o.g.exterior)  # θέση, διαστάσεις και στροφή μαζί
        return bool(max(d, abs(self.z0 - o.z0), abs(self.z1 - o.z1)) <= ANOXI_KOUFOMATOS)

    @property
    def pleyra(self) -> float:
        a, b, c, d = self.g.bounds
        return float(max(c - a, d - b))


def _koufomata_sxediou(sxedia: list[Sxedio]) -> list[_Koufoma]:
    r = []
    for s in (s for x in sxedia for s in x.sximata if s.rolos in ("πόρτες", "παράθυρα") and not s.epipedo):
        z = [q for _, a, b in s.stroseis for q in (a, b)] or s.plegma[0][:, 2].tolist()  # type: ignore[index]
        r.append(_Koufoma(s.katopsi().convex_hull, min(z), max(z), s.gid, s.onoma or s.gid or ""))
    return r


def _koufomata_montelou(m: ModeloIfc) -> list[_Koufoma]:
    r = []
    for s in m.koufomata:
        k = kouti(*s.plaisio) if s.plaisio else None
        if k is not None:
            r.append(_Koufoma(k.perigrammata[0], k.z, k.z + k.ypsos, s.gid, s.onoma or s.gid))
        else:
            g = apotyposa(s.plaisio[0]) if s.plaisio else box(*s.bbox)
            r.append(_Koufoma(g.convex_hull, s.zmin, s.zmax, s.gid, s.onoma or s.gid))
    return r


def _koufomata(sxedia: list[Sxedio], m: ModeloIfc) -> list[tuple[float, Any, dict[str, Any]]]:
    """(μέσο ύψος, σχήμα, απόκλιση) για κάθε κούφωμα που λείπει, περισσεύει ή είναι αλλού. Το ταίρι βγαίνει από τον
    GlobalId, αλλιώς είναι το πλησιέστερο. Μόνο με τρισδιάστατο σχέδιο: στην επίπεδη κάτοψη το κούφωμα είναι σύμβολο,
    και φαίνεται από το άνοιγμα στον τοίχο."""
    if not any(s.trisdiastato for s in sxedia):
        return []
    sx, mo = _koufomata_sxediou(sxedia), _koufomata_montelou(m)
    zevgi = [(a.gid != b.gid, a.apexei(b), i, j) for i, a in enumerate(sx) for j, b in enumerate(mo)]
    tairia: dict[int, int] = {}
    for alla, d, i, j in sorted(zevgi):
        if i not in tairia and j not in tairia.values() and (not alla or d <= max(sx[i].pleyra, mo[j].pleyra)):
            tairia[i] = j
    r = []
    for i, a in enumerate(sx):
        if i not in tairia:
            r.append(((a.z0 + a.z1) / 2, a.g, _koufoma(a, None)))
        elif not a.idio(b := mo[tairia[i]]):
            r.append(((b.z0 + b.z1) / 2, a.g.union(b.g), _koufoma(a, b)))
    r += [((b.z0 + b.z1) / 2, b.g, _koufoma(None, b)) for j, b in enumerate(mo) if j not in tairia.values()]
    return r


def _koufoma(sx: _Koufoma | None, mo: _Koufoma | None) -> dict[str, Any]:
    ola = [k for k in (sx, mo) if k is not None]
    c, oria = ola[0].g.centroid, enosi(k.g for k in ola).bounds
    r = {
        "ti": "κούφωμα",
        "eidos": "leipei_apo_montelo" if mo is None else "leipei_apo_sxedio" if sx is None else "se_alli_thesi",
        "embado_sxedio": round(sx.g.area, 3) if sx else 0.0,
        "embado_montelo": round(mo.g.area, 3) if mo else 0.0,
        "mikos": stroggylo(max(k.pleyra for k in ola)),
        "metatopisi": None,
        "x": stroggylo(c.x),
        "y": stroggylo(c.y),
        "oria": [stroggylo(x) for x in oria],
        "sto_sxedio": [sx.onoma] if sx else [],
        "sto_montelo": [mo.onoma] if mo else [],
    }
    if sx and mo:
        d = sx.g.centroid.distance(mo.g.centroid)
        r["metatopisi"] = round(d, 3) if d > ANOXI_KOUFOMATOS else None
        for k, x in (("diafora_kato", mo.z0 - sx.z0), ("diafora_pano", mo.z1 - sx.z1)):
            if abs(x) > ANOXI_KOUFOMATOS:
                r[k] = round(x, 3)
    return r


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
    koufomata: dict[str, list[tuple[Any, dict[str, Any]]]] = defaultdict(list)
    for h, g, a in _koufomata(sxedia, m):
        koufomata[next((n for n, z in reversed(seira) if z <= h), seira[0][0])].append((g, a))
    for i, (onoma, z) in enumerate(seira):
        epomeno = next((b for _, b in seira if b > z + 0.5), z + 3.0)
        ap.append(_orofos(Orofos(i, onoma, z, epomeno, KatopsiDxf(Path(), "")), m, sxedia, koufomata[onoma], fakelos))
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
    for k, ti_kai in (("diafora_kato", "ποδιά ή κάτω όψη"), ("diafora_pano", "πάνω όψη")):
        if k in a:
            logos += f", {ti_kai} στο μοντέλο {_ar(abs(a[k]))} m πιο {'πάνω' if a[k] > 0 else 'κάτω'}"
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
