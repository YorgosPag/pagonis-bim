"""ΜΕΛ-IFC.1α: σύγκριση πεδίο προς πεδίο του χειροποίητου αρχείου μελέτης με το παραγόμενο από το IFC.

Αρχή «strangler» (#72): ο νέος παραγωγός βγάζει το ίδιο σχήμα με το σημερινό χειροποίητο `<κωδικός>.json`, και η
πηγή αλλάζει μόνο όταν οι διαφορές είναι μηδέν ή εξηγημένες. Εδώ μόνο η σύγκριση· η σελίδα και τα αρχεία δεν
αλλάζουν.

Κανόνες:
  αριθμοί      ίσοι όταν |α − β| ≤ ανοχή του είδους του πεδίου· το bool δεν είναι αριθμός. Η σελίδα είναι σε
               εκατοστά και τα εμβαδά σε τ.μ., γι' αυτό κάθε είδος έχει δική του ανοχή (`sygkrisi_anoxes`): μήκος,
               εμβαδόν, πλήθος, γωνία (κύκλος 180°· 360° για τις κατευθύνσεις του `sygkrisi_gonies_360`), γεωγραφικό
               (πλάτος / μήκος σε μοίρες). Ποιο πεδίο είναι τι: `sygkrisi_pedia`· άγνωστο πεδίο → `agnosto`, η
               αυστηρή ανοχή
  λίστες       ταίριασμα ανά κλειδί (`KLEIDIA`, το πρώτο που υπάρχει και είναι μοναδικό και στις δύο πλευρές)·
               αλλιώς, και για όσα δεν βρήκαν ταίρι με κλειδί που δεν είναι GlobalId, ανά κοντινότερο κέντρο ως
               `sygkrisi_apostasi_thesis_cm`, όταν κάθε στοιχείο έχει περίγραμμα (`KLEIDIA_THESIS`) ή είναι
               ορθογώνιο [x0, z0, x1, z1, …]· διαδρομή `[~<n του χειροποίητου>]`· αλλιώς ανά σειρά
  ευρήματα     το `evrimata` ταιριάζει με την ταυτότητα του `evrima_kleidi` (έλεγχος, `refs` ταξινομημένα) και,
               μέσα στο ίδιο κλειδί, κατά `bbox` ως `sygkrisi_apostasi_thesis_cm`· εύρημα χωρίς `bbox` παίρνει ό,τι
               έμεινε με το ίδιο κλειδί. Άλλο κείμενο `t` στο ίδιο εύρημα = `keimeno`
  χωρίς κλειδί οι λίστες του `sygkrisi_listes_xoris_kleidi` δεν συγκρίνονται ποτέ κατά σειρά: πρώτα κοινό κλειδί, μετά
               κοντινότερη θέση (σημείο x/z, τμήμα ή ορθογώνιο) ως `sygkrisi_apostasi_thesis_cm` με ίδιο είδος `t`, και
               ό,τι δεν έχει θέση ως πολυσύνολο: μόνο τι προστέθηκε και τι αφαιρέθηκε. Ποτέ ζευγάρι με άλλο GlobalId
  πολύγωνα     στα `sygkrisi_polygona` δεν μετρά από ποια κορυφή ή προς ποια φορά γράφτηκε το ίδιο περίγραμμα
  αντικείμενα  ανά όνομα πεδίου· πεδίο μόνο στη μία πλευρά = διαφορά
Όλες οι τιμές είναι παράμετροι του `parametroi_meletis.json` (ΠΑΡ-01).
Είδη διαφοράς: `timi`, `typos`, `mono_xeiropoiito`, `mono_paragomeno`, `keimeno`.
Ίδια είσοδος ⇒ ίδια bytes (σταθερή σειρά, καμία ώρα εκτέλεσης). Τα αρχεία εισόδου μένουν μόνο για ανάγνωση.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from . import evrima_kleidi as ek

EKDOSI_SXHMATOS = 5
PROSARMOGEAS = "pagonis_bim.meleti 5.0"
ARXEIO = "meleti_sygkrisi.json"
SXHMA = "meleti_sygkrisi.schema.json"
ARXEIO_PARAMETRON = "parametroi_meletis.json"
KLEIDIA = ("global_id", "GlobalId", "id", "kodikos", "name")
KLEIDIA_GLOBAL = ("global_id", "GlobalId")
KLEIDIA_THESIS = ("sec", "p", "b", "bbox")  # περίγραμμα [[x, z], …] ή ορθογώνιο [x0, z0, x1, z1, …]
EIDI = ("mikos", "emvado", "plithos", "gonia", "geografiko")  # είδη πεδίων με δική τους ανοχή· κάθε άλλο: «agnosto»
KYKLOS_GONIAS = 180.0  # μοίρες· διεύθυνση γραμμής: 0° και 180° είναι η ίδια
KYKLOS_KATEYTHYNSIS = 360.0  # μοίρες· κατεύθυνση (φορά συμβόλου, όψη): 0° και 180° είναι αντίθετες
_APAGOREYMENOS_FAKELOS = "public"
_RIZA = "$"
EVRIMATA = "evrimata"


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


@cache
def _proepiloges() -> dict[str, Any]:
    keimeno = resources.files(__package__).joinpath(ARXEIO_PARAMETRON).read_text(encoding="utf-8")
    return {k: v["timi"] for k, v in json.loads(keimeno).items() if k.startswith("sygkrisi_")}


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


Kouti = tuple[float, float, float, float]
Diadromi = tuple[str, ...]


def _tairiazei(protypo: Sequence[str], thesi: Diadromi) -> bool:
    """Το πρότυπο (π.χ. `walls.*.p`) καλύπτει τη θέση και ό,τι βρίσκεται κάτω από αυτήν."""
    return len(protypo) <= len(thesi) and all(m in ("*", t) for m, t in zip(protypo, thesi, strict=False))


def _kouti(s: object) -> Kouti | None:
    """Το περιγεγραμμένο ορθογώνιο ενός στοιχείου λίστας, ή None όταν δεν έχει θέση."""
    if isinstance(s, dict):
        return next((_kouti_sximatos(s[k]) for k in KLEIDIA_THESIS if k in s), None)
    return _kouti_sximatos(s) if isinstance(s, list) and s and _arithmos(s[0]) else None


def _kouti_sximatos(p: object) -> Kouti | None:
    if not isinstance(p, list) or not p:
        return None
    if all(isinstance(v, list) and len(v) >= 2 and _arithmos(v[0]) and _arithmos(v[1]) for v in p):
        xs, zs = [float(v[0]) for v in p], [float(v[1]) for v in p]
    elif len(p) >= 4 and all(_arithmos(v) for v in p[:4]):
        xs, zs = [float(p[0]), float(p[2])], [float(p[1]), float(p[3])]
    else:
        return None
    return min(xs), min(zs), max(xs), max(zs)


def _apostasi(p: Kouti, q: Kouti) -> tuple[float, float]:
    """Απόσταση κέντρων και διαφορά μεγέθους (πλάτος + βάθος) δύο ορθογωνίων."""
    kentra = math.hypot((p[0] + p[2] - q[0] - q[2]) / 2, (p[1] + p[3] - q[1] - q[3]) / 2)
    return kentra, abs((p[2] - p[0]) - (q[2] - q[0])) + abs((p[3] - p[1]) - (q[3] - q[1]))


def _anomoia(a: object, b: object) -> int:
    """Πόσα απλά κοινά πεδία διαφέρουν· ξεχωρίζει στοιχεία στην ίδια θέση (π.χ. ντουλάπι κάτω και πάνω)."""
    if isinstance(a, dict) and isinstance(b, dict):
        return sum(a[k] != b[k] for k in a.keys() & b.keys() if not isinstance(a[k], list | dict))
    if isinstance(a, list) and isinstance(b, list):
        return sum(x != y for x, y in zip(a[4:], b[4:], strict=False))
    return 0


def _global_id(s: object) -> str | None:
    if not isinstance(s, dict):
        return None
    return next((s[k] for k in KLEIDIA_GLOBAL if isinstance(s.get(k), str)), None)


def _kouti_stoixeiou(s: object) -> Kouti | None:
    """Η θέση στοιχείου λίστας χωρίς κλειδί: περίγραμμα, τμήμα x0/z0–x1/z1, σημείο x/z ή ορθογώνιο μέσα στη λίστα."""
    if isinstance(s, dict):
        for pedia in (("x0", "z0", "x1", "z1"), ("x", "z", "x", "z")):
            times = [s.get(k) for k in pedia]
            if all(_arithmos(t) for t in times):
                return _kouti_sximatos(times)
    if isinstance(s, list) and s and not _arithmos(s[0]):
        return next((k for k in map(_kouti_sximatos, s) if k is not None), None)
    return _kouti(s)


def _apla(s: object) -> dict[str, Any]:
    """Τα απλά πεδία ενός στοιχείου (όχι λίστες ή αντικείμενα), με όνομα ή θέση στη λίστα."""
    pedia = s.items() if isinstance(s, dict) else enumerate(s) if isinstance(s, list) else [("", s)]
    return {str(k): v for k, v in pedia if not isinstance(v, list | dict)}


def _etiketa_xoris_kleidi(s: object) -> str:
    """Τι είναι το στοιχείο: όνομα ή είδος `t`· σε λίστα το πρώτο κείμενο, και χωρίς θέση όλα τα κείμενα."""
    if isinstance(s, dict):
        return "~" + str(s.get("n") or s.get("t") or "")
    keimena = [v for v in s if isinstance(v, str)] if isinstance(s, list) else [str(s)]
    return "~" + "|".join(keimena if _kouti_stoixeiou(s) is None else keimena[:1])


def _monadikes(etiketes: Iterable[str]) -> list[str]:
    """Οι ετικέτες με τη σειρά τους· η δεύτερη ίδια παίρνει «·2» κ.ο.κ."""
    piasmenes: set[str] = set()
    exodos: list[str] = []
    for e in etiketes:
        k, n = e, 2
        while k in piasmenes:
            k, n = f"{e}·{n}", n + 1
        piasmenes.add(k)
        exodos.append(k)
    return exodos


def _evthygrammise(a: list[Any], b: list[Any]) -> list[Any]:
    """Το πολύγωνο β από την αρχή και με τη φορά που πλησιάζουν περισσότερο το α (ίδιο πλήθος κορυφών)."""
    if len(a) != len(b) or len(a) < 3 or _kouti_sximatos(a) is None or _kouti_sximatos(b) is None:
        return b
    if not all(isinstance(v, list) for v in a + b):
        return b
    morfes = [f[i:] + f[:i] for f in (b, b[::-1]) for i in range(len(b))]
    return min(morfes, key=lambda f: sum(math.dist(p[:2], q[:2]) for p, q in zip(a, f, strict=True)))


def _einai_evrimata(lista: list[Any]) -> bool:
    return all(
        isinstance(e, dict) and isinstance(e.get("elegxos"), str) and isinstance(e.get("refs"), list) for e in lista
    )


def _etiketa(s: object, i: int) -> str:
    n = s.get("n") if isinstance(s, dict) else None
    return f"~{n}" if isinstance(n, str) and n else f"~#{i}"


@dataclass
class _Sygkritis:
    anoxes: dict[str, float]
    pedia: dict[str, list[list[str]]]
    polygona: list[list[str]]
    apostasi: float
    gonies_360: list[list[str]] = field(default_factory=list)
    xoris_kleidi: list[list[str]] = field(default_factory=list)
    diafores: list[dict[str, Any]] = field(default_factory=list)

    def eidos(self, thesi: Diadromi) -> str:
        return next((e for e in EIDI if any(_tairiazei(p, thesi) for p in self.pedia[e])), "agnosto")

    def _grapse(self, diadromi: str, eidos: str, a: object, b: object, apoklisi: float | None = None) -> int:
        self.diafores.append(_diafora(diadromi, eidos, a, b, apoklisi))
        return 0

    def sygkrine(self, a: object, b: object, diadromi: str, thesi: Diadromi = ()) -> int:
        """Γεμίζει τις διαφορές και επιστρέφει πόσα φύλλα (τιμές) βρέθηκαν ίδια."""
        if _arithmos(a) and _arithmos(b):
            assert isinstance(a, int | float) and isinstance(b, int | float)
            eidos = self.eidos(thesi)
            d = abs(float(a) - float(b))
            if eidos == "gonia" and math.isfinite(d):
                kateythynsi = any(_tairiazei(p, thesi) for p in self.gonies_360)
                kyklos = KYKLOS_KATEYTHYNSIS if kateythynsi else KYKLOS_GONIAS
                d = min(d % kyklos, kyklos - d % kyklos)
            if not math.isfinite(d) or d > self.anoxes[eidos] + 1e-9:
                return self._grapse(diadromi, "timi", a, b, round(d, 6) if math.isfinite(d) else None)
            return 1
        if _typos(a) != _typos(b):
            return self._grapse(diadromi, "typos", _typos(a), _typos(b))
        if isinstance(a, dict) and isinstance(b, dict):
            return sum(
                self._zeygari(a.get(k), b.get(k), k in a, k in b, f"{diadromi}.{k}", (*thesi, str(k)))
                for k in sorted(a.keys() | b.keys())
            )
        if isinstance(a, list) and isinstance(b, list):
            if thesi[:1] == (EVRIMATA,) and thesi[2:] == ("refs",):
                a, b = sorted(a, key=str), sorted(b, key=str)
            if any(len(p) == len(thesi) and _tairiazei(p, thesi) for p in self.polygona):
                b = _evthygrammise(a, b)
            return sum(
                self._zeygari(
                    None if i is None else a[i],
                    None if j is None else b[j],
                    i is not None,
                    j is not None,
                    f"{diadromi}[{et}]",
                    (*thesi, str(j if i is None else i)),
                )
                for et, i, j in self._zeygi(a, b, thesi)
            )
        if a == b:
            return 1
        keimeno = isinstance(a, str) and thesi[:1] == (EVRIMATA,) and thesi[2:] == ("t",)
        return self._grapse(diadromi, "keimeno" if keimeno else "timi", a, b)

    def _zeygari(self, a: object, b: object, exei_a: bool, exei_b: bool, diadromi: str, thesi: Diadromi) -> int:
        if not exei_b:
            return self._grapse(diadromi, "mono_xeiropoiito", _typos(a), None)
        if not exei_a:
            return self._grapse(diadromi, "mono_paragomeno", None, _typos(b))
        return self.sygkrine(a, b, diadromi, thesi)

    def _zeygi(self, a: list[Any], b: list[Any], thesi: Diadromi) -> list[tuple[str, int | None, int | None]]:
        """Ζευγάρια (ετικέτα, δείκτης χειροποίητου ή None, δείκτης παραγόμενου ή None)."""
        if thesi == (EVRIMATA,) and _einai_evrimata(a + b):
            return self._zeygi_evrimaton(a, b, thesi)
        if any(len(p) == len(thesi) and _tairiazei(p, thesi) for p in self.xoris_kleidi):
            return self._zeygi_xoris_kleidi(a, b, thesi)
        kleidi = _kleidi_listas(a, b)
        if kleidi is None:
            kata_thesi = self._zeygi_thesis(a, b, range(len(a)), range(len(b)), thesi)
            if kata_thesi is not None:
                return kata_thesi
            return [(str(i), i if i < len(a) else None, i if i < len(b) else None) for i in range(max(len(a), len(b)))]
        pa = {str(s[kleidi]): i for i, s in enumerate(a)}
        pb = {str(s[kleidi]): j for j, s in enumerate(b)}
        monoi_a, monoi_b = [pa[k] for k in pa if k not in pb], [pb[k] for k in pb if k not in pa]
        ypoloipoi = None
        if kleidi not in KLEIDIA_GLOBAL and monoi_a and monoi_b:
            ypoloipoi = self._zeygi_thesis(a, b, monoi_a, monoi_b, thesi)
        koina = sorted(pa.keys() & pb.keys() if ypoloipoi is not None else pa.keys() | pb.keys())
        return [(f"{kleidi}={k}", pa.get(k), pb.get(k)) for k in koina] + (ypoloipoi or [])

    def _zeygi_xoris_kleidi(
        self, a: list[Any], b: list[Any], thesi: Diadromi
    ) -> list[tuple[str, int | None, int | None]]:
        """Ταυτότητα πρώτα, θέση δεύτερα, αλλιώς πολυσύνολο· η σειρά των λιστών δεν επηρεάζει ούτε τις ετικέτες."""
        kleidi = _kleidi_listas(a, b)
        sa = sorted(range(len(a)), key=lambda i: _se_bytes(a[i]))
        sb = sorted(range(len(b)), key=lambda j: _se_bytes(b[j]))
        ypopsifia: list[tuple[int, int, int, float, int, int]] = []  # οι δύο τελευταίοι: θέσεις στα sa, sb
        for m, i in enumerate(sa):
            for n, j in enumerate(sb):
                ga, gb = _global_id(a[i]), _global_id(b[j])
                if ga is not None and gb is not None and ga != gb:
                    continue
                if (ga is not None and ga == gb) or (kleidi is not None and a[i][kleidi] == b[j][kleidi]):
                    ypopsifia.append((0, 0, 0, 0.0, m, n))
                    continue
                p, q = _kouti_stoixeiou(a[i]), _kouti_stoixeiou(b[j])
                if p is not None and q is not None:
                    kentra, megethos = _apostasi(p, q)
                    pa, pb = _apla(a[i]), _apla(b[j])
                    if kentra <= self.apostasi + 1e-9 and (not isinstance(a[i], dict) or pa.get("t") == pb.get("t")):
                        anomoia = sum(pa.get(k) != pb.get(k) for k in pa.keys() | pb.keys())
                        ypopsifia.append((1, round(kentra + megethos), anomoia, kentra, m, n))
                elif p is None and q is None and self._idia(a[i], b[j], (*thesi, str(i))):
                    ypopsifia.append((2, 0, 0, 0.0, m, n))
        zeygi: dict[int, int] = {}
        piasmena: set[int] = set()
        for *_, m, n in sorted(ypopsifia):
            if m not in zeygi and n not in piasmena:
                zeygi[m] = n
                piasmena.add(n)
        ola: list[tuple[int | None, int | None]] = [(i, sb[zeygi[m]] if m in zeygi else None) for m, i in enumerate(sa)]
        ola += [(None, j) for n, j in enumerate(sb) if n not in piasmena]
        etiketes = _monadikes(_etiketa_xoris_kleidi(b[j] if i is None and j is not None else a[i or 0]) for i, j in ola)
        return [(e, i, j) for e, (i, j) in zip(etiketes, ola, strict=True)]

    def _idia(self, a: object, b: object, thesi: Diadromi) -> bool:
        """Ίδια μέσα στις ανοχές, χωρίς να γραφτεί διαφορά."""
        dokimi = replace(self, diafores=[])
        dokimi.sygkrine(a, b, _RIZA, thesi)
        return not dokimi.diafores

    def _zeygi_evrimaton(self, a: list[Any], b: list[Any], thesi: Diadromi) -> list[tuple[str, int | None, int | None]]:
        """Ζευγάρια ευρημάτων με το ίδιο κλειδί: πρώτα κατά θέση, μετά όσα δεν έχουν ``bbox``· όχι κατά σειρά."""

        def omades(lista: list[Any]) -> dict[ek.Kleidi, list[int]]:
            out: dict[ek.Kleidi, list[int]] = {}
            for i in sorted(range(len(lista)), key=lambda i: _se_bytes(lista[i])):  # ανεξάρτητα από τη σειρά
                out.setdefault(ek.kleidi(lista[i]), []).append(i)
            return out

        oa, ob = omades(a), omades(b)
        exodos: list[tuple[str, int | None, int | None]] = []
        for kleidi in sorted(oa.keys() | ob.keys()):
            ia, ib = oa.get(kleidi, []), ob.get(kleidi, [])
            pa, pb = [i for i in ia if _kouti(a[i])], [j for j in ib if _kouti(b[j])]
            kata_thesi = self._zeygi_thesis(
                [a[i] for i in pa], [b[j] for j in pb], range(len(pa)), range(len(pb)), thesi
            )
            zeygi = {pa[m]: pb[n] for _, m, n in kata_thesi or [] if m is not None and n is not None}
            xoris = [
                (_kouti(a[i]) != _kouti(b[j]), _anomoia(a[i], b[j]), m, n, i, j)
                for m, i in enumerate(ia)
                for n, j in enumerate(ib)
                if _kouti(a[i]) is None or _kouti(b[j]) is None
            ]
            for *_, i, j in sorted(xoris):
                if i not in zeygi and j not in zeygi.values():
                    zeygi[i] = j
            ola = [(i, zeygi.get(i)) for i in ia] + [(None, j) for j in ib if j not in zeygi.values()]
            onoma = f"{kleidi[0]}|{','.join(kleidi[1])}"
            exodos += [(onoma if n == 1 else f"{onoma}·{n}", i, j) for n, (i, j) in enumerate(ola, 1)]
        return exodos

    def _zeygi_thesis(
        self, a: list[Any], b: list[Any], ia: Iterable[int], ib: Iterable[int], thesi: Diadromi
    ) -> list[tuple[str, int | None, int | None]] | None:
        """Ταίριασμα κατά κοντινότερο κέντρο· None όταν κάποιο στοιχείο δεν έχει θέση σε εκατοστά."""
        ka, kb = {i: _kouti(a[i]) for i in ia}, {j: _kouti(b[j]) for j in ib}
        if not ka or not kb or not all(self._se_ekatosta(s, thesi) for s in [a[i] for i in ka] + [b[j] for j in kb]):
            return None
        ypopsifia: list[tuple[int, int, int, float, int, int]] = []
        for i, p in ka.items():
            for j, q in kb.items():
                if p is None or q is None:
                    return None
                kentra, megethos = _apostasi(p, q)
                ga, gb = _global_id(a[i]), _global_id(b[j])
                idio = ga is not None and ga == gb
                if idio or (kentra <= self.apostasi + 1e-9 and (ga is None or gb is None)):
                    # σε ακέραια εκ., ώστε στην ίδια θέση να αποφασίζουν τα πεδία και όχι τα δέκατα
                    ypopsifia.append((not idio, round(kentra + megethos), _anomoia(a[i], b[j]), kentra, i, j))
        zeygi: dict[int, int] = {}
        piasmena: set[int] = set()
        for *_, i, j in sorted(ypopsifia):
            if i not in zeygi and j not in piasmena:
                zeygi[i] = j
                piasmena.add(j)
        ola: list[tuple[int | None, int | None]] = [(i, zeygi.get(i)) for i in ka]
        ola += [(None, j) for j in kb if j not in piasmena]
        onomata = [_etiketa(a[i], i) for i in ka] + [_etiketa(b[j], j) for j in kb if j not in piasmena]
        return [(e, i, j) for e, (i, j) in zip(_monadikes(onomata), ola, strict=True)]

    def _se_ekatosta(self, s: object, thesi: Diadromi) -> bool:
        """Το περίγραμμα του στοιχείου είναι πεδίο μήκους (όχι π.χ. μέτρα του `kleidi`)."""
        if _kouti(s) is None:
            return False
        pedio = next((k for k in KLEIDIA_THESIS if k in s), None) if isinstance(s, dict) else None
        return self.eidos((*thesi, "0", *((pedio,) if pedio else ()))) == "mikos"


def _pedio(diadromi: str) -> str:
    """Το πεδίο πρώτου επιπέδου μιας διαδρομής (π.χ. `$.rooms[id=Χ1].area` → `rooms`)."""
    ypoloipo = diadromi[len(_RIZA) + 1 :]
    for i, c in enumerate(ypoloipo):
        if c in ".[":
            return ypoloipo[:i]
    return ypoloipo or _RIZA


def _sha256(x: object) -> str:
    return hashlib.sha256(_se_bytes(x)).hexdigest()


def _protypa(times: object, onoma: str) -> list[list[str]]:
    """Λίστα προτύπων· σκέτο κείμενο θα διαβαζόταν ανά χαρακτήρα και το «*» θα έπιανε κάθε πεδίο."""
    if not isinstance(times, list) or not all(isinstance(t, str) and t for t in times):
        raise ValueError(f"το {onoma} πρέπει να είναι λίστα από μη κενά κείμενα: {times!r}")
    return [t.split(".") for t in times]


def _mi_arnitikos(x: object, onoma: str) -> float:
    if isinstance(x, int | float) and not isinstance(x, bool):
        try:
            v = float(x)
        except OverflowError:  # ακέραιος πέρα από το εύρος του float
            v = math.inf
        if math.isfinite(v) and v >= 0:
            return v
    raise ValueError(f"{onoma}: πρέπει να είναι αριθμός, πεπερασμένος και ≥ 0: {x!r}")


def _ana_eidos(k: str, pro: Mapping[str, Any], times: object) -> dict[str, Any]:
    """Μερική αλλαγή: ό,τι λείπει μένει στην προεπιλογή."""
    if not isinstance(times, Mapping):
        raise ValueError(f"το {k} πρέπει να είναι αντικείμενο ανά είδος πεδίου: {times!r}")
    agnosta = sorted(str(e) for e in times if e not in pro)
    if agnosta:
        raise ValueError(f"άγνωστο είδος πεδίου στο {k}: {', '.join(agnosta)}")
    return {**pro, **times}


def _sygkritis(par: Mapping[str, Any]) -> _Sygkritis:
    """Ο συγκριτής με τις προεπιλογές του πακέτου και, από πάνω, όσα κλειδιά `sygkrisi_*` δίνει το `par`."""
    pro = _proepiloges()
    agnosta = sorted(k for k in par if isinstance(k, str) and k.startswith("sygkrisi_") and k not in pro)
    if agnosta:
        raise ValueError(f"άγνωστη παράμετρος σύγκρισης: {', '.join(agnosta)}")
    times: dict[str, Any] = {k: par.get(k, v) for k, v in pro.items()}
    anoxes, pedia = (_ana_eidos(k, pro[k], times[k]) for k in ("sygkrisi_anoxes", "sygkrisi_pedia"))
    protypa = {k: _protypa(v, f"sygkrisi_pedia.{k}") for k, v in pedia.items()}
    gonies_360 = _protypa(times["sygkrisi_gonies_360"], "sygkrisi_gonies_360")
    protypa["gonia"] = protypa["gonia"] + gonies_360
    return _Sygkritis(
        {k: _mi_arnitikos(v, f"ανοχή {k}") for k, v in anoxes.items()},
        protypa,
        _protypa(times["sygkrisi_polygona"], "sygkrisi_polygona"),
        _mi_arnitikos(times["sygkrisi_apostasi_thesis_cm"], "απόσταση ταιριάσματος"),
        gonies_360,
        _protypa(times["sygkrisi_listes_xoris_kleidi"], "sygkrisi_listes_xoris_kleidi"),
    )


def sygkrise(xeiropoiito: object, paragomeno: object, par: Mapping[str, Any] | None = None) -> Anafora:
    """Συγκρίνει δύο αρχεία μελέτης (ήδη φορτωμένα) και επιστρέφει επικυρωμένη αναφορά διαφορών.

    `par`: παράμετροι μελέτης (ΠΑΡ-01)· διαβάζονται μόνο τα κλειδιά `sygkrisi_*`, και άγνωστο ή άκυρο δίνει ValueError.
    """
    sygkritis = _sygkritis(par or {})
    idia = sygkritis.sygkrine(xeiropoiito, paragomeno, _RIZA)
    diafores = sygkritis.diafores
    diafores.sort(key=lambda d: (d["diadromi"], d["eidos"]))
    ana_pedio: dict[str, dict[str, int]] = {}
    for d in diafores:
        metrites = ana_pedio.setdefault(_pedio(d["diadromi"]), {})
        metrites[d["eidos"]] = metrites.get(d["eidos"], 0) + 1
    dedomena: dict[str, Any] = {
        "ekdosi_sxhmatos": EKDOSI_SXHMATOS,
        "prosarmogeas": PROSARMOGEAS,
        "anoxes": sygkritis.anoxes,
        "apostasi_thesis": sygkritis.apostasi,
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


def sygkrise_arxeia(xeiropoiito: Path, paragomeno: Path, par: Mapping[str, Any] | None = None) -> Anafora:
    """Όπως η `sygkrise`, από αρχεία JSON (UTF-8)."""
    a = json.loads(Path(xeiropoiito).read_text(encoding="utf-8"))
    b = json.loads(Path(paragomeno).read_text(encoding="utf-8"))
    return sygkrise(a, b, par)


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
