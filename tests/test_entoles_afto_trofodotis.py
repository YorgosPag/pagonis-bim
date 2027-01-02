"""ΕΝΤ-ΑΥΤΟ-02: τροφοδότης θέματα-εντολές (Firebase) ⇒ eiserxomena, με ψεύτικο αναγνώστη (καμία κλήση δικτύου)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from pagonis_bim.entoles_afto import ergatis, trofodotis
from pagonis_bim.entoles_afto.trofodotis import aitimata_metakinisis, taxinomisi, trofodosia
from pagonis_bim.entoles_koina import bcf

G1, G2, G3 = "1aBcDeFgH1234567890123", "2aBcDeF$H1234567890123", "0Ab_cdEfGhIjKlMnOpQrSt"
ERGO = f"/themata/{ergatis.parametroi()['trofodotis_ergo']}"  # το έργο της σελίδας, από τις παραμέτρους


def _thema3d(guid: str, entoli: dict[str, Any] | None, typos: str = "Διαγραφή", katastasi: str = "Ανοιχτό") -> str:
    d: dict[str, Any] = {
        "v": 1,
        "thema": {
            "v": 1,
            "guid": guid,
            "typos": typos,
            "katastasi": katastasi,
            "titlos": f"Θέμα {guid[:4]}",
            "perigrafi": "να φύγει",
            "syggrafeas": "Georgios Pagonis",
            "stoixeia": [G1],
        },
        "opseis": [],
    }
    if entoli is not None:
        d["entoli"] = entoli
    return json.dumps(d, ensure_ascii=False)


def _diag(*guids: str) -> dict[str, Any]:
    return {"entoli": "diagrafi", "guid": guids[0], "guids": list(guids), "klasi": "IfcWall", "onoma": "Τοίχος"}


def _metak(*guids: str, epiv: bool = False) -> dict[str, Any]:
    e: dict[str, Any] = {**_diag(*guids), "entoli": "metakinisi", "metatopisi": {"dx": 0.5, "dy": 0, "dz": -0.1}}
    if epiv:
        e["epivevaiothike"] = True
    return e


class Vasi:
    """Ψεύτικη βάση: {guid: {"json": …, "katastasi": …}}· μετρά τις αναγνώσεις."""

    def __init__(self, themata: dict[str, dict[str, Any]]) -> None:
        self.themata = themata
        self.kliseis: list[tuple[str, bool]] = []

    def __call__(self, diadromi: str, mono_kleidia: bool = False) -> Any:
        self.kliseis.append((diadromi, mono_kleidia))
        if diadromi == ERGO:
            assert mono_kleidia, "η λίστα διαβάζεται μόνο με --shallow"
            return {k: True for k in self.themata}
        assert diadromi.startswith(ERGO + "/") and not mono_kleidia
        guid, pedio = diadromi[len(ERGO) + 1 :].split("/")
        assert pedio in ("json", "katastasi"), "ποτέ ανάγνωση του stigmiotypo / ολόκληρης εγγραφής"
        return self.themata[guid].get(pedio)


def _ora() -> str:
    return "2026-12-23T18:00:00+02:00"


@pytest.fixture
def riza(tmp_path: Path) -> Path:
    return tmp_path / "afto"


T_D = "aaaaaaaa-0000-4000-8000-000000000001"
T_M = "aaaaaaaa-0000-4000-8000-000000000002"
T_X = "aaaaaaaa-0000-4000-8000-000000000003"


def test_diagrafi_grafetai_bcf_pou_diavazei_o_worker(riza: Path) -> None:
    v = Vasi({T_D: {"json": _thema3d(T_D, _diag(G1, G2)), "katastasi": "Ανοιχτό"}})
    out = trofodosia(riza, v, _ora)
    assert out == [f"{T_D}: eisagogi (diagrafi)"]
    p = riza / "eiserxomena" / f"{T_D}.bcfzip"
    assert not (riza / "eiserxomena" / f"{T_D}.json").exists()
    th = bcf.diavase(p)
    assert [(t.guid, t.tipos, t.katastasi) for t in th] == [(T_D, "Διαγραφή", "Ανοιχτό")]
    assert th[0].guids_stoixeion == [G1, G2]
    assert "Τοίχος" in th[0].perigrafi
    # ο worker το βλέπει ως είσοδο διαγραφής
    (e,) = ergatis.eisodoi(ergatis.Riza(riza))
    assert e.id == T_D and ergatis._eidos(e, th) == "diagrafi"
    assert (
        json.loads((riza / "trofodotis.json").read_text(encoding="utf-8"))["themata"][T_D]["apotelesma"] == "eisagogi"
    )
    assert any(
        json.loads(g)["gegonos"] == "trofodosia" for g in (riza / "istoriko.jsonl").read_text("utf-8").splitlines()
    )


def test_metakinisi_grafei_kai_aitimata(riza: Path) -> None:
    v = Vasi({T_M: {"json": _thema3d(T_M, _metak(G1, G3, epiv=True), typos="Μετακίνηση"), "katastasi": None}})
    trofodosia(riza, v, _ora)
    a = json.loads((riza / "eiserxomena" / f"{T_M}.json").read_text(encoding="utf-8"))
    assert [x["guid"] for x in a] == [G1, G3]
    assert a[0] == {
        "entoli": "metakinisi",
        "guid": G1,
        "parametroi": {"dx": 0.5, "dy": 0.0, "dz": -0.1, "epivevaiothike": True, "epivevaiosi": True},
        "themaId": T_M,
    }
    (e,) = ergatis.eisodoi(ergatis.Riza(riza))
    assert e.aitimata is not None and ergatis._eidos(e, bcf.diavase(e.bcf)) == "metakinisi"


def test_idempoteia_kai_mia_anagnosi_ana_thema(riza: Path) -> None:
    v = Vasi(
        {
            T_D: {"json": _thema3d(T_D, _diag(G1)), "katastasi": "Ανοιχτό"},
            T_X: {"json": _thema3d(T_X, None, typos="Θέμα μοντέλου")},
        }
    )
    trofodosia(riza, v, _ora)
    n = len(v.kliseis)
    (riza / "eiserxomena" / f"{T_D}.bcfzip").unlink()  # ο worker το πήρε (ή χάθηκε): ποτέ ξανά
    assert trofodosia(riza, v, _ora) == []
    assert v.kliseis[n:] == [(ERGO, True)]  # μόνο η λίστα· κανένα θέμα δεν ξαναδιαβάζεται
    assert json.loads((riza / "trofodotis.json").read_text("utf-8"))["themata"][T_X]["apotelesma"] == "oxi_entoli"


def test_xameno_vivlio_den_xanagrafei_eisodo(riza: Path) -> None:
    (riza / "epexergasmena").mkdir(parents=True)
    (riza / "epexergasmena" / f"{T_D}_1.bcfzip").write_bytes(b"x")
    v = Vasi({T_D: {"json": _thema3d(T_D, _diag(G1)), "katastasi": "Ανοιχτό"}})
    assert trofodosia(riza, v, _ora) == [f"{T_D}: eisagogi (υπήρχε ήδη είσοδος)"]
    assert not (riza / "eiserxomena").exists()
    assert v.kliseis == [(ERGO, True)]


def test_katastasi_eggrafis_yperisxyei(riza: Path) -> None:
    v = Vasi({T_D: {"json": _thema3d(T_D, _diag(G1)), "katastasi": "Προς έλεγχο"}})
    assert trofodosia(riza, v, _ora) == [f"{T_D}: paralipsi (κατάσταση 'Προς έλεγχο')"]
    assert not (riza / "eiserxomena").exists()


def test_orio_gyrou_kai_sfalma_xanadokimazetai(riza: Path) -> None:
    themata = {f"aaaaaaaa-0000-4000-8000-00000000001{i}": {"json": _thema3d("x", None)} for i in range(5)}
    v = Vasi(themata)
    prota = sorted(themata)[0]

    def me_sfalma(d: str, k: bool = False) -> Any:
        if d.endswith(f"{prota}/json"):
            raise OSError("δίκτυο")
        return v(d, k)

    out = trofodosia(riza, me_sfalma, _ora, orio=2)
    assert out[0] == f"✗ {prota}: δίκτυο" and out[-1] == "… 3 θέματα για τους επόμενους γύρους"
    vivlio = json.loads((riza / "trofodotis.json").read_text("utf-8"))["themata"]
    assert prota not in vivlio and len(vivlio) == 1
    trofodosia(riza, v, _ora, orio=10)
    assert len(json.loads((riza / "trofodotis.json").read_text("utf-8"))["themata"]) == 5


@pytest.mark.parametrize(
    ("thema", "katastasi", "anamenomeno"),
    [
        (_thema3d(T_D, _diag(G1)), "Ανοιχτό", ("diagrafi", "")),
        (_thema3d(T_D, _diag(G1), katastasi="Κλειστό"), None, ("paralipsi", "κατάσταση 'Κλειστό'")),
        (_thema3d(T_D, _diag(G1), typos="Μετακίνηση"), None, ("paralipsi", "τύπος θέματος 'Μετακίνηση' ≠ 'Διαγραφή'")),
        (_thema3d(T_D, _diag("όχι-guid")), None, ("paralipsi", "χωρίς έγκυρα στοιχεία (IFC GUID)")),
        (
            _thema3d(T_D, {**_metak(G1), "metatopisi": {"dx": "1"}}, typos="Μετακίνηση"),
            None,
            ("paralipsi", "μετακίνηση χωρίς αριθμητικά dx, dy, dz"),
        ),
        (_thema3d(T_D, {"entoli": "spasimo", "guids": [G1]}), None, ("paralipsi", "άγνωστη εντολή 'spasimo'")),
        (_thema3d(T_D, None), None, ("oxi_entoli", "")),
        ("όχι json", None, ("oxi_entoli", "")),
    ],
)
def test_taxinomisi(thema: str, katastasi: str | None, anamenomeno: tuple[str, str]) -> None:
    assert taxinomisi(trofodotis._json_thematos(thema), katastasi, ["Ανοιχτό"]) == anamenomeno


def test_guid_diaforetiko_apo_kleidi(riza: Path) -> None:
    v = Vasi({T_D: {"json": _thema3d(T_X, _diag(G1)), "katastasi": "Ανοιχτό"}})
    assert trofodosia(riza, v, _ora) == [f"{T_D}: paralipsi (το guid του θέματος διαφέρει από το κλειδί της εγγραφής)"]


def test_aitimata_xoris_epivevaiosi() -> None:
    a = aitimata_metakinisis(json.loads(_thema3d(T_M, _metak(G1), typos="Μετακίνηση")))
    assert a == [{"entoli": "metakinisi", "guid": G1, "parametroi": {"dx": 0.5, "dy": 0.0, "dz": -0.1}, "themaId": T_M}]


def test_firebase_anagnostis_entoli(monkeypatch: pytest.MonkeyPatch) -> None:
    klisi: list[list[str]] = []

    def run(cmd: list[str], **kw: Any) -> subprocess.CompletedProcess[bytes]:
        klisi.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, json.dumps({"a": True}).encode(), b"")

    monkeypatch.setattr(trofodotis.shutil, "which", lambda x: None)
    monkeypatch.setattr(trofodotis.subprocess, "run", run)
    anag = trofodotis.firebase_anagnostis()
    assert anag(ERGO, True) == {"a": True}
    assert klisi[0] == ["firebase", "database:get", ERGO, "--project", "pagonis-elegxoi", "--shallow"]


def test_firebase_anagnostis_sfalmata(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(trofodotis.shutil, "which", lambda x: None)
    monkeypatch.setattr(
        trofodotis.subprocess,
        "run",
        lambda cmd, **kw: subprocess.CompletedProcess(cmd, 1, b"", b"Error: not logged in"),
    )
    with pytest.raises(OSError, match="not logged in"):
        trofodotis.firebase_anagnostis()(ERGO, True)

    def argo(cmd: list[str], **kw: Any) -> None:
        raise subprocess.TimeoutExpired(cmd, 1)

    monkeypatch.setattr(trofodotis.subprocess, "run", argo)
    with pytest.raises(OSError, match="όριο χρόνου"):
        trofodotis.firebase_anagnostis()(ERGO, True)
    monkeypatch.setattr(trofodotis.subprocess, "run", lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, b"", b""))
    assert trofodotis.firebase_anagnostis()(ERGO + "/x/katastasi", False) is None


def test_cli(riza: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    from pagonis_bim.entoles import entoles_trofodotis as cli

    v = Vasi({T_D: {"json": _thema3d(T_D, _diag(G1)), "katastasi": "Ανοιχτό"}})
    monkeypatch.setattr(trofodotis, "firebase_anagnostis", lambda par=None: v)
    a = cli.parser(__import__("argparse").ArgumentParser().add_subparsers()).parse_args(["--riza", str(riza)])
    assert cli.trexe(a) == 0
    assert f"{T_D}: eisagogi (diagrafi)" in capsys.readouterr().out

    def kako(par: Any = None) -> Any:
        def f(d: str, k: bool = False) -> Any:
            raise OSError("χωρίς σύνδεση")

        return f

    monkeypatch.setattr(trofodotis, "firebase_anagnostis", kako)
    assert cli.trexe(a) == 2
    assert "χωρίς σύνδεση" in capsys.readouterr().err
