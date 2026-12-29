"""Από δύο IFC σε μικρά GLB ορόφων με τα νέα και τα αλλαγμένα, και λίστα με όσα κρύβονται (ADR-0026).

Τα GLB τα βγάζουν οι ίδιοι κώδικες με το πλήρες 3D (`vendor/claude_bim/ifc_se_montelo3d.py`, `glb-orofon`, `glb-klasi`,
`glb-arthroseis`), που διαβάζουν μόνο τα στοιχεία της λίστας. Έτσι ένα στοιχείο βγαίνει ίδιο στο πακέτο και στην πλήρη
έκδοση.
Τα δύο IFC μένουν μόνο για ανάγνωση.
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import shutil
import sys
import tempfile
import types
from collections import Counter
from collections.abc import Callable, Collection, Iterable, Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ifcopenshell.geom
import ifcopenshell.util.element as uel
import numpy as np

from ..glb_arthroseis import arthroseis_ifc
from ..glb_klasi import emploutismos as _k
from ..glb_orofon import KRATISE_PROEPILOGI, fortose_paragogo
from ..glb_orofon import paragogi as glb_orofon
from . import layers, simeia
from .apotypoma import AGNOOUNTAI, EIDI, KENO_SXIMA, Apotypomata, apotypomata, diavase
from .trigonismos import XorisTrigona, lista, soma, trigona_sti_mnimi

EKDOSI_SXIMATOS = 1
ARXEIO = "paketo.json"
VENDOR_MONTELO = Path(__file__).resolve().parents[3] / "vendor" / "claude_bim" / "ifc_se_montelo3d.py"
# Πόσα στοιχεία επιτρέπεται να λείπουν από το νέο IFC. Περισσότερα σημαίνουν μάλλον λάθος αρχείο ή μισή εξαγωγή.
# Σχεδιαστική τιμή χωρίς εξωτερική πηγή, παράμετρος της εντολής.
ORIO_EFYGAN = 300
YPOGEIO, YPOGEIO_ONOMA, YPOGEIO_FAKELOS = "-1", "Υπόγειο", "ΥΠΟΓΕΙΟ"
_APAGOREYMENOS_FAKELOS = "public"
_KLASI, _OROFOS, _ONOMA, _DIADROMI = 3, 4, 5, 6  # θέσεις στο αποτύπωμα (apotypoma.py)
_FILTRO = frozenset({"IfcProduct", "IfcElement", "IfcMember", "IfcShadingDevice", "IfcDoor", "IfcWindow", "IfcSpace"})


class OrioEfygan(ValueError):
    """Έφυγαν περισσότερα στοιχεία από όσα επιτρέπει το όριο: το πακέτο δεν βγαίνει."""


@dataclass(frozen=True)
class Ktirio:
    """Ένα κτίριο: το IFC της ζωντανής έκδοσης και το νέο. Ίδιο αρχείο και στα δύο = κτίριο που δεν άλλαξε."""

    onoma: str
    palio: Path
    neo: Path


@dataclass(frozen=True)
class Allages:
    """GlobalId ανά κατάσταση· στα αλλαγμένα και ποια από τα `EIDI` διαφέρουν. Χωριστά στοιχεία και χώροι."""

    nea: list[str]
    efygan: list[str]
    allaxan: dict[str, list[str]]
    idia: int
    xoroi: dict[str, int]


def allages(palia: Apotypomata, nea: Apotypomata) -> Allages:
    p, n = palia.stoixeia, nea.stoixeia
    koina = sorted(set(p) & set(n))
    allaxan = {g: [e for i, e in enumerate(EIDI) if p[g][i] != n[g][i]] for g in koina}
    for g in koina:  # άλλη κλάση ή άλλος όροφος: η κάρτα και τα επίπεδα της σελίδας αλλάζουν
        if p[g][_KLASI : _OROFOS + 1] != n[g][_KLASI : _OROFOS + 1] and "idiotites" not in allaxan[g]:
            allaxan[g].append("idiotites")
    ola = {
        "nea": sorted(set(n) - set(p)),
        "efygan": sorted(set(p) - set(n)),
        "allaxan": [g for g in koina if allaxan[g]],
    }

    def xoros(g: str) -> bool:
        return (n.get(g) or p[g])[_KLASI] == "IfcSpace"

    return Allages(
        nea=[g for g in ola["nea"] if not xoros(g)],
        efygan=[g for g in ola["efygan"] if not xoros(g)],
        allaxan={g: allaxan[g] for g in ola["allaxan"] if not xoros(g)},
        idia=sum(not allaxan[g] and not xoros(g) for g in koina),
        xoroi={k: sum(map(xoros, v)) for k, v in ola.items()},
    )


def _omada(diadromi: str | None, omades: Collection[str]) -> str | None:
    """Η ομάδα που ο παραγωγός δείχνει ως έναν όγκο (`BOX_GROUP`), από τη διαδρομή του στοιχείου· αλλιώς None."""
    meri = (diadromi or "").split("/")
    i = next((i for i, m in enumerate(meri[:-1]) if m in omades), None)
    return None if i is None else "/".join(meri[: i + 1])


def _adelfia(gids: Iterable[str], pou: Apotypomata, omades: Collection[str]) -> set[str]:
    """Τα στοιχεία μαζί με όσα δείχνει ο παραγωγός στον ίδιο όγκο: ο όγκος κρύβεται και ξαναβγαίνει ολόκληρος."""
    gids = set(gids)
    theloun = {_omada(pou.stoixeia[g][_DIADROMI], omades) for g in gids if g in pou.stoixeia} - {None}
    if not theloun:
        return gids
    return gids | {g for g, s in pou.stoixeia.items() if _omada(s[_DIADROMI], omades) in theloun}


class _Ypomontelo:
    """Το ίδιο IFC, αλλά οι κατάλογοι στοιχείων δίνουν μόνο όσα ζητήθηκαν."""

    def __init__(self, f: Any, gids: Collection[str]) -> None:
        self._f, self._gids = f, gids

    def by_type(self, typos: str, *a: Any) -> list[Any]:
        r = self._f.by_type(typos, *a)
        return [e for e in r if e.GlobalId in self._gids] if typos in _FILTRO else list(r)

    def __getattr__(self, onoma: str) -> Any:
        return getattr(self._f, onoma)


def _montelo3d(f: Any, arxeio: Path, gids: Collection[str], exodos: Path) -> dict[str, Any]:
    """Τρέχει τον `ifc_se_montelo3d.py` μόνο για τα `gids` → το `montelo_3d.json` του. Ο κώδικάς του δεν αλλάζει."""
    spec = importlib.util.spec_from_file_location("ifc_se_montelo3d", VENDOR_MONTELO)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"δεν φορτώνεται ο {VENDOR_MONTELO.name}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    # μόνο μέσα σε αυτό το αντίγραφο του module: το πραγματικό ifcopenshell μένει όπως είναι
    mod.ifcopenshell = types.SimpleNamespace(open=lambda _: _Ypomontelo(f, gids), geom=ifcopenshell.geom)  # type: ignore[attr-defined]
    # το υπόγειο είναι δικός του όροφος στη σελίδα· ο παραγωγός ξέρει μόνο από το ισόγειο και πάνω
    mod.OROFOI = [(int(YPOGEIO), YPOGEIO_FAKELOS), *mod.OROFOI]  # type: ignore[attr-defined]
    mod.STOREY_TOP = {YPOGEIO: YPOGEIO_FAKELOS, **mod.STOREY_TOP}  # type: ignore[attr-defined]
    argv = sys.argv
    sys.argv = [VENDOR_MONTELO.name, str(arxeio), str(exodos)]
    try:
        with trigona_sti_mnimi(f, gids), contextlib.redirect_stdout(io.StringIO()):
            mod.main()
    finally:
        sys.argv = argv
    d: dict[str, Any] = json.loads((exodos / "montelo_3d.json").read_text(encoding="utf-8"))
    eidi = None
    if not f.by_type("IfcPresentationLayerAssignment"):
        ola = [f.by_guid(o["gid"]) for o in d["objs"]]
        eidi = {e.GlobalId: e.ObjectType if getattr(e, "PredefinedType", None) == "USERDEFINED" else None for e in ola}
    layers.efarmose(d, mod.LAYERS, eidi)
    return d


def _mesa_se_kouti(o: dict[str, Any], koutia: dict[str, list[list[float]]], anoxi: float) -> bool:
    """Ίδιος κανόνας με το `mesa_se_kouti` του παραγωγού: ό,τι κρύβει το κουτί του ρολού δεν φαίνεται."""
    b = o["bb"]
    return any(
        all(b[i] >= k[i] - anoxi for i in range(3)) and all(b[i] <= k[i] + anoxi for i in range(3, 6))
        for k in koutia.get(o["p"].rsplit("/", 1)[0], ())
    )


def _me_progonous(f: Any, gids: Iterable[str]) -> set[str]:
    """Τα στοιχεία και οι γονείς τους (IfcRelAggregates / IfcRelNests): η άρθρωση ενός φύλλου γράφεται στο κούφωμα."""
    ola: set[str] = set()
    for g in gids:
        x: Any = f.by_guid(g)
        while x is not None and x.is_a("IfcElement") and x.GlobalId not in ola:
            ola.add(x.GlobalId)
            x = uel.get_aggregate(x) or uel.get_nest(x)
    return ola


def _gid(ft: dict[str, Any]) -> list[str]:
    g = ft.get("gid")
    return [x for x in (g if isinstance(g, list) else [g]) if isinstance(x, str) and x]


@contextlib.contextmanager
def _xoris_aplopoiisi(S: dict[str, Any]) -> Iterator[None]:
    """Ο παραγωγός αφήνει τα τρίγωνα όπως είναι στο IFC. Η απλοποίηση με έλεγχο απόκλισης κρατά σχεδόν όλο τον χρόνο του
    πλήρους 3D, και σε λίγα στοιχεία δεν γλιτώνει μέγεθος που να μετρά."""
    palia = {k: S[k] for k in ("SIMPL_MIN_TRIS", "SLOPPY_MIN_TRIS")}
    S.update(dict.fromkeys(palia, sys.maxsize))
    try:
        yield
    finally:
        S.update(palia)


def _glb(
    f: Any,
    arxeio: Path,
    gids: set[str],
    koutia: set[str],
    prosorinos: Path,
    paragogos: types.ModuleType,
    trigona: dict[str, simeia.Trigona],
) -> dict[str, tuple[bytes, dict[str, Any]]]:
    """Όροφος → (GLB, εγγραφή του στο index). `koutia`: μπαίνουν μόνο για να κριθεί τι κρύβουν, δεν βγαίνουν στο GLB.
    Στο `trigona` μπαίνουν τα τρίγωνα των στοιχείων του GLB, στις συντεταγμένες της σελίδας."""
    if not gids:
        return {}
    S = paragogos.SETTINGS
    src, glb = prosorinos / "montelo", prosorinos / "glb"
    m = _montelo3d(f, arxeio, gids | koutia, src)
    me_sxima = {g for g in gids if (e := f.by_guid(g)).is_a("IfcElement") and soma(e)}
    _ola_vgikan(f, me_sxima, {o["gid"] for o in m["objs"]})
    ana: dict[str, list[list[float]]] = {}
    for o in m["objs"]:
        if o["n"].startswith(S["KOUTI"]):
            ana.setdefault(o["p"].rsplit("/", 1)[0], []).append(o["bb"])
    m["objs"] = [
        o
        for o in m["objs"]
        if o["gid"] in gids and (o["n"].startswith(S["KOUTI"]) or not _mesa_se_kouti(o, ana, S["KOUTI_TOL_CM"]))
    ]
    fainontai = [o for o in m["objs"] if not any(o["n"].startswith(d) for d in S["DROP"] if d not in _kratise(S))]
    if not fainontai:
        return {}
    trigona.update(_trigona(src / "montelo_3d.bin", fainontai, paragogos))
    (src / "montelo_3d.json").write_text(json.dumps(m, ensure_ascii=True), encoding="ascii", newline="\n")
    with _xoris_aplopoiisi(S):
        glb_orofon(src, glb, kratise=_kratise(S), paragogos=paragogos)
    ix = json.loads((glb / "montelo_3d_index.json").read_text(encoding="utf-8"))
    oikogeneia = _Ypomontelo(f, _me_progonous(f, gids))
    klaseis, arthroseis = _k.pliroforia(oikogeneia), arthroseis_ifc(oikogeneia)
    apo: dict[str, tuple[bytes, dict[str, Any]]] = {}
    vgikan: set[str] = set()
    for o in ix["orofoi"]:
        js, chunks = _k.diavase_glb((glb / f"montelo_3d_{o['id']}.glb").read_bytes())
        for ft in _k._features(js):
            _k._emploutise_feature(ft, klaseis, set(), set())
            if isinstance(ft.get("gid"), str):
                ft |= arthroseis.get(ft["gid"], {})
        b = _k.grapse_glb(js, chunks)
        gid = sorted({g for ft in _k._features(js) for g in _gid(ft)})
        if o["id"] == YPOGEIO:
            o["onoma"] = YPOGEIO_ONOMA
        vgikan.update(gid)
        apo[o["id"]] = b, {**o, "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest(), "gid": gid}
    _ola_vgikan(f, {o["gid"] for o in fainontai}, vgikan)
    apo[""] = b"", {"layers": ix["layers"], "materials": ix["materials"]}
    return apo


def _trigona(arxeio: Path, objs: list[dict[str, Any]], paragogos: types.ModuleType) -> dict[str, simeia.Trigona]:
    b, apo = arxeio.read_bytes(), {}
    for o in objs:
        meri = []
        for off, n, ioff, nt, _ in o["seg"]:
            v = np.frombuffer(b, np.float32, n * 3, off).reshape(-1, 3).astype(np.float64)
            tx, tz = paragogos.SETTINGS["TX"]
            v = np.stack([v[:, 0] - tx, v[:, 1], tz - v[:, 2]], axis=1) / 100.0
            meri.append(v[np.frombuffer(b, np.uint32, nt * 3, ioff).reshape(-1, 3)])
        apo[o["gid"]] = np.concatenate(meri)
    return apo


def _ola_vgikan(f: Any, perimena: set[str], vgikan: set[str]) -> None:
    if leipoun := perimena - vgikan:
        raise XorisTrigona(f"{len(leipoun)} στοιχεία με σχήμα δεν βγήκαν στο 3D: {lista(f, leipoun)}")


def _kratise(S: dict[str, Any]) -> tuple[str, ...]:
    return tuple(k for k in KRATISE_PROEPILOGI if k in S["DROP"])


def _idiotites(e: Any) -> dict[str, dict[str, Any]]:
    return {
        s: {k: v for k, v in t.items() if k != "id" and isinstance(v, (str, int, float, bool))}
        for s, t in sorted(uel.get_psets(e).items())
    }


def _ktirio(
    k: Ktirio,
    exodos: Path,
    prosorinos: Path,
    paragogos: types.ModuleType,
    *,
    apothiki: Path | None,
    orio_efygan: int,
    agnoountai: Sequence[str],
    anoxi_simeiou: float,
    meridio_olou: float,
    ergates: ProcessPoolExecutor,
    simeiose: Callable[[str], None],
) -> dict[str, Any]:
    palia = apotypomata(k.palio, apothiki=apothiki, agnoountai=agnoountai)
    simeiose(f"{k.onoma}: αποτύπωμα του παλιού")
    f = diavase(k.neo)
    nea = apotypomata(k.neo, f, apothiki=apothiki, agnoountai=agnoountai)
    simeiose(f"{k.onoma}: άνοιγμα και αποτύπωμα του νέου")
    al = allages(palia, nea)
    if len(al.efygan) > orio_efygan:
        raise OrioEfygan(f"{k.onoma}: έφυγαν {len(al.efygan)} στοιχεία, όριο {orio_efygan}")
    adeiasan = {  # το παλιό θα κρυβόταν και στη θέση του δεν θα ερχόταν τίποτα· αν χωρίστηκε σε μέρη, έρχονται εκείνα
        g
        for g in al.allaxan
        if palia.stoixeia[g][0] != KENO_SXIMA and nea.stoixeia[g][0] == KENO_SXIMA and not uel.get_parts(f.by_guid(g))
    }
    if adeiasan:
        raise XorisTrigona(f"{k.onoma}: {len(adeiasan)} στοιχεία έχασαν το σχήμα τους: {lista(f, adeiasan)}")
    omades, prothema = paragogos.SETTINGS["BOX_GROUP"], paragogos.SETTINGS["KOUTI"]
    peiraxtikan = {*al.nea, *al.efygan, *al.allaxan}
    vgainoun = _adelfia({*al.nea, *al.allaxan, *_adelfia(al.efygan, palia, omades)} & set(nea.stoixeia), nea, omades)
    kryvontai = _adelfia((peiraxtikan | vgainoun) & set(palia.stoixeia), palia, omades)
    vgainoun |= kryvontai & set(nea.stoixeia)
    thesi = {g: (st[_DIADROMI] or "").rpartition("/") for g, st in nea.stoixeia.items()}  # (φάκελος, "/", όνομα)
    fakeloi = {thesi[g][0] for g in vgainoun} - {""}
    koutia = {g for g, (fakelos, _, onoma) in thesi.items() if fakelos in fakeloi and onoma.startswith(prothema)}
    prosorinos.mkdir()
    # ό,τι ο παραγωγός δείχνει ως έναν όγκο ή ως κουτί δεν έχει στο 3D τις δικές του επιφάνειες
    os_ogkos = {g for g in al.allaxan if _omada(nea.stoixeia[g][_DIADROMI], omades) or thesi[g][2].startswith(prothema)}
    me_sxima = {g for g, e in al.allaxan.items() if "geometria" in e}
    sygkrisi = simeia.Sygkrisi(ergates, k.palio, me_sxima - os_ogkos)
    trigona: dict[str, simeia.Trigona] = {}
    glb = _glb(f, k.neo, vgainoun, koutia, prosorinos, paragogos, trigona)
    simeiose(f"{k.onoma}: GLB")
    koina = glb.pop("", (b"", {}))[1]
    orofoi = []
    for fk, (b, eggrafi) in glb.items():
        onoma = f"{k.onoma}_{fk}.glb"
        (exodos / onoma).write_bytes(b)
        orofoi.append({"arxeio": onoma, **eggrafi})
    sto_glb = {g for o in orofoi for g in o.pop("gid")}
    pou = dict.fromkeys(me_sxima & os_ogkos & sto_glb, simeia.OLO) | sygkrisi.simeia(
        {g: t for g, t in trigona.items() if g in sygkrisi.gids}, anoxi=anoxi_simeiou, meridio_olou=meridio_olou
    )
    simeiose(f"{k.onoma}: σημεία αλλαγής")

    def eggrafi_stoixeiou(g: str, kat: str) -> dict[str, Any]:
        s = (palia if kat == "efyge" else nea).stoixeia[g]
        d: dict[str, Any] = {"kat": kat, "klasi": s[_KLASI], "orofos": s[_OROFOS], "onoma": s[_ONOMA]}
        if kat != "efyge":
            d["sto_glb"] = g in sto_glb
        if kat == "allaxe":
            d["eidi"] = al.allaxan[g]
            if g in pou:
                d["simeio"] = pou[g]
        return d

    stoixeia = {g: eggrafi_stoixeiou(g, "neo") for g in al.nea}
    stoixeia |= {g: eggrafi_stoixeiou(g, "allaxe") for g in al.allaxan}
    stoixeia |= {g: eggrafi_stoixeiou(g, "efyge") for g in al.efygan}
    return {
        "ktirio": k.onoma,
        "vasi": {"arxeio": k.palio.name, "sha256": palia.sha256},
        "neo": {"arxeio": k.neo.name, "sha256": nea.sha256},
        "synopsi": {"nea": len(al.nea), "efygan": len(al.efygan), "allaxan": len(al.allaxan), "idia": al.idia},
        "eidi": dict(sorted(Counter(e for v in al.allaxan.values() for e in v).items())),
        "xoroi": al.xoroi,
        "orofoi": orofoi,
        **koina,
        "monada_simeiou": simeia.MONADA,
        "kryvontai": sorted(kryvontai),
        "stoixeia": dict(sorted(stoixeia.items())),
        "idiotites": {g: _idiotites(f.by_guid(g)) for g in sorted({*al.nea, *al.allaxan})},
    }


def paragogi(
    ktiria: Sequence[Ktirio],
    exodos: Path,
    *,
    apothiki: Path | None = None,
    orio_efygan: int = ORIO_EFYGAN,
    agnoountai: Sequence[str] = AGNOOUNTAI,
    anoxi_simeiou: float = simeia.ANOXI,
    meridio_olou: float = simeia.MERIDIO_OLOU,
    paragogos: types.ModuleType | None = None,
    simeiose: Callable[[str], None] = lambda _: None,
) -> dict[str, Any]:
    """Γράφει στο `exodos` τα μικρά GLB και το `paketo.json`. Σε σφάλμα δεν μένει τίποτα εκεί.

    `apothiki`: φάκελος με αποτυπώματα IFC από πριν· αλλάζει μόνο ο χρόνος.
    `simeiose`: καλείται στο τέλος κάθε βήματος (μέτρηση χρόνου)."""
    exodos = Path(exodos).resolve()
    onomata = [k.onoma for k in ktiria]
    if not ktiria or len(set(onomata)) != len(onomata):
        raise ValueError("θέλει τουλάχιστον ένα κτίριο, και κάθε κτίριο μία φορά")
    if kakon := [o for o in onomata if not (o.isascii() and o.isalnum())]:
        raise ValueError(f"το όνομα κτιρίου μπαίνει σε όνομα αρχείου, μόνο λατινικά γράμματα και αριθμοί: {kakon}")
    if not (anoxi_simeiou > 0 and 0 < meridio_olou <= 1):
        raise ValueError("η ανοχή του σημείου αλλαγής είναι θετική, και το μέρος του «όλο» από 0 ως 1")
    if any(m.lower() == _APAGOREYMENOS_FAKELOS for m in exodos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {exodos}")
    if exodos.exists() and any(exodos.iterdir()):
        raise ValueError(f"ο φάκελος εξόδου δεν είναι άδειος: {exodos}")
    mod = paragogos if paragogos is not None else fortose_paragogo()
    exodos.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=exodos.parent, prefix="_paketo_") as t, simeia.ergates() as ergates:
        neos = Path(t) / "exodos"
        neos.mkdir()
        d = {
            "v": EKDOSI_SXIMATOS,
            "ergaleio": "pagonis_bim paketo-allagon",
            "ktiria": [
                _ktirio(
                    k,
                    neos,
                    Path(t) / k.onoma,
                    mod,
                    apothiki=None if apothiki is None else Path(apothiki).resolve(),
                    orio_efygan=orio_efygan,
                    agnoountai=agnoountai,
                    anoxi_simeiou=anoxi_simeiou,
                    meridio_olou=meridio_olou,
                    ergates=ergates,
                    simeiose=simeiose,
                )
                for k in ktiria
            ],
        }
        (neos / ARXEIO).write_text(
            json.dumps(d, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        if exodos.exists():
            exodos.rmdir()
        shutil.move(neos, exodos)
    return d
