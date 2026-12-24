"""Κανόνες σκαλιών, ΦΕΚ Β΄ 3985/2023 (Κτιριοδομικός Κανονισμός), άρθρο 11 παρ. 4, πίνακας (τύπος ΙΙΙ), σελ. 41037."""

from __future__ import annotations

from dataclasses import dataclass

PIGI = "ΦΕΚ Β΄ 3985/2023, άρθρο 11 παρ. 4, πίνακας (τύπος ΙΙΙ), σελ. 41037"
_EPSILON = 1e-9


@dataclass(frozen=True)
class Kanones:
    """Όρια σε μέτρα. Δεν αλλάζουν με το χέρι: μόνο με νέα πηγή (ΦΕΚ) και νέο εισιτήριο."""

    ypsos_min: float = 0.13
    ypsos_max: float = 0.18
    patima_min: float = 0.25  # στα `patima_apo_esoterikh` από την εσωτερική πλευρά
    patima_apo_esoterikh: float = 0.60
    esoteriko_min: float = 0.07  # λοξά σκαλιά, στην εσωτερική πλευρά
    diplo_ypsos_synolo_min: float = 0.60  # 2Υ + Π
    diplo_ypsos_synolo_max: float = 0.66
    eleftheros_ypsos_min: float = 2.20
    platos_min: float = 0.60  # εσωτερική σκάλα ενιαίας κατοικίας, άρθρο 11 παρ. 2, σελ. 41036 (ανοιχτό προς ΥΔΟΜ)
    # Στόχος του 2Υ+Π στη σχεδίαση (όχι όριο): None = μέσο του διαστήματος 2Υ+Π, χωρίς άλλη πηγή (ΠΑΡ-01, #366).
    ideal_synolo: float | None = None

    def __post_init__(self) -> None:
        s = self.ideal_synolo
        if s is not None and not self.diplo_ypsos_synolo_min <= s <= self.diplo_ypsos_synolo_max:
            raise ValueError(
                f"ideal_synolo {s} εκτός του 2Υ+Π {self.diplo_ypsos_synolo_min}–{self.diplo_ypsos_synolo_max}"
            )

    @property
    def stoxos_synolo(self) -> float:
        """Ο στόχος του 2Υ+Π που κυνηγούν οι λύσεις (lyse, lyse_gamma, lyse_gamma_lopa)."""
        if self.ideal_synolo is not None:
            return self.ideal_synolo
        return (self.diplo_ypsos_synolo_min + self.diplo_ypsos_synolo_max) / 2


KANONES = Kanones()


@dataclass(frozen=True)
class Skalopati:
    """Ένα σκαλί: ύψος ριχτιού, πάτημα στα 0,60 από την εσωτερική πλευρά, πάτημα στην εσωτερική πλευρά."""

    ypsos: float
    patima: float
    esoteriko: float | None = None  # μόνο στα λοξά σκαλιά
    eleftheros_ypsos: float | None = None


@dataclass(frozen=True)
class Evrima:
    skalopati: int  # δείκτης από 0
    kanonas: str
    minima: str


def elegxos(skalia: list[Skalopati], kanones: Kanones = KANONES) -> list[Evrima]:
    """Ελέγχει κάθε σκαλί· επιστρέφει ένα εύρημα ανά παράβαση (κενή λίστα = όλα εντάξει)."""
    ev: list[Evrima] = []
    for i, s in enumerate(skalia):
        if not kanones.ypsos_min - _EPSILON <= s.ypsos <= kanones.ypsos_max + _EPSILON:
            ev.append(Evrima(i, "ypsos", f"ύψος {s.ypsos:.4f} εκτός {kanones.ypsos_min}–{kanones.ypsos_max}"))
        if s.patima < kanones.patima_min - _EPSILON:
            ev.append(
                Evrima(i, "patima", f"πάτημα {s.patima:.4f} < {kanones.patima_min} στα {kanones.patima_apo_esoterikh}")
            )
        synolo = 2 * s.ypsos + s.patima
        if not kanones.diplo_ypsos_synolo_min - _EPSILON <= synolo <= kanones.diplo_ypsos_synolo_max + _EPSILON:
            ev.append(
                Evrima(
                    i,
                    "2Y+P",
                    f"2Υ+Π {synolo:.4f} εκτός {kanones.diplo_ypsos_synolo_min}–{kanones.diplo_ypsos_synolo_max}",
                )
            )
        if s.esoteriko is not None and s.esoteriko < kanones.esoteriko_min - _EPSILON:
            ev.append(Evrima(i, "esoteriko", f"εσωτερικό πάτημα {s.esoteriko:.4f} < {kanones.esoteriko_min}"))
        if s.eleftheros_ypsos is not None and s.eleftheros_ypsos < kanones.eleftheros_ypsos_min - _EPSILON:
            ev.append(
                Evrima(
                    i, "eleftheros_ypsos", f"ελεύθερο ύψος {s.eleftheros_ypsos:.4f} < {kanones.eleftheros_ypsos_min}"
                )
            )
    return ev


class AsynepisLysi(RuntimeError):
    """Εσωτερική ασυνέπεια: η λύση που βρέθηκε παραβιάζει τους κανόνες (σφάλμα κώδικα, όχι των δεδομένων)."""


def apaitise_entaxei(skalia: list[Skalopati], kanones: Kanones = KANONES) -> None:
    """Ρητός έλεγχος της λύσης (όχι `assert`, που εξαφανίζεται με `python -O`, #366)."""
    ev = elegxos(skalia, kanones)
    if ev:
        raise AsynepisLysi(
            "η λύση παραβιάζει τους κανόνες: " + "· ".join(f"σκαλί {e.skalopati + 1}: {e.minima}" for e in ev)
        )
