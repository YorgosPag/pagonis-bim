"""Φύλλο σχεδίου κάτοψης σε κλίμακα (ΣΧΕΔ-01 πιλοτικό, #247): το IFC είναι η πηγή (Κ-099), το φύλλο προβολή του.

Απόφαση συντονιστή 24/12/2026 (#247): τα σχέδια παράγονται από το IFC (IfcOpenShell, SVG / DXF)· πιλοτικό μία κάτοψη
ορόφου 1:100 κατά ISO 128. Η κάτοψη είναι η ίδια με της `katopseis-dxf` (`katopseis.sxedio.katopsi`)· εδώ μπαίνει
σε φύλλο χαρτιού: πλαίσιο, πινακίδα, γραφική κλίμακα, πάχη γραμμών της σειράς ISO 128, όλα σε χιλιοστά χαρτιού.

Έξοδος SVG χωρίς νέα εξάρτηση: το SVG γράφεται εδώ, όχι από το drawing add-on του ezdxf, που θέλει Pillow.
Κάθε σχεδιαστική τιμή είναι παράμετρος (ΠΑΡ-01) με την πηγή της στο `PIGES`.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from ..katopseis import dxf as katopsi_dxf
from ..katopseis import onoma_arxeiou, sxedio
from ..katopseis.ifc import Montelo, diavase
from ..symfiliosi.geometria import kommatia

EKDOSI = 1
ARXEIO_ANAFORAS = "fyllo.json"

# ISO 216, σειρά Α, οριζόντια (πλάτος × ύψος σε mm)· ο προσανατολισμός του φύλλου: `diastaseis`
XARTIA: dict[str, tuple[float, float]] = {
    "A4": (297.0, 210.0),
    "A3": (420.0, 297.0),
    "A2": (594.0, 420.0),
    "A1": (841.0, 594.0),
    "A0": (1189.0, 841.0),
}
# ISO 128-20: σειρά παχών γραμμής σε mm (λόγος √2)
SEIRA_ISO_128 = (0.13, 0.18, 0.25, 0.35, 0.5, 0.7, 1.0, 1.4, 2.0)
PROSANATOLISMOI = ("auto", "orthios", "orizontios")  # auto = A4 όρθιο, A3–A0 οριζόντια (ISO 5457)
# βήματα της γραφικής κλίμακας όταν το ζητούμενο τμήμα δεν χωρά (σειρά 1-2-5, m)
_STROGYLA = tuple(m * 10.0**e for e in range(-2, 3) for m in (1.0, 2.0, 5.0))
# χαρακτήρες που δεν επιτρέπει το XML 1.0 (π.χ. \x01 σε όνομα του IFC)
_OXI_XML = re.compile("[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")
PROEPILOGI_STROSIS = (7, "Continuous", 18)  # στρώση που δεν υπάρχει στο πρότυπο: λεπτή συνεχής

PIGES: dict[str, str] = {
    "klimaka": "απόφαση συντονιστή 24/12/2026 στο #247 (πιλοτικό 1:100)",
    "xarti": "ISO 216, σειρά Α (πρότυπο επί πληρωμής, μόνο παραπομπή)· e-Άδειες: Εγχειρίδιο μηχανικών ΤΕΕ v2.0,"
    " §3.4.4, σελ. 32–33 (σωστό μέγεθος χαρτιού)",
    "perithoria": "ISO 5457 (περιθώριο βιβλιοδεσίας 20 mm, τα άλλα 10 mm· πρότυπο επί πληρωμής, μόνο παραπομπή)",
    "prosanatolismos": "ISO 5457 (το A4 κατά κανόνα όρθιο, τα μεγαλύτερα οριζόντια· πρότυπο επί πληρωμής, μόνο"
    " παραπομπή)",
    "pinakida": "ISO 7200 (πλάτος πινακίδας ως 180 mm· πρότυπο επί πληρωμής, μόνο παραπομπή)",
    "pachi": "ISO 128-20 (σειρά παχών, μόνο παραπομπή)· πάχη ανά στρώση από τις προκαταρκτικές κατόψεις του"
    " γραφείου (`katopseis.dxf.STROSEIS`)",
    "diakekommenes": "ISO 128-20 (02: παύλα 12d, κενό 3d· 07: τελεία 0,5d, κενό 3d)",
    "megisto_mb": "e-Άδειες: Εγχειρίδιο μηχανικών ΤΕΕ v2.0, §3.4.4, σελ. 32–33 (αρχείο ως 30 MB)",
    "xromata": "χωρίς πηγή (γκρι γεμίσματα τομής για ασπρόμαυρη εκτύπωση)",
    "grafiki_klimaka": "χωρίς πηγή (5 τμήματα του 1 m, ύψος 1,5 mm, 8 mm από το πλαίσιο· όταν δεν χωρά, λιγότερα"
    " τμήματα ή μικρότερο τμήμα της σειράς 1-2-5)",
    "keimena": "χωρίς πηγή (ύψη κειμένων της πινακίδας 2,5 / 5 mm, μικρά 0,7 του ύψους, εσοχή 2 mm, κενό 2,5 mm)",
    "diairesi_pinakidas": "χωρίς πηγή (η κάτω γραμμή χωρίζεται στο 0,6 του πλάτους)",
}


def _stin_seira(p: float) -> bool:
    return any(abs(p - s) < 1e-9 for s in SEIRA_ISO_128)


@dataclass(frozen=True)
class Parametroi:
    klimaka: int = 100  # 1:klimaka
    xarti: str = "auto"  # auto = το μικρότερο Α που χωρά το σχέδιο, αλλιώς A4..A0
    prosanatolismos: str = "auto"  # auto = A4 όρθιο, A3–A0 οριζόντια· ή orthios / orizontios
    perithorio_desis: float = 20.0  # mm, αριστερά
    perithorio: float = 10.0  # mm, οι άλλες πλευρές
    keno_sxediou: float = 10.0  # mm, ανάμεσα στο σχέδιο και στο πλαίσιο / την πινακίδα
    platos_pinakidas: float = 180.0  # mm
    ypsos_pinakidas: float = 40.0  # mm
    pachos_plaisiou: float = 0.7  # mm
    pachos_pinakidas: float = 0.35  # mm
    ypsos_keimenou: float = 2.5  # mm, κείμενα πινακίδας
    ypsos_titlou: float = 5.0  # mm, τίτλος σχεδίου στην πινακίδα
    logos_mikrou_keimenou: float = 0.7  # ύψος μικρών κειμένων της πινακίδας / ypsos_keimenou
    esoxi_keimenou: float = 2.0  # mm, από την αριστερή γραμμή ως το κείμενο
    keno_keimenou: float = 2.5  # mm, από τη γραμμή βάσης του κειμένου ως την κάτω γραμμή
    diairesi_pinakidas: float = 0.6  # θέση της κάθετης γραμμής της κάτω σειράς (κλάσμα του πλάτους)
    xroma_tomis: str = "#a0a0a0"
    xroma_feronton: str = "#606060"
    tmimata_klimakas: int = 5
    tmima_klimakas: float = 1.0  # m ανά τμήμα της γραφικής κλίμακας
    ypsos_klimakas: float = 1.5  # mm, ύψος της ράβδου
    keimeno_klimakas: float = 2.0  # mm, ύψος των αριθμών
    apostasi_klimakas: float = 8.0  # mm, από την κάτω γραμμή του πλαισίου (ή από την πινακίδα, όταν πάει από πάνω)
    elaxisto_mikos_klimakas: float = 40.0  # mm· λιγότερος χώρος δίπλα στην πινακίδα ⇒ η κλίμακα πάει πάνω από αυτήν
    pachos_klimakas: float = 0.18  # mm
    megisto_mb: float = 30.0
    pachi: dict[str, float] = field(default_factory=dict)  # στρώση → mm (υπερισχύει της STROSEIS)

    def __post_init__(self) -> None:
        if self.klimaka <= 0:
            raise ValueError("η κλίμακα είναι θετικός ακέραιος (1:klimaka)")
        if self.xarti != "auto" and self.xarti not in XARTIA:
            raise ValueError(f"άγνωστο χαρτί {self.xarti!r}: δώσε auto ή {', '.join(XARTIA)}")
        if self.prosanatolismos not in PROSANATOLISMOI:
            raise ValueError(f"άγνωστος προσανατολισμός {self.prosanatolismos!r}: {', '.join(PROSANATOLISMOI)}")
        if min(self.perithorio_desis, self.perithorio, self.keno_sxediou) < 0:
            raise ValueError("τα περιθώρια δεν είναι αρνητικά")
        if min(self.platos_pinakidas, self.ypsos_pinakidas, self.ypsos_keimenou, self.ypsos_titlou) <= 0:
            raise ValueError("οι διαστάσεις της πινακίδας και των κειμένων είναι θετικές")
        thetika = (
            self.tmima_klimakas,
            self.megisto_mb,
            self.ypsos_klimakas,
            self.keimeno_klimakas,
            self.elaxisto_mikos_klimakas,
        )
        if self.tmimata_klimakas <= 0 or min(thetika) <= 0:
            raise ValueError("η γραφική κλίμακα και το όριο μεγέθους είναι θετικά")
        if min(self.apostasi_klimakas, self.esoxi_keimenou, self.keno_keimenou) < 0:
            raise ValueError("οι αποστάσεις της κλίμακας και των κειμένων δεν είναι αρνητικές")
        if not (0 < self.logos_mikrou_keimenou <= 1 and 0 < self.diairesi_pinakidas < 1):
            raise ValueError("ο λόγος μικρού κειμένου είναι στο (0, 1] και η διαίρεση της πινακίδας στο (0, 1)")
        pachi = [
            ("πλαισίου", self.pachos_plaisiou),
            ("πινακίδας", self.pachos_pinakidas),
            ("κλίμακας", self.pachos_klimakas),
            *self.pachi.items(),
        ]
        for onoma, p in pachi:
            if not _stin_seira(p):
                raise ValueError(f"πάχος {onoma} {p} mm εκτός της σειράς ISO 128-20 {SEIRA_ISO_128}")


@dataclass(frozen=True)
class Pinakida:
    """Τα κείμενα της πινακίδας που δεν βγαίνουν από το IFC (δίνονται στην εντολή)."""

    ergo: str = "Έργο"
    anatheorisi: str = "A"
    imerominia: str = ""


@dataclass
class Apotelesma:
    anafora: dict[str, Any]
    svg: Path


def pachos(stroma: str, par: Parametroi) -> float:
    """Πάχος γραμμής της στρώσης σε mm χαρτιού."""
    if stroma in par.pachi:
        return par.pachi[stroma]
    return katopsi_dxf.STROSEIS.get(stroma, PROEPILOGI_STROSIS)[2] / 100.0


def diastaseis(xarti: str, par: Parametroi) -> tuple[float, float]:
    """Πλάτος × ύψος του φύλλου σε mm, με τον προσανατολισμό της παραμέτρου (auto: A4 όρθιο, ISO 5457)."""
    w, h = XARTIA[xarti]
    orthios = par.prosanatolismos == "orthios" or (par.prosanatolismos == "auto" and xarti == "A4")
    return (h, w) if orthios else (w, h)


def dipla_stin_pinakida(w: float, par: Parametroi) -> float:
    """Πλάτος (mm) που μένει για τη γραφική κλίμακα αριστερά της πινακίδας· 0 ⇒ πάει πάνω από την πινακίδα."""
    dipla = w - par.perithorio_desis - par.perithorio - par.platos_pinakidas - 2 * par.keno_sxediou
    return dipla if dipla >= par.elaxisto_mikos_klimakas else 0.0


def _zoni_klimakas(w: float, par: Parametroi) -> float:
    """Ύψος (mm) που κρατιέται πάνω από την πινακίδα για τη γραφική κλίμακα, όταν δεν χωρά δίπλα της."""
    return 0.0 if dipla_stin_pinakida(w, par) else par.apostasi_klimakas


def dialexe_xarti(platos: float, ypsos: float, par: Parametroi) -> str:
    """Το μικρότερο χαρτί Α που χωρά σχέδιο `platos` × `ypsos` mm πάνω από την πινακίδα (ή το ζητούμενο)."""
    for onoma in [par.xarti] if par.xarti != "auto" else list(XARTIA):
        w, h = diastaseis(onoma, par)
        diath_w = w - par.perithorio_desis - par.perithorio - 2 * par.keno_sxediou
        diath_h = h - 2 * par.perithorio - par.ypsos_pinakidas - _zoni_klimakas(w, par) - 2 * par.keno_sxediou
        xora_pinakida = par.platos_pinakidas <= w - par.perithorio_desis - par.perithorio
        if platos <= diath_w + 1e-9 and ypsos <= diath_h + 1e-9 and xora_pinakida:
            return onoma
    poio = par.xarti if par.xarti != "auto" else "ούτε σε A0"
    raise ValueError(f"το σχέδιο ({platos:.0f} × {ypsos:.0f} mm στο 1:{par.klimaka}) δεν χωρά {poio}")


def _xml(t: str) -> str:
    """Κείμενο για SVG: χωρίς χαρακτήρες που απαγορεύει το XML 1.0, μετά escape."""
    return escape(_OXI_XML.sub("", t))


def _f(x: float) -> str:
    s = f"{x:.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


class _Svg:
    """Μετατροπή συντεταγμένων μοντέλου (m) σε χαρτί (mm, y προς τα κάτω) και συλλογή στοιχείων."""

    def __init__(self, x0: float, y0: float, klimaka: int) -> None:
        self.x0, self.y0, self.k = x0, y0, 1000.0 / klimaka  # (x0, y0) = σημείο χαρτιού της αρχής του μοντέλου
        self.mesa: list[str] = []

    def p(self, x: float, y: float) -> tuple[float, float]:
        return self.x0 + x * self.k, self.y0 - y * self.k

    def pts(self, simeia: list[tuple[float, float]]) -> str:
        return " ".join(f"{_f(a)},{_f(b)}" for a, b in (self.p(x, y) for x, y in simeia))


def _diakekommeni(typos: str, pachos_mm: float) -> str:
    """stroke-dasharray κατά ISO 128-20 (μήκη ως πολλαπλάσια του πάχους d)."""
    if typos == "ISO128-02.1":
        return f' stroke-dasharray="{_f(12 * pachos_mm)} {_f(3 * pachos_mm)}"'
    if typos == "ISO128-07.1":
        return f' stroke-dasharray="{_f(0.5 * pachos_mm)} {_f(3 * pachos_mm)}" stroke-linecap="round"'
    return ""


def _sxedio(k: sxedio.Katopsi, s: _Svg, par: Parametroi) -> None:
    for gm in k.gemismata:
        xroma = par.xroma_feronton if gm.stroma.startswith("S-") else par.xroma_tomis
        d = []
        for q in kommatia(gm.g):
            for r in (q.exterior, *q.interiors):
                c = [(float(x), float(y)) for x, y in r.coords][:-1]
                if len(c) >= 3:
                    d.append("M" + " L".join(s.pts([pt]) for pt in c) + " Z")
        if d:
            s.mesa.append(f'<path class="{gm.stroma}" d="{" ".join(d)}" fill="{xroma}" fill-rule="evenodd"/>')
    for gr in k.grammes:
        w = pachos(gr.stroma, par)
        typos = katopsi_dxf.STROSEIS.get(gr.stroma, PROEPILOGI_STROSIS)[1]
        tag = "polygon" if gr.kleisti else "polyline"
        s.mesa.append(
            f'<{tag} class="{gr.stroma}" points="{s.pts(gr.simeia)}" fill="none" stroke="#000"'
            f' stroke-width="{_f(w)}" stroke-linejoin="round"{_diakekommeni(typos, w)}/>'
        )
    for t in k.toxa:
        w = pachos(t.stroma, par)
        a0, a1 = math.radians(t.arxi), math.radians(t.telos)
        evros = (t.telos - t.arxi) % 360.0
        x0, y0 = s.p(t.kentro[0] + t.aktina * math.cos(a0), t.kentro[1] + t.aktina * math.sin(a0))
        x1, y1 = s.p(t.kentro[0] + t.aktina * math.cos(a1), t.kentro[1] + t.aktina * math.sin(a1))
        r = t.aktina * s.k
        megalo = 1 if evros > 180.0 else 0
        # αριστερόστροφα στο μοντέλο = δεξιόστροφα στο χαρτί (ο άξονας y αναποδογυρίζει): sweep-flag 0
        s.mesa.append(
            f'<path class="{t.stroma}" d="M{_f(x0)},{_f(y0)} A{_f(r)},{_f(r)} 0 {megalo} 0 {_f(x1)},{_f(y1)}"'
            f' fill="none" stroke="#000" stroke-width="{_f(w)}"/>'
        )
    for kt in k.keimena:
        x, y = s.p(*kt.thesi)
        s.mesa.append(
            f'<text class="{kt.stroma}" x="{_f(x)}" y="{_f(y)}" font-size="{_f(kt.ypsos * s.k)}"'
            f' text-anchor="middle" dominant-baseline="central">{_xml(kt.keimeno)}</text>'
        )


def _keimeno(x: float, y: float, ypsos: float, t: str, varia: bool = False) -> str:
    v = ' font-weight="bold"' if varia else ""
    return f'<text x="{_f(x)}" y="{_f(y)}" font-size="{_f(ypsos)}"{v}>{_xml(t)}</text>'


def tmimata_klimakas(diathesimo: float, par: Parametroi) -> tuple[int, float]:
    """(πλήθος τμημάτων, m ανά τμήμα) ώστε η γραφική κλίμακα να χωρά σε `diathesimo` mm χαρτιού.

    Πρώτα λιγότερα τμήματα του `tmima_klimakas` (τουλάχιστον 2)· αλλιώς το μεγαλύτερο μικρότερο τμήμα της σειράς
    1-2-5. Χώρος κρατιέται και για τη μονάδα «m» δεξιά.
    """
    xoros = diathesimo - par.esoxi_keimenou - 2 * par.keimeno_klimakas
    for tmima in (par.tmima_klimakas, *sorted((x for x in _STROGYLA if x < par.tmima_klimakas), reverse=True)):
        n = min(par.tmimata_klimakas, int(xoros // (tmima * 1000.0 / par.klimaka) + 1e-9))
        if n >= min(2, par.tmimata_klimakas):
            return n, tmima
    raise ValueError(f"η γραφική κλίμακα δεν χωρά σε {diathesimo:.0f} mm (1:{par.klimaka})")


def _grafiki_klimaka(x: float, y: float, diathesimo: float, par: Parametroi) -> tuple[list[str], dict[str, Any]]:
    """Γραφική κλίμακα που χωρά σε `diathesimo` mm: τμήματα εναλλάξ μαύρα / λευκά, αριθμοί από κάτω."""
    n, tmima = tmimata_klimakas(diathesimo, par)
    tm = tmima * 1000.0 / par.klimaka
    ypsos, ts = par.ypsos_klimakas, par.keimeno_klimakas
    ap = []
    for i in range(n):
        gemisma = "#000" if i % 2 == 0 else "#fff"
        ap.append(
            f'<rect x="{_f(x + i * tm)}" y="{_f(y)}" width="{_f(tm)}" height="{_f(ypsos)}" fill="{gemisma}"'
            f' stroke="#000" stroke-width="{_f(par.pachos_klimakas)}"/>'
        )
    for i in range(n + 1):
        timi = f"{round(i * tmima, 6):g}".replace(".", ",")
        ap.append(
            f'<text x="{_f(x + i * tm)}" y="{_f(y + ypsos + ts * 1.25)}" font-size="{_f(ts)}"'
            f' text-anchor="middle">{timi}</text>'
        )
    ap.append(_keimeno(x + n * tm + par.esoxi_keimenou, y + ypsos, ts, "m"))
    return ap, {"tmimata": n, "tmima_m": tmima, "mikos_mm": round(n * tm, 3)}


def _pinakida(
    m: Montelo,
    orofos: str,
    xarti: str,
    ypsi_txt: str,
    plaisio: tuple[float, float, float, float],
    par: Parametroi,
    pin: Pinakida,
) -> list[str]:
    """Πινακίδα κάτω δεξιά: έργο · τίτλος + τομή · κλίμακα / χαρτί / αναθεώρηση / ημερομηνία | sha256 του IFC."""
    _, _, px1, py1 = plaisio
    tx0, ty0 = px1 - par.platos_pinakidas, py1 - par.ypsos_pinakidas
    gr = par.ypsos_pinakidas / 4.0
    ts, mikro = par.ypsos_keimenou, par.ypsos_keimenou * par.logos_mikrou_keimenou
    ex, kn = par.esoxi_keimenou, par.keno_keimenou
    dx = tx0 + par.platos_pinakidas * par.diairesi_pinakidas
    st = f' stroke="#000" stroke-width="{_f(par.pachos_pinakidas)}"'
    return [
        f'<rect x="{_f(tx0)}" y="{_f(ty0)}" width="{_f(par.platos_pinakidas)}" height="{_f(par.ypsos_pinakidas)}"'
        f' fill="#fff"{st}/>',
        *(f'<line x1="{_f(tx0)}" y1="{_f(ty0 + j * gr)}" x2="{_f(px1)}" y2="{_f(ty0 + j * gr)}"{st}/>' for j in (1, 3)),
        f'<line x1="{_f(dx)}" y1="{_f(ty0 + 3 * gr)}" x2="{_f(dx)}" y2="{_f(py1)}"{st}/>',
        _keimeno(tx0 + ex, ty0 + gr - kn, ts, pin.ergo),
        _keimeno(tx0 + ex, ty0 + 2 * gr + par.ypsos_titlou / 2, par.ypsos_titlou, f"ΚΑΤΟΨΗ ΟΡΟΦΟΥ {orofos}", True),
        _keimeno(
            tx0 + ex,
            ty0 + 3 * gr - kn * par.logos_mikrou_keimenou,
            mikro,
            f"Τομή {ypsi_txt} m από τη στάθμη · από {m.arxeio.name} (παράγεται από το IFC, όχι με το χέρι)",
        ),
        _keimeno(
            tx0 + ex,
            py1 - kn,
            ts,
            f"Κλίμακα 1:{par.klimaka} · {xarti} · Αναθ. {pin.anatheorisi}"
            + (f" · {pin.imerominia}" if pin.imerominia else ""),
        ),
        _keimeno(dx + ex, py1 - kn, mikro, f"IFC sha256 {m.sha256[:16]}"),
    ]


def fyllo_svg(
    m: Montelo, orofos: str, par: Parametroi, pinakida: Pinakida, ypsi: tuple[float, ...] = sxedio.YPSI_TOMIS
) -> tuple[str, dict[str, Any]]:
    """Το SVG του φύλλου της κάτοψης του ορόφου `orofos` και τα στοιχεία του (για την αναφορά)."""
    onomata = [o.onoma for o in m.orofoi]
    if orofos not in onomata:
        raise ValueError(f"δεν υπάρχει όροφος {orofos!r} στο IFC (υπάρχουν: {', '.join(onomata)})")
    i = onomata.index(orofos)
    k = sxedio.katopsi(m, i, ypsi)
    oria = k.oria()
    if oria is None:
        raise ValueError(f"ο όροφος {orofos} δεν έχει τίποτα να σχεδιαστεί")
    kl = 1000.0 / par.klimaka
    platos, ypsos = (oria[2] - oria[0]) * kl, (oria[3] - oria[1]) * kl
    xarti = dialexe_xarti(platos, ypsos, par)
    w, h = diastaseis(xarti, par)

    # πλαίσιο· σχέδιο κεντραρισμένο στον χώρο πάνω από την πινακίδα (και τη γραφική κλίμακα, αν πάει από πάνω)
    plaisio = (par.perithorio_desis, par.perithorio, w - par.perithorio, h - par.perithorio)
    px0, py0, px1, py1 = plaisio
    zoni = _zoni_klimakas(w, par)
    kx, ky = (px0 + px1) / 2.0, (py0 + py1 - par.ypsos_pinakidas - zoni) / 2.0
    s = _Svg(kx - (oria[0] + oria[2]) / 2.0 * kl, ky + (oria[1] + oria[3]) / 2.0 * kl, par.klimaka)
    _sxedio(k, s, par)

    dipla = dipla_stin_pinakida(w, par)
    if dipla:  # αριστερά της πινακίδας, πάνω από την κάτω γραμμή του πλαισίου
        klimaka, kl_st = _grafiki_klimaka(px0 + par.keno_sxediou, py1 - par.apostasi_klimakas, dipla, par)
    else:  # πάνω από την πινακίδα, σε όλο το πλάτος του πλαισίου
        y_kl = py1 - par.ypsos_pinakidas - par.apostasi_klimakas
        klimaka, kl_st = _grafiki_klimaka(px0 + par.keno_sxediou, y_kl, px1 - px0 - 2 * par.keno_sxediou, par)
    ypsi_txt = " / ".join(f"+{y:.2f}".replace(".", ",") for y in ypsi)
    titlos = f"ΚΑΤΟΨΗ ΟΡΟΦΟΥ {orofos} 1:{par.klimaka}"
    svg = "\n".join(
        [
            '<?xml version="1.0" encoding="UTF-8"?>',
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{_f(w)}mm" height="{_f(h)}mm"'
            f' viewBox="0 0 {_f(w)} {_f(h)}" font-family="Arial, Helvetica, sans-serif">',
            f"<title>{_xml(titlos)}</title>",
            f'<rect x="0" y="0" width="{_f(w)}" height="{_f(h)}" fill="#fff"/>',
            '<g id="sxedio">',
            *s.mesa,
            "</g>",
            f'<rect id="plaisio" x="{_f(px0)}" y="{_f(py0)}" width="{_f(px1 - px0)}" height="{_f(py1 - py0)}"'
            f' fill="none" stroke="#000" stroke-width="{_f(par.pachos_plaisiou)}"/>',
            '<g id="pinakida">',
            *_pinakida(m, orofos, xarti, ypsi_txt, plaisio, par, pinakida),
            "</g>",
            '<g id="klimaka">',
            *klimaka,
            "</g>",
            "</svg>",
            "",
        ]
    )
    o = m.orofoi[i]
    stoixeia = {
        "orofos": o.onoma,
        "stathmi": round(o.z, 4) + 0.0,
        "ypsi_tomis": [round(y, 4) + 0.0 for y in k.ypsi],
        "xarti": xarti,
        "prosanatolismos": "orthios" if h > w else "orizontios",
        "diastaseis_mm": [w, h],
        "grafiki_klimaka": {**kl_st, "thesi": "dipla_stin_pinakida" if dipla else "pano_apo_pinakida"},
        "sxedio_mm": [round(platos, 1), round(ypsos, 1)],
        "plithos": dict(sorted(k.plithos.items())),
    }
    return svg, stoixeia


def onoma_fyllou(onoma_dxf: str, klimaka: int, xarti: str) -> str:
    """`A-FPnn_<ifc>_1-100_A3.svg`: μόνο λατινικά (κανόνας e-Άδειες και του C:)."""
    onoma = f"{Path(onoma_dxf).stem}_1-{klimaka}_{xarti}.svg"
    if not re.fullmatch(r"[A-Za-z0-9._-]+", onoma):
        raise ValueError(f"το όνομα αρχείου δεν είναι μόνο λατινικά: {onoma}")
    return onoma


def exagage(
    ifc: Path,
    fakelos: Path,
    orofos: str,
    par: Parametroi | None = None,
    pinakida: Pinakida | None = None,
    ypsi: tuple[float, ...] = sxedio.YPSI_TOMIS,
    nimata: int | None = None,
    force: bool = False,
    montelo: Montelo | None = None,
) -> Apotelesma:
    """Γράφει το φύλλο SVG του ορόφου και το `fyllo.json` στο `fakelos`. Υπάρχοντα αρχεία μόνο με `force`."""
    ifc, fakelos = Path(ifc), Path(fakelos)
    par = par if par is not None else Parametroi()
    pinakida = pinakida if pinakida is not None else Pinakida()
    m = montelo if montelo is not None else diavase(ifc, nimata=nimata)
    svg, st = fyllo_svg(m, orofos, par, pinakida, ypsi)
    i = [o.onoma for o in m.orofoi].index(orofos)
    onoma = onoma_fyllou(onoma_arxeiou(m.orofoi[i], ifc), par.klimaka, st["xarti"])
    exodoi = [fakelos / onoma, fakelos / ARXEIO_ANAFORAS]
    for p in exodoi:
        if p.exists() and p.resolve() == ifc.resolve():
            raise ValueError(f"η έξοδος θα έγραφε πάνω στην είσοδο: {p}")
    ypar = [p for p in exodoi if p.exists()]
    if ypar and not force:
        raise ValueError(f"υπάρχει ήδη: {ypar[0]} (χρειάζεται --force)")
    dedomena = svg.encode("utf-8")
    mb = len(dedomena) / 1_000_000
    if mb > par.megisto_mb:
        raise ValueError(f"το φύλλο είναι {mb:.1f} MB, πάνω από το όριο {par.megisto_mb:g} MB (e-Άδειες)")
    pachi = sorted(
        {pachos(x, par) for x in katopsi_dxf.STROSEIS}
        | {par.pachos_plaisiou, par.pachos_pinakidas, par.pachos_klimakas}
    )
    ektos = [p for p in pachi if not _stin_seira(p)]
    if ektos:
        raise ValueError(f"πάχη εκτός της σειράς ISO 128-20: {ektos}")
    fakelos.mkdir(parents=True, exist_ok=True)
    (fakelos / onoma).write_bytes(dedomena)
    anafora: dict[str, Any] = {
        "ekdosi": EKDOSI,
        "ifc": {"arxeio": ifc.name, "sha256": m.sha256},
        "fyllo": {"arxeio": onoma, "sha256": hashlib.sha256(dedomena).hexdigest(), "megethos_mb": round(mb, 3)},
        "klimaka": f"1:{par.klimaka}",
        **st,
        "elegxoi": {"latinika_onomata": True, "megethos_ok": True, "xarti_iso_216": True, "pachi_iso_128": pachi},
        "parametroi": asdict(par),
        "piges": PIGES,
    }
    q = fakelos / ARXEIO_ANAFORAS
    q.write_text(json.dumps(anafora, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return Apotelesma(anafora, fakelos / onoma)
