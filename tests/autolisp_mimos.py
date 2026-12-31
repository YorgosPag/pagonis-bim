"""Μικρός μιμητής AutoLISP για τα σενάρια δοκιμής: τρέχει τις γραμμές LISP ενός `.scr` με ψεύτικο AutoCAD.

Δεν αποδεικνύει ότι το σενάριο δουλεύει στο AutoCAD. Πιάνει ό,τι δεν χρειάζεται AutoCAD για να φανεί: συνάρτηση που δεν
υπάρχει, λάθος ορίσματα, βρόχο που δεν τελειώνει, αποτυχία που δεν σταματά το σενάριο. Το `CMDACTIVE` έχει πάντα το 4
(«τρέχει script»), όπως στην τεκμηρίωση της Autodesk."""

from __future__ import annotations

import re
from typing import Any

_LEKSI = re.compile(r"""\s*(?:;[^\n]*|('|\(|\)|"(?:\\.|[^"\\])*"|[^\s()'"]+))""")


class Sym(str):
    __slots__ = ()


class LispLathos(Exception):
    pass


class Ekleise(Exception):
    """Το QUIT έκλεισε το πρόγραμμα."""


class Atermono(AssertionError):
    pass


def diavase(t: str) -> list[Any]:
    s: list[list[Any]] = [[]]
    quotes: list[int] = [0]

    def vale(x: Any) -> None:
        for _ in range(quotes[-1]):
            x = [Sym("quote"), x]
        quotes[-1] = 0
        s[-1].append(x)

    for m in _LEKSI.finditer(t):
        k = m.group(1)
        if k is None:
            continue
        if k == "'":
            quotes[-1] += 1
        elif k == "(":
            s.append([])
            quotes.append(0)
        elif k == ")":
            x = s.pop()
            quotes.pop()
            vale((x[0], x[2]) if len(x) == 3 and x[1] == "." else x)
        elif k[0] == '"':
            vale(k[1:-1].replace("\\n", "\n").replace("\\\\", "\\"))
        else:
            try:
                vale(int(k) if re.fullmatch(r"[-+]?\d+", k) else float(k))
            except ValueError:
                vale(Sym(k.lower()))
    if len(s) != 1:
        raise LispLathos("ανοιχτή παρένθεση")
    return s[0]


class Mimos:
    """`enter`: πόσα Enter θέλει ακόμη κάθε εντολή αφού πάρει τα ορίσματά της. `kolla`: εντολή που δεν τελειώνει ποτέ.
    `xanei`: εντολή που δεν βγάζει τίποτα. `kleinei`: αν το QUIT κλείνει πράγματι το πρόγραμμα."""

    ORIO = 20_000

    def __init__(self, *, enter: int = 0, kolla: str = "", xanei: str = "", kleinei: bool = True) -> None:
        self.enter, self.kolla, self.xanei, self.kleinei = enter, kolla, xanei, kleinei
        self.log, self.vimata, self.anoixti, self.menoun = "", 0, "", 0
        self.entoles: list[list[Any]] = []
        self.arxeia: set[str] = set()
        self.ontotites: list[dict[str, Any]] = []
        self.block: list[dict[str, Any]] = []
        for t in ("LWPOLYLINE", "INSERT", "MESH"):
            self.nea(t)
        self.g: dict[str, Any] = {"t": True, "nil": None}

    def nea(self, typos: str) -> dict[str, Any]:
        e = {"typos": typos, "h": f"{len(self.ontotites) + 16:X}", "zei": True}
        self.ontotites.append(e)
        return e

    # --- AutoCAD ---
    def command(self, *a: Any) -> None:
        self.entoles.append(list(a))
        if not a:
            self.anoixti = ""
            return
        if a == ("",):
            if self.anoixti and self.anoixti != self.kolla:
                self.menoun -= 1
                if self.menoun <= 0:
                    self.anoixti = ""
            return
        if self.anoixti:
            return
        onoma = str(a[0]).lstrip("_.-").upper()
        self.anoixti, self.menoun = (onoma, self.enter) if self.enter or onoma == self.kolla else ("", 0)
        if onoma == "QUIT" and self.kleinei:
            raise Ekleise
        if onoma in (self.xanei, self.kolla):
            return
        if onoma == "COPY":
            self.nea(a[1]["typos"])
        elif onoma == "EXPLODE":
            a[1]["zei"] = False
            meri = [e["typos"] for e in self.block] if a[1].get("wblock") else ["LINE", "LINE"]
            for t in meri:
                self.nea(t)
        elif onoma == "WBLOCK":
            self.arxeia.add(a[1])
            self.block = [dict(e, h=f"B{i}") for i, e in enumerate(a[5])]
        elif onoma == "INSERT":
            self.nea("INSERT")["wblock"] = True

    def _entnext(self, e: dict[str, Any]) -> Any:
        s = self.block if any(e is x for x in self.block) else self.ontotites
        i = next(i for i, x in enumerate(s) if x is e)
        return next((x for x in s[i + 1 :] if x["zei"]), None)

    def _princ(self, *a: Any) -> Any:
        if a:
            self.log += str(a[0])
        return a[0] if a else None

    def _ssget(self, _x: str, f: list[Any]) -> Any:
        r = [e for e in self.ontotites if e["zei"] and e["typos"] == f[0][1]]
        return r or None

    def _ssadd(self, *a: Any) -> Any:
        if a:
            a[1].append(a[0])
            return a[1]
        return []

    def _exit(self) -> None:
        raise LispLathos("quit / exit abort")

    def _apply(self, f: Any, a: Any) -> Any:
        try:
            return self.kalese(f, list(a or []))
        except LispLathos as e:
            return e

    def _delete(self, p: str) -> Any:
        ypirxe = p in self.arxeia
        self.arxeia.discard(p)
        return ypirxe or None

    def _entget(self, e: dict[str, Any]) -> Any:
        return [(0, e["typos"]), (5, e["h"])]

    def _strcat(self, *a: Any) -> str:
        if not all(type(x) is str for x in a):
            raise LispLathos("bad argument type: stringp")
        return "".join(a)

    def ensomatomenes(self) -> dict[str, Any]:
        zei = lambda: next((e for e in reversed(self.ontotites) if e["zei"]), None)  # noqa: E731
        return {
            "command": self.command,
            "getvar": lambda _: 4 | bool(self.anoixti),
            "princ": self._princ,
            "strcat": self._strcat,
            "itoa": str,
            "list": lambda *a: list(a) or None,
            "cons": lambda a, b: (a, b),
            "car": lambda x: x[0] if x else None,
            "cdr": lambda x: x[1] if x else None,
            "assoc": lambda k, x: next((p for p in x if p[0] == k), None),
            "null": lambda x: x is None or None,
            "not": lambda x: x is None or None,
            "equal": lambda a, b: a is b or None,
            "/=": lambda a, b: a != b or None,
            "logand": lambda a, b: a & b,
            "logior": lambda a, b: a | b,
            "~": lambda a: ~a,
            "entlast": zei,
            "entget": self._entget,
            "entnext": self._entnext,
            "ssget": self._ssget,
            "ssname": lambda s, i: s[i],
            "ssadd": self._ssadd,
            "findfile": lambda p: p if p in self.arxeia else None,
            "vl-file-delete": self._delete,
            "vl-remove": lambda x, y: [e for e in y if e is not x] or None,
            "mapcar": lambda f, x: [self.kalese(f, [e]) for e in x],
            "tblsearch": lambda _, n: [(2, n), (-2, self.block[0])] if self.block else None,
            "exit": self._exit,
            "vl-catch-all-apply": self._apply,
            "vl-catch-all-error-p": lambda r: isinstance(r, LispLathos) or None,
            "vl-catch-all-error-message": str,
        }

    # --- LISP ---
    def kalese(self, f: Any, a: list[Any]) -> Any:
        if isinstance(f, Sym):
            f = self.g.get(f) or self.ensomatomenes().get(f)
        if isinstance(f, tuple):
            params, soma = f
            i = params.index("/") if "/" in params else len(params)
            if i != len(a):
                raise LispLathos("too few / too many arguments")
            topika = params[:i] + params[i + 1 :]
            palia = {k: self.g.get(k) for k in topika}
            self.g |= dict(zip(params[:i], a, strict=True)) | dict.fromkeys(params[i + 1 :])
            try:
                return self.seira(soma)
            finally:
                self.g |= palia
        if f is None:
            raise LispLathos("no function definition")
        return f(*a)

    def seira(self, x: list[Any]) -> Any:
        r = None
        for e in x:
            r = self.timi(e)
        return r

    def timi(self, x: Any) -> Any:
        self.vimata += 1
        if self.vimata > self.ORIO:
            raise Atermono("το σενάριο δεν τελειώνει")
        if isinstance(x, Sym):
            return self.g.get(x)
        if not isinstance(x, list):
            return x
        if not x:
            return None
        f, *a = x
        if f == "quote":
            return a[0]
        if f == "setq":
            r = None
            for k, v in zip(a[::2], a[1::2], strict=True):
                r = self.g[k] = self.timi(v)
            return r
        if f == "defun":
            self.g[a[0]] = ([str(p) for p in a[1]], a[2:])
            return a[0]
        if f == "if":
            return self.timi(a[1]) if self.timi(a[0]) is not None else self.seira(a[2:3])
        if f == "progn":
            return self.seira(a)
        if f == "and":
            return all(self.timi(e) is not None for e in a) or None
        if f == "or":
            return any(self.timi(e) is not None for e in a) or None
        if f == "while":
            while self.timi(a[0]) is not None:
                self.seira(a[1:])
            return None
        if f == "repeat":
            for _ in range(self.timi(a[0])):
                self.seira(a[1:])
            return None
        if f == "foreach":
            for e in self.timi(a[1]) or []:
                self.g[a[0]] = e
                self.seira(a[2:])
            return None
        return self.kalese(f, [self.timi(e) for e in a])

    def trexe(self, senario: str) -> str:
        """Κάθε γραμμή LISP χωριστά, όπως το script: λάθος σε μία δεν σταματά τις επόμενες. Επιστρέφει το ημερολόγιο."""
        try:
            for g in senario.splitlines():
                if g.startswith("("):
                    try:
                        self.seira(diavase(g))
                    except LispLathos as e:
                        self.log += f"\n; error: {e}\n"
                elif not g.startswith(";"):
                    self.log += f"\nCommand: {g}\n"
        except Ekleise:
            self.log += "\nQUIT\n"
        return self.log
