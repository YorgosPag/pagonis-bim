"""Κάγκελο σκάλας Γ με λοξά σκαλιά (ΣΚΑΛ-01, φάση 8, κανόνας Κ-107).

Ευθέα σκέλη: ο ίδιος κανόνας με το ευθύ σκέλος (`kagkelo`), χωριστά για κάθε σκέλος. Λοξά σκαλιά: ένας ορθοστάτης
ανά πλευρά πάνω στη μέση ακτίνα του σκαλιού· εσωτερικά (προς το στύλο) στην εσωτερική ακτίνα `r`, εξωτερικά στο
περίγραμμα. Κ-107: πάνω στο πάτημα όταν το πλάτος της ακτίνας (από `r` ως το περίγραμμα) μετά τους ορθοστάτες μένει
≥ ελάχιστο πλάτος σκάλας, αλλιώς πλάι στο σόκορο, έξω από το πάτημα. Πλευρά «αριστερά/δεξιά» ως προς τη φορά ανόδου.
"""

from __future__ import annotations

import math

from .kagkelo import PLATOS_STYLOU, PLEURES, Stylos, fora_pros, kagkelo
from .kanonismos import KANONES, Kanones
from .lopa_gamma import DiataxiGammaLopa


def kagkelo_lopa(
    d: DiataxiGammaLopa,
    *,
    pleures: tuple[str, ...] = PLEURES,
    kathe: int = 2,
    platos_stylou: float = PLATOS_STYLOU,
    kanones: Kanones = KANONES,
) -> list[Stylos]:
    """Θέσεις ορθοστατών για όλη τη σκάλα (ευθέα σκέλη + λοξά), σε σειρά ανόδου."""
    for s in pleures:
        if s not in PLEURES:
            raise ValueError(f"άγνωστη πλευρά κάγκελου: {s} (aristera | dexia)")
    if platos_stylou <= 0:
        raise ValueError("platos_stylou πρέπει να είναι θετικό")
    skelos_1 = [p for p in d.patimata if p.arithmos <= d.a]
    skelos_2 = [p for p in d.patimata if p.arithmos > d.a + d.n_lopa]
    lopa = [p for p in d.patimata if d.a < p.arithmos <= d.a + d.n_lopa]
    # σκέλος με ένα πάτημα (a = 1 ή b = 1, το επιτρέπει η λύση): φορά κάθετη στην κοινή ακμή με τα λοξά (#366)
    fora_1 = fora_pros(skelos_1[-1], lopa[0]) if len(skelos_1) == 1 and lopa else None
    fora_2 = fora_pros(lopa[-1], skelos_2[0]) if len(skelos_2) == 1 and lopa else None
    apotelesma = kagkelo(
        skelos_1, pleures=pleures, kathe=kathe, platos_stylou=platos_stylou, kanones=kanones, fora=fora_1
    )
    cx, cy = d.kentro
    for akt in d.aktines:
        platos = akt.mikos - d.r_esoteriko
        epano = platos - len(pleures) * platos_stylou >= kanones.platos_min - 1e-9
        lat = (-akt.anodos[1], akt.anodos[0])  # αριστερά ως προς τη φορά ανόδου
        exo_aristera = lat[0] * akt.exo[0] + lat[1] * akt.exo[1] > 0
        for pleura in pleures:
            exoterika = (pleura == "aristera") == exo_aristera
            if exoterika:
                t = akt.mikos - platos_stylou / 2 if epano else akt.mikos + platos_stylou / 2
            else:
                t = d.r_esoteriko + platos_stylou / 2 if epano else d.r_esoteriko - platos_stylou / 2
            m = math.hypot(*akt.exo)
            apotelesma.append(
                Stylos(
                    akt.arithmos,
                    pleura,
                    (cx + t * akt.exo[0] / m, cy + t * akt.exo[1] / m),
                    "epano" if epano else "plai",
                )
            )
    apotelesma += kagkelo(
        skelos_2, pleures=pleures, kathe=kathe, platos_stylou=platos_stylou, kanones=kanones, fora=fora_2
    )
    return apotelesma
