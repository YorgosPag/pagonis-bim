"""Τα σοβαρά λάθη ενός IFC, που σταματούν την έγκρισή του (ADR-0033). Το IFC μόνο διαβάζεται.

Κάθε έλεγχος κρατά δύο λίστες: όσα βρέθηκαν και όσα δεν μετρήθηκαν. Το αποτέλεσμα είναι 0 μόνο όταν είναι άδειες και οι
δύο. Αν δεν βρέθηκε τίποτα αλλά κάτι έμεινε αμέτρητο, είναι None, δηλαδή «δεν ελέγχθηκε».
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import numpy as np

from ..epikalypseis.elegxos import Parametroi, _orofos
from ..epikalypseis.epilogi import Epilogi, diavase_epilogi
from ..epikalypseis.metrisi import metrise
from ..epikalypseis.pyli import EIDI_LATHOUS, EIDI_THESIS, Oria
from ..koufomata.opes import KLASEIS, einai_koufoma, syndesi
from ..plegma import plegmata

NOK, FERON, LAYER_KODIKOS, OPI = "nok", "feron", "layer_kodikos", "opi"
TITLOI = {
    NOK: "παράβαση ΝΟΚ",
    FERON: "σύγκρουση στον φέροντα οργανισμό",
    LAYER_KODIKOS: "στοιχείο χωρίς layer ή χωρίς κωδικό",
    OPI: "άνοιγμα γραμμένο αλλά όχι κομμένο",
}
SYGKROUSEIS = ("diplo", "epikalypsi", "vathytera")  # όσα ευρήματα της πύλης είναι σύγκρουση
# όσα λένε ότι η πύλη δεν μέτρησε, ή όχι με σιγουριά: στοιχείο σε λάθος θέση δεν ακουμπά τίποτα
AMETRITA = ("anelegkto", "anoixto", "xoris_plegma", "opi_dyo_fores", *EIDI_THESIS)
SHA = re.compile(r"[0-9a-f]{64}")


@dataclass
class Elegxos:
    kodikos: str
    vrethikan: list[dict[str, Any]] = field(default_factory=list)
    ametrita: list[dict[str, Any]] = field(default_factory=list)
    plithos: int | None = None  # όταν το πλήθος έρχεται έτοιμο από άλλο έλεγχο
    piges: list[str] = field(default_factory=list)
    eisodos: dict[str, Any] = field(default_factory=dict)  # από ποια αρχεία βγήκε
    mazi: list[str] | None = None  # sha256 των άλλων μοντέλων που μέτρησαν μαζί

    @property
    def lathi(self) -> int | None:
        n = len(self.vrethikan) if self.plithos is None else self.plithos
        return n or (None if self.ametrita else 0)

    def json(self) -> dict[str, Any]:
        return {
            "kodikos": self.kodikos,
            "titlos": TITLOI[self.kodikos],
            "lathi": self.lathi,
            "den_elegxthikan": len(self.ametrita),
            "piges": self.piges,
            "eisodos": self.eisodos,
            **({} if self.mazi is None else {"mazi": self.mazi}),
            "vrethikan": self.vrethikan,
            "ametrita": self.ametrita,
        }


def apotypoma(p: Path) -> str:
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _json(p: Path) -> Any:
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise ValueError(f"{p.name}: άκυρο JSON ({e})") from e


def _xoris(kodikos: str, logos: str) -> Elegxos:
    return Elegxos(kodikos, ametrita=[{"logos": logos}])


def _stoixeio(e: Any, logos: str, **alla: Any) -> dict[str, Any]:
    return {
        "global_id": str(e.GlobalId or ""),
        "klasi": e.is_a(),
        "onoma": e.Name or "",
        "orofos": _orofos(e),
        "logos": logos,
        **alla,
    }


def elegxos_nok(p: Path | None, sha: str) -> Elegxos:
    """``{"ifc_sha256", "lathi", "piges": [άρθρα], "mazi": [sha256 άλλων μοντέλων]}`` από τον έλεγχο δόμησης.

    Προαιρετικό ``ametrita``: λίστα με όσα δεν κρίνονται αυτόματα, π.χ. χώρος μέσα στην ανοχή του ορίου."""
    if p is None:
        return _xoris(NOK, "δεν δόθηκε αρχείο του ελέγχου ΝΟΚ")
    d = _json(p)
    if not isinstance(d, dict) or not {"ifc_sha256", "lathi", "piges"} <= set(d):
        raise ValueError(f"{p.name}: θέλει ifc_sha256, lathi και piges")
    if d["ifc_sha256"] != sha:
        return _xoris(NOK, f"το αρχείο {p.name} είναι για άλλο IFC")
    n, piges, mazi, ametrita = d["lathi"], d["piges"], d.get("mazi", []), d.get("ametrita", [])
    if not isinstance(piges, list) or not all(isinstance(x, str) and x.strip() for x in piges):
        raise ValueError(f"{p.name}: piges = λίστα με τα άρθρα")
    if not isinstance(mazi, list) or not all(isinstance(x, str) and SHA.fullmatch(x) for x in mazi):
        raise ValueError(f"{p.name}: mazi = λίστα με sha256")
    if not isinstance(ametrita, list) or not all(isinstance(x, str) and x.strip() for x in ametrita):
        raise ValueError(f"{p.name}: ametrita = λίστα με το τι δεν κρίθηκε και γιατί")
    if n is None:
        return _xoris(NOK, f"το αρχείο {p.name} γράφει ότι δεν ελέγχθηκε")
    if not isinstance(n, int) or isinstance(n, bool) or n < 0:
        raise ValueError(f"{p.name}: lathi = ακέραιος από 0 και πάνω, ή null")
    if n and not piges:
        raise ValueError(f"{p.name}: παράβαση νόμου χωρίς άρθρο")
    return Elegxos(
        NOK,
        ametrita=[{"logos": x} for x in ametrita],
        plithos=n,
        piges=piges,
        eisodos={"arxeio": p.name, "sha256": apotypoma(p)},
        mazi=mazi,
    )


def diavase_feronta(p: Path) -> list[Epilogi]:
    """``{"feron": [επιλογή, …], "pigi": "…"}``: ποια στοιχεία του έργου είναι φέρων."""
    d = _json(p)
    if not isinstance(d, dict) or set(d) != {"feron", "pigi"} or not isinstance(d["feron"], list) or not d["feron"]:
        raise ValueError(f"{p.name}: θέλει feron (λίστα επιλογών) και pigi")
    if not str(d["pigi"]).strip():
        raise ValueError(f"{p.name}: η pigi δεν μένει κενή")
    epiloges = [diavase_epilogi(x) for x in d["feron"]]
    if any(x.ola for x in epiloges):
        raise ValueError(f"{p.name}: «ola» δεν ξεχωρίζει τον φέροντα")
    return epiloges


def elegxos_feronta(f: Any, layers: dict[int, list[str]], pyli: Path | None, ergo: Path | None, sha: str) -> Elegxos:
    """Από την αναφορά της πύλης, όσες συγκρούσεις έχουν τουλάχιστον ένα στοιχείο του φέροντα."""
    if pyli is None or ergo is None:
        ti = "αναφορά της πύλης επικαλύψεων" if pyli is None else "αρχείο έργου που λέει ποια στοιχεία είναι φέρων"
        return _xoris(FERON, f"δεν δόθηκε {ti}")
    d = _json(pyli)
    if not isinstance(d, dict) or not {"sha256_ifc", "vathmida", "evrimata"} <= set(d):
        raise ValueError(f"{pyli.name}: δεν είναι αναφορά της πύλης επικαλύψεων")
    epiloges = diavase_feronta(ergo)
    if d["sha256_ifc"] != sha:
        return _xoris(FERON, f"η αναφορά {pyli.name} είναι για άλλο IFC")
    if d["vathmida"] != "episimi":
        return _xoris(FERON, "η πρόχειρη πύλη κοιτάζει μόνο ό,τι άλλαξε")
    if d.get("apotelesmata"):  # ADR-0036
        return _xoris(FERON, "η πύλη χρησιμοποίησε αποθηκευμένα αποτελέσματα· η έγκριση θέλει πλήρη έλεγχο")
    feron = {str(e.GlobalId) for e in _me_soma(f) if any(x.pianei(e, _onomata_layer(e, layers)) for x in epiloges)}
    if not feron:
        return _xoris(FERON, f"το {ergo.name} δεν πιάνει κανένα στοιχείο φέροντα")
    r = Elegxos(
        FERON,
        eisodos={
            "pyli": {"arxeio": pyli.name, "sha256": apotypoma(pyli), "kanones": d.get("kanones")},
            "ergo": {"arxeio": ergo.name, "sha256": apotypoma(ergo)},
            "stoixeia_feronta": len(feron),
        },
    )
    for x in d["evrimata"]:
        meri = [y for y in (x["a"], x["b"]) if y]
        if x["kathestos"] != "lathos" or not any(y["global_id"] in feron for y in meri):
            continue
        g = {k: x.get(k) for k in ("id", "a", "b", "ogkos_m3", "vathos_m", "thesi")}
        g["logos"] = EIDI_LATHOUS.get(x["eidos"], x["eidos"])
        if x["eidos"] in SYGKROUSEIS:
            r.vrethikan.append(g)
        elif x["eidos"] in AMETRITA:
            r.ametrita.append(g)
    return r


def _me_soma(f: Any) -> list[Any]:
    ektos = Parametroi().exairoumenes_klaseis
    return [e for e in f.by_type("IfcElement") if e.Representation is not None and not any(e.is_a(k) for k in ektos)]


def layers_ana_antikeimeno(f: Any) -> dict[int, list[str]]:
    r: dict[int, list[str]] = {}
    for ly in f.by_type("IfcPresentationLayerAssignment"):
        if str(ly.Name or "").strip():
            for x in ly.AssignedItems:
                r.setdefault(x.id(), []).append(str(ly.Name))
    return r


def _antikeimena(rep: Any) -> Iterator[Any]:
    """Η αναπαράσταση και τα σχήματά της, και μέσα στο κοινό σχήμα του τύπου."""
    yield rep
    for x in rep.Items:
        yield x
        if x.is_a("IfcMappedItem"):
            yield from _antikeimena(x.MappingSource.MappedRepresentation)


def _onomata_layer(e: Any, layers: dict[int, list[str]]) -> list[str]:
    o = [n for r in e.Representation.Representations for x in _antikeimena(r) for n in layers.get(x.id(), [])]
    return list(dict.fromkeys(o))


def _egkyros(gid: str) -> bool:
    # 22 ψηφία, 132 μπιτ για αριθμό 128: το πρώτο είναι ως 3
    return re.fullmatch(r"[0-3][0-9A-Za-z_$]{21}", gid) is not None


def elegxos_layer_kodikou(f: Any, layers: dict[int, list[str]]) -> Elegxos:
    """Κωδικός είναι το GlobalId. Layer θέλει όποιο στοιχείο έχει δικό του σώμα· το σύνολο το παίρνει από τα μέρη."""
    r = Elegxos(LAYER_KODIKOS)
    fores = Counter(str(x.GlobalId or "") for x in f.by_type("IfcRoot"))
    me_soma = {e.id() for e in _me_soma(f)}
    ektos = Parametroi().exairoumenes_klaseis
    for e in f.by_type("IfcElement"):
        if any(e.is_a(k) for k in ektos):
            continue
        gid = str(e.GlobalId or "")
        logoi = []
        if not _egkyros(gid):
            logoi.append("χωρίς έγκυρο κωδικό")
        elif fores[gid] > 1:
            logoi.append("ο κωδικός υπάρχει και αλλού")
        if e.id() in me_soma and not _onomata_layer(e, layers):
            logoi.append("χωρίς layer")
        if logoi:
            r.vrethikan.append(_stoixeio(e, " · ".join(logoi)))
    return r


def _foreis(e: Any) -> list[Any]:
    """Όσα σώματα κόβει ένα άνοιγμα: του φορέα, ή των μερών του όταν ο ίδιος δεν έχει σώμα."""
    if e.Representation is not None:
        return [e]
    return [x for m in uel.get_parts(e) for x in _foreis(m)]


def elegxos_opon(f: Any, nimata: int | None = None, oria: Oria | None = None) -> Elegxos:
    """Ο φορέας, όπως τον δίνει ο τριγωνιστής μετά το κόψιμο, δεν έχει υλικό μέσα στο άνοιγμα."""
    o = oria or Oria()
    r = Elegxos(OPI, eisodos={"vathos_m": o.vathos_m, "ogkos_m3": o.ogkos_m3})
    foreis = {
        q.id(): [] if (h := uel.get_voided_element(q)) is None else _foreis(h) for q in f.by_type("IfcOpeningElement")
    }
    opes = [f.by_id(i) for i in foreis]
    pl = plegmata(f, [q for q in opes if q.Representation is not None], nimata=nimata) if opes else {}
    somata = {e.id(): e for x in foreis.values() for e in x}
    pf = plegmata(f, list(somata.values()), nimata=nimata) if somata else {}
    for q in sorted(opes, key=lambda x: str(x.GlobalId)):
        h = uel.get_voided_element(q)
        if h is None:
            r.vrethikan.append(_stoixeio(q, "δεν κόβει κανένα στοιχείο"))
            continue
        koino = {"foreas": str(h.GlobalId), "foreas_onoma": h.Name or ""}
        meri = [pf[e.id()] for e in foreis[q.id()] if e.id() in pf]
        if q.id() not in pl or not meri or len(meri) != len(foreis[q.id()]):
            r.ametrita.append(_stoixeio(q, "το άνοιγμα ή ο φορέας του δεν έχει σώμα που να διαβάζεται", **koino))
            continue
        v, t = pl[q.id()]
        ogkos, vathos, akyro, agizei = 0.0, 0.0, 0.0, False
        for w, s in meri:
            kato, pano = np.maximum(v.min(0), w.min(0)), np.minimum(v.max(0), w.max(0))
            agizei |= bool((pano - kato > -o.vathos_m).all())
            if (pano - kato <= 1e-9).any():
                continue
            k = metrise(v[t], w[s], np.concatenate([kato, pano]), o.vima_m)
            akyro = max(akyro, k.akyro)
            if k.ogkos > o.ogkos_m3 and k.vathos > o.vathos_m:
                ogkos, vathos = ogkos + k.ogkos, max(vathos, k.vathos)
        if not agizei:
            r.vrethikan.append(_stoixeio(q, "είναι έξω από το στοιχείο που λέει ότι κόβει", **koino))
        elif ogkos:
            m = {"ogkos_m3": round(ogkos, 6), "vathos_m": round(vathos, 4)}
            r.vrethikan.append(_stoixeio(q, "ο φορέας μένει γεμάτος μέσα στο άνοιγμα", **koino, **m))
        elif akyro > o.akyro:
            r.ametrita.append(_stoixeio(q, "δεν μετρήθηκε, ένα από τα δύο σώματα δεν κλείνει", **koino))
    for e in sorted((x for k in KLASEIS for x in f.by_type(k)), key=lambda x: str(x.GlobalId)):
        if einai_koufoma(e) and syndesi(e)[0] is None:
            r.ametrita.append(_stoixeio(e, "κούφωμα χωρίς δηλωμένο άνοιγμα"))
    return r


def sovara(
    ifc: Path,
    *,
    nok: Path | None = None,
    pyli: Path | None = None,
    ergo: Path | None = None,
    nimata: int | None = None,
) -> dict[str, Any]:
    """Και οι τέσσερις έλεγχοι, στη μορφή που διαβάζει η έγκριση: ``{ifc_sha256, elegxoi: [{kodikos, lathi, …}]}``."""
    sha = apotypoma(ifc)
    f = ifcopenshell.open(str(ifc))
    layers = layers_ana_antikeimeno(f)
    elegxoi = [
        elegxos_nok(nok, sha),
        elegxos_feronta(f, layers, pyli, ergo, sha),
        elegxos_layer_kodikou(f, layers),
        elegxos_opon(f, nimata),
    ]
    return {"ifc": ifc.name, "ifc_sha256": sha, "elegxoi": [x.json() for x in elegxoi]}


def keimeno(d: dict[str, Any], deigma: int = 40) -> str:
    o = [f"# Σοβαρά λάθη · {d['ifc']}", "", f"sha256 `{d['ifc_sha256']}`", ""]
    o += ["| Έλεγχος | Λάθη | Δεν ελέγχθηκαν |", "|---|---|---|"]
    for x in d["elegxoi"]:
        n = "**ΔΕΝ ΕΛΕΓΧΘΗΚΕ**" if x["lathi"] is None else str(x["lathi"])
        o.append(f"| {x['titlos']} | {n} | {x['den_elegxthikan'] or ''} |")
    for x in d["elegxoi"]:
        for titlos, lista in (("βρέθηκαν", x["vrethikan"]), ("δεν ελέγχθηκαν", x["ametrita"])):
            if not lista:
                continue
            o += ["", f"## {x['titlos']}: {titlos}", ""]
            o += [f"- {n} · {logos}" for logos, n in Counter(y["logos"] for y in lista).most_common()]
            atoma = [y for y in lista if "global_id" in y or "a" in y]
            if atoma:
                o.append("")
            for y in atoma[:deigma]:
                meri = [m for m in (y.get("a"), y.get("b")) if m] or [y]
                poia = " ↔ ".join(f"{m['klasi']} {m['onoma']} `{m['global_id']}` ({m['orofos']})" for m in meri)
                vathos = f" · βάθος {y['vathos_m'] * 100:.1f} εκ." if y.get("vathos_m") else ""
                o.append(f"  - {poia} · {y['logos']}{vathos}")
            if len(atoma) > deigma:
                o.append(f"  - και άλλα {len(atoma) - deigma} στο JSON")
        if x["piges"]:
            o += ["", *(f"- {p}" for p in x["piges"])]
    return "\n".join(o) + "\n"
