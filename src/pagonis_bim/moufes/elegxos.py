# mypy: disallow-untyped-calls=False
"""ΜΟΥΦ-01: έλεγχος μουφών, οπών διέλευσης και κλίσεων σωληνώσεων στο IFC — μόνο ανάγνωση (#249, #85).

Ευρήματα (σφάλμα = ``sfalma``, προειδοποίηση = ``proeidopoiisi``):

* ``ΜΟΥΦ-Ε01`` (σφάλμα): σωλήνας περνά μέσα από πλάκα ή τοίχο χωρίς οπή (ο άξονας ή η περιφέρειά του τέμνουν
  το πλέγμα, που έχει ήδη αφαιρεμένες τις οπές).
* ``ΜΟΥΦ-Ε02`` (σφάλμα): σωλήνας, οπή ή μούφα μέσα σε δοκάρι ή κολόνα.
* ``ΜΟΥΦ-Ε03`` (προειδοποίηση): οπή πιο κοντά στην ακμή δοκαριού / κολόνας από το όριο των παραμέτρων.
* ``ΜΟΥΦ-Ε04`` (προειδοποίηση): ορφανή οπή (χωρίς ``IfcRelVoidsElement`` ή χωρίς σωλήνα / μούφα μέσα της).
* ``ΜΟΥΦ-Ε05`` (σφάλμα): σωλήνας περνά από οπή χωρίς μούφα διέλευσης.
* ``ΜΟΥΦ-Ε06`` (σφάλμα): σωλήνας χωρίς θύρες ή με ασύνδετη θύρα (κενό στην όδευση).
* ``ΜΟΥΦ-Ε07`` (σφάλμα): αλλαγή διεύθυνσης δύο σωλήνων χωρίς ``IfcPipeFitting``.
* ``ΜΟΥΦ-Ε08`` (σφάλμα): τεμάχιο σωλήνα μακρύτερο από το μήκος εμπορίου (``mikos_temaxiou_m`` του προφίλ).
* ``ΜΟΥΦ-Ε09`` (σφάλμα): ένωση δύο σωλήνων της ίδιας διεύθυνσης χωρίς μούφα ``IfcPipeFitting`` CONNECTOR / TRANSITION.
* ``ΜΟΥΦ-Ε10`` (προειδοποίηση): όδευση χωρίς μούφα διαστολής στην απόσταση που ορίζει η ``apostasi_moufon_diastolis_m``
  (ελέγχεται μόνο όταν η παράμετρος έχει τιμή με πηγή).
* ``ΜΟΥΦ-Ε-ΚΛΙΣΗ`` (σφάλμα): κλίση κάτω από το ελάχιστο (ή πάνω από το μέγιστο, αν υπάρχει πηγή).
* ``ΜΟΥΦ-Ε-ΑΝΤΙΡΡΟΗ`` (σφάλμα): η φορά από τις θύρες ανεβαίνει προς τον αποδέκτη.
* ``ΜΟΥΦ-Ε-ΜΗΔΕΝ`` (σφάλμα): μη κατακόρυφος σωλήνας με μηδενική κλίση.

Οι τιμές που δεν έχουν πηγή γράφονται στο ``parametroi`` με την ένδειξη «χωρίς πηγή»· καμία τιμή από μνήμη.
Η είσοδος δεν αλλάζει· η αναφορά είναι ντετερμινιστική (ταξινόμηση κατά GlobalId).
"""

from __future__ import annotations

import hashlib
import itertools
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element
import ifcopenshell.util.placement
import ifcopenshell.util.system
import ifcopenshell.util.unit as uun
import jsonschema
import numpy as np
from numpy.typing import NDArray

from ..plegma import plegmata as plegmata_ifc
from ..ydrorroes.diorthosi import _PARALLHLA, ELAXISTI_KLISI, PIGI_KLISIS, _aggizoun
from ..ydrorroes.elegxos import _exartima_anamesa
from . import profil as profil_ylikou

PROSARMOGEAS = "pagonis_bim.moufes.elegxos 1.0"
ARXEIO = "moufes_elegxos.json"
SXHMA = "moufes_elegxos.schema.json"
_APAGOREYMENOS_FAKELOS = "public"
_KATAKORYFO = 0.99  # |u_z| από εδώ και πάνω ⇒ κατακόρυφος
_ESOXI_PERIFEREIAS = 0.001  # οι γραμμές περιφέρειας μπαίνουν 1 χιλ. προς τα μέσα
_ESOXI_AKRON = 0.001  # ο έλεγχος τομής αφήνει 1 χιλ. από κάθε άκρο
_KLASEIS_PLAKAS_TOIXOU = ("IfcSlab", "IfcWall")
_KLASEIS_FEROUSAS = ("IfcBeam", "IfcColumn")
_SYGKOLLISI = 1e-5  # κορυφές πιο κοντά από 0,01 χιλ. = ίδια κορυφή (μ)
_PARALLHLES = 0.9998  # |cos| από εδώ και πάνω ⇒ παράλληλες ακμές / συνεπίπεδα τρίγωνα (≈ 1,1°)


def parametroi_arxeiou() -> dict[str, dict[str, Any]]:
    d: dict[str, dict[str, Any]] = json.loads((Path(__file__).parent / "parametroi.json").read_text(encoding="utf-8"))
    return d


@dataclass(frozen=True)
class Apotelesma:
    dedomena: dict[str, Any]

    @property
    def json_bytes(self) -> bytes:
        return (json.dumps(self.dedomena, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8")


@dataclass
class Solinas:
    e: Any
    a: NDArray[np.float64]  # άνω άκρο
    b: NDArray[np.float64]  # κάτω άκρο
    w: NDArray[np.float64]
    n: NDArray[np.float64]
    d: float
    korifes: NDArray[np.float64]
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def u(self) -> NDArray[np.float64]:
        x = self.b - self.a
        return np.asarray(x / np.linalg.norm(x), dtype=np.float64)

    @property
    def mikos(self) -> float:
        return float(np.linalg.norm(self.b - self.a))

    @property
    def katakoryfos(self) -> bool:
        return abs(float(self.u[2])) >= _KATAKORYFO


def _r(x: float, psifia: int = 4) -> float:
    return round(float(x), psifia) + 0.0


def _md(p: Path, alg: str) -> str:
    h = hashlib.new(alg)
    h.update(p.read_bytes())
    return h.hexdigest()


def _orofos(e: Any) -> str:
    c = ifcopenshell.util.element.get_container(e)
    return str(c.Name) if c is not None and c.Name else "—"


def _eurima(kodikos: str, varytita: str, stoixeia: list[Any], perigrafi: str, **timi: Any) -> dict[str, Any]:
    return {
        "kodikos": kodikos,
        "varytita": varytita,
        "stoixeia": [str(e.GlobalId) for e in stoixeia],
        "onomata": [str(e.Name or "") for e in stoixeia],
        "perigrafi": perigrafi,
        **timi,
    }


@dataclass(frozen=True)
class Skelos:
    """Ευθύγραμμο σκέλος πολυγωνικού σωλήνα: άξονας a→b, άξονες διατομής w, n και διάμετρος (πλευρά) d."""

    a: NDArray[np.float64]
    b: NDArray[np.float64]
    w: NDArray[np.float64]
    n: NDArray[np.float64]
    d: float


def _kanoniki(t: NDArray[np.float64]) -> NDArray[np.float64]:
    """Ίδιο πρόσημο για παράλληλες ακμές: η μεγαλύτερη συνιστώσα θετική."""
    return t if t[int(np.argmax(np.abs(t)))] > 0 else -t


def _akmes_xaraktiristikes(
    v: NDArray[np.float64], tri: NDArray[np.int64]
) -> tuple[NDArray[np.float64], list[tuple[int, int]]]:
    """Κορυφές μετά τη συγκόλληση (0,01 χιλ.) και ακμές ανάμεσα σε μη συνεπίπεδα τρίγωνα (όχι οι διαγώνιοι έδρας)."""
    _, inv = np.unique(np.round(v / _SYGKOLLISI).astype(np.int64), axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    vv = np.zeros((int(inv.max()) + 1, 3))
    np.add.at(vv, inv, v)
    vv /= np.bincount(inv)[:, None]
    t = inv[tri]
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    kath = np.cross(vv[t[:, 1]] - vv[t[:, 0]], vv[t[:, 2]] - vv[t[:, 0]])
    mk = np.linalg.norm(kath, axis=1)
    ok = mk > 1e-12
    kath = kath[ok] / mk[ok, None]
    t = t[ok]
    akmes: dict[tuple[int, int], list[int]] = {}
    for i, (x, y, z) in enumerate(t.tolist()):
        for p, q in ((x, y), (y, z), (z, x)):
            akmes.setdefault((min(p, q), max(p, q)), []).append(i)
    xar = [
        k for k, tr in akmes.items() if len(tr) == 1 or any(float(kath[tr[0]] @ kath[j]) < _PARALLHLES for j in tr[1:])
    ]
    return vv, sorted(xar)


def _skelh(v: NDArray[np.float64], tri: NDArray[np.int64]) -> list[Skelos] | None:
    """Ευθύγραμμα σκέλη σωλήνα από τις χαρακτηριστικές ακμές του πλέγματος, με τη σειρά της πορείας (άνω άκρο
    πρώτο). Κάθε σκέλος = δέσμη ≥ 3 παράλληλων ακμών (οι ακμές του πρίσματος)· η διάμετρός του = το πλάτος της
    δέσμης κάθετα στη διεύθυνση (η πραγματική διατομή, όχι το περίγραμμα όλου του σωλήνα). ``None`` όταν το
    πλέγμα δεν δίνει αλυσίδα ≥ 2 σκελών (ευθύς σωλήνας ή σχήμα που δεν αναγνωρίζεται)."""
    if len(v) < 4 or len(tri) < 4:
        return None
    vv, xar = _akmes_xaraktiristikes(v, tri)
    # 1. δέσμες ίδιας διεύθυνσης· σε κάθε δέσμη, ευθείες (ίδιο ίχνος κάθετα) με ενωμένα διαστήματα
    dieyth: list[NDArray[np.float64]] = []
    eytheies: list[tuple[int, NDArray[np.float64], float, float]] = []  # (δέσμη, ίχνος, s0, s1)
    for p, q in xar:
        dv = vv[q] - vv[p]
        mk = float(np.linalg.norm(dv))
        if mk <= _SYGKOLLISI:
            continue
        t = _kanoniki(dv / mk)
        k = next((i for i, x in enumerate(dieyth) if float(abs(x @ t)) >= _PARALLHLES), None)
        if k is None:
            dieyth.append(t)
            k = len(dieyth) - 1
        tk = dieyth[k]
        s0, s1 = sorted((float(vv[p] @ tk), float(vv[q] @ tk)))
        eytheies.append((k, vv[p] - (vv[p] @ tk) * tk, s0, s1))
    tmimata: list[tuple[int, NDArray[np.float64], float, float]] = []
    for k, ix, s0, s1 in sorted(eytheies, key=lambda x: (x[0], x[2])):
        for j, (k2, ix2, a2, b2) in enumerate(tmimata):
            if k2 == k and float(np.linalg.norm(ix2 - ix)) <= 1e-4 and s0 <= b2 + 1e-4:
                tmimata[j] = (k, ix2, a2, max(b2, s1))
                break
        else:
            tmimata.append((k, ix, s0, s1))
    if not tmimata:
        return None

    def epikalypsi(i: int, j: int) -> float:
        return min(tmimata[i][3], tmimata[j][3]) - max(tmimata[i][2], tmimata[j][2])

    def mikos(i: int) -> float:
        return tmimata[i][3] - tmimata[i][2]

    def omades(orio: float) -> list[list[int]]:
        gon = list(range(len(tmimata)))

        def riza(i: int) -> int:
            while gon[i] != i:
                gon[i] = gon[gon[i]]
                i = gon[i]
            return i

        for i in range(len(tmimata)):
            for j in range(i + 1, len(tmimata)):
                if tmimata[i][0] != tmimata[j][0]:
                    continue
                m = min(mikos(i), mikos(j))
                apo = float(np.linalg.norm(tmimata[i][1] - tmimata[j][1]))
                if epikalypsi(i, j) >= 0.5 * m and apo <= (orio if orio > 0 else 0.25 * m):
                    gon[riza(i)] = riza(j)
        om: dict[int, list[int]] = {}
        for i in range(len(tmimata)):
            om.setdefault(riza(i), []).append(i)
        return list(om.values())

    def skelos(om: list[int]) -> tuple[Skelos, float] | None:
        """(σκέλος, εύρος διατομής) ή ``None`` όταν η δέσμη δεν είναι πρίσμα (< 3 ακμές ή επίπεδη)."""
        if len(om) < 3:
            return None
        tk = dieyth[tmimata[om[0]][0]]
        ix = np.array([tmimata[i][1] for i in om])
        c = ix.mean(axis=0)
        _, sv, vt = np.linalg.svd(ix - c, full_matrices=False)
        w = vt[0] - (vt[0] @ tk) * tk
        if float(np.linalg.norm(w)) <= 1e-9 or sv[1] <= 1e-6:
            return None
        w = w / np.linalg.norm(w)
        n = np.cross(tk, w)
        pw, pn = (ix - c) @ w, (ix - c) @ n
        d = max(float(np.ptp(pw)), float(np.ptp(pn)))
        c = c + w * (pw.max() + pw.min()) / 2 + n * (pn.max() + pn.min()) / 2
        s0 = min(tmimata[i][2] for i in om)
        s1 = max(tmimata[i][3] for i in om)
        if d <= 1e-4 or s1 - s0 < d:
            return None
        return Skelos(c + s0 * tk, c + s1 * tk, w, n, d), float(np.hypot(np.ptp(pw), np.ptp(pn)))

    # 2. το μακρύτερο σκέλος δίνει το μέγεθος της διατομής· με αυτό ομαδοποιούνται και τα κοντά σκέλη
    proto = [x for x in (skelos(om) for om in omades(0.0)) if x is not None]
    if not proto:
        return None
    _, evros = max(proto, key=lambda x: float(np.linalg.norm(x[0].b - x[0].a)))
    sk = [x[0] for x in (skelos(om) for om in omades(1.5 * evros)) if x is not None]
    if len(sk) < 2:
        return None
    # 3. αλυσίδα: διαδοχικά σκέλη με άκρα σε απόσταση ≤ 2 διαμέτρους
    geit: dict[int, list[int]] = {i: [] for i in range(len(sk))}
    for i in range(len(sk)):
        for j in range(i + 1, len(sk)):
            orio = 2 * max(sk[i].d, sk[j].d)
            if min(float(np.linalg.norm(p - q)) for p in (sk[i].a, sk[i].b) for q in (sk[j].a, sk[j].b)) <= orio:
                geit[i].append(j)
                geit[j].append(i)
    akra = [i for i, g in geit.items() if len(g) == 1]
    if len(akra) != 2 or any(len(g) > 2 for g in geit.values()):
        return None
    seira = [akra[0]]
    while len(seira) < len(sk):
        epomeno = [j for j in geit[seira[-1]] if j not in seira]
        if not epomeno:
            return None
        seira.append(epomeno[0])
    # 4. γωνίες = πλησιέστερα σημεία των αξόνων διαδοχικών σκελών· άκρα = τα ελεύθερα άκρα του πρώτου / τελευταίου
    gonies: list[NDArray[np.float64]] = []
    for i, j in itertools.pairwise(seira):
        pa, ua = sk[i].a, sk[i].b - sk[i].a
        pb, ub = sk[j].a, sk[j].b - sk[j].a
        aa, bb, cc, dd, ee = ua @ ua, ua @ ub, ub @ ub, ua @ (pa - pb), ub @ (pa - pb)
        den = float(aa * cc - bb * bb)
        if abs(den) <= 1e-12:
            return None
        ta = (bb * ee - cc * dd) / den
        tb = (aa * ee - bb * dd) / den
        gonies.append(((pa + ta * ua) + (pb + tb * ub)) / 2)
    proto_sk, teleyt = sk[seira[0]], sk[seira[-1]]
    arxi = max((proto_sk.a, proto_sk.b), key=lambda x: float(np.linalg.norm(x - gonies[0])))
    telos = max((teleyt.a, teleyt.b), key=lambda x: float(np.linalg.norm(x - gonies[-1])))
    simeia = [arxi, *gonies, telos]
    seira_sk = [sk[i] for i in seira]
    if simeia[0][2] < simeia[-1][2]:
        simeia, seira_sk = simeia[::-1], seira_sk[::-1]
    return [Skelos(p, q, s.w, s.n, s.d) for p, q, s in zip(simeia[:-1], simeia[1:], seira_sk, strict=True)]


def _axonas(e: Any, v: NDArray[np.float64], tri: NDArray[np.int64] | None = None) -> Solinas | None:
    """Άξονας και διάμετρος από το πλέγμα (κύρια διεύθυνση)· άνω άκρο πρώτο.

    Με τα τρίγωνα (``tri``) αναγνωρίζεται και ο πολυγωνικός σωλήνας (λαιμός, μετατόπιση): τότε η διάμετρος είναι η
    μεγαλύτερη διατομή των σκελών του (όχι το πλάτος όλου του σχήματος) και τα σκέλη μπαίνουν στο ``extra["skelh"]``."""
    if len(v) < 4:
        return None
    c = v.mean(axis=0)
    _, _, vt = np.linalg.svd(v - c, full_matrices=False)
    u, w, n = vt[0], vt[1], vt[2]
    if u[2] > 0:
        u = -u
    pu, pw, pn = (v - c) @ u, (v - c) @ w, (v - c) @ n
    tol = max(0.001, 0.02 * float(np.ptp(pu)))
    a = v[pu <= pu.min() + tol].mean(axis=0)
    b = v[pu >= pu.max() - tol].mean(axis=0)
    d = max(float(np.ptp(pw)), float(np.ptp(pn)))
    if d <= 1e-4 or float(np.linalg.norm(b - a)) <= 1e-4:
        return None
    sk = _skelh(v, tri) if tri is not None else None
    if sk:
        return Solinas(e, a, b, w, n, max(x.d for x in sk), v, {"skelh": sk})
    return Solinas(e, a, b, w, n, d, v)


def _tomi_tmimatos(
    p0: NDArray[np.float64], p1: NDArray[np.float64], v: NDArray[np.float64], tri: NDArray[np.int64]
) -> bool:
    """Möller–Trumbore: το ευθύγραμμο τμήμα p0→p1 (χωρίς τα άκρα του) τέμνει κάποιο τρίγωνο."""
    d = p1 - p0
    mikos = float(np.linalg.norm(d))
    if mikos <= 2 * _ESOXI_AKRON:
        return False
    a, b, c = v[tri[:, 0]], v[tri[:, 1]], v[tri[:, 2]]
    e1, e2 = b - a, c - a
    h = np.cross(d, e2)
    det = np.einsum("ij,ij->i", e1, h)
    ok = np.abs(det) > 1e-12
    with np.errstate(divide="ignore", invalid="ignore"):
        f = 1.0 / det
        s = p0 - a
        uu = f * np.einsum("ij,ij->i", s, h)
        q = np.cross(s, e1)
        vv = f * (q @ d)
        t = f * np.einsum("ij,ij->i", e2, q)
        eps = _ESOXI_AKRON / mikos
        return bool(np.any(ok & (uu >= 0) & (vv >= 0) & (uu + vv <= 1) & (t > eps) & (t < 1 - eps)))


def _tomi_solina(s: Solinas, v: NDArray[np.float64], tri: NDArray[np.int64]) -> bool:
    """Ο άξονας ή 4 γραμμές στην περιφέρεια (1 χιλ. προς τα μέσα) τέμνουν το πλέγμα."""
    r = max(s.d / 2 - _ESOXI_PERIFEREIAS, 0.0)
    for dw, dn in ((0, 0), (r, 0), (-r, 0), (0, r), (0, -r)):
        m = s.w * dw + s.n * dn
        if _tomi_tmimatos(s.a + m, s.b + m, v, tri):
            return True
    return False


def _kouti(v: NDArray[np.float64]) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    return v.min(axis=0), v.max(axis=0)


def _apostasi_koution(a: tuple[Any, Any], b: tuple[Any, Any]) -> float:
    kena = np.maximum(0.0, np.maximum(a[0] - b[1], b[0] - a[1]))
    return float(np.linalg.norm(kena))


def _anoigei(a: tuple[Any, Any], b: tuple[Any, Any], anoxi: float) -> bool:
    return bool(np.all(a[0] - anoxi <= b[1]) and np.all(b[0] - anoxi <= a[1]))


def einai_moufa(e: Any, lexeis: list[str]) -> bool:
    """``IfcPipeFitting`` με λέξη μούφας διέλευσης στο Name / ObjectType."""
    if not e.is_a("IfcPipeFitting"):
        return False
    keimeno = f"{e.Name or ''} {e.ObjectType or ''}".casefold()
    return any(x.casefold() in keimeno for x in lexeis)


def _systima(e: Any) -> str | None:
    for r in getattr(e, "HasAssignments", None) or []:
        if r.is_a("IfcRelAssignsToGroup") and r.RelatingGroup.is_a("IfcDistributionSystem"):
            return str(r.RelatingGroup.Name or r.RelatingGroup.PredefinedType or "")
    return None


def _theseis_thyron(e: Any, klimaka: float) -> list[tuple[Any, NDArray[np.float64] | None]]:
    ap = []
    for p in ifcopenshell.util.system.get_ports(e):
        z: NDArray[np.float64] | None = None
        if p.ObjectPlacement is not None:
            z = np.asarray(ifcopenshell.util.placement.get_local_placement(p.ObjectPlacement)[:3, 3]) * klimaka
        ap.append((p, z))
    return ap


def _fora_apo_thyres(thyres: list[tuple[Any, NDArray[np.float64] | None]]) -> float | None:
    """Δz (έξοδος − είσοδος) από τις θύρες SOURCE / SINK· None αν δεν προσδιορίζεται."""
    eisodos = [z for p, z in thyres if z is not None and p.FlowDirection == "SINK"]
    exodos = [z for p, z in thyres if z is not None and p.FlowDirection == "SOURCE"]
    if len(eisodos) != 1 or len(exodos) != 1:
        return None
    return float(exodos[0][2] - eisodos[0][2])


def _asyndeti(thyres: list[tuple[Any, Any]]) -> int:
    return sum(1 for p, _ in thyres if not p.ConnectedTo and not p.ConnectedFrom)


def _gonea_anoigmatos(op: Any) -> Any | None:
    for r in getattr(op, "VoidsElements", None) or []:
        return r.RelatingBuildingElement
    return None


def _pyrasfaleia(host: Any) -> str | None:
    ps = ifcopenshell.util.element.get_psets(host)
    for pset in ps.values():
        x = pset.get("FireRating")
        if x:
            return str(x)
    return None


def _xoris_diastoli(solines: list[Solinas], enoseis: list[Any], apostaseis: dict[int, float]) -> list[dict[str, Any]]:
    """Συνεχής όδευση (σωλήνες + μούφες σύνδεσης) με μήκος > απόσταση × (1 + μούφες διαστολής).

    ``apostaseis``: απόσταση ανά σωλήνα, μόνο όπου το προφίλ έχει τιμή· σε όδευση με πολλά προφίλ μετρά η μικρότερη.
    """
    kombos: dict[int, Any] = {s.e.id(): s.e for s in solines}
    kombos.update({m.id(): m for m in enoseis})
    mikos = {s.e.id(): s.mikos for s in solines}
    goneas = {i: i for i in kombos}

    def riza(i: int) -> int:
        while goneas[i] != i:
            goneas[i] = goneas[goneas[i]]
            i = goneas[i]
        return i

    for i, e in kombos.items():
        for p in ifcopenshell.util.system.get_ports(e):
            for q in [r.RelatedPort for r in p.ConnectedTo or []] + [r.RelatingPort for r in p.ConnectedFrom or []]:
                o = ifcopenshell.util.system.get_port_element(q)
                if o is not None and o.id() in kombos:
                    goneas[riza(i)] = riza(o.id())
    omades: dict[int, list[int]] = {}
    for i in kombos:
        omades.setdefault(riza(i), []).append(i)
    euremata: list[dict[str, Any]] = []
    for mel in omades.values():
        times = [apostaseis[i] for i in mel if i in apostaseis]
        if not times:
            continue
        apostasi = min(times)
        synoliko = sum(mikos.get(i, 0.0) for i in mel)
        diastoles = sum(
            1
            for i in mel
            if kombos[i].is_a("IfcPipeFitting")
            and "Pagonis_MoufaDiastolis" in ifcopenshell.util.element.get_psets(kombos[i])
        )
        if synoliko > apostasi * (1 + diastoles) + 1e-6:
            es = sorted((kombos[i] for i in mel if i in mikos), key=lambda e: str(e.GlobalId))
            euremata.append(
                _eurima(
                    "ΜΟΥΦ-Ε10",
                    "proeidopoiisi",
                    es,
                    f"όδευση {_r(synoliko, 3)} μ με {diastoles} μούφες διαστολής (ανά {apostasi} μ)",
                    mikos_m=_r(synoliko, 3),
                )
            )
    return euremata


def _parametroi_profil(profil: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Οι διαστάσεις των προφίλ για την αναφορά· με πάνω από ένα προφίλ το κλειδί γράφει και το όνομά του."""
    d = {"profil_ydrorrois": {"timi": list(profil), "pigi": f"{profil_ylikou.PSET} του IFC, αλλιώς «geniko»"}}
    for o, p in profil.items():
        d.update({k if len(profil) == 1 else f"{k} [{o}]": p[k] for k in profil_ylikou.DIASTASEIS})
    return d


def elegxos(ifc: Path, anatheorisi: str | None = None) -> Apotelesma:
    """Έλεγχος μουφών / οπών / κλίσεων του IFC· η είσοδος μόνο διαβάζεται."""
    par = parametroi_arxeiou()
    anoxi = float(par["anoxi_epafis_m"]["timi"])
    elax_akmis = float(par["elaxisti_apostasi_akmis_m"]["timi"])
    anoxi_orf = float(par["anoxi_orfanis_opis_m"]["timi"])
    mideniki = float(par["mideniki_klisi_pct"]["timi"])
    megisti = par["megisti_klisi_pct"]["timi"]
    anoxi_antirrois = float(par["anoxi_antirrois_m"]["timi"])
    lexeis = [str(x) for x in par["lexeis_moufas"]["timi"]]
    elax_pct = ELAXISTI_KLISI * 100.0

    f = ifcopenshell.open(str(ifc))
    klimaka = float(uun.calculate_unit_scale(f))
    def_gid = lambda e: str(e.GlobalId)  # noqa: E731
    sola: list[Any] = sorted(f.by_type("IfcPipeSegment"), key=def_gid)
    exartimata_oloi: list[Any] = sorted(f.by_type("IfcPipeFitting"), key=def_gid)
    moufes = [e for e in exartimata_oloi if einai_moufa(e, lexeis)]
    exartimata = [e for e in exartimata_oloi if e not in moufes]
    # το προφίλ που γράφει το IFC σε κάθε σωλήνα, αλλιώς το «geniko»· άγνωστο προφίλ ⇒ ValueError
    onoma_profil = {e.id(): profil_ylikou.profil_stoixeiou(e) or profil_ylikou.PROEPILOGI for e in sola}
    profil = {o: profil_ylikou.fortose(o) for o in sorted({*onoma_profil.values()} or {profil_ylikou.PROEPILOGI})}
    profil_solina = {i: profil[o] for i, o in onoma_profil.items()}
    gonoi: list[Any] = sorted(
        [e for k in (*_KLASEIS_PLAKAS_TOIXOU, *_KLASEIS_FEROUSAS) for e in f.by_type(k)], key=def_gid
    )
    anoigmata_ifc: list[Any] = sorted(f.by_type("IfcOpeningElement"), key=def_gid)
    pl = plegmata_ifc(f, [*sola, *exartimata_oloi, *gonoi, *anoigmata_ifc])

    euremata: list[dict[str, Any]] = []
    parakampsi: list[dict[str, Any]] = []
    solines: list[Solinas] = []
    for e in sola:
        if e.id() not in pl:
            parakampsi.append({"global_id": str(e.GlobalId), "onoma": e.Name, "aitia": "XORIS-GEOMETRIA"})
            continue
        s = _axonas(e, *pl[e.id()])
        if s is None:
            parakampsi.append({"global_id": str(e.GlobalId), "onoma": e.Name, "aitia": "ARKETA-MIKRO"})
            continue
        solines.append(s)

    kouta = {s.e.id(): _kouti(s.korifes) for s in solines}
    kouta_exart = {e.id(): _kouti(pl[e.id()][0]) for e in exartimata if e.id() in pl}
    kouta_moufon = {e.id(): _kouti(pl[e.id()][0]) for e in moufes if e.id() in pl}
    kouta_gonon = {e.id(): _kouti(pl[e.id()][0]) for e in gonoi if e.id() in pl}

    # διελεύσεις μέσα από πλάκες / τοίχους / φέροντα
    for s in solines:
        kb = kouta[s.e.id()]
        for g in gonoi:
            if g.id() not in kouta_gonon or not _anoigei(kb, kouta_gonon[g.id()], s.d):
                continue
            if not _tomi_solina(s, *pl[g.id()]):
                continue
            if g.is_a() in _KLASEIS_FEROUSAS:
                euremata.append(_eurima("ΜΟΥΦ-Ε02", "sfalma", [s.e, g], f"σωλήνας μέσα σε {g.is_a()}"))
            else:
                euremata.append(_eurima("ΜΟΥΦ-Ε01", "sfalma", [s.e, g], f"σωλήνας διαπερνά {g.is_a()} χωρίς οπή"))

    # οπές
    anoigmata: list[dict[str, Any]] = []
    dielefseis: list[dict[str, Any]] = []
    for op in anoigmata_ifc:
        if getattr(op, "HasFillings", None):  # οπή κουφώματος: όχι δική μας
            continue
        goneas = _gonea_anoigmatos(op)
        kp = _kouti(pl[op.id()][0]) if op.id() in pl else None
        solines_mesa = [s for s in solines if kp is not None and _anoigei(kouta[s.e.id()], kp, anoxi)]
        exart_mesa = [
            e
            for e in exartimata
            if kp is not None and e.id() in kouta_exart and _anoigei(kouta_exart[e.id()], kp, anoxi)
        ]
        moufes_mesa = [
            e for e in moufes if kp is not None and e.id() in kouta_moufon and _anoigei(kouta_moufon[e.id()], kp, anoxi)
        ]
        anoigmata.append(
            {
                "global_id": str(op.GlobalId),
                "onoma": op.Name,
                "gonas": str(goneas.GlobalId) if goneas is not None else None,
                "klasi_gonea": goneas.is_a() if goneas is not None else None,
                "solines": [str(s.e.GlobalId) for s in solines_mesa],
                "moufes": [str(e.GlobalId) for e in moufes_mesa],
            }
        )
        if goneas is None:
            euremata.append(_eurima("ΜΟΥΦ-Ε04", "proeidopoiisi", [op], "οπή χωρίς IfcRelVoidsElement (ορφανή)"))
            continue
        if goneas.is_a() in _KLASEIS_FEROUSAS:
            euremata.append(_eurima("ΜΟΥΦ-Ε02", "sfalma", [op, goneas], f"οπή μέσα σε {goneas.is_a()}"))
        if kp is not None:
            for g in gonoi:
                if g.is_a() in _KLASEIS_FEROUSAS and g != goneas and g.id() in kouta_gonon:
                    apo = _apostasi_koution(kp, kouta_gonon[g.id()])
                    if apo < elax_akmis:
                        euremata.append(
                            _eurima(
                                "ΜΟΥΦ-Ε03",
                                "proeidopoiisi",
                                [op, g],
                                f"οπή {_r(apo, 3)} μ. από την ακμή {g.is_a()} (ελάχιστο {elax_akmis} μ.)",
                                apostasi_m=_r(apo, 3),
                            )
                        )
        if kp is not None and not solines_mesa and not exart_mesa and not moufes_mesa:
            kena = any(_apostasi_koution(kp, kouta[s.e.id()]) <= anoxi_orf for s in solines) or any(
                _apostasi_koution(kp, k) <= anoxi_orf for k in kouta_exart.values()
            )
            if not kena:
                euremata.append(_eurima("ΜΟΥΦ-Ε04", "proeidopoiisi", [op, goneas], "ορφανή οπή (κανένας σωλήνας μέσα)"))
        for s in solines_mesa:
            moufa = moufes_mesa[0] if moufes_mesa else None
            dielefseis.append(
                {
                    "anoigma": str(op.GlobalId),
                    "gonas": str(goneas.GlobalId),
                    "klasi_gonea": goneas.is_a(),
                    "solinas": str(s.e.GlobalId),
                    "diametros_m": _r(s.d),
                    "moufa": str(moufa.GlobalId) if moufa is not None else None,
                    "pyrasfaleia": _pyrasfaleia(goneas),
                }
            )
            if moufa is None:
                euremata.append(_eurima("ΜΟΥΦ-Ε05", "sfalma", [s.e, op], "διέλευση από οπή χωρίς μούφα διέλευσης"))

    # όδευση: θύρες
    for s in solines:
        th = _theseis_thyron(s.e, klimaka)
        if not th:
            euremata.append(
                _eurima(
                    "ΜΟΥΦ-Ε06",
                    "sfalma",
                    [s.e],
                    "σωλήνας χωρίς θύρες (δεν ανήκει σε συνεχή όδευση)",
                    aitia="XORIS-THYRES",
                )
            )
        elif (k := _asyndeti(th)) > 0:
            euremata.append(
                _eurima("ΜΟΥΦ-Ε06", "sfalma", [s.e], f"{k} ασύνδετη θύρα (κενό στην όδευση)", aitia="ASYNDETI-THYRA")
            )

    # αλλαγή διεύθυνσης χωρίς εξάρτημα
    enoseis_moufes = [e for e in exartimata_oloi if e.PredefinedType in ("CONNECTOR", "TRANSITION")]
    exart_koutia = [(e, v) for e in exartimata_oloi if e.id() in pl and e not in moufes for v in [pl[e.id()][0]]]
    for s in solines:
        mikos_temaxiou = float(profil_solina[s.e.id()]["mikos_temaxiou_m"]["timi"])
        if s.mikos > mikos_temaxiou + 1e-6:
            euremata.append(
                _eurima(
                    "ΜΟΥΦ-Ε08",
                    "sfalma",
                    [s.e],
                    f"τεμάχιο μήκους {_r(s.mikos, 3)} μ > μήκος εμπορίου {mikos_temaxiou} μ",
                    mikos_m=_r(s.mikos, 3),
                )
            )
    for i, a in enumerate(solines):
        for b in solines[i + 1 :]:
            if not _aggizoun(a.korifes, b.korifes):
                continue
            apo = min(float(np.linalg.norm(p - q)) for p in (a.a, a.b) for q in (b.a, b.b))
            if apo > max(a.d, b.d):
                continue
            syn = abs(float(a.u @ b.u))
            if syn >= _PARALLHLA:
                if apo <= anoxi and not _exartima_anamesa(a.e, b.e, exart_koutia, a.korifes, b.korifes):
                    euremata.append(_eurima("ΜΟΥΦ-Ε09", "sfalma", [a.e, b.e], "ένωση σωλήνων χωρίς μούφα"))
                continue
            if _exartima_anamesa(a.e, b.e, exart_koutia, a.korifes, b.korifes):
                continue
            moires = _r(float(np.degrees(np.arccos(min(1.0, syn)))), 1)
            euremata.append(
                _eurima("ΜΟΥΦ-Ε07", "sfalma", [a.e, b.e], "αλλαγή διεύθυνσης χωρίς IfcPipeFitting", gonia_moires=moires)
            )

    # όδευση χωρίς μούφα διαστολής (μόνο όταν η απόσταση έχει τιμή με πηγή)
    apostaseis = {
        i: float(p["apostasi_moufon_diastolis_m"]["timi"])
        for i, p in profil_solina.items()
        if p["apostasi_moufon_diastolis_m"]["timi"] is not None
    }
    euremata.extend(_xoris_diastoli(solines, enoseis_moufes, apostaseis))

    # κλίσεις
    tmimata: list[dict[str, Any]] = []
    for s in solines:
        thyres = _theseis_thyron(s.e, klimaka)
        grammi: dict[str, Any] = {
            "global_id": str(s.e.GlobalId),
            "onoma": s.e.Name,
            "orofos": _orofos(s.e),
            "systima": _systima(s.e),
            "diametros_m": _r(s.d),
            "mikos_m": _r(s.mikos),
            "katakoryfos": s.katakoryfos,
            "klisi_pct": None,
            "elaxisto_pct": None,
            "pigi_elaxistou": None,
            "apotelesma": "KATAKORYFOS",
        }
        tmimata.append(grammi)
        if s.katakoryfos:
            continue
        orizontio = float(np.linalg.norm((s.b - s.a)[:2]))
        klisi = 100.0 * abs(float((s.b - s.a)[2])) / orizontio if orizontio > 1e-6 else None
        grammi.update({"klisi_pct": _r(klisi, 3) if klisi is not None else None})
        grammi.update({"elaxisto_pct": _r(elax_pct, 3), "pigi_elaxistou": PIGI_KLISIS, "apotelesma": "NAI"})
        if klisi is None:
            continue
        kodikoi: list[str] = []
        if klisi < mideniki:
            kodikoi.append("ΜΟΥΦ-Ε-ΜΗΔΕΝ")
            euremata.append(_eurima("ΜΟΥΦ-Ε-ΜΗΔΕΝ", "sfalma", [s.e], "μηδενική κλίση", klisi_pct=_r(klisi, 3)))
        elif klisi < elax_pct - 1e-9:
            kodikoi.append("ΜΟΥΦ-Ε-ΚΛΙΣΗ")
            euremata.append(
                _eurima(
                    "ΜΟΥΦ-Ε-ΚΛΙΣΗ",
                    "sfalma",
                    [s.e],
                    f"κλίση {_r(klisi, 3)} % < ελάχιστο {_r(elax_pct, 3)} %",
                    klisi_pct=_r(klisi, 3),
                )
            )
        elif megisti is not None and klisi > float(megisti):
            kodikoi.append("ΜΟΥΦ-Ε-ΚΛΙΣΗ")
            euremata.append(
                _eurima(
                    "ΜΟΥΦ-Ε-ΚΛΙΣΗ",
                    "sfalma",
                    [s.e],
                    f"κλίση {_r(klisi, 3)} % > μέγιστο {megisti} %",
                    klisi_pct=_r(klisi, 3),
                )
            )
        dz = _fora_apo_thyres(thyres)
        grammi["fora_apo_thyres"] = None if dz is None else _r(dz, 4)
        if dz is not None and dz > anoxi_antirrois:
            kodikoi.append("ΜΟΥΦ-Ε-ΑΝΤΙΡΡΟΗ")
            euremata.append(
                _eurima(
                    "ΜΟΥΦ-Ε-ΑΝΤΙΡΡΟΗ",
                    "sfalma",
                    [s.e],
                    "η ροή από τις θύρες ανεβαίνει προς τον αποδέκτη",
                    dz_m=_r(dz, 4),
                )
            )
        if kodikoi:
            grammi["apotelesma"] = "OXI"
            grammi["kodikoi"] = kodikoi

    euremata.sort(key=lambda x: (x["kodikos"], x["stoixeia"]))
    kodikoi_olon = sorted({x["kodikos"] for x in euremata})
    dedomena: dict[str, Any] = {
        "ekdosi_sxhmatos": 1,
        "prosarmogeas": PROSARMOGEAS,
        "pigi_ifc": {
            "arxeio": ifc.name,
            "bytes": ifc.stat().st_size,
            "md5": _md(ifc, "md5"),
            "sha256": _md(ifc, "sha256"),
            "sxhma": str(f.schema),
            "anatheorisi": anatheorisi,
        },
        "parametroi": {
            **par,
            **_parametroi_profil(profil),
            "elaxisti_klisi_pct": {"timi": _r(elax_pct, 3), "pigi": PIGI_KLISIS},
        },
        "tmimata": tmimata,
        "anoigmata": anoigmata,
        "dielefseis": dielefseis,
        "euremata": euremata,
        "parakampsi": parakampsi,
        "synolo": {
            "solines": len(solines),
            "anoigmata": len(anoigmata),
            "dielefseis": len(dielefseis),
            "moufes": len(moufes),
            "sfalmata": sum(1 for x in euremata if x["varytita"] == "sfalma"),
            "proeidopoiiseis": sum(1 for x in euremata if x["varytita"] == "proeidopoiisi"),
            "ana_kodiko": {k: sum(1 for x in euremata if x["kodikos"] == k) for k in kodikoi_olon},
            "apotelesma": "OXI" if any(x["varytita"] == "sfalma" for x in euremata) else "NAI",
        },
    }
    epikyrosi(dedomena)
    return Apotelesma(dedomena)


def epikyrosi(dedomena: dict[str, Any]) -> None:
    sxhma = json.loads((Path(__file__).parent / "sxhmata" / SXHMA).read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator(sxhma).validate(dedomena)


def md_bytes(a: Apotelesma) -> bytes:
    d = a.dedomena
    s = d["synolo"]
    p = d["pigi_ifc"]
    gr = [
        "# Μούφες, οπές διέλευσης και κλίσεις: έλεγχος (ΜΟΥΦ-01)",
        "",
        f"Πηγή: `{p['arxeio']}` · sha256 `{p['sha256']}` · αναθεώρηση {p['anatheorisi'] or '—'}",
        "",
        f"**Αποτέλεσμα: {'ΝΑΙ' if s['apotelesma'] == 'NAI' else 'ΟΧΙ'}** · σφάλματα {s['sfalmata']} · "
        f"προειδοποιήσεις {s['proeidopoiiseis']} · σωλήνες {s['solines']} · οπές {s['anoigmata']} · "
        f"διελεύσεις {s['dielefseis']} · μούφες {s['moufes']}",
        "",
        "## Ευρήματα ανά κωδικό",
        "",
    ]
    gr += [f"- **{k}**: {n}" for k, n in s["ana_kodiko"].items()] or ["Κανένα."]
    gr += [
        "",
        "## Κλίσεις",
        "",
        "| Τμήμα | Όροφος | Διάμετρος (μ) | Μήκος (μ) | Κλίση % | Ελάχιστο % | Αποτέλεσμα |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    for x in d["tmimata"]:
        kl = "—" if x["klisi_pct"] is None else f"{x['klisi_pct']:.3f}"
        el = "—" if x["elaxisto_pct"] is None else f"{x['elaxisto_pct']:.3f}"
        gr.append(
            f"| `{x['global_id']}` {x['onoma'] or ''} | {x['orofos']} | {x['diametros_m']:.3f} | {x['mikos_m']:.3f} "
            f"| {kl} | {el} | {x['apotelesma']} |"
        )
    gr += ["", "## Ευρήματα", ""]
    if not d["euremata"]:
        gr.append("Κανένα.")
    for x in d["euremata"]:
        stoixeia = ", ".join(f"`{g}` {o}".rstrip() for g, o in zip(x["stoixeia"], x["onomata"], strict=True))
        gr.append(f"- **{x['kodikos']}** ({x['varytita']}): {x['perigrafi']}" + (f" — {stoixeia}" if stoixeia else ""))
    gr += ["", "## Παράμετροι και πηγές", ""]
    for k, v in sorted(d["parametroi"].items()):
        gr.append(f"- `{k}` = {v['timi']} — {v['pigi']}")
    if d["parakampsi"]:
        gr += ["", "## Δεν ελέγχθηκαν", ""]
        gr += [f"- `{x['global_id']}` {x['onoma'] or ''}: {x['aitia']}" for x in d["parakampsi"]]
    return ("\n".join(gr) + "\n").encode("utf-8")


def grapse(a: Apotelesma, fakelos: Path) -> list[Path]:
    """Γράφει JSON, Markdown και το .sha256 του JSON (τελευταίο). Αρνείται φάκελο «public»."""
    if _APAGOREYMENOS_FAKELOS in {x.casefold() for x in fakelos.resolve().parts}:
        raise ValueError("η αναφορά δεν γράφεται σε φάκελο «public»")
    fakelos.mkdir(parents=True, exist_ok=True)
    ap = []
    for onoma, periexomeno in ((ARXEIO, a.json_bytes), ("moufes_elegxos.md", md_bytes(a))):
        p = fakelos / onoma
        p.write_bytes(periexomeno)
        ap.append(p)
    athroisma = fakelos / f"{ARXEIO}.sha256"
    athroisma.write_text(f"{hashlib.sha256(a.json_bytes).hexdigest()}  {ARXEIO}\n", encoding="utf-8")
    ap.append(athroisma)
    return ap
