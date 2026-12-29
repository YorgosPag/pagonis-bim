"""Κοινή αποθήκη αποτελεσμάτων (ADR-0035): ο γρήγορος έλεγχος δίνει ό,τι και ο πλήρης. Μόνο συνθετικά δεδομένα."""

from __future__ import annotations

import dataclasses
import json
import sqlite3
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from pagonis_bim.apotelesmata import PINAKAS, Apotelesmata, Geitones, apotypoma
from pagonis_bim.epikalypseis.pyli import ARXEIO_PYLIS_MD, Montelo, diavase_kanones, grapse_pyli, pyli
from pagonis_bim.epikalypseis.synexeia import ELEGXOS, PISO_AGNOSTO, PISO_THERMAINOMENOS, vres
from test_synexeia_opsis import APAITISI, TOIXOI, _imiypaithrios, _kan, _montelo, _xoros

GYMNES = {"toixoi": TOIXOI, "apaitisi": APAITISI}


def test_apotypoma_ksexorizei_eidos_kai_oria() -> None:
    a = np.zeros((2, 3))
    ola = [("ab", "c"), ("a", "bc"), (1,), (1.0,), ("1",), (b"1",), (True,), (None,), (("a",), "b"), ("a", "b"), (a,)]
    ola += [(a.reshape(3, 2),), (a.astype(np.int64),), (0.0,), (-0.0,)]
    assert len({apotypoma(*x) for x in ola}) == len(ola)
    with pytest.raises(TypeError):
        apotypoma({1})


def test_apothiki_etoima_xalasmena_kai_alli_ekdosi(tmp_path: Path) -> None:
    p = tmp_path / "a.sqlite"
    kliseis: list[int] = []

    def f(x: int) -> list[Any]:
        kliseis.append(x)
        return [x, 0.1 + 0.2, "ά", None]

    for ekdosi, etoima in (("1", 0), ("1", 1), ("2", 0)):
        with Apotelesmata(p, "a", ekdosi) as a:
            assert a.pare(("k",), f, 7) == [7, 0.1 + 0.2, "ά", None]
            assert (a.m.etoima, a.m.nea, a.m.sfalma) == (etoima, 1 - etoima, None)
    with Apotelesmata(p, "b", "2") as b:  # άλλος έλεγχος, ίδιο κλειδί
        b.pare(("k",), f, 8)
        assert b.m.nea == 1
    assert kliseis == [7, 7, 8]
    db = sqlite3.connect(p)
    assert db.execute(f"SELECT count(*) FROM {PINAKAS}").fetchone() == (2,)  # τα παλιά της έκδοσης 1 έφυγαν
    db.execute(f"UPDATE {PINAKAS} SET timi = '[]'")
    db.commit()
    db.close()
    with Apotelesmata(p, "a", "2") as a:
        assert a.pare(("k",), f, 9)[0] == 9  # το άθροισμα δεν βγαίνει: υπολογίζεται ξανά


def test_kseni_vasi_den_allazei(tmp_path: Path) -> None:
    p = tmp_path / "kseni.sqlite"
    db = sqlite3.connect(p)
    db.execute("CREATE TABLE alla (x)")
    db.commit()
    db.close()
    prin = p.read_bytes()
    with Apotelesmata(p, "a", "1") as a:
        assert a.pare(("k",), lambda: 1) == 1
        assert a.m.sfalma and "δεν είναι αποθήκη" in a.m.sfalma
    assert p.read_bytes() == prin and [x.name for x in tmp_path.iterdir()] == ["kseni.sqlite"]


def test_geitones_se_strameni_zoni() -> None:
    def kyvos(x: float, y: float, eidos: str = "") -> Any:
        v = np.array([[x + i, y + j, k] for i in (0, 0.1) for j in (0, 0.1) for k in (0, 1)], dtype=np.float64)
        return v, np.array([[0, 1, 2]]), (eidos,)

    n = np.array([np.cos(0.6), np.sin(0.6)])
    konta, makria = kyvos(*(2 * n)), kyvos(*(5 * n))
    zoni = [("", (1.0, 3.0, -0.5, 0.5, 0.0, 1.0))]
    k = Geitones([konta, makria]).se(n, zoni)
    assert k and k == Geitones([konta]).se(n, zoni) == Geitones([konta, kyvos(*(6 * n))]).se(n, zoni)
    assert k != Geitones([konta, kyvos(*(2.5 * n))]).se(n, zoni)
    assert k != Geitones([kyvos(*(2 * n), "άλλο")]).se(n, zoni)
    assert Geitones([]).se(n, zoni) == b""
    omades = {"a": np.array([False, True])}
    assert Geitones([konta, makria], omades).se(n, [("a", zoni[0][1])]) == b""


def _allages(m: Montelo, xoroi: list[Any]) -> list[tuple[str, dict[str, Any], list[Any]]]:
    """Κάθε στοιχείο και κάθε χώρος με μία αλλαγή τη φορά: θέση, ύψος, λείπει, ιδιότητες."""
    r = []
    for g, s in m.st.items():
        onoma = m.stoixeia[g].Name
        for d in ((0.06, -0.06, 0), (0, 0.8, -0.5)):
            r.append((f"{onoma} {d}", m.st | {g: dataclasses.replace(s, v=s.v + np.array(d))}, xoroi))
        r.append((f"{onoma} λείπει", {k: v for k, v in m.st.items() if k != g}, xoroi))
    for i, x in enumerate(xoroi):
        nea = [
            dataclasses.replace(x, v=x.v + np.array([0.3, 0.3, 0])),
            dataclasses.replace(x, ekso=not x.ekso),
            dataclasses.replace(x, thermansi=PISO_AGNOSTO if x.thermansi == PISO_THERMAINOMENOS else "αποθήκη"),
            dataclasses.replace(x, onoma="A"),
        ]
        r += [(f"χώρος {x.onoma} {j}", m.st, [*xoroi[:i], y, *xoroi[i + 1 :]]) for j, y in enumerate(nea)]
        r.append((f"χώρος {x.onoma} λείπει", m.st, [*xoroi[:i], *xoroi[i + 1 :]]))
    return r


def test_grigoros_idios_me_ton_pliri_se_kathe_allagi(tmp_path: Path) -> None:
    ifc = _imiypaithrios(
        tmp_path / "a.ifc",
        epipleon=[
            ("IfcWall", "TOYVLO_PANO", (98, 0, 3.3, 99, 0.2, 6)),  # γυμνός, χωρίς χώρο μπροστά
            # πίσω του ο μεγάλος χώρος, και πίσω από το χώρισμα ο μικρός: ποιος μετρά το κρίνει το χώρισμα
            ("IfcWall", "TOYVLO_XORISMA", (98, 0.27, 3.3, 99, 0.33, 6)),
            ("IfcWall", "APENANTI", (98, -6.5, 0, 99.5, -6.3, 7)),  # κλείνει τη θέα από μακριά
            ("IfcWall", "FRAGMA", (99.9, -1.2, 0, 103.1, -1, 3)),  # κλείνει τον ημιυπαίθριο: η παρειά δεν βγάζει έξω
            ("IfcWall", "SKEPASTRO", (99.5, 0, 3, 103.5, 2, 3.2)),
        ],
        plaino=0.05,
    )
    _xoros(
        _xoros(ifc, "APOTHIKI", "INTERNAL", (97, 0.2, 3.3, 99, 3, 6)),
        "DOMATIO_X",
        "INTERNAL",
        (98, 0.34, 3.3, 99, 1, 6),
    )
    kan = diavase_kanones(_kan(tmp_path / "k.json", gymnes=GYMNES)).synexeia
    assert kan is not None and kan.gymnes is not None and kan.gymnes.apaitisi is not None
    m = Montelo(ifc, None, 1)
    m.fortose(m.stoixeia)
    xoroi = m.xoroi(kan)
    vasi = vres(m.st, m.layers, kan, xoroi)
    # η θέα μετριέται μόνο από όσα είναι στο κλειδί: ο απέναντι τοίχος, στα 6,3 μ., πρέπει να είναι μέσα
    onoma = {str(e.Name): g for g, e in m.stoixeia.items()}

    def amfivoles(k: list[Any]) -> list[bool]:
        return [x.amfivolo for x in k if x.gid == onoma["TOYVLO_PANO"] and x.moires == 270]

    xoris = {g: x for g, x in m.st.items() if g != onoma["APENANTI"]}
    assert (amfivoles(vasi), amfivoles(vres(xoris, m.layers, kan, xoroi))) == ([True], [False])
    # το ίδιο στα πλάγια: με το φράγμα η στενή όψη της κολόνας δεν είναι παρειά ανοίγματος, και θέλει 10 εκ.
    xoris = {g: x for g, x in m.st.items() if g != onoma["FRAGMA"]}
    lepta = [
        [x.elaxisto for x in k if x.gid == onoma["KOL_A"] and x.moires == 0]
        for k in (vasi, vres(xoris, m.layers, kan, xoroi))
    ]
    assert lepta == [[0.1], []]
    with Apotelesmata(tmp_path / "r.sqlite", ELEGXOS, "1") as a:
        assert vres(m.st, m.layers, kan, xoroi, a) == vasi
        nea = a.m.nea
        assert vres(m.st, m.layers, kan, xoroi, a) == vasi
        assert a.m.nea == nea  # δεύτερη φορά δεν μετρά τίποτα
    allaxan = etoima = 0
    for ti, st, x in _allages(m, xoroi):
        pliris = vres(st, m.layers, kan, x)
        # κάθε αλλαγή ξεκινά από την αποθήκη του αρχικού μοντέλου, αλλιώς η μία θα κάλυπτε την άλλη
        antigrafo = tmp_path / "t.sqlite"
        antigrafo.write_bytes((tmp_path / "r.sqlite").read_bytes())
        with Apotelesmata(antigrafo, ELEGXOS, "1") as a:
            assert vres(st, m.layers, kan, x, a) == pliris, ti
            assert a.m.sfalma is None
            etoima += a.m.etoima
        allaxan += pliris != vasi
    assert allaxan > 40 and etoima > 0
    # οι κανόνες: κάθε αριθμός που αλλάζει το αποτέλεσμα είναι στο κλειδί
    allaxan = 0
    for pou, onoma, epi in [
        *(("oria", f.name, e) for f in dataclasses.fields(kan.oria) for e in (0.5, 1.5)),
        *(("ap", f.name, e) for f in dataclasses.fields(kan.gymnes.apaitisi) if f.name[-2:] == "_m" for e in (0.6, 3)),
    ]:
        if pou == "oria":
            k = dataclasses.replace(kan, oria=dataclasses.replace(kan.oria, **{onoma: getattr(kan.oria, onoma) * epi}))
        else:
            ap = dataclasses.replace(kan.gymnes.apaitisi, **{onoma: getattr(kan.gymnes.apaitisi, onoma) * epi})
            k = dataclasses.replace(kan, gymnes=dataclasses.replace(kan.gymnes, apaitisi=ap))
        pliris = vres(m.st, m.layers, k, xoroi)
        antigrafo.write_bytes((tmp_path / "r.sqlite").read_bytes())
        with Apotelesmata(antigrafo, ELEGXOS, "1") as a:
            assert vres(m.st, m.layers, k, xoroi, a) == pliris, onoma
        allaxan += pliris != vasi
    assert allaxan > 5


def test_i_pyli_grafei_oti_itan_grigori(tmp_path: Path) -> None:
    k = _kan(tmp_path / "k.json", gymnes=GYMNES)
    ena, dyo = _montelo(tmp_path / "1.ifc"), _montelo(tmp_path / "2.ifc", psila=5.0)
    p = tmp_path / "ola.sqlite"  # πλέγματα και αποτελέσματα στο ίδιο αρχείο

    def trexe(ifc: Path, apotelesmata: Path | None) -> Any:
        return pyli(ifc, "episimi", kanones=k, nimata=1, apothiki=p, apotelesmata=apotelesmata)

    trexe(ena, p)
    for ifc in (ena, dyo):
        grigora, pliris = trexe(ifc, p), trexe(ifc, None)
        x = grigora.dedomena.pop("apotelesmata")
        assert x["etoima"] and not x["sfalma"] and (x["nea"] == 0) is (ifc == ena)
        assert pliris.dedomena.pop("apotelesmata") is None
        assert json.dumps(grigora.dedomena) == json.dumps(pliris.dedomena)
    grapse_pyli(trexe(ena, p), tmp_path / "g")
    assert "**Γρήγορος έλεγχος:**" in (tmp_path / "g" / ARXEIO_PYLIS_MD).read_text(encoding="utf-8")
