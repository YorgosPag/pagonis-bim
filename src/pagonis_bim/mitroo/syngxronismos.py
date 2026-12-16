"""Συγχρονισμός μητρώο → `_CLAUDE` (ΣΥΜΠ-03 Φάση Β, Ε4) + γραμμές ΙΣΤΟΡΙΚΟΥ / ημερολογίου από το `git log`.

Ασφάλεια (καμία σιωπηλή αντικατάσταση):
  1. το `mitroo/` πρέπει να είναι δεσμευμένο (καμία αλλαγή χωρίς commit) — η πηγή είναι πάντα μια έκδοση του Git·
  2. το ΠΑΡΑΓΟΜΕΝΟ μέρος κάθε αρχείου του `_CLAUDE` πρέπει να ισούται με την παραγωγή ΚΑΠΟΙΑΣ δεσμευμένης έκδοσης του
     μητρώου (ή του δέντρου εργασίας)· αλλιώς κάποιος το άλλαξε με το χέρι → ΣΤΟΠ με αναφορά, τίποτα δεν γράφεται·
  3. πριν από κάθε εγγραφή: αντίγραφο `scripts\\_backup\\<όνομα>_ΗΗΗΗ-ΜΜ-ΗΗ_ΩΩΛΛ.<ext>` και νέα μέτρηση md5 — αν το
     αρχείο άλλαξε από τη στιγμή που διαβάστηκε (γράφει κάποιος άλλος), ΣΤΟΠ· εγγραφή μέσω προσωρινού + os.replace.
Τα μη παραγόμενα μέρη (αριθμημένα σημεία του ΣΥΝΕΧΕΙΑ, ο κώδικας του neo_ktirio.py) μένουν ως έχουν.
"""

from __future__ import annotations

import hashlib
import io
import re
import shutil
import subprocess
import tarfile
import tempfile
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from . import apothiki, kataxorisi
from . import paragogi as pg
from .apothiki import RIZA_REPO, Mitroo

EGX = "ΕΓΧΕΙΡΙΔΙΟ_ΚΤΙΡΙΟΥ.md"
SYN = "ΣΥΝΕΧΕΙΑ_ΝΕΑ_ΣΥΝΕΔΡΙΑ.md"
MIT = "scripts/kanones_mitroo.json"
NK = "scripts/neo_ktirio.py"
ISTORIKO = "ΙΣΤΟΡΙΚΟ_CLAUDE.md"
RE_COMMIT_KANONA = re.compile(r"^kanonas\((Κ-\d{3})\): (.*)$")


DENTRO = "δέντρο εργασίας"


def periexetai(rev: str, repo: Path) -> bool:
    """Το commit `rev` είναι πρόγονος (ή ίδιο) του HEAD;"""
    r = subprocess.run(["git", "merge-base", "--is-ancestor", rev, "HEAD"], cwd=repo, capture_output=True, check=False)
    return r.returncode == 0


class SfalmaSyngxronismou(RuntimeError):
    """Χειροκίνητη αλλαγή σε παραγόμενο, αδέσμευτο μητρώο ή αρχείο που άλλαξε την ώρα της εγγραφής."""


def tmima(onoma: str, keimeno: str) -> str:
    """Το παραγόμενο μέρος ενός αρχείου του `_CLAUDE`, χωρίς σημάνσεις."""
    if onoma == EGX:
        return keimeno.removeprefix(pg.SIMANSI_MD)
    if onoma == SYN:
        return "".join(g + "\n" for g in pg.synexeia_pagioi(keimeno))
    if onoma == NK:
        return pg.nk_plan_tmima(keimeno)
    return keimeno


def tmima_mitroou(onoma: str, m: Mitroo) -> str:
    if onoma == EGX:
        return pg.egxeiridio(m, simansi=False)
    if onoma == SYN:
        return "".join(pg.synexeia_grammes(m))
    if onoma == NK:
        return "".join(pg.nk_plan_grammes(m))
    return pg.mitroo_json(m)


def paragoga(m: Mitroo, keimena: dict[str, str]) -> dict[str, str]:
    """Τα 4 αρχεία με τις σημάνσεις, πάνω στα τρέχοντα κείμενα (για ΣΥΝΕΧΕΙΑ / neo_ktirio αλλάζει μόνο το μπλοκ)."""
    return {
        EGX: pg.egxeiridio(m),
        SYN: pg.synexeia(keimena[SYN], m),
        MIT: pg.mitroo_json(m),
        NK: pg.neo_ktirio(keimena[NK], m),
    }


def git(*entoli: str, repo: Path = RIZA_REPO) -> str:
    r = subprocess.run(["git", *entoli], cwd=repo, capture_output=True, text=True, encoding="utf-8", check=False)
    if r.returncode != 0:
        raise SfalmaSyngxronismou(f"git {entoli[0]}: {r.stderr.strip()}")
    return r.stdout


def ekdoseis(fakelos: Path, repo: Path = RIZA_REPO, orio: int = 30) -> Iterator[tuple[str, Mitroo]]:
    """Το δέντρο εργασίας και μετά οι τελευταίες δεσμευμένες εκδόσεις του μητρώου (όλοι οι κλάδοι)."""
    yield DENTRO, apothiki.diavase(fakelos)
    sxetiko = fakelos.resolve().relative_to(repo.resolve()).as_posix()
    for rev in git("rev-list", "--all", "-n", str(orio), "--", sxetiko, repo=repo).split():
        arxeio = subprocess.run(["git", "archive", rev, sxetiko], cwd=repo, capture_output=True, check=True).stdout
        with tempfile.TemporaryDirectory() as tmp, tarfile.open(fileobj=io.BytesIO(arxeio)) as tar:
            tar.extractall(tmp, filter="data")
            yield rev[:7], apothiki.diavase(Path(tmp) / sxetiko)


def elegxos_xeirokiniton(keimena: dict[str, str], pigi: Iterator[tuple[str, Mitroo]]) -> dict[str, str | None]:
    """Για κάθε αρχείο: ποια έκδοση του μητρώου δίνει το σημερινό παραγόμενο μέρος (None = χειροκίνητη αλλαγή)."""
    zitoumena = {onoma: tmima(onoma, k) for onoma, k in keimena.items()}
    vrethike: dict[str, str | None] = dict.fromkeys(keimena)
    for etiketa, m in pigi:
        for onoma, t in zitoumena.items():
            if vrethike[onoma] is None and tmima_mitroou(onoma, m) == t:
                vrethike[onoma] = etiketa
        if all(vrethike.values()):
            break
    return vrethike


@dataclass
class CommitKanona:
    sha: str
    imera: str  # ΗΗΗΗ-ΜΜ-ΗΗ
    pote: str  # ΗΗ/ΜΜ/ΗΗΗΗ ΩΩ:ΛΛ
    kwdikos: str
    thema: str
    neos: bool


def commits_kanonon(fakelos: Path, rev: str = "HEAD", repo: Path = RIZA_REPO) -> list[CommitKanona]:
    """Τα commits `kanonas(Κ-xxx): …` που άγγιξαν το μητρώο, από το παλιότερο στο νεότερο."""
    sxetiko = fakelos.resolve().relative_to(repo.resolve()).as_posix()
    exodos = git(
        "log", "--reverse", "--format=%H%x1f%ad%x1f%s", "--date=format:%Y-%m-%d %H:%M", rev, "--", sxetiko, repo=repo
    )
    lista = []
    for grammi in exodos.splitlines():
        sha, imerominia, thema = grammi.split("\x1f")
        m = RE_COMMIT_KANONA.match(thema)
        if not m:
            continue
        nea = git("diff-tree", "--no-commit-id", "--name-only", "--diff-filter=A", "-r", sha, repo=repo).split()
        arxeio = f"{sxetiko}/{apothiki.onoma_arxeiou(m.group(1))}.json"
        imera, ora = imerominia.split()
        pote = datetime.strptime(imera, "%Y-%m-%d").strftime("%d/%m/%Y") + f" {ora}"
        lista.append(CommitKanona(sha, imera, pote, m.group(1), m.group(2), arxeio in nea))
    return lista


def _prosartisi(keimeno: str, eggrafes: list[str]) -> str:
    if not eggrafes:
        return keimeno
    keno = "" if keimeno.endswith("\n\n") or not keimeno else "\n" if keimeno.endswith("\n") else "\n\n"
    return keimeno + keno + "\n".join(eggrafes)


def istoriko(keimeno: str, m: Mitroo, commits: list[CommitKanona]) -> str:
    """Προσθέτει στο ΙΣΤΟΡΙΚΟ μία γραμμή ανά commit κανόνα που δεν υπάρχει ήδη (κλειδί: το σύντομο SHA)."""
    nees = []
    for c in commits:
        if c.sha[:7] in keimeno or c.kwdikos not in m.kanones:
            continue
        if c.neos:
            nees.append(kataxorisi.istoriko_grammi(m.kanones[c.kwdikos], f"commit {c.sha[:7]}"))
        else:
            nees.append(f"**{c.pote} — {c.kwdikos} (αλλαγή μέσω μητρώου):** {c.thema} · commit {c.sha[:7]}.\n")
    return _prosartisi(keimeno, nees)


def hmerologio(keimeno: str, m: Mitroo, commits: list[CommitKanona], mina: str) -> str:
    """Εγγραφή ημερολογίου για κάθε ΝΕΟ κανόνα του μήνα (ΗΗΗΗ-ΜΜ) που δεν υπάρχει ήδη."""
    for c in commits:
        if not c.neos or not c.imera.startswith(mina) or c.kwdikos not in m.kanones:
            continue
        k = m.kanones[c.kwdikos]
        if f"Νέος κανόνας: {k.dedomena['titlos']}\n" not in keimeno:
            keimeno += kataxorisi.hmerologio_eggrafi(k, keimeno, c.imera)
    return keimeno


def md5(keimeno: str) -> str:
    return hashlib.md5(keimeno.encode("utf-8")).hexdigest()  # ταυτότητα αρχείου, όχι ασφάλεια


@dataclass
class Eggrafi:
    diadromi: Path
    prin: str
    meta: str
    antigrafa: list[Path] = field(default_factory=list)


def grapse_asfalos(e: Eggrafi, backup: Path, sfragida: str) -> Path:
    """Αντίγραφο → έλεγχος ότι το αρχείο δεν άλλαξε από την ανάγνωση → εγγραφή μέσω προσωρινού (bytes)."""
    if e.diadromi.is_file():
        tora = e.diadromi.read_bytes().decode("utf-8")
        if md5(tora) != md5(e.prin):
            raise SfalmaSyngxronismou(f"{e.diadromi.name}: άλλαξε την ώρα του συγχρονισμού (γράφει κάποιος άλλος)")
        backup.mkdir(parents=True, exist_ok=True)
        antigrafo = backup / f"{e.diadromi.stem}_{sfragida}{e.diadromi.suffix}"
        if antigrafo.exists():
            raise SfalmaSyngxronismou(f"υπάρχει ήδη αντίγραφο {antigrafo.name} — ξανά σε ένα λεπτό")
        shutil.copy2(e.diadromi, antigrafo)
        e.antigrafa.append(antigrafo)
    e.diadromi.parent.mkdir(parents=True, exist_ok=True)
    proswrino = e.diadromi.with_name(e.diadromi.name + ".syngxronismos.tmp")
    proswrino.write_bytes(e.meta.encode("utf-8"))
    proswrino.replace(e.diadromi)
    return e.diadromi


def diavase_keimeno(diadromi: Path) -> str:
    return diadromi.read_bytes().decode("utf-8") if diadromi.is_file() else ""


@dataclass
class Apotelesma:
    ekdosi: str  # το commit της πηγής
    eggrafes: list[Eggrafi]
    proeleysi: dict[str, str | None]


def proetoimasia(claude: Path, fakelos: Path, apo_klado: bool = False, repo: Path | None = None) -> Apotelesma:
    """Διαβάζει, ελέγχει και υπολογίζει — δεν γράφει τίποτα. Repository = αυτό που περιέχει το μητρώο."""
    repo = repo or Path(git("rev-parse", "--show-toplevel", repo=Path(fakelos)).strip())
    sxetiko = fakelos.resolve().relative_to(repo.resolve()).as_posix()
    if git("status", "--porcelain", "--", sxetiko, repo=repo).strip():
        raise SfalmaSyngxronismou("το μητρώο έχει αλλαγές χωρίς commit — η πηγή πρέπει να είναι έκδοση του Git")
    klados = git("branch", "--show-current", repo=repo).strip()
    if klados != "main" and not apo_klado:
        raise SfalmaSyngxronismou(f"ο συγχρονισμός γίνεται από το main (τρέχων κλάδος: {klados or 'κανένας'})")
    keimena = {onoma: diavase_keimeno(claude / onoma) for onoma in (EGX, SYN, MIT, NK)}
    proeleysi = elegxos_xeirokiniton(keimena, ekdoseis(fakelos, repo))
    xeirokinita = [onoma for onoma, rev in proeleysi.items() if rev is None]
    if xeirokinita:
        raise SfalmaSyngxronismou(
            "ΣΤΟΠ — το παραγόμενο μέρος δεν βγαίνει από καμία έκδοση του μητρώου (χειροκίνητη αλλαγή;): "
            + ", ".join(xeirokinita)
        )
    ektos_head = sorted({rev for rev in proeleysi.values() if rev and rev != DENTRO and not periexetai(rev, repo)})
    if ektos_head:
        raise SfalmaSyngxronismou(
            f"ΣΤΟΠ — τα σημερινά αρχεία βγήκαν από την έκδοση {', '.join(ektos_head)}, που ΔΕΝ περιέχεται στο HEAD "
            "(π.χ. συγχρονισμός από κλάδο που δεν έγινε merge): ο συγχρονισμός θα έσβηνε αλλαγές"
        )
    m = apothiki.diavase(fakelos)
    eggrafes = [Eggrafi(claude / o, keimena[o], k) for o, k in paragoga(m, keimena).items()]
    commits = commits_kanonon(fakelos, repo=repo)
    ist = claude / ISTORIKO
    eggrafes.append(Eggrafi(ist, diavase_keimeno(ist), istoriko(diavase_keimeno(ist), m, commits)))
    for mina in sorted({c.imera[:7] for c in commits if c.neos}):
        hm = claude.parents[3] / "_ΗΜΕΡΟΛΟΓΙΟ" / f"{mina}.md"
        eggrafes.append(Eggrafi(hm, diavase_keimeno(hm), hmerologio(diavase_keimeno(hm), m, commits, mina)))
    ekdosi = git("rev-parse", "--short", "HEAD", repo=repo).strip()
    return Apotelesma(ekdosi, [e for e in eggrafes if e.prin != e.meta], proeleysi)


def efarmogi(ap: Apotelesma, claude: Path, sfragida: str | None = None) -> list[Path]:
    sfragida = sfragida or datetime.now().strftime("%Y-%m-%d_%H%M")
    return [grapse_asfalos(e, claude / "scripts" / "_backup", sfragida) for e in ap.eggrafes]
