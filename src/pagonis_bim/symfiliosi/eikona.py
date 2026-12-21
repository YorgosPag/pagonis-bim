"""Εικόνες επικάλυψης ανά όροφο (PNG) χωρίς εξωτερική βιβλιοθήκη γραφικών: DWG μαύρο, μοντέλο κόκκινο, κωδικοί.

Απλή ψηφιοποίηση (raster): γέμισμα πολυγώνων με σαρωτικές γραμμές (κανόνας άρτιου–περιττού), γραμμές με δειγματοληψία,
αριθμοί με γραμματοσειρά 3×5, εγγραφή PNG με zlib + struct (ντετερμινιστικά bytes).
"""

from __future__ import annotations

import math
import struct
import zlib
from collections.abc import Iterable
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from .geometria import kommatia

MEGISTO = 2000
PERITHORIO = 20

MAVRO = (0, 0, 0)
GKRI = (170, 170, 170)
KOKKINO = (220, 0, 0)
ROZ = (255, 170, 170)
MPLE = (0, 70, 200)
LEYKO = (255, 255, 255)

_GRAMMATA = {
    "0": ("111", "101", "101", "101", "111"),
    "1": ("010", "110", "010", "010", "111"),
    "2": ("111", "001", "111", "100", "111"),
    "3": ("111", "001", "111", "001", "111"),
    "4": ("101", "101", "111", "001", "001"),
    "5": ("111", "100", "111", "001", "111"),
    "6": ("111", "100", "111", "101", "111"),
    "7": ("111", "001", "010", "010", "010"),
    "8": ("111", "101", "111", "101", "111"),
    "9": ("111", "101", "111", "001", "111"),
    "-": ("000", "000", "111", "000", "000"),
}


class Kamvas:
    """Εικόνα RGB με μετασχηματισμό από μέτρα σε εικονοστοιχεία (ο άξονας y προς τα πάνω)."""

    def __init__(self, oria: tuple[float, float, float, float], megisto: int = MEGISTO) -> None:
        minx, miny, maxx, maxy = oria
        w, h = max(maxx - minx, 1e-6), max(maxy - miny, 1e-6)
        self.k = (megisto - 2 * PERITHORIO) / max(w, h)
        self.minx, self.maxy = minx, maxy
        self.W = math.ceil(w * self.k) + 2 * PERITHORIO
        self.H = math.ceil(h * self.k) + 2 * PERITHORIO
        self.img: NDArray[np.uint8] = np.full((self.H, self.W, 3), 255, dtype=np.uint8)

    def px(self, x: float, y: float) -> tuple[float, float]:
        return (x - self.minx) * self.k + PERITHORIO, (self.maxy - y) * self.k + PERITHORIO

    def _daktylioi(self, g: Any) -> list[NDArray[np.float64]]:
        res: list[NDArray[np.float64]] = []
        for q in kommatia(g):
            for r in (q.exterior, *q.interiors):
                c = np.array(r.coords, dtype=np.float64)
                res.append(np.column_stack(self.px(c[:, 0], c[:, 1])))  # type: ignore[arg-type]
        return res

    def gemise(self, g: Any, xroma: tuple[int, int, int]) -> None:
        """Γέμισμα (πολυ)πολυγώνου με τον κανόνα άρτιου–περιττού."""
        dakt = self._daktylioi(g)
        if not dakt:
            return
        akmes = np.vstack([np.column_stack([d[:-1], d[1:]]) for d in dakt if len(d) > 1])
        y0 = max(0, math.floor(akmes[:, [1, 3]].min()))
        y1 = min(self.H - 1, math.ceil(akmes[:, [1, 3]].max()))
        for yy in range(y0, y1 + 1):
            yc = yy + 0.5
            a = akmes[(akmes[:, 1] > yc) != (akmes[:, 3] > yc)]
            if not len(a):
                continue
            xs = np.sort(a[:, 0] + (yc - a[:, 1]) * (a[:, 2] - a[:, 0]) / (a[:, 3] - a[:, 1]))
            for xa, xb in zip(xs[0::2], xs[1::2], strict=False):
                ia, ib = max(0, math.ceil(xa - 0.5)), min(self.W - 1, math.floor(xb - 0.5))
                if ib >= ia:
                    self.img[yy, ia : ib + 1] = xroma

    def grammi(
        self, a: tuple[float, float], b: tuple[float, float], xroma: tuple[int, int, int], pachos: int = 1
    ) -> None:
        (xa, ya), (xb, yb) = self.px(*a), self.px(*b)
        n = max(2, int(math.hypot(xb - xa, yb - ya) * 1.5) + 1)
        xs = np.rint(np.linspace(xa, xb, n)).astype(int)
        ys = np.rint(np.linspace(ya, yb, n)).astype(int)
        for d in range(-(pachos // 2), pachos - pachos // 2):
            for xx, yy in ((xs + d, ys), (xs, ys + d)):
                ok = (xx >= 0) & (xx < self.W) & (yy >= 0) & (yy < self.H)
                self.img[yy[ok], xx[ok]] = xroma

    def perigramma(self, g: Any, xroma: tuple[int, int, int], pachos: int = 1) -> None:
        for q in kommatia(g):
            for r in (q.exterior, *q.interiors):
                c = list(r.coords)
                for a, b in pairwise(c):
                    self.grammi(a, b, xroma, pachos)

    def keimeno(self, x: float, y: float, s: str, xroma: tuple[int, int, int], klimaka: int = 3) -> None:
        """Αριθμοί (και «-») με γραμματοσειρά 3×5, με λευκό φόντο για να διαβάζονται."""
        cx, cy = self.px(x, y)
        x0 = int(cx) - (len(s) * 4 * klimaka) // 2
        y0 = int(cy) - (5 * klimaka) // 2
        x1, y1 = x0 + len(s) * 4 * klimaka, y0 + 5 * klimaka
        self.img[max(0, y0 - 1) : max(0, min(self.H, y1 + 1)), max(0, x0 - 1) : max(0, min(self.W, x1 + 1))] = LEYKO
        for i, ch in enumerate(s):
            for r, seira in enumerate(_GRAMMATA.get(ch, _GRAMMATA["-"])):
                for c, bit in enumerate(seira):
                    if bit == "1":
                        xa, ya = x0 + (i * 4 + c) * klimaka, y0 + r * klimaka
                        if xa >= 0 and xa + klimaka <= self.W and ya >= 0 and ya + klimaka <= self.H:
                            self.img[ya : ya + klimaka, xa : xa + klimaka] = xroma

    def png(self) -> bytes:
        return grapse_png(self.img)


def grapse_png(img: NDArray[np.uint8]) -> bytes:
    """PNG RGB 8-bit (χωρίς φίλτρα, zlib επίπεδο 9)."""
    h, w, _ = img.shape
    raw = b"".join(b"\x00" + img[y].tobytes() for y in range(h))

    def kommati(t: bytes, d: bytes) -> bytes:
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    return (
        b"\x89PNG\r\n\x1a\n"
        + kommati(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
        + kommati(b"IDAT", zlib.compress(raw, 9))
        + kommati(b"IEND", b"")
    )


def epikalypsi(
    DW: Any,
    MW: Any,
    grammes_dwg: Iterable[Any],
    plaka_m: Any,
    etiketes: list[tuple[str, Any]],
    oria: tuple[float, float, float, float],
    arxeio: Path,
) -> Path:
    """Εικόνα ενός ορόφου: DWG (γέμισμα γκρι, περίγραμμα μαύρο), μοντέλο (κόκκινο), κωδικοί (μπλε)."""
    k = Kamvas(oria)
    k.perigramma(plaka_m, ROZ)
    k.gemise(DW, GKRI)
    k.perigramma(DW, MAVRO)
    for g in grammes_dwg:
        c = list(g.coords)
        for a, b in pairwise(c):
            k.grammi(a, b, MAVRO)
    k.perigramma(MW, KOKKINO, 2)
    for kodikos, g in etiketes:
        if g is None or g.is_empty:
            continue
        k.perigramma(g.envelope.buffer(0.15), MPLE, 2)
        p = g.representative_point()
        k.keimeno(p.x, p.y, "".join(ch for ch in kodikos if ch.isdigit()) or "-", MPLE)
    arxeio.write_bytes(k.png())
    return arxeio
