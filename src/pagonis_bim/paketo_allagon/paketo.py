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
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import ifcopenshell.geom
import ifcopenshell.util.element as uel

from ..glb_arthroseis import arthroseis_ifc
from ..glb_arthroseis import fyllarakia as _f
from ..glb_klasi import emploutismos as _k
from ..glb_orofon import KRATISE_PROEPILOGI, fortose_paragogo
from ..glb_orofon import paragogi as glb_orofon
from . import apothiki as apothikes
from . import kopi, layers, simeia
from .apotypoma import AGNOOUNTAI, EIDI, KENO_SXIMA, Apotypomata, Ypomontelo, apotypomata, diavase, sha_arxeiou
from .theseis import Theseis
from .trigonismos import XorisTrigona, lista, soma, trigona_sti_mnimi

EKDOSI_SXIMATOS = 1
ARXEIO = "paketo.json"
VENDOR_MONTELO = Path(__file__).resolve().parents[3] / "vendor" / "claude_bim" / "ifc_se_montelo3d.py"
# Πόσα στοιχεία επιτρέπεται να λείπουν από το νέο IFC. Περισσότερα σημαίνουν μάλλον λάθος αρχείο ή μισή εξαγωγή.
# Σχεδιαστική τιμή χωρίς εξωτερική πηγή, παράμετρος της εντολής.
ORIO_EFYGAN = 300
YPOGEIO, YPOGEIO_ONOMA, YPOGEIO_FAKELOS = "-1", "Υπόγειο", "ΥΠΟΓΕΙΟ"
_APAGOREYMENOS_FAKELOS = "public"
_KLASI, _OROFOS, _ONOMA, _DIADROMI, _ROLO = 3, 4, 5, 6, 7  # θέσεις στο αποτύπωμα (apotypoma.py)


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


def _xoris_idia(al: Allages, idia: Collection[str]) -> Allages:
    """Στοιχεία που γράφτηκαν με άλλα τρίγωνα αλλά έχουν την ίδια επιφάνεια: δεν άλλαξε το σχήμα τους."""
    allaxan = {g: [x for x in e if x != "geometria"] if g in idia else e for g, e in al.allaxan.items()}
    menoun = {g: e for g, e in allaxan.items() if e}
    return replace(al, allaxan=menoun, idia=al.idia + len(allaxan) - len(menoun))


def _omada(diadromi: str | None, omades: Collection[str]) -> str | None:
    """Η ομάδα που ο παραγωγός δείχνει ως έναν όγκο (`BOX_GROUP`), από τη διαδρομή του στοιχείου· αλλιώς None."""
    meri = (diadromi or "").split("/")
    i = next((i for i, m in enumerate(meri[:-1]) if m in omades), None)
    return None if i is None else "/".join(meri[: i + 1])


def _adelfia(gids: Iterable[str], pou: Apotypomata, omades: Collection[str]) -> set[str]:
    """Τα στοιχεία μαζί με όσα δείχνει ο παραγωγός στον ίδιο όγκο, και με τα υπόλοιπα μέρη του ίδιου ρολού: κρύβονται
    και ξαναβγαίνουν όλα μαζί. Μισό ρολό στο ζωντανό και μισό στο πακέτο δεν θα κινούνταν ως ένα."""
    gids = set(gids)

    def synola(s: list[str | None]) -> set[tuple[str, str | None]]:
        ola = {("ogkos", _omada(s[_DIADROMI], omades)), ("rolo", s[_ROLO])}
        return {x for x in ola if x[1] is not None}

    theloun = {x for g in gids if g in pou.stoixeia for x in synola(pou.stoixeia[g])}
    if not theloun:
        return gids
    return gids | {g for g, s in pou.stoixeia.items() if synola(s) & theloun}


def _grigoro_sxima(f: Any) -> Callable[[Any, Any], Any]:
    def create_shape(rythmiseis: Any, e: Any) -> Any:
        s = kopi.sxima(f, e)
        return ifcopenshell.geom.create_shape(rythmiseis, e) if s is None else s

    return create_shape


def _etoimo(mod: types.ModuleType) -> Callable[[Any], bool]:
    """Υαλοπίνακας με χωριστά τζάμια: ο παραγωγός διαβάζει κάθε σώμα του με το δικό του υλικό."""
    return lambda e: isinstance(mod.yalopinakas(e), dict)


def _montelo3d(f: Any, arxeio: Path, gids: Collection[str], exodos: Path) -> dict[str, Any]:
    """Τρέχει τον `ifc_se_montelo3d.py` μόνο για τα `gids` → το `montelo_3d.json` του. Ο κώδικάς του δεν αλλάζει."""
    spec = importlib.util.spec_from_file_location("ifc_se_montelo3d", VENDOR_MONTELO)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"δεν φορτώνεται ο {VENDOR_MONTELO.name}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    # μόνο μέσα σε αυτό το αντίγραφο του module: το πραγματικό ifcopenshell μένει όπως είναι
    geom = types.SimpleNamespace(settings=ifcopenshell.geom.settings, create_shape=_grigoro_sxima(f))
    mod.ifcopenshell = types.SimpleNamespace(open=lambda _: Ypomontelo(f, gids), geom=geom)  # type: ignore[attr-defined]
    theseis = Theseis()
    mod.upl = theseis  # type: ignore[attr-defined]
    # το υπόγειο είναι δικός του όροφος στη σελίδα· ο παραγωγός ξέρει μόνο από το ισόγειο και πάνω
    mod.OROFOI = [(int(YPOGEIO), YPOGEIO_FAKELOS), *mod.OROFOI]  # type: ignore[attr-defined]
    mod.STOREY_TOP = {YPOGEIO: YPOGEIO_FAKELOS, **mod.STOREY_TOP}  # type: ignore[attr-defined]
    argv = sys.argv
    sys.argv = [VENDOR_MONTELO.name, str(arxeio), str(exodos)]
    try:
        with trigona_sti_mnimi(f, gids, theseis, _etoimo(mod)), contextlib.redirect_stdout(io.StringIO()):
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
    ola_ta_fyllarakia: bool,
) -> dict[str, tuple[bytes, dict[str, Any]]]:
    """Όροφος → (GLB, εγγραφή του στο index). `koutia`: μπαίνουν μόνο για να κριθεί τι κρύβουν, δεν βγαίνουν στο GLB."""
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
    (src / "montelo_3d.json").write_text(json.dumps(m, ensure_ascii=True), encoding="ascii", newline="\n")
    with _xoris_aplopoiisi(S):
        glb_orofon(src, glb, kratise=_kratise(S), paragogos=paragogos)
    ix = json.loads((glb / "montelo_3d_index.json").read_text(encoding="utf-8"))
    oikogeneia = Ypomontelo(f, _me_progonous(f, gids))
    klaseis, arthroseis = _k.pliroforia(oikogeneia), arthroseis_ifc(oikogeneia)
    kourtines = {} if ola_ta_fyllarakia else _f.kourtines(oikogeneia)
    enoseis: list[_f.Apotelesma] = []
    apo: dict[str, tuple[bytes, dict[str, Any]]] = {}
    vgikan: set[str] = set()
    for o in ix["orofoi"]:
        js, chunks = _k.diavase_glb((glb / f"montelo_3d_{o['id']}.glb").read_bytes())
        for ft in _k._features(js):
            _k._emploutise_feature(ft, klaseis, set(), set())
            if isinstance(ft.get("gid"), str):
                ft |= arthroseis.get(ft["gid"], {})
        js, chunks, enosi = _f.symptyxe(js, chunks, kourtines)
        enoseis.append(enosi)
        if enosi.omades:
            o |= _f.metra(js)
        b = _k.grapse_glb(js, chunks)
        gid = sorted({g for ft in _k._features(js) for g in _gid(ft)})
        if o["id"] == YPOGEIO:
            o["onoma"] = YPOGEIO_ONOMA
        vgikan.update(gid)
        apo[o["id"]] = b, {**o, "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest(), "gid": gid}
    _ola_vgikan(f, {o["gid"] for o in fainontai}, vgikan)
    omades = [x for e in enoseis for x in e.omades]
    koina = {"layers": ix["layers"], "materials": ix["materials"], "rola": _f.sygkentrotika(enoseis)}
    apo[""] = b"", {**koina, "omades": omades}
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


def mia_ana_kourtina(
    stoixeia: dict[str, dict[str, Any]],
    kourtines: Iterable[list[str]],
    palia: Collection[str],
    eggrafi: Callable[[str, str], dict[str, Any]],
) -> None:
    """Κουρτίνα που δείχνεται με ένα φυλλαράκι έχει μία εγγραφή, με πλήθη. Η σελίδα τη βρίσκει από όποιο GlobalId της
    λίστας `gid` έχει εγγραφή, και κρύβει τα παλιά από την ίδια λίστα."""
    for gids in kourtines:
        dika = {g: stoixeia.pop(g) for g in gids if g in stoixeia}
        if not dika:
            continue
        nea = sum(e["kat"] == "neo" for e in dika.values())
        prin = [g for g in gids if g in palia]
        allagmena = [g for g in dika if dika[g]["kat"] == "allaxe"]
        kleidi = next(iter([*allagmena, *prin, *dika]))
        e = dika.get(kleidi) or eggrafi(kleidi, "neo")
        if prin:  # η κουρτίνα υπήρχε: άλλαξε, και με νέα φυλλαράκια άλλαξε και το σχήμα της
            eidi = {x for g in allagmena for x in dika[g]["eidi"]} | ({"geometria"} if nea else set())
            e = {**e, "kat": "allaxe", "eidi": [x for x in EIDI if x in eidi]}
            if "geometria" in eidi:
                e["simeio"] = simeia.OLO
        stoixeia[kleidi] = {**e, "fyllarakia": {"synolo": len(gids), "nea": nea, "allaxan": len(allagmena)}}


def mia_ana_rolo(stoixeia: dict[str, dict[str, Any]], palia: Apotypomata) -> None:
    """Όσα μέρη ενός ρολού έφυγαν: ένα κρατά ολόκληρη την εγγραφή με το πλήθος, τα υπόλοιπα μόνο ότι έφυγαν. Η σελίδα
    χρειάζεται κάθε GlobalId για να τα κρύψει."""
    ana: dict[str, list[str]] = {}
    for g, e in stoixeia.items():
        if e["kat"] == "efyge" and (r := palia.stoixeia[g][_ROLO]) is not None:
            ana.setdefault(r, []).append(g)
    for r, gids in ana.items():
        if len(gids) < 2:
            continue
        kyrio = r if r in gids else min(gids)
        stoixeia[kyrio]["meri"] = len(gids)
        for g in gids:
            if g != kyrio:
                stoixeia[g] = {"kat": "efyge"}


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
    orio_simeiou: int,
    ola_ta_fyllarakia: bool,
    ergates: ProcessPoolExecutor,
    simeiose: Callable[[str], None],
) -> dict[str, Any]:
    kleidi = None
    if apothiki is not None:
        simeiou = (anoxi_simeiou, meridio_olou, orio_simeiou)
        parametroi = (orio_efygan, sorted(agnoountai), *simeiou, ola_ta_fyllarakia, repr(paragogos.SETTINGS))
        kleidi = apothikes.kleidi(sha_arxeiou(k.palio), sha_arxeiou(k.neo), *parametroi)
        if d := apothikes.pare_ktirio(apothiki, kleidi, k.onoma, exodos):
            simeiose(f"{k.onoma}: έτοιμο από την αποθήκη")
            d["vasi"]["arxeio"], d["neo"]["arxeio"] = k.palio.name, k.neo.name
            return d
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
    thesi = {g: (st[_DIADROMI] or "").rpartition("/") for g, st in nea.stoixeia.items()}  # (φάκελος, "/", όνομα)
    # ό,τι ο παραγωγός δείχνει ως έναν όγκο ή ως κουτί δεν έχει στο 3D τις δικές του επιφάνειες
    os_ogkos = {g for g in al.allaxan if _omada(nea.stoixeia[g][_DIADROMI], omades) or thesi[g][2].startswith(prothema)}
    me_sxima = {g for g, e in al.allaxan.items() if "geometria" in e}
    if (etoima := apothikes.pare_simeia(apothiki, kleidi)) is None:
        pros_sygkrisi = sorted(me_sxima - os_ogkos)
        sygkrisi = simeia.Sygkrisi(ergates, k.palio, {g: str(palia.stoixeia[g][0]) for g in pros_sygkrisi}, apothiki)
        plegmata = simeia.plegmata_selidas(f, {g: str(nea.stoixeia[g][0]) for g in pros_sygkrisi}, apothiki)
        simeiose(f"{k.onoma}: πλέγματα του νέου")
        pou, idia, den_metrithikan = sygkrisi.simeia(plegmata, anoxi=anoxi_simeiou, meridio_olou=meridio_olou)
        xoris = {g for g in pros_sygkrisi if g not in plegmata and nea.stoixeia[g][0] != KENO_SXIMA}
        den_metrithikan |= dict.fromkeys(xoris, "δεν βγήκαν τρίγωνα από το νέο IFC")
        etoima = pou | dict.fromkeys(xoris, simeia.OLO), idia, den_metrithikan
        apothikes.fylaxe_simeia(apothiki, kleidi, *etoima)
    pou, idia, den_metrithikan = etoima
    pou, varia = simeia.me_orio(pou, orio_simeiou)
    pou |= dict.fromkeys(me_sxima & os_ogkos, simeia.OLO)
    simeiose(f"{k.onoma}: σημεία αλλαγής")
    al = _xoris_idia(al, idia)
    peiraxtikan = {*al.nea, *al.efygan, *al.allaxan}
    vgainoun = _adelfia({*al.nea, *al.allaxan, *_adelfia(al.efygan, palia, omades)} & set(nea.stoixeia), nea, omades)
    kryvontai = _adelfia((peiraxtikan | vgainoun) & set(palia.stoixeia), palia, omades)
    vgainoun |= kryvontai & set(nea.stoixeia)
    fakeloi = {thesi[g][0] for g in vgainoun} - {""}
    koutia = {g for g, (fakelos, _, onoma) in thesi.items() if fakelos in fakeloi and onoma.startswith(prothema)}
    prosorinos.mkdir()
    glb = _glb(f, k.neo, vgainoun, koutia, prosorinos, paragogos, ola_ta_fyllarakia)
    simeiose(f"{k.onoma}: GLB")
    koina = {"rola": _f.sygkentrotika([]), **glb.pop("", (b"", {}))[1]}
    kourtines = koina.pop("omades", [])
    orofoi = []
    for fk, (b, eggrafi) in glb.items():
        onoma = f"{k.onoma}_{fk}.glb"
        (exodos / onoma).write_bytes(b)
        orofoi.append({"arxeio": onoma, **eggrafi})
    sto_glb = {g for o in orofoi for g in o.pop("gid")}

    def eggrafi_stoixeiou(g: str, kat: str) -> dict[str, Any]:
        s = (palia if kat == "efyge" else nea).stoixeia[g]
        d: dict[str, Any] = {"kat": kat, "klasi": s[_KLASI], "orofos": s[_OROFOS], "onoma": s[_ONOMA]}
        if kat != "efyge":
            d["sto_glb"] = g in sto_glb
        if kat == "allaxe":
            d["eidi"] = al.allaxan[g]
            if g in pou and g in sto_glb and "geometria" in al.allaxan[g]:
                d["simeio"] = pou[g]
        return d

    stoixeia = {g: eggrafi_stoixeiou(g, "neo") for g in al.nea}
    stoixeia |= {g: eggrafi_stoixeiou(g, "allaxe") for g in al.allaxan}
    stoixeia |= {g: eggrafi_stoixeiou(g, "efyge") for g in al.efygan}
    olo_apo_orio = sum(g in varia and "simeio" in e for g, e in stoixeia.items())
    mia_ana_kourtina(stoixeia, kourtines, set(palia.stoixeia), eggrafi_stoixeiou)
    mia_ana_rolo(stoixeia, palia)
    d = {
        "ktirio": k.onoma,
        "vasi": {"arxeio": k.palio.name, "sha256": palia.sha256},
        "neo": {"arxeio": k.neo.name, "sha256": nea.sha256},
        "synopsi": {
            "nea": len(al.nea),
            "efygan": len(al.efygan),
            "allaxan": len(al.allaxan),
            "idia": al.idia,
            "olo_apo_orio": olo_apo_orio,
        },
        "eidi": dict(sorted(Counter(e for v in al.allaxan.values() for e in v).items())),
        "xoroi": al.xoroi,
        "orofoi": orofoi,
        **koina,
        "den_metrithikan": [
            {"gid": g, "klasi": nea.stoixeia[g][_KLASI], "onoma": nea.stoixeia[g][_ONOMA], "logos": logos}
            for g, logos in sorted(den_metrithikan.items())
        ],
        "monada_simeiou": simeia.MONADA,
        "kryvontai": sorted(kryvontai),
        "stoixeia": dict(sorted(stoixeia.items())),
        "idiotites": {
            g: _idiotites(f.by_guid(g)) for g in sorted(g for g, e in stoixeia.items() if e["kat"] != "efyge")
        },
    }
    if apothiki is not None and kleidi is not None:  # πριν αρχίσει το επόμενο κτίριο: διακοπή μετά δεν το χάνει
        apothikes.fylaxe_ktirio(apothiki, kleidi, d, exodos)
    return d


def paragogi(
    ktiria: Sequence[Ktirio],
    exodos: Path,
    *,
    apothiki: Path | None = None,
    orio_efygan: int = ORIO_EFYGAN,
    agnoountai: Sequence[str] = AGNOOUNTAI,
    anoxi_simeiou: float = simeia.ANOXI,
    meridio_olou: float = simeia.MERIDIO_OLOU,
    orio_simeiou: int = simeia.ORIO_SIMEIOU,
    ola_ta_fyllarakia: bool = False,
    paragogos: types.ModuleType | None = None,
    simeiose: Callable[[str], None] = lambda _: None,
) -> dict[str, Any]:
    """Γράφει στο `exodos` τα μικρά GLB και το `paketo.json`. Σε σφάλμα δεν μένει τίποτα εκεί.

    `apothiki`: φάκελος με αποτυπώματα IFC, αργά πλέγματα και έτοιμα κτίρια από πριν· αλλάζει μόνο ο χρόνος.
    `simeiose`: καλείται στο τέλος κάθε βήματος (μέτρηση χρόνου)."""
    exodos = Path(exodos).resolve()
    onomata = [k.onoma for k in ktiria]
    if not ktiria or len(set(onomata)) != len(onomata):
        raise ValueError("θέλει τουλάχιστον ένα κτίριο, και κάθε κτίριο μία φορά")
    if kakon := [o for o in onomata if not (o.isascii() and o.isalnum())]:
        raise ValueError(f"το όνομα κτιρίου μπαίνει σε όνομα αρχείου, μόνο λατινικά γράμματα και αριθμοί: {kakon}")
    if not (anoxi_simeiou > 0 and 0 < meridio_olou <= 1):
        raise ValueError("η ανοχή του σημείου αλλαγής είναι θετική, και το μέρος του «όλο» από 0 ως 1")
    if orio_simeiou < 1:
        raise ValueError(f"το όριο χαρακτήρων του σημείου αλλαγής είναι θετικό: {orio_simeiou}")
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
                    orio_simeiou=orio_simeiou,
                    ola_ta_fyllarakia=ola_ta_fyllarakia,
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
