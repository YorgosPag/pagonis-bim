"""ΤΟΙΧ-02: τομή κλειστού τριγωνικού στερεού με επίπεδο, σε δύο κλειστά στερεά (με «καπάκια» στην τομή).

* κορυφές με ίδιες συντεταγμένες ενώνονται· απόσταση από το επίπεδο κάτω από ``eps`` = πάνω στο επίπεδο·
* το στερεό πρέπει να είναι **γεωμετρικά** κλειστό: κάθε ανοιχτή ακμή καλύπτεται ακριβώς από ακμές αντίθετης φοράς
  πάνω στην ίδια ευθεία (δέχεται κουτιά του ίδιου πλέγματος με κοινή εσωτερική όψη, τριγωνισμένη διαφορετικά από
  κάθε πλευρά, και κορυφές πάνω σε ακμές)·
* τρίγωνο που τέμνεται χωρίζεται σε πολύγωνα ανά πλευρά, με κοινά σημεία τομής ανά ακμή· τρίγωνο πάνω στο επίπεδο
  πάει στην πλευρά που κλείνει (κάθετη +n → αρνητική)·
* καπάκι: οι ανοιχτές ακμές της αρνητικής πλευράς πάνω στο επίπεδο → όψεις (``shapely.polygonize``)· μένουν οι όψεις
  με αριθμό περιέλιξης −1 (η εσωτερική όψη αλληλοαναιρείται, οι τρύπες μένουν τρύπες) → περιορισμένος
  τριγωνισμός Delaunay χωρίς νέες κορυφές·
* κάθε κομμάτι πρέπει να βγει γεωμετρικά κλειστό (μηδενικό άθροισμα διανυσμάτων επιφάνειας) με θετικό όγκο και οι
  όγκοι να αθροίζουν στον αρχικό· αλλιώς ``None`` (ποτέ εικασία: ο καλών αφήνει το στοιχείο ακέραιο).
"""

from __future__ import annotations

from collections import Counter, defaultdict

import numpy as np
import shapely
from numpy.typing import NDArray

Stereo = tuple[NDArray[np.float64], NDArray[np.int64]]
_ANOXI = 1e-7  # σχετικό |Σ διανυσμάτων επιφάνειας| για γεωμετρικά κλειστή επιφάνεια


def ogkos(simeia: NDArray[np.float64], tri: NDArray[np.int64]) -> float:
    """Προσημασμένος όγκος (θεώρημα απόκλισης)· θετικός για στερεό με κάθετες προς τα έξω."""
    a, b, c = simeia[tri[:, 0]], simeia[tri[:, 1]], simeia[tri[:, 2]]
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6.0)


def _anoixtes(tri: NDArray[np.int64] | list[tuple[int, int, int]]) -> list[tuple[int, int]]:
    """Κατευθυνόμενες ακμές χωρίς την αντίθετή τους (με πολλαπλότητα)."""
    akmes = Counter((int(t[i]), int(t[(i + 1) % 3])) for t in tri for i in range(3))
    ap: list[tuple[int, int]] = []
    for (a, b), n in akmes.items():
        ap.extend([(a, b)] * (n - akmes.get((b, a), 0)))
    return ap


def kleisto(simeia: NDArray[np.float64], tri: NDArray[np.int64], eps: float) -> bool:
    """Γεωμετρικά κλειστό: οι ανοιχτές ακμές κάθε ευθείας αλληλοαναιρούνται σημείο προς σημείο (ανοχή ``eps``)."""
    eftheies: dict[tuple[float, ...], list[tuple[float, int]]] = defaultdict(list)
    for a, b in _anoixtes(tri):
        pa, pb = simeia[a], simeia[b]
        d = pb - pa
        m = float(np.linalg.norm(d))
        if m <= eps:
            continue
        d = d / m
        k = int(np.flatnonzero(np.abs(d) > 1e-9)[0])
        if d[k] < 0:
            d = -d
        ta, tb = float(pa @ d), float(pb @ d)
        kathetos = pa - ta * d
        kleidi = (*np.round(d, 6).tolist(), *np.round(kathetos / (10 * eps)).tolist())
        eftheies[kleidi].extend([(ta, 1), (tb, -1)] if ta < tb else [(tb, -1), (ta, 1)])
    for gegonota in eftheies.values():
        gegonota.sort()
        kalypsi, i = 0, 0
        while i < len(gegonota):
            t = gegonota[i][0]
            while i < len(gegonota) and gegonota[i][0] - t <= eps:
                kalypsi += gegonota[i][1]
                i += 1
            if kalypsi != 0:
                return False
    return True


def _anoigma(simeia: NDArray[np.float64], tri: NDArray[np.int64]) -> float:
    """|Σ διανυσμάτων επιφάνειας| / Σ εμβαδών: 0 για κλειστή επιφάνεια (ανεξάρτητα από τη σύνδεση)."""
    a, b, c = simeia[tri[:, 0]], simeia[tri[:, 1]], simeia[tri[:, 2]]
    x = np.cross(b - a, c - a)
    olo = float(np.linalg.norm(x, axis=1).sum())
    return float(np.linalg.norm(x.sum(axis=0))) / olo if olo > 0 else 1.0


def _symptyxi(simeia: NDArray[np.float64], tri: NDArray[np.int64]) -> Stereo:
    idx = np.unique(tri)
    neos = np.full(len(simeia), -1, dtype=np.int64)
    neos[idx] = np.arange(len(idx))
    return simeia[idx], neos[tri]


def _perielixi(simeio: tuple[float, float], akmes: NDArray[np.float64]) -> int:
    """Αριθμός περιέλιξης του σημείου ως προς κατευθυνόμενα ευθύγραμμα τμήματα (N×2×2)."""
    x, y = simeio
    a, b = akmes[:, 0], akmes[:, 1]
    pano = (a[:, 1] <= y) & (b[:, 1] > y)
    kato = (a[:, 1] > y) & (b[:, 1] <= y)
    pleyra = (b[:, 0] - a[:, 0]) * (y - a[:, 1]) - (x - a[:, 0]) * (b[:, 1] - a[:, 1])
    return int((pano & (pleyra > 0)).sum() - (kato & (pleyra < 0)).sum())


def _kapaki(
    simeia: NDArray[np.float64],
    arnitika: list[tuple[int, int, int]],
    n: NDArray[np.float64],
    eps: float,
    epipedo: NDArray[np.bool_],
) -> list[tuple[int, int, int]] | None:
    """Τρίγωνα του καπακιού της αρνητικής πλευράς (κάθετη +n)· ``None`` αν δεν σχηματίζεται καθαρή επιφάνεια.

    ``epipedo``: ποιες κορυφές είναι πάνω στο επίπεδο· μόνο ανοιχτές ακμές με τα δύο άκρα εκεί σχηματίζουν το καπάκι.
    """
    anoixtes = [(a, b) for a, b in _anoixtes(arnitika) if epipedo[a] and epipedo[b]]
    if not anoixtes:
        return []  # η τομή περνά από υπάρχουσα όψη: κάθε πλευρά είναι ήδη κλειστή
    e1 = np.cross(n, (1.0, 0.0, 0.0) if abs(n[0]) < 0.9 else (0.0, 1.0, 0.0))
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(n, e1)
    korifes = sorted({i for ak in anoixtes for i in ak})
    p2 = {i: (float(simeia[i] @ e1), float(simeia[i] @ e2)) for i in korifes}
    kleidi = {(round(x / eps), round(y / eps)): i for i, (x, y) in p2.items()}
    if len(kleidi) != len(korifes):
        return None
    tmimata = np.asarray([[p2[a], p2[b]] for a, b in anoixtes], dtype=np.float64)
    opseis = shapely.polygonize(shapely.unary_union(shapely.MultiLineString(tmimata.tolist())).geoms).geoms
    krata = []
    for o in opseis:
        p = o.representative_point()
        w = _perielixi((p.x, p.y), tmimata)
        if w not in (0, -1):  # οι ανοιχτές ακμές της αρνητικής πλευράς κυκλώνουν το καπάκι (κάθετη +n) αντίστροφα
            return None
        if w == -1:
            krata.append(o)
    if not krata:
        return None
    trigona: list[tuple[int, int, int]] = []
    for o in krata:
        for tr in shapely.constrained_delaunay_triangles(o).geoms:
            ids: list[int] = []
            for x, y in list(tr.exterior.coords)[:3]:
                i = kleidi.get((round(x / eps), round(y / eps)))
                if i is None:
                    return None
                ids.append(i)
            a, b, c = ids
            if len({a, b, c}) < 3:
                continue
            kath = np.cross(simeia[b] - simeia[a], simeia[c] - simeia[a])
            trigona.append((a, b, c) if float(kath @ n) > 0 else (a, c, b))
    return trigona


def kopse(
    simeia: NDArray[np.float64], tri: NDArray[np.int64], simeio: NDArray[np.float64], n: NDArray[np.float64], eps: float
) -> tuple[Stereo, Stereo] | None:
    """(αρνητική πλευρά, θετική πλευρά) του στερεού ως προς το επίπεδο (σημείο, μοναδιαίο n), ή ``None``.

    ``None`` όταν το επίπεδο δεν τέμνει το στερεό, όταν το στερεό δεν είναι γεωμετρικά κλειστό, ή όταν κάποιο κομμάτι
    δεν βγαίνει κλειστό / οι όγκοι δεν αθροίζουν.
    """
    n = np.asarray(n, dtype=np.float64) / float(np.linalg.norm(n))
    simeio = np.asarray(simeio, dtype=np.float64)
    monadika, ena = np.unique(np.asarray(simeia, dtype=np.float64), axis=0, return_inverse=True)
    t0 = ena.reshape(-1)[np.asarray(tri, dtype=np.int64)]
    t0 = t0[(t0[:, 0] != t0[:, 1]) & (t0[:, 1] != t0[:, 2]) & (t0[:, 0] != t0[:, 2])]
    d = (monadika - simeio) @ n
    d[np.abs(d) < eps] = 0.0
    if not (d < 0).any() or not (d > 0).any():
        return None
    if not kleisto(monadika, t0, eps):
        return None
    s = np.sign(d).astype(np.int64)
    nea: list[NDArray[np.float64]] = []
    tomes: dict[tuple[int, int], int] = {}

    def simeio_tomis(a: int, b: int) -> int:
        k = (min(a, b), max(a, b))
        if k not in tomes:
            ta = d[k[0]] / (d[k[0]] - d[k[1]])
            p = monadika[k[0]] + ta * (monadika[k[1]] - monadika[k[0]])
            p = p - ((p - simeio) @ n) * n  # ακριβώς πάνω στο επίπεδο
            tomes[k] = len(monadika) + len(nea)
            nea.append(p)
        return tomes[k]

    arnitika: list[tuple[int, int, int]] = []
    thetika: list[tuple[int, int, int]] = []
    for t in t0:
        st = s[t]
        tr = (int(t[0]), int(t[1]), int(t[2]))
        if not st.any():  # πάνω στο επίπεδο: στην πλευρά που κλείνει
            kath = np.cross(monadika[tr[1]] - monadika[tr[0]], monadika[tr[2]] - monadika[tr[0]])
            (arnitika if float(kath @ n) > 0 else thetika).append(tr)
            continue
        if (st <= 0).all():
            arnitika.append(tr)
            continue
        if (st >= 0).all():
            thetika.append(tr)
            continue
        neg: list[int] = []
        pos: list[int] = []
        for i in range(3):
            a, b = tr[i], tr[(i + 1) % 3]
            if s[a] <= 0:
                neg.append(a)
            if s[a] >= 0:
                pos.append(a)
            if s[a] * s[b] < 0:
                x = simeio_tomis(a, b)
                neg.append(x)
                pos.append(x)
        arnitika.extend((neg[0], neg[k], neg[k + 1]) for k in range(1, len(neg) - 1))
        thetika.extend((pos[0], pos[k], pos[k + 1]) for k in range(1, len(pos) - 1))
    oles = np.vstack([monadika, *nea]) if nea else monadika
    epipedo = np.concatenate([d == 0, np.ones(len(nea), dtype=bool)])
    kapaki = _kapaki(oles, arnitika, n, eps, epipedo)
    if kapaki is None:
        return None
    arn = np.asarray(arnitika + kapaki, dtype=np.int64)
    the = np.asarray(thetika + [(a, c, b) for a, b, c in kapaki], dtype=np.int64)
    if max(_anoigma(oles, arn), _anoigma(oles, the)) > _ANOXI:
        return None
    v, va, vt = ogkos(monadika, t0), ogkos(oles, arn), ogkos(oles, the)
    if va <= 0 or vt <= 0 or abs(va + vt - v) > 1e-6 * abs(v) + eps**3:
        return None
    return _symptyxi(oles, arn), _symptyxi(oles, the)


def kopse_se(
    simeia: NDArray[np.float64],
    tri: NDArray[np.int64],
    arxi: NDArray[np.float64],
    u: NDArray[np.float64],
    theseis: list[float],
    eps: float,
) -> list[Stereo] | None:
    """Κομμάτια κατά μήκος του άξονα u (σημείο ``arxi``) στις θέσεις ``theseis`` (αύξουσες)· ``None`` σε αποτυχία."""
    kommatia: list[Stereo] = []
    ypoloipo: Stereo = (np.asarray(simeia, dtype=np.float64), np.asarray(tri, dtype=np.int64))
    for th in sorted(theseis):
        r = kopse(ypoloipo[0], ypoloipo[1], arxi + th * u, u, eps)
        if r is None:
            return None
        kommatia.append(r[0])
        ypoloipo = r[1]
    kommatia.append(ypoloipo)
    return kommatia
