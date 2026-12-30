"""Δήλωση κοπών σε αντίγραφο IFC (ADR-0038): μόνο φανταστικά μοντέλα."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import ifcopenshell
import pytest

from pagonis_bim.cli import main
from pagonis_bim.epikalypseis.ierarchia import grapse, ierarchia
from pagonis_bim.epikalypseis.ierarchia_ifc import _step, dilose
from test_ierarchia_feronta import PLAKA, Ktirio


@pytest.fixture
def k(tmp_path: Path) -> Ktirio:
    k = Ktirio(tmp_path)
    k.vale("PLAKA", "IfcSlab", PLAKA)
    k.vale("KOLONA", "IfcColumn", (1, 1, 0, 1.5, 1.5, 3))
    k.vale("DOKARI", "IfcBeam", (2, 1, 2.8, 5, 1.25, 3.2))  # ασυμφωνία, χάνει το μισό
    k.vale("AGNOSTO", "IfcColumn", (4, 4, 0, 4.5, 4.5, 3), typos="NOTDEFINED")
    return k


def _katataxi(k: Ktirio) -> tuple[Path, Path]:
    ifc, pyli, ergo = k.arxeia(*(k.zevgos("PLAKA", x) for x in ("KOLONA", "DOKARI", "AGNOSTO")))
    return ifc, grapse(ierarchia(ifc, pyli, ergo, nimata=1), k.tmp / "o")[0]


def _allakse(p: Path, **alla: Any) -> Path:
    p.write_text(json.dumps(json.loads(p.read_text(encoding="utf-8")) | alla), encoding="utf-8")
    return p


def test_mono_oi_kopes_me_ti_fora_tou_protypou(k: Ktirio) -> None:
    ifc, kopes = _katataxi(k)
    prin, neo = ifc.read_bytes(), k.tmp / "n" / "neo.ifc"
    assert main(["ierarchia-dilosi", str(ifc), str(neo), "--kopes", str(kopes)]) == 0
    assert ifc.read_bytes() == prin
    (r,) = ifcopenshell.open(str(neo)).by_type("IfcRelInterferesElements")
    assert (r.RelatingElement.Name, r.RelatedElement.Name, r.ImpliedOrder) == ("KOLONA", "PLAKA", True)
    assert r.Name == "ADR-0038 ιεραρχία φέροντα"
    assert "πλάκα πριν από κολόνα" in r.Description
    # τα παλιά byte μένουν όλα, οι νέες γραμμές μπαίνουν σε ένα σημείο
    meta, i = neo.read_bytes(), prin.rfind(b"ENDSEC;")
    assert meta.startswith(prin[:i]) and meta.endswith(prin[i:])
    d = json.loads((k.tmp / "n" / "neo.dilosi.json").read_text(encoding="utf-8"))
    assert d["palio"]["sha256"] == hashlib.sha256(prin).hexdigest()
    assert d["neo"]["sha256"] == hashlib.sha256(meta).hexdigest()
    assert d["palio"]["sha256"] in (k.tmp / "n" / "neo.dilosi.md").read_text(encoding="utf-8")


def test_i_pyli_dechetai_ti_dilosi_kai_afinei_ta_alla(k: Ktirio) -> None:
    def pyli(ifc: Path, onoma: str) -> dict[str, tuple[str, str]]:
        assert main(["elegxos-epikalypseon", str(ifc), str(k.tmp / onoma), "--pyli", "episimi"]) == 1
        d = json.loads((k.tmp / onoma / "pyli_epikalypseon.json").read_text(encoding="utf-8"))
        return {x["bcf_guid"]: (x["kathestos"], x["a"]["onoma"] + x["b"]["onoma"]) for x in d["evrimata"]}

    ifc, kopes = _katataxi(k)
    dilose(ifc, kopes, k.tmp / "neo.ifc")
    prin, meta = pyli(ifc, "p1"), pyli(k.tmp / "neo.ifc", "p2")
    allagi = [g for g in prin if prin[g] != meta[g]]
    assert prin.keys() == meta.keys() and len(prin) == 3
    # 20 εκ. βάθος: δεν είναι πια λάθος, μένει στις δηλωμένες αλλά βαθιές
    assert [meta[g][0] for g in allagi] == ["dilomeni_vathia"]
    assert "KOLONA" in meta[allagi[0]][1]


def test_idia_kopi_idios_kodikos(k: Ktirio) -> None:
    ifc, kopes = _katataxi(k)
    a, b = (dilose(ifc, kopes, k.tmp / x) for x in ("a1.ifc", "a2.ifc"))
    assert a["neo"]["sha256"] == b["neo"]["sha256"]


def test_pote_pano_se_yparxon(k: Ktirio) -> None:
    ifc, kopes = _katataxi(k)
    prin = ifc.read_bytes()
    assert main(["ierarchia-dilosi", str(ifc), str(ifc), "--kopes", str(kopes)]) == 2
    assert ifc.read_bytes() == prin


def test_lathos_lista_stamata_xoris_arxeio(k: Ktirio) -> None:
    ifc, kopes = _katataxi(k)
    d, neo = json.loads(kopes.read_text(encoding="utf-8")), k.tmp / "neo.ifc"
    den = d["den_krithikan"][0]
    krymmeni = d["kopes"][0] | {"kovei": den["a"], "kovetai": den["b"]}
    periptoseis: list[tuple[str, dict[str, Any]]] = [
        ("άλλο IFC", {"ifc_sha256": "0" * 64}),
        ("παλιά έκδοση", {"ekdosi": 1}),
        ("δεν είναι αποτέλεσμα", {"ergaleio": "allo"}),
        ("καμία κοπή", {"kopes": []}),
        ("καθαρή κοπή", {"kopes": d["asymfonies"]}),
        ("καθαρή κοπή", {"kopes": [krymmeni]}),
        ("καθαρή κοπή", {"kopes": d["kopes"] * 2}),
    ]
    for ti, alla in periptoseis:
        with pytest.raises(ValueError, match=ti):
            dilose(ifc, _allakse(kopes, **(d | alla)), neo)
        assert not neo.exists() and not list(k.tmp.glob("*.tmp"))


def test_idi_dilomeno_zevgos_stamata(k: Ktirio) -> None:
    k.m.f.create_entity(
        "IfcRelInterferesElements",
        GlobalId="0FANTASTIKO00000000001",
        RelatingElement=k.e["PLAKA"],
        RelatedElement=k.e["KOLONA"],
        ImpliedOrder=True,
    )
    ifc, kopes = _katataxi(k)
    with pytest.raises(ValueError, match="δηλώνει ήδη"):
        dilose(ifc, kopes, k.tmp / "neo.ifc")


def test_keimeno_step() -> None:
    assert _step("a'b\\") == "'a''b\\\\'"
    assert _step("α b") == "'\\X2\\03B1\\X0\\ b'"


def test_ifc2x3_den_exei_ti_sxesi(k: Ktirio) -> None:
    _, kopes = _katataxi(k)
    palio = k.tmp / "palio.ifc"
    ifcopenshell.file(schema="IFC2X3").write(str(palio))
    _allakse(kopes, ifc_sha256=hashlib.sha256(palio.read_bytes()).hexdigest())
    with pytest.raises(ValueError, match="IFC4 ή νεότερο"):
        dilose(palio, kopes, k.tmp / "neo.ifc")
