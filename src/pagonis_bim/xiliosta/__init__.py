"""ΧΙΛ-01: χιλιοστά συνιδιοκτησίας και δαπανών με βάση τη σχετική αξία κάθε ιδιοκτησίας (ADR-0011).

Το αποτέλεσμα είναι πάντα πρόταση προς έλεγχο από συμβολαιογράφο. Δεδομένο που λείπει δεν γίνεται μηδέν ούτε
εκτίμηση: ο υπολογισμός μένει «ελλιπής» και λέει τι λείπει.
"""

from .anafora import markdown
from .apo_ifc import symplirose
from .eisodos import diavase, elegxe_anafores, epikyrosi, sxhma
from .parametroi import PROEPILOGES, Parametros, rythmiseis
from .stroggylopoiisi import Meridio, megalytero_ypoloipo
from .ypologismos import SIMANSI, dianomi, ypologise

__all__ = [
    "PROEPILOGES",
    "SIMANSI",
    "Meridio",
    "Parametros",
    "dianomi",
    "diavase",
    "elegxe_anafores",
    "epikyrosi",
    "markdown",
    "megalytero_ypoloipo",
    "rythmiseis",
    "sxhma",
    "symplirose",
    "ypologise",
]
