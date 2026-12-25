"""Επιλογή τύπου ανελκυστήρα για ένα μετρημένο φρεάτιο (ΑΝΕΛ-01, #348).

Κανόνας Γιώργου: μετράμε πρώτα, κρατάμε μόνο τους τύπους του καταλόγου που χωρούν. Προεπιλογή = ο μεγαλύτερος τύπος
που χωρά **και** καλύπτει EN 81-70 (θάλαμος, μετά φορτίο). Αν δεν χωρά κανένας, δεν μπαίνει ανελκυστήρας: βγαίνει
εύρημα με τη διάσταση που λείπει, για κάθε τύπο και για τον τύπο αναφοράς.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .freatio import Freatio
from .katalogos import Typos


@dataclass
class Elegxos:
    typos: Typos
    leipoun_mm: dict[str, float] = field(default_factory=dict)

    @property
    def xora(self) -> bool:
        return not self.leipoun_mm


def elegxos(fr: Freatio, t: Typos, apolixi_max_mm: float) -> Elegxos:
    """Τι λείπει (mm) για να μπει ο τύπος: W, D, pit, headroom, και πόσο ξεπερνά η απόληξη το όριο του ΝΟΚ."""
    leipoun: dict[str, float] = {}
    if t.freatio_w > fr.W_mm:
        leipoun["W"] = round(t.freatio_w - fr.W_mm, 1)
    if t.freatio_d > fr.D_mm:
        leipoun["D"] = round(t.freatio_d - fr.D_mm, 1)
    if fr.pit_mm is None or t.pit_min > fr.pit_mm:
        leipoun["pit"] = round(t.pit_min - (fr.pit_mm or 0.0), 1)
    if fr.headroom_mm is None or t.headroom_min > fr.headroom_mm:
        leipoun["headroom"] = round(t.headroom_min - (fr.headroom_mm or 0.0), 1)
    if fr.apolixi_mm is not None:
        apaitoumeni = fr.apolixi_mm + leipoun.get("headroom", 0.0)
        if apaitoumeni > apolixi_max_mm:
            leipoun["apolixi_pano_apo_orio"] = round(apaitoumeni - apolixi_max_mm, 1)
    return Elegxos(t, leipoun)


def _megethos(t: Typos) -> tuple[int, int, int]:
    return (t.thalamos_w * t.thalamos_d, t.fortio_kg, -(t.freatio_w * t.freatio_d))


@dataclass
class Apotelesma:
    xorane: list[str]
    proepilogi: str | None
    anafora: dict[str, Any]
    evrimata: list[str]
    elegxoi: list[dict[str, Any]]


def prosoxi(fr: Freatio, pit_min_mm: float | None, anoxi_D_mm: float | None) -> list[str]:
    """Ευρήματα προσοχής του φρεατίου (#440), ανεξάρτητα από τον τύπο: δεν αλλάζουν την επιλογή και δεν σταματούν την
    παραγωγή (οι τιμές είναι «χωρίς πηγή»). ``None`` ⇒ ο έλεγχος δεν γίνεται. Τα «λείπουν mm» ανά τύπο μένουν στο
    ``elegxos``· η ανοχή **δεν** χρησιμοποιείται ποτέ για να χωρέσει ένας τύπος."""
    ev: list[str] = []
    if pit_min_mm is not None and fr.pit_mm is not None and fr.pit_mm < pit_min_mm:
        ev.append(f"προσοχή: pit {fr.pit_mm:.0f} mm κάτω από το ελάχιστο {pit_min_mm:.0f} mm (pit_min_mm)")
    if anoxi_D_mm is not None:
        metrimena = [d for d in fr.D_ana_stasi_mm if d is not None]
        ametrites = [s.orofos for s, d in zip(fr.staseis, fr.D_ana_stasi_mm, strict=False) if d is None]
        if ametrites:
            ev.append(
                f"προσοχή: το D δεν μετρήθηκε στη στάση {', '.join(ametrites)}:"
                " η κατακορυφότητα του φρεατίου δεν ελέγχθηκε εκεί"
            )
        apoklisi = round(max(metrimena) - min(metrimena), 1) if metrimena else 0.0
        if apoklisi > anoxi_D_mm:
            ev.append(
                f"προσοχή: το D αλλάζει {apoklisi:.1f} mm ανάμεσα στις στάσεις, πάνω από την ανοχή"
                f" {anoxi_D_mm:.0f} mm (anoxi_D_mm· κατακορυφότητα φρεατίου)"
            )
    return ev


def epilogi(
    fr: Freatio,
    typoi: list[Typos],
    typos_anaforas: str,
    apolixi_max_mm: float,
    pit_min_mm: float | None = None,
    anoxi_D_mm: float | None = None,
) -> Apotelesma:
    el = [elegxos(fr, t, apolixi_max_mm) for t in typoi]
    xorane = [e for e in el if e.xora]
    me_en81 = [e for e in xorane if e.typos.en81_70 is not None]
    proepilogi = max(me_en81, key=lambda e: _megethos(e.typos)).typos.id if me_en81 else None
    evrimata: list[str] = []
    if not xorane:
        evrimata.append("κανένας τύπος του καταλόγου δεν χωρά στο φρεάτιο: δεν τοποθετείται ανελκυστήρας")
    elif proepilogi is None:
        evrimata.append("χωρούν μόνο τύποι χωρίς EN 81-70: δεν ορίζεται προεπιλογή")
    anaf = next((e for e in el if e.typos.id == typos_anaforas), None)
    if anaf is None:
        evrimata.append(f"ο τύπος αναφοράς {typos_anaforas} δεν υπάρχει στον κατάλογο (ή στην ταχύτητα / CH)")
        anafora: dict[str, Any] = {"id": typos_anaforas, "vrethike": False}
    else:
        anafora = {"id": anaf.typos.id, "vrethike": True, "xora": anaf.xora, "leipoun_mm": anaf.leipoun_mm}
        for k, v in anaf.leipoun_mm.items():
            evrimata.append(f"τύπος αναφοράς {anaf.typos.id}: λείπουν {v:.0f} mm ({k})")
    evrimata += prosoxi(fr, pit_min_mm, anoxi_D_mm)
    return Apotelesma(
        xorane=[e.typos.id for e in xorane],
        proepilogi=proepilogi,
        anafora=anafora,
        evrimata=evrimata,
        elegxoi=[{"typos": asdict(e.typos), "xora": e.xora, "leipoun_mm": e.leipoun_mm} for e in el],
    )
