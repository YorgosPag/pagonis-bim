"""ΜΕΛ-IFC.1α: σύγκριση πεδίο προς πεδίο του χειροποίητου αρχείου μελέτης με το παραγόμενο από το IFC.

Αρχή «strangler» (#72): ο νέος παραγωγός βγάζει το ίδιο σχήμα με το σημερινό χειροποίητο `<κωδικός>.json`, και η
πηγή αλλάζει μόνο όταν οι διαφορές είναι μηδέν ή εξηγημένες. Εδώ μόνο η σύγκριση· η σελίδα και τα αρχεία δεν
αλλάζουν.

Κανόνες:
  αριθμοί      ίσοι όταν |α − β| ≤ η ανοχή του είδους του πεδίου (`ANOXES`, bim#432)· το bool δεν είναι αριθμός:
                 mikos    1,0 εκ.   αριθμοί μέσα σε λίστα (πολύγωνα, σημεία, ορθογώνια, `lintels`) και τα πεδία
                                    `MIKOS_PEDIA` (`y0`, `y1`, `hl`, `L`, `oikodomikh_x`)
                 emvado   0,01 τ.μ. πεδίο `area` (`rooms[].area`)
                 plithos  0         ό,τι είναι κάτω από `summary` (πλήθη: ακριβώς ίσα)
                 gonia    0,1°      πεδίο `phi` (`ragues[].phi`), με κύκλο 180° (179,95 ≈ 0)
                 agnosto  0,01      κάθε άλλος αριθμός (η αυστηρή ανοχή)
               Γιατί όχι μία ανοχή 1,0 για όλα: θα έκρυβε 1 τ.μ. στο εμβαδόν ή μία σύγκρουση στο `summary`.
  λίστες       ταίριασμα ανά κλειδί (`KLEIDIA`, το πρώτο που υπάρχει και είναι μοναδικό και στις δύο πλευρές)·
               αλλιώς, όταν κάθε στοιχείο έχει πολύγωνο (`KLEIDIA_THESIS`: `sec` των ανοιγμάτων, όπου ο κωδικός
               του χειροποίητου «ΜΠ1» δεν υπάρχει στο IFC, ή `p` τοίχων, χώρων, επίπλων), ανά κοντινότερο κέντρο ως
               `apostasi_thesis` (μονάδες της σελίδας)· διαδρομή `[~<n του χειροποίητου>]`· αλλιώς ανά σειρά
  evrimata     (bim#491) κλειδί `(elegxos, refs ταξινομημένα)`· το `t` δεν ανήκει στο κλειδί, αλλαγή του ⇒ `keimeno`·
               ίδιο κλειδί σε πάνω από ένα εύρημα ⇒ ταίριασμα κατά κοντινότερο κέντρο του `bbox` ως `apostasi_thesis`·
               εύρημα χωρίς `bbox` ταιριάζει μόνο με το κλειδί, χωρίς να χαλά το ταίριασμα των υπολοίπων
  αντικείμενα  ανά όνομα πεδίου· πεδίο μόνο στη μία πλευρά = διαφορά
Είδη διαφοράς: `timi`, `typos`, `mono_xeiropoiito`, `mono_paragomeno`, `keimeno`.
Ίδια είσοδος ⇒ ίδια bytes (σταθερή σειρά, καμία ώρα εκτέλεσης). Τα αρχεία εισόδου μένουν μόνο για ανάγνωση.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

EKDOSI_SXHMATOS = 2
PROSARMOGEAS = "pagonis_bim.meleti 1.0"
ARXEIO = "meleti_sygkrisi.json"
SXHMA = "meleti_sygkrisi.schema.json"
# ΠΑΡ-01: προεπιλογές ανά είδος πεδίου· «χωρίς πηγή» (απόφαση συντονιστή στο bim#432, ΕΡΩΤ-01 pagonis-elegxoi#803)
ANOXES: dict[str, float] = {
    "mikos": 1.0,  # εκ. της σελίδας
    "emvado": 0.01,  # τ.μ.
    "plithos": 0.0,  # ακριβώς ίσα
    "gonia": 0.1,  # μοίρες, κύκλος 180°
    "agnosto": 0.01,  # άγνωστο πεδίο: η αυστηρή
}
MIKOS_PEDIA = frozenset({"y0", "y1", "hl", "L", "oikodomikh_x"})
KYKLOS_GONIAS = 180.0
KLEIDIA = ("global_id", "GlobalId", "id", "kodikos", "name")
KLEIDIA_THESIS = ("sec", "p")
APOSTASI_THESIS = 30.0  # μονάδες της σελίδας (εκ.)· «χωρίς πηγή»: μισό φύλλο της στενότερης πόρτας
_APAGOREYMENOS_FAKELOS = "public"
_RIZA = "$"


@dataclass(frozen=True)
class Anafora:
    dedomena: dict[str, Any]
    periexomeno: bytes

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.periexomeno).hexdigest()

    @property
    def idia(self) -> bool:
        return not self.dedomena["diafores"]


@cache
def sxhma() -> dict[str, Any]:
    keimeno = resources.files(__package__).joinpath("sxhmata", SXHMA).read_text(encoding="utf-8")
    dedomena: dict[str, Any] = json.loads(keimeno)
    return dedomena


def epikyrosi(dedomena: object) -> list[str]:
    elegktis = Draft202012Validator(sxhma())
    return sorted(f"{e.json_path}: {e.message}" for e in elegktis.iter_errors(dedomena))


def _se_bytes(dedomena: object) -> bytes:
    return (json.dumps(dedomena, ensure_ascii=False, sort_keys=True, indent=1, allow_nan=False) + "\n").encode("utf-8")


def _arithmos(x: object) -> bool:
    return isinstance(x, int | float) and not isinstance(x, bool)


def _typos(x: object) -> str:
    if x is None:
        return "null"
    if isinstance(x, bool):
        return "boolean"
    if _arithmos(x):
        return "number"
    if isinstance(x, str):
        return "string"
    if isinstance(x, list):
        return "array"
    return "object"


def anoxes_me(allages: Mapping[str, float] | None = None) -> dict[str, float]:
    """Οι προεπιλεγμένες `ANOXES` με τις αλλαγές· σφάλμα σε άγνωστο είδος ή σε ανοχή μη πεπερασμένη ή < 0."""
    anoxes = dict(ANOXES)
    for k, v in (allages or {}).items():
        if k not in ANOXES:
            raise ValueError(f"άγνωστο είδος ανοχής «{k}» (γνωστά: {', '.join(ANOXES)})")
        if not _arithmos(v) or not math.isfinite(v) or v < 0:
            raise ValueError(f"η ανοχή «{k}» πρέπει να είναι πεπερασμένη και ≥ 0: {v}")
        anoxes[k] = float(v)
    return anoxes


def _eidos_pediou(pedia: tuple[str, ...], se_lista: bool) -> str:
    """Το είδος ανοχής ενός αριθμού από τα ονόματα πεδίων της διαδρομής του και το αν είναι στοιχείο λίστας."""
    teleytaio = "" if se_lista or not pedia else pedia[-1]
    if pedia and pedia[0] == "summary":
        return "plithos"
    if teleytaio == "phi":
        return "gonia"
    if teleytaio == "area":
        return "emvado"
    if se_lista or teleytaio in MIKOS_PEDIA or (pedia and pedia[0] == "lintels"):
        return "mikos"
    return "agnosto"


def _apoklisi(a: float, b: float, eidos: str) -> float:
    d = abs(a - b)
    if eidos == "gonia" and math.isfinite(d):
        d %= KYKLOS_GONIAS
        d = min(d, KYKLOS_GONIAS - d)
    return d


def _kleidi_listas(a: list[Any], b: list[Any]) -> str | None:
    """Το πρώτο κλειδί που υπάρχει σε κάθε στοιχείο και των δύο λιστών, με μοναδικές τιμές κειμένου ή ακέραιου."""
    if not a or not b or not all(isinstance(s, dict) for s in a + b):
        return None
    for kleidi in KLEIDIA:
        for lista in (a, b):
            times = [s.get(kleidi) for s in lista]
            if not all(isinstance(t, str | int) and not isinstance(t, bool) for t in times):
                break
            if len(set(times)) != len(times):
                break
        else:
            return kleidi
    return None


def _diafora(
    diadromi: str, eidos: str, xeiropoiito: object, paragomeno: object, apoklisi: float | None = None
) -> dict[str, Any]:
    return {
        "diadromi": diadromi,
        "eidos": eidos,
        "xeiropoiito": xeiropoiito,
        "paragomeno": paragomeno,
        "apoklisi": apoklisi,
    }


def _sygkrine(
    a: object,
    b: object,
    diadromi: str,
    anoxes: Mapping[str, float],
    exodos: list[dict[str, Any]],
    thesi: float = APOSTASI_THESIS,
    pedia: tuple[str, ...] = (),
    se_lista: bool = False,
) -> int:
    """Γεμίζει τις διαφορές και επιστρέφει πόσα φύλλα (τιμές) βρέθηκαν ίδια."""
    if _arithmos(a) and _arithmos(b):
        assert isinstance(a, int | float) and isinstance(b, int | float)
        eidos = _eidos_pediou(pedia, se_lista)
        d = _apoklisi(float(a), float(b), eidos)
        if not math.isfinite(d) or d > anoxes[eidos] + 1e-9:
            exodos.append(_diafora(diadromi, "timi", a, b, round(d, 6) if math.isfinite(d) else None))
            return 0
        return 1
    if _typos(a) != _typos(b):
        exodos.append(_diafora(diadromi, "typos", _typos(a), _typos(b)))
        return 0
    if isinstance(a, dict) and isinstance(b, dict):
        idia = 0
        evrima = bool(pedia) and pedia[-1] == "evrimata"
        for k in sorted(set(a) | set(b)):
            ypo = f"{diadromi}.{k}"
            if k not in b:
                exodos.append(_diafora(ypo, "mono_xeiropoiito", _typos(a[k]), None))
            elif k not in a:
                exodos.append(_diafora(ypo, "mono_paragomeno", None, _typos(b[k])))
            elif evrima and k == "t":
                # bim#491: το `t` δεν ανήκει στο κλειδί ταιριάσματος· η αλλαγή του αναφέρεται ως `keimeno`, όχι `timi`.
                if a[k] == b[k]:
                    idia += 1
                else:
                    exodos.append(_diafora(ypo, "keimeno", a[k], b[k]))
            else:
                idia += _sygkrine(a[k], b[k], ypo, anoxes, exodos, thesi, (*pedia, str(k)))
        return idia
    if isinstance(a, list) and isinstance(b, list):
        return _sygkrine_listes(a, b, diadromi, anoxes, exodos, thesi, pedia)
    if a != b:
        exodos.append(_diafora(diadromi, "timi", a, b))
        return 0
    return 1


def _kentro(s: object) -> tuple[float, float] | None:
    """Μέσος όρος των κορυφών του πρώτου πολυγώνου `KLEIDIA_THESIS` που έχει το στοιχείο, ή None."""
    if not isinstance(s, dict):
        return None
    p = next((s[k] for k in KLEIDIA_THESIS if k in s), None)
    if not isinstance(p, list) or not p:
        return None
    if not all(isinstance(v, list) and len(v) >= 2 and _arithmos(v[0]) and _arithmos(v[1]) for v in p):
        return None
    return (sum(float(v[0]) for v in p) / len(p), sum(float(v[1]) for v in p) / len(p))


def _etiketa(s: dict[str, Any], i: int) -> str:
    n = s.get("n")
    return f"~{n}" if isinstance(n, str) and n else f"~#{i}"


def _monadiki(etiketa: str, etiketes: set[str]) -> str:
    """Η `etiketa`, ή `etiketa·2`, `etiketa·3`, ... ώστε να μην ξαναχρησιμοποιηθεί μέσα στο ίδιο `etiketes`."""
    k, n = etiketa, 2
    while k in etiketes:
        k, n = f"{etiketa}·{n}", n + 1
    etiketes.add(k)
    return k


def _zeygi_thesis(a: list[Any], b: list[Any], thesi: float) -> list[tuple[str, Any, Any]] | None:
    """Ζευγάρια (ετικέτα, χειροποίητο ή None, παραγόμενο ή None) κατά κοντινότερο κέντρο· None αν δεν εφαρμόζεται."""
    ka, kb = [_kentro(s) for s in a], [_kentro(s) for s in b]
    if not a or not b or any(k is None for k in ka + kb):
        return None
    zeygi = sorted(
        (math.dist(p, q), i, j)
        for i, p in enumerate(ka)
        for j, q in enumerate(kb)
        if p is not None and q is not None and math.dist(p, q) <= thesi + 1e-9
    )
    pianei_a: dict[int, int] = {}
    pianei_b: set[int] = set()
    for _d, i, j in zeygi:
        if i not in pianei_a and j not in pianei_b:
            pianei_a[i] = j
            pianei_b.add(j)
    exodos: list[tuple[str, Any, Any]] = []
    etiketes: set[str] = set()
    for i, s in enumerate(a):
        zeygari = pianei_a.get(i)
        exodos.append((_monadiki(_etiketa(s, i), etiketes), s, b[zeygari] if zeygari is not None else None))
    for j, s in enumerate(b):
        if j not in pianei_b:
            exodos.append((_monadiki(_etiketa(s, j), etiketes), None, s))
    return exodos


def _evrima_kleidi(s: object) -> tuple[str, tuple[str, ...]] | None:
    """Το κλειδί ταιριάσματος `(elegxos, refs ταξινομημένα)` ενός `evrima`, ή None αν δεν έχει τη μορφή."""
    if not isinstance(s, dict):
        return None
    elegxos, refs = s.get("elegxos"), s.get("refs")
    if not isinstance(elegxos, str) or not isinstance(refs, list) or not all(isinstance(r, str) for r in refs):
        return None
    return (elegxos, tuple(sorted(refs)))


def _kentro_bbox(s: object) -> tuple[float, float] | None:
    """Το κέντρο του `bbox` (`[minx, miny, maxx, maxy]`) ενός `evrima`, ή None αν λείπει/είναι κενό."""
    if not isinstance(s, dict):
        return None
    bbox = s.get("bbox")
    if not isinstance(bbox, list) or len(bbox) != 4 or not all(_arithmos(v) for v in bbox):
        return None
    minx, miny, maxx, maxy = (float(v) for v in bbox)
    return ((minx + maxx) / 2, (miny + maxy) / 2)


def _zeygi_evrimatos(
    a: list[Any], b: list[Any], idx_a: list[int], idx_b: list[int], thesi: float
) -> list[tuple[int | None, int | None]]:
    """Ζεύγη δεικτών μέσα σε μία ομάδα ίδιου κλειδιού evrimata: κατά κοντινότερο `bbox`, αλλιώς κατά σειρά."""
    if len(idx_a) == 1 and len(idx_b) == 1:
        return [(idx_a[0], idx_b[0])]
    ka = {i: _kentro_bbox(a[i]) for i in idx_a}
    kb = {j: _kentro_bbox(b[j]) for j in idx_b}
    ypopsifia: list[tuple[float, int, int]] = []
    for i in idx_a:
        ka_i = ka[i]
        if ka_i is None:
            continue
        for j in idx_b:
            kb_j = kb[j]
            if kb_j is None:
                continue
            apostasi = math.dist(ka_i, kb_j)
            if apostasi <= thesi + 1e-9:
                ypopsifia.append((apostasi, i, j))
    zeygi = sorted(ypopsifia)
    pianei_a: dict[int, int] = {}
    pianei_b: set[int] = set()
    for _d, i, j in zeygi:
        if i not in pianei_a and j not in pianei_b:
            pianei_a[i] = j
            pianei_b.add(j)
    ypoloipa_a = [i for i in idx_a if i not in pianei_a]
    ypoloipa_b = [j for j in idx_b if j not in pianei_b]
    zeygaria: list[tuple[int | None, int | None]] = list(pianei_a.items())
    n = min(len(ypoloipa_a), len(ypoloipa_b))
    zeygaria.extend(zip(ypoloipa_a[:n], ypoloipa_b[:n], strict=True))
    zeygaria.extend((i, None) for i in ypoloipa_a[n:])
    zeygaria.extend((None, j) for j in ypoloipa_b[n:])
    return zeygaria


def _sygkrine_evrimata(
    a: list[Any],
    b: list[Any],
    diadromi: str,
    anoxes: Mapping[str, float],
    exodos: list[dict[str, Any]],
    thesi: float,
    pedia: tuple[str, ...],
) -> int | None:
    """Σύγκριση `evrimata` (bim#491) κατά `(elegxos, refs)`· None αν δεν εφαρμόζεται (πέφτει στη γενική σύγκριση)."""
    if not a or not b or not all(isinstance(s, dict) for s in a + b):
        return None
    kleidia_a = [_evrima_kleidi(s) for s in a]
    kleidia_b = [_evrima_kleidi(s) for s in b]
    if any(k is None for k in kleidia_a + kleidia_b):
        return None
    omades: dict[tuple[str, tuple[str, ...]], tuple[list[int], list[int]]] = {}
    for i, k in enumerate(kleidia_a):
        assert k is not None
        omades.setdefault(k, ([], []))[0].append(i)
    for j, k in enumerate(kleidia_b):
        assert k is not None
        omades.setdefault(k, ([], []))[1].append(j)
    idia = 0
    for kleidi in sorted(omades):
        idx_a, idx_b = omades[kleidi]
        etiketes: set[str] = set()
        base = f"elegxos={kleidi[0]},refs={'|'.join(kleidi[1])}"
        for ia, jb in _zeygi_evrimatos(a, b, idx_a, idx_b, thesi):
            ypo = f"{diadromi}[{_monadiki(base, etiketes)}]"
            if jb is None:
                assert ia is not None
                exodos.append(_diafora(ypo, "mono_xeiropoiito", _typos(a[ia]), None))
            elif ia is None:
                exodos.append(_diafora(ypo, "mono_paragomeno", None, _typos(b[jb])))
            else:
                idia += _sygkrine(a[ia], b[jb], ypo, anoxes, exodos, thesi, pedia, True)
    return idia


def _sygkrine_listes(
    a: list[Any],
    b: list[Any],
    diadromi: str,
    anoxes: Mapping[str, float],
    exodos: list[dict[str, Any]],
    thesi: float = APOSTASI_THESIS,
    pedia: tuple[str, ...] = (),
) -> int:
    if pedia and pedia[-1] == "evrimata":
        evrimata = _sygkrine_evrimata(a, b, diadromi, anoxes, exodos, thesi, pedia)
        if evrimata is not None:
            return evrimata
    kleidi = _kleidi_listas(a, b)
    zeygi = _zeygi_thesis(a, b, thesi) if kleidi is None else None
    if zeygi is not None:
        idia = 0
        for et, sa, sb in zeygi:
            ypo = f"{diadromi}[{et}]"
            if sb is None:
                exodos.append(_diafora(ypo, "mono_xeiropoiito", _typos(sa), None))
            elif sa is None:
                exodos.append(_diafora(ypo, "mono_paragomeno", None, _typos(sb)))
            else:
                idia += _sygkrine(sa, sb, ypo, anoxes, exodos, thesi, pedia, True)
        return idia
    if kleidi is None:
        zeygi_a = {str(i): s for i, s in enumerate(a)}
        zeygi_b = {str(i): s for i, s in enumerate(b)}
        seira = [str(i) for i in range(max(len(a), len(b)))]
        morfi = "{diadromi}[{k}]"
    else:
        zeygi_a = {str(s[kleidi]): s for s in a}
        zeygi_b = {str(s[kleidi]): s for s in b}
        seira = sorted(set(zeygi_a) | set(zeygi_b))
        morfi = "{diadromi}[" + kleidi + "={k}]"
    idia = 0
    for k in seira:
        ypo = morfi.format(diadromi=diadromi, k=k)
        if k not in zeygi_b:
            exodos.append(_diafora(ypo, "mono_xeiropoiito", _typos(zeygi_a[k]), None))
        elif k not in zeygi_a:
            exodos.append(_diafora(ypo, "mono_paragomeno", None, _typos(zeygi_b[k])))
        else:
            idia += _sygkrine(zeygi_a[k], zeygi_b[k], ypo, anoxes, exodos, thesi, pedia, True)
    return idia


def _pedio(diadromi: str) -> str:
    """Το πεδίο πρώτου επιπέδου μιας διαδρομής (π.χ. `$.rooms[id=Χ1].area` → `rooms`)."""
    ypoloipo = diadromi[len(_RIZA) + 1 :]
    for i, c in enumerate(ypoloipo):
        if c in ".[":
            return ypoloipo[:i]
    return ypoloipo or _RIZA


def _sha256(x: object) -> str:
    return hashlib.sha256(_se_bytes(x)).hexdigest()


def sygkrise(
    xeiropoiito: object,
    paragomeno: object,
    anoxes: Mapping[str, float] | None = None,
    apostasi_thesis: float = APOSTASI_THESIS,
) -> Anafora:
    """Συγκρίνει δύο αρχεία μελέτης (ήδη φορτωμένα) και επιστρέφει επικυρωμένη αναφορά διαφορών.

    `anoxes`: αλλαγές στις προεπιλεγμένες `ANOXES` ανά είδος πεδίου (π.χ. `{"emvado": 0.05}`).
    """
    oles = anoxes_me(anoxes)
    if not math.isfinite(apostasi_thesis) or apostasi_thesis < 0:
        raise ValueError(f"η απόσταση ταιριάσματος πρέπει να είναι πεπερασμένη και ≥ 0: {apostasi_thesis}")
    diafores: list[dict[str, Any]] = []
    idia = _sygkrine(xeiropoiito, paragomeno, _RIZA, oles, diafores, apostasi_thesis)
    diafores.sort(key=lambda d: (d["diadromi"], d["eidos"]))
    ana_pedio: dict[str, dict[str, int]] = {}
    for d in diafores:
        metrites = ana_pedio.setdefault(_pedio(d["diadromi"]), {})
        metrites[d["eidos"]] = metrites.get(d["eidos"], 0) + 1
    dedomena: dict[str, Any] = {
        "ekdosi_sxhmatos": EKDOSI_SXHMATOS,
        "prosarmogeas": PROSARMOGEAS,
        "anoxes": oles,
        "apostasi_thesis": apostasi_thesis,
        "sha256_xeiropoiitou": _sha256(xeiropoiito),
        "sha256_paragomenou": _sha256(paragomeno),
        "idia_fylla": idia,
        "ana_pedio": ana_pedio,
        "diafores": diafores,
    }
    lathi = epikyrosi(dedomena)
    if lathi:
        raise ValueError("η αναφορά σύγκρισης δεν περνά το σχήμα: " + "; ".join(lathi))
    return Anafora(dedomena, _se_bytes(dedomena))


def sygkrise_arxeia(
    xeiropoiito: Path,
    paragomeno: Path,
    anoxes: Mapping[str, float] | None = None,
    apostasi_thesis: float = APOSTASI_THESIS,
) -> Anafora:
    """Όπως η `sygkrise`, από αρχεία JSON (UTF-8)."""
    a = json.loads(Path(xeiropoiito).read_text(encoding="utf-8"))
    b = json.loads(Path(paragomeno).read_text(encoding="utf-8"))
    return sygkrise(a, b, anoxes, apostasi_thesis)


def grapse(anafora: Anafora, fakelos: Path) -> list[Path]:
    """Γράφει την αναφορά και το .sha256 της (τελευταίο). Αρνείται φάκελο «public»."""
    fakelos = Path(fakelos).resolve()
    if any(meros.lower() == _APAGOREYMENOS_FAKELOS for meros in fakelos.parts):
        raise ValueError(f"η έξοδος δεν γράφεται κάτω από «{_APAGOREYMENOS_FAKELOS}»: {fakelos}")
    fakelos.mkdir(parents=True, exist_ok=True)
    arxeio = fakelos / ARXEIO
    arxeio.write_bytes(anafora.periexomeno)
    athroisma = fakelos / f"{ARXEIO}.sha256"
    athroisma.write_bytes(f"{anafora.sha256}  {ARXEIO}\n".encode("ascii"))
    return [arxeio, athroisma]
