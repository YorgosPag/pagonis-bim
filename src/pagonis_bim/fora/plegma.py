"""ΦΟΡΑ-01: συνεπής φορά τριγώνων και κάθετες προς τα έξω (θετικός προσημασμένος όγκος) σε τριγωνικό πλέγμα.

Ίδια λογική με τα «Recalculate Outside» του Blender / Bonsai και το ``fix_normals`` των βιβλιοθηκών πλεγμάτων:

1. Οι κορυφές «κολλούν» στη θέση τους (ίδιο σημείο ⇒ ίδια κορυφή, ανοχή ``kollima``), ώστε δύο τρίγωνα με κοινή ακμή να
   είναι γείτονες ακόμη κι αν το αρχείο έχει διπλές κορυφές.
2. Σε κάθε συνεκτικό κομμάτι, η φορά διαδίδεται από τρίγωνο σε γειτονικό (διάσχιση κατά πλάτος, από το τρίγωνο με τον
   μικρότερο αριθμό): σε κάθε κοινή ακμή δύο τριγώνων, οι δύο φορές πρέπει να είναι αντίθετες. Ακμές με > 2 τρίγωνα
   (μη πολλαπλότητα) δεν διαδίδουν φορά· μετρώνται.
3. Κλειστό κομμάτι (κάθε ακμή σε ακριβώς δύο τρίγωνα) με αρνητικό προσημασμένο όγκο ⇒ αντιστρέφεται ολόκληρο
   (κάθετες προς τα έξω, ISO 10303-42 / glTF 2.0 §3.7.2.1: αριστερόστροφα = μπροστινή όψη). Ανοιχτό κομμάτι δεν έχει
   «μέσα»: κρατά τη φορά που είχε η πλειονότητα (κατά εμβαδό) των τριγώνων του, για τη μικρότερη δυνατή αλλαγή.

Τα σημεία δεν αλλάζουν ποτέ· αλλάζει μόνο η σειρά (a, b, c) → (a, c, b) μέσα σε τρίγωνα. Ίδια είσοδος ⇒ ίδια έξοδος.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

ANOXI_OGKOU = 1.0  # ×10⁻⁶ × (μεγαλύτερη διάσταση)³: κάτω από αυτό ο όγκος θεωρείται μηδέν (επίπεδο, διπλή όψη)


@dataclass(frozen=True)
class Diagnosi:
    """Τι βρέθηκε (και τι άλλαξε) σε ένα πλέγμα."""

    trigona: int
    kommatia: int
    kleista: int
    anoixta: int
    asynepi_prin: int  # κοινές ακμές με ίδια φορά και στα δύο τρίγωνα, πριν
    kleista_me_allagi: int  # κλειστά κομμάτια που δεν είχαν παντού κάθετες προς τα έξω
    pollaples_akmes: int  # ακμές με > 2 τρίγωνα
    sygkrouseis: int  # ακμές που μένουν ασυνεπείς (μη προσανατολίσιμο κομμάτι, π.χ. λωρίδα Möbius)
    antistrofes: int  # τρίγωνα που αντιστράφηκαν
    ogkos_prin: float
    ogkos_meta: float

    @property
    def lathos(self) -> bool:
        return self.antistrofes > 0 or self.sygkrouseis > 0


def proshmasmenos_ogkos(simeia: NDArray[np.float64], tri: NDArray[np.int64]) -> float:
    """Προσημασμένος όγκος (θεώρημα απόκλισης): > 0 όταν οι κάθετες κοιτούν προς τα έξω."""
    if len(tri) == 0:
        return 0.0
    a, b, c = simeia[tri[:, 0]], simeia[tri[:, 1]], simeia[tri[:, 2]]
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6.0)


def _kollima(simeia: NDArray[np.float64], anoxi: float) -> NDArray[np.int64]:
    kl = np.round(simeia / anoxi).astype(np.int64)
    _u, inv = np.unique(kl, axis=0, return_inverse=True)
    return np.asarray(inv, dtype=np.int64).reshape(-1)


def prosanatolismos(
    simeia: NDArray[np.float64], tri: NDArray[np.int64], kollima: float
) -> tuple[NDArray[np.int64], Diagnosi]:
    """→ (τρίγωνα με συνεπή φορά και κάθετες προς τα έξω, διάγνωση). ``kollima``: ανοχή ταύτισης κορυφών."""
    simeia = np.asarray(simeia, dtype=np.float64)
    tri = np.asarray(tri, dtype=np.int64).reshape(-1, 3)
    n = len(tri)
    ogkos_prin = proshmasmenos_ogkos(simeia, tri)
    if n == 0:
        return tri.copy(), Diagnosi(0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0)
    kor = _kollima(simeia, kollima)[tri]  # κορυφές μετά το κόλλημα, n × 3
    # κατευθυνόμενες ακμές: (τρίγωνο, i → j)
    apo = kor[:, [0, 1, 2]].reshape(-1)
    pros = kor[:, [1, 2, 0]].reshape(-1)
    trigono = np.repeat(np.arange(n, dtype=np.int64), 3)
    ok = apo != pros  # εκφυλισμένες ακμές δεν μετρούν
    apo, pros, trigono = apo[ok], pros[ok], trigono[ok]
    lo, hi = np.minimum(apo, pros), np.maximum(apo, pros)
    mprosta = apo == lo  # φορά της ακμής μέσα στο τρίγωνο: lo → hi
    akmi: dict[tuple[int, int], list[tuple[int, bool]]] = {}
    for t, a, b, m in zip(trigono.tolist(), lo.tolist(), hi.tolist(), mprosta.tolist(), strict=True):
        akmi.setdefault((a, b), []).append((t, m))
    geitones: list[list[tuple[int, bool]]] = [[] for _ in range(n)]  # (γείτονας, ίδια φορά στην κοινή ακμή;)
    pollaples = asynepi = 0
    anoixti_akmi = np.zeros(n, dtype=bool)
    for lista in akmi.values():
        if len(lista) > 2:
            pollaples += 1
            continue
        if len(lista) == 1:
            anoixti_akmi[lista[0][0]] = True
            continue
        (t1, m1), (t2, m2) = lista
        if t1 == t2:
            continue
        idia = m1 == m2
        asynepi += int(idia)
        geitones[t1].append((t2, idia))
        geitones[t2].append((t1, idia))
    if pollaples:
        for lista in akmi.values():
            if len(lista) > 2:
                for t, _m in lista:
                    anoixti_akmi[t] = True
    # διάδοση της φοράς: anapoda[t] = True ⇒ το τρίγωνο αντιστρέφεται
    anapoda = np.zeros(n, dtype=bool)
    kommati = np.full(n, -1, dtype=np.int64)
    kommatia: list[list[int]] = []
    sygkrouseis = 0
    for arxi in range(n):
        if kommati[arxi] >= 0:
            continue
        k = len(kommatia)
        kommati[arxi] = k
        meli = [arxi]
        oura = deque([arxi])
        while oura:
            t = oura.popleft()
            for g, idia in geitones[t]:
                thelo = bool(anapoda[t]) ^ idia
                if kommati[g] < 0:
                    kommati[g] = k
                    anapoda[g] = thelo
                    meli.append(g)
                    oura.append(g)
                elif bool(anapoda[g]) != thelo and t < g:
                    sygkrouseis += 1
        kommatia.append(sorted(meli))
    nea = tri.copy()
    nea[anapoda] = nea[anapoda][:, [0, 2, 1]]
    kleista = kleista_allagi = 0
    a, b, c = simeia[tri[:, 0]], simeia[tri[:, 1]], simeia[tri[:, 2]]
    embado = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2.0
    for meli in kommatia:
        idx = np.asarray(meli, dtype=np.int64)
        if not bool(anoixti_akmi[idx].any()):
            kleista += 1
            kouti = simeia[tri[idx].reshape(-1)]
            mikos = float((kouti.max(0) - kouti.min(0)).max())
            if proshmasmenos_ogkos(simeia, nea[idx]) < -ANOXI_OGKOU * mikos**3 * 1e-6:
                anapoda[idx] = ~anapoda[idx]
            kleista_allagi += int(anapoda[idx].any())
        elif float(embado[idx][anapoda[idx]].sum()) > float(embado[idx][~anapoda[idx]].sum()):
            anapoda[idx] = ~anapoda[idx]  # ανοιχτό: η πλειονότητα (κατά εμβαδό) κρατά τη φορά της
    nea = tri.copy()
    nea[anapoda] = nea[anapoda][:, [0, 2, 1]]
    diag = Diagnosi(
        trigona=n,
        kommatia=len(kommatia),
        kleista=kleista,
        anoixta=len(kommatia) - kleista,
        asynepi_prin=asynepi,
        kleista_me_allagi=kleista_allagi,
        pollaples_akmes=pollaples,
        sygkrouseis=sygkrouseis,
        antistrofes=int(anapoda.sum()),
        ogkos_prin=ogkos_prin,
        ogkos_meta=proshmasmenos_ogkos(simeia, nea),
    )
    return nea, diag
