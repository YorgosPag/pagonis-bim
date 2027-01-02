# mypy: disallow-untyped-calls=False
"""Κάθε εξωτερικό κούφωμα έχει το πηχάκι στην πλευρά του κλειστού χώρου (ADR-0035, σημείο 13).

Το πηχάκι κρατά το τζάμι και μπαίνει από μέσα. Αν κοιτά έξω, όλο το κούφωμα είναι ανάποδα.

- Πλευρά του πηχακιού: από ποια μεριά του τζαμιού βρίσκεται, κατά το πάχος. Από τη γεωμετρία, όχι από ονόματα.
- Συρόμενα όπου το πηχάκι δεν είναι δικό του στοιχείο: μέσα είναι η αντίθετη πλευρά από τον οδηγό του ρολού. Όπου
  υπάρχουν και τα δύο πρέπει να συμφωνούν.
- Κλειστός χώρος: ``IfcSpace`` στο ύψος του κουφώματος, σε απόσταση ``apostasi`` από την κάσα. Αν στο ίδιο σημείο είναι
  και ανοιχτός χώρος (εξώστης, ημιυπαίθριος), η πλευρά είναι ανοιχτή: το περίγραμμα του ακινήτου συχνά τον περιέχει.
- Κλειστό και από τις δύο πλευρές: εσωτερικό κούφωμα, δεν κρίνεται. Κλειστό από καμία: δεν κρίνεται, αλλά γράφεται.
"""

from __future__ import annotations

from typing import Any

import ifcopenshell.util.element as uel
import numpy as np
from shapely.geometry import Point

from ..domatia.katigoria import einai_exoterikos
from ..plegma import plegmata
from ..symfiliosi.geometria import apotyposa
from .apografi import _onoma_xorou

PICHAKI, TZAMI, ODIGOS, KASA = "ΠΗΧΑΚΙ", "ΤΖΑΜ", "ΟΔΗΓΟΣ", ("ΤΕΛΑΡΟ", "ΚΑΣΑ")
APOSTASI = 0.35  # μ. από την κάσα ως το σημείο που ψάχνει χώρο· χωρίς πηγή, ίδιο με το koufomata-fora
ANOXI = 0.002  # μ. κατά το πάχος, κάτω από αυτό η πλευρά δεν βγαίνει
SOSTO, ANAPODA, ESOTERIKO = "σωστό", "ανάποδα", "εσωτερικό"
XORIS_PICHAKI, XORIS_XORO, ASAFES = "χωρίς πηχάκι και χωρίς ρολό", "χωρίς κλειστό χώρο δίπλα", "ασαφής πλευρά"


def _anoixtos(x: Any) -> bool:
    v = uel.get_psets(x).get("Pset_SpaceCommon", {}).get("IsExternal")
    eidos = " ".join(str(t) for t in (_onoma_xorou(x), x.ObjectType) if t)
    return v is True or x.PredefinedType == "EXTERNAL" or einai_exoterikos(eidos)


def elegxos(f: Any, *, apostasi: float = APOSTASI) -> list[dict[str, Any]]:
    """Μία εγγραφή ανά κούφωμα με μέρη: ``GlobalId``, ``onoma``, ``apotelesma``, χώροι ``pichaki`` και ``apenanti``."""
    if not apostasi > 0:
        raise ValueError("απόσταση χώρου: θετικός αριθμός")
    koufomata = [k for c in ("IfcDoor", "IfcWindow") for k in f.by_type(c)]
    meri = {
        k.id(): [m for m in uel.get_decomposition(k) if m.Representation and not m.is_a("IfcDoor")] for k in koufomata
    }
    xoroi = [x for x in f.by_type("IfcSpace") if x.Representation]
    pl = plegmata(f, [m for v in meri.values() for m in v] + xoroi)
    ch = [(x, pl[x.id()][0], apotyposa(pl[x.id()]), _anoixtos(x)) for x in xoroi if x.id() in pl]

    def pleura(xy: Any, z: float) -> tuple[bool | None, str]:
        """Κλειστή; (None = κανένας χώρος) και τα ονόματα των χώρων."""
        p = Point(float(xy[0]), float(xy[1]))
        mesa = [(x, a) for x, v, g, a in ch if v[:, 2].min() <= z <= v[:, 2].max() and g.covers(p)]
        onomata = ", ".join(sorted({str(x.Name or _onoma_xorou(x)) for x, _ in mesa}))
        return (not any(a for _, a in mesa) if mesa else None), onomata

    ap = []
    for k in koufomata:
        if not meri[k.id()]:
            continue
        v = {
            eidos: [
                pl[m.id()][0] for m in meri[k.id()] if m.id() in pl and any(t in (m.Name or "").upper() for t in ts)
            ]
            for eidos, ts in (("pichaki", (PICHAKI,)), ("tzami", (TZAMI,)), ("odigos", (ODIGOS,)), ("kasa", KASA))
        }
        d: dict[str, Any] = {"GlobalId": k.GlobalId, "onoma": k.Name, "pichaki": "", "apenanti": ""}
        ap.append(d)
        if not v["tzami"] or not (v["pichaki"] or (v["odigos"] and v["kasa"])):
            d["apotelesma"] = XORIS_PICHAKI
            continue
        ola = np.vstack(v["kasa"] or v["pichaki"] + v["tzami"])  # χωρίς κάσα υπάρχει πάντα πηχάκι
        xy = ola[:, :2]
        # άξονας του κουφώματος: η μεγάλη πλευρά του στενότερου ορθογωνίου γύρω από την κάτοψη
        gon = np.radians(np.arange(0, 180, 0.25))
        n_ = np.c_[-np.sin(gon), np.cos(gon)]
        n = n_[np.argmin(np.ptp(xy @ n_.T, axis=0))]
        u = np.array([n[1], -n[0]])

        def meso(kom: list[Any], n: Any = n) -> float:
            return float(np.mean([(np.max(c[:, :2] @ n) + np.min(c[:, :2] @ n)) / 2 for c in kom]))

        endeixeis = [meso(v["pichaki"]) - meso(v["tzami"])] if v["pichaki"] else []
        if v["odigos"] and v["kasa"]:
            endeixeis.append(meso(v["kasa"]) - meso(v["odigos"]))
        diafora = endeixeis[0]
        if any(abs(x) < ANOXI or np.sign(x) != np.sign(diafora) for x in endeixeis):
            d["apotelesma"] = ASAFES
            continue
        bathos, mikos = xy @ n, xy @ u
        z = float((ola[:, 2].min() + ola[:, 2].max()) / 2)
        res: dict[str, tuple[bool | None, str]] = {}
        for onoma, s in (("pichaki", np.sign(diafora)), ("apenanti", -np.sign(diafora))):
            b = (bathos.max() if s > 0 else bathos.min()) + s * apostasi
            res[onoma] = (None, "")
            for t in (0.5, 0.25, 0.75):  # στη μέση, αλλιώς πιο δίπλα: ένα χώρισμα μπορεί να πέφτει ακριβώς στη μέση
                res[onoma] = pleura(n * b + u * (mikos.min() + t * np.ptp(mikos)), z)
                if res[onoma][0] is not None:
                    break
            d[onoma] = res[onoma][1]
        mesa, exo = res["pichaki"][0], res["apenanti"][0]
        if mesa:
            d["apotelesma"] = ESOTERIKO if exo else SOSTO
        else:
            d["apotelesma"] = ANAPODA if exo else XORIS_XORO
    return ap
