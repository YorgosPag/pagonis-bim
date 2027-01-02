"""Ιεραρχία φέροντα (ADR-0038): μόνο φανταστικά μοντέλα από κουτιά."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import ifcopenshell.api.pset
import pytest

from pagonis_bim.cli import main
from pagonis_bim.entoles_koina import bcf
from pagonis_bim.epikalypseis.ierarchia import ParametroiIerarchias, diavase_parametrous, ierarchia
from test_symfiliosi import Mont

TYPOI = {"IfcSlab": "FLOOR", "IfcColumn": "COLUMN", "IfcWall": "SHEAR", "IfcBeam": "BEAM", "IfcFooting": "PAD_FOOTING"}
PLAKA = (0.0, 0.0, 2.8, 6.0, 6.0, 3.0)


class Ktirio:
    def __init__(self, tmp: Path) -> None:
        self.m, self.tmp, self.koutia, self.e = Mont([("01", 0.0)]), tmp, {}, {}

    def vale(self, onoma: str, klasi: str, *koutia: Any, typos: str | None = None) -> Any:
        e = self.m.stoixeio(klasi, onoma, "01", list(koutia), predefined_type=typos or TYPOI[klasi])
        self.koutia[onoma], self.e[onoma] = koutia, e
        return e

    def diatomi(self, onoma: str, keimeno: str) -> None:
        ps = ifcopenshell.api.pset.add_pset(self.m.f, product=self.e[onoma], name="FANTASTIKO")
        ifcopenshell.api.pset.edit_pset(self.m.f, pset=ps, properties={"diatomi": keimeno})

    def _meros(self, onoma: str) -> dict[str, Any]:
        e = self.e[onoma]
        return {"global_id": e.GlobalId, "klasi": e.is_a(), "onoma": onoma, "orofos": "01"}

    def zevgos(self, a: str, b: str, eidos: str = "epikalypsi", kathestos: str = "lathos") -> dict[str, Any]:
        ogkos, vathos, thesi = 0.0, 0.0, [0.0, 0.0, 0.0]
        for p in self.koutia[a]:
            for q in self.koutia[b]:
                d = [min(p[i + 3], q[i + 3]) - max(p[i], q[i]) for i in range(3)]
                if min(d) > 0:
                    ogkos, vathos = ogkos + d[0] * d[1] * d[2], max(vathos, min(d))
                    thesi = [(min(p[i + 3], q[i + 3]) + max(p[i], q[i])) / 2 for i in range(3)]
        return {
            "id": f"{a}-{b}",
            "kathestos": kathestos,
            "eidos": eidos,
            "logos": "",
            "a": self._meros(a),
            "b": self._meros(b),
            "ogkos_m3": ogkos,
            "vathos_m": vathos,
            "thesi": thesi,
        }

    def arxeia(self, *evrimata: dict[str, Any], **alla: Any) -> tuple[Path, Path, Path]:
        ifc = self.m.grapse(self.tmp / "a.ifc")
        sha = hashlib.sha256(ifc.read_bytes()).hexdigest()
        pyli, ergo = self.tmp / "pyli.json", self.tmp / "ergo.json"
        d = {"sha256_ifc": sha, "vathmida": "episimi", "evrimata": list(evrimata)} | alla
        pyli.write_text(json.dumps(d), encoding="utf-8")
        ergo.write_text(json.dumps({"feron": [{"klasi": sorted(TYPOI)}], "pigi": "φανταστικό"}), encoding="utf-8")
        return ifc, pyli, ergo

    def trexe(self, *evrimata: dict[str, Any], **par: Any) -> dict[str, Any]:
        return ierarchia(*self.arxeia(*evrimata), ParametroiIerarchias(**par), nimata=1)


@pytest.fixture
def k(tmp_path: Path) -> Ktirio:
    return Ktirio(tmp_path)


def _plithi(d: dict[str, Any]) -> tuple[int, int, int]:
    return d["synolo"]["kopes"], d["synolo"]["asymfonies"], d["synolo"]["den_krithikan"]


SOMATA = {
    "IfcFooting": (0.0, 0.0, 0.0, 2.0, 2.0, 1.0),
    "IfcSlab": (1.9, 0.0, 0.0, 4.0, 2.0, 1.0),
    "IfcColumn": (1.9, 0.0, 0.0, 4.0, 2.0, 1.0),
    "IfcWall": (1.9, 0.0, 0.0, 4.0, 2.0, 1.0),
    "IfcBeam": (1.9, 0.0, 0.0, 4.0, 2.0, 1.0),
}


@pytest.mark.parametrize(
    ("proto", "deftero"),
    [("IfcFooting", "IfcSlab"), ("IfcSlab", "IfcColumn"), ("IfcColumn", "IfcWall"), ("IfcWall", "IfcBeam")],
)
def test_i_seira_orizei_poio_kovetai(k: Ktirio, proto: str, deftero: str) -> None:
    # το δεύτερο είναι μεγαλύτερο και γράφεται πρώτο στο ζεύγος: μετρά μόνο ο ρόλος
    k.vale("MIKRO", proto, SOMATA["IfcFooting"])
    k.vale("MEGALO", deftero, SOMATA[deftero])
    d = k.trexe(k.zevgos("MEGALO", "MIKRO"))
    assert _plithi(d) == (1, 0, 0)
    x = d["kopes"][0]
    assert (x["kovei"]["onoma"], x["kovetai"]["onoma"]) == ("MIKRO", "MEGALO")
    assert {"ogkos_m3", "vathos_m", "pososto", "kanonas"} <= set(x)
    assert x["pososto"] == pytest.approx(0.1 / 2.1, abs=1e-4)


def test_i_seira_einai_parametros(k: Ktirio) -> None:
    k.vale("PLAKA", "IfcSlab", PLAKA)
    k.vale("KOLONA", "IfcColumn", (1, 1, 0, 1.5, 1.5, 3))
    d = k.trexe(k.zevgos("PLAKA", "KOLONA"), seira=("themelio", "kolona", "plaka", "toixio", "dokari"))
    assert d["kopes"][0]["kovei"]["onoma"] == "KOLONA"
    assert "prokathorismeni" in d["parametroi"]["seira"]
    assert "prokathorismeni" not in d["parametroi"]["max_pososto"]


def test_idia_katigoria_menei_to_megalytero_kai_meta_to_mikrotero_globalid(k: Ktirio) -> None:
    k.vale("MAKRY", "IfcWall", (0, 0, 0, 5, 0.25, 3))
    k.vale("KONTO", "IfcWall", (0, 0, 0, 0.25, 3, 3))
    k.vale("ISO", "IfcWall", (0, 2.75, 0, 3, 3, 3))  # ίδιος όγκος με το KONTO
    d = k.trexe(k.zevgos("KONTO", "MAKRY"), k.zevgos("KONTO", "ISO"))
    assert _plithi(d) == (2, 0, 0)
    assert d["kopes"][0]["kovei"]["onoma"] == "MAKRY"
    gids = sorted(k.e[x].GlobalId for x in ("KONTO", "ISO"))
    assert [d["kopes"][1][x]["global_id"] for x in ("kovei", "kovetai")] == gids


def test_megalo_pososto_paei_ston_statiko(k: Ktirio) -> None:
    k.vale("PLAKA", "IfcSlab", PLAKA)
    k.vale("ANESTRAMMENO", "IfcBeam", (1, 1, 2.8, 5, 1.25, 3.2))  # το μισό μέσα στην πλάκα
    d = k.trexe(k.zevgos("PLAKA", "ANESTRAMMENO"))
    assert _plithi(d) == (0, 1, 0)
    assert list(d["asymfonies"][0]["kritiria"]) == ["pososto"]
    assert _plithi(k.trexe(k.zevgos("PLAKA", "ANESTRAMMENO"), max_pososto=0.6)) == (1, 0, 0)


def test_kopi_pou_xorizei_paei_ston_statiko(k: Ktirio) -> None:
    k.vale("KOLONA", "IfcColumn", (2, 0, 0, 2.4, 0.4, 3))
    k.vale("DOKARI", "IfcBeam", (0, 0.05, 2.4, 5, 0.3, 3))
    d = k.trexe(k.zevgos("KOLONA", "DOKARI"))
    assert list(d["asymfonies"][0]["kritiria"]) == ["kommatia"]
    assert "2 κομμάτια από 1" in d["asymfonies"][0]["kritiria"]["kommatia"]


def test_kopi_pou_eksafanizei_paei_ston_statiko(k: Ktirio) -> None:
    k.vale("PLAKA", "IfcSlab", PLAKA)
    k.vale("DOKARI", "IfcBeam", (1, 1, 2.85, 3, 1.2, 2.95))
    d = k.trexe(k.zevgos("PLAKA", "DOKARI"), max_pososto=1.0)
    assert d["asymfonies"][0]["kritiria"] == {"kommatia": "δεν μένει τίποτα"}


def test_kolona_pou_perna_plaka_epitrepetai_na_xoristei(k: Ktirio) -> None:
    k.vale("PLAKA", "IfcSlab", PLAKA)
    k.vale("KOLONA", "IfcColumn", (1, 1, 0, 1.4, 1.4, 6))
    k.vale("DOKARI", "IfcBeam", (3, 1, 0, 3.4, 1.4, 6))  # ίδιο σχήμα, αλλά δοκάρι
    d = k.trexe(k.zevgos("PLAKA", "KOLONA"), k.zevgos("PLAKA", "DOKARI"))
    assert [x["kovetai"]["onoma"] for x in d["kopes"]] == ["KOLONA"]
    assert [x["kovetai"]["onoma"] for x in d["asymfonies"]] == ["DOKARI"]


def test_toixio_pou_xorizei_plagia_apo_plaka_den_eksaireitai(k: Ktirio) -> None:
    k.vale("PLAKA", "IfcSlab", (2, 0, 0, 2.2, 6, 3))  # όρθια «πλάκα» κόβει το τοιχίο σε αριστερό και δεξί
    k.vale("TOIXIO", "IfcWall", (0, 1, 0, 5, 1.25, 3))
    assert _plithi(k.trexe(k.zevgos("PLAKA", "TOIXIO"))) == (0, 1, 0)


@pytest.mark.parametrize(("mesa", "plithi"), [(0.01, (1, 0, 0)), (0.05, (0, 1, 0))])
def test_plaka_se_plaka(k: Ktirio, mesa: float, plithi: tuple[int, int, int]) -> None:
    k.vale("PLAKA", "IfcSlab", PLAKA)
    k.vale("ALLI", "IfcSlab", (6.0 - mesa, 0.0, 2.8, 9.0, 6.0, 3.0))
    d = k.trexe(k.zevgos("PLAKA", "ALLI"))
    assert _plithi(d) == plithi
    if plithi[1]:
        assert list(d["asymfonies"][0]["kritiria"]) == ["plaka_se_plaka"]


PIGI = {"pset": "FANTASTIKO", "idiotita": "diatomi", "monada_m": 0.01}


@pytest.mark.parametrize(
    ("onoma", "keimeno", "apotelesma"),
    [
        ("KOLONA", "50×40", "συμφωνεί"),
        ("KOLONA", "50×60", "διαφέρει"),
        ("KOLONA", "40×50 σχήμα Γ", "δεν ελέγχθηκε: η δηλωμένη διατομή δεν είναι β×h"),
        ("KOLONA", None, "δεν ελέγχθηκε: δεν υπάρχει δηλωμένη διατομή"),
        ("DOKARI", "25×60", "συμφωνεί"),  # 40 κάτω από την πλάκα και 20 η πλάκα
        ("DOKARI", "25×80", "διαφέρει"),
        ("DOKARI", "35×60", "διαφέρει"),
        ("TOIXIO", "25×300", "συμφωνεί"),
        ("TOIXIO", "20×300", "διαφέρει"),
    ],
)
def test_dilomeni_diatomi(k: Ktirio, tmp_path: Path, onoma: str, keimeno: str | None, apotelesma: str) -> None:
    k.vale("PLAKA", "IfcSlab", PLAKA)
    k.vale("KOLONA", "IfcColumn", (1, 1, 0, 1.5, 1.4, 2.83))
    k.vale("DOKARI", "IfcBeam", (2, 1, 2.4, 5, 1.25, 2.81))
    k.vale("TOIXIO", "IfcWall", (2, 3, 0, 5, 3.25, 2.83))
    if keimeno:
        k.diatomi(onoma, keimeno)
    p = tmp_path / "par.json"
    p.write_text(json.dumps({"pigi_diatomis": PIGI}), encoding="utf-8")
    d = ierarchia(*k.arxeia(k.zevgos("PLAKA", onoma)), diavase_parametrous(p), nimata=1)
    x = (d["kopes"] + d["asymfonies"])[0]
    assert x["diatomi"]["kovetai"] == apotelesma
    assert _plithi(d) == ((0, 1, 0) if apotelesma == "διαφέρει" else (1, 0, 0))


def test_diatomi_apo_to_profil_tou_ylikou(k: Ktirio) -> None:
    f = k.m.f
    k.vale("PLAKA", "IfcSlab", PLAKA)
    e = k.vale("KOLONA", "IfcColumn", (1, 1, 0, 1.5, 1.4, 2.83))
    profil = f.create_entity("IfcRectangleProfileDef", ProfileType="AREA", XDim=0.5, YDim=0.6)
    y = f.create_entity("IfcMaterialProfile", Profile=profil)
    y = f.create_entity("IfcMaterialProfileSet", MaterialProfiles=[y])
    guid = "0FANTASTIKO00000000001"
    f.create_entity("IfcRelAssociatesMaterial", GlobalId=guid, RelatedObjects=[e], RelatingMaterial=y)
    assert list(k.trexe(k.zevgos("PLAKA", "KOLONA"))["asymfonies"][0]["kritiria"]) == ["diatomi"]


@pytest.mark.parametrize("typos", ["NOTDEFINED", "USERDEFINED"])
def test_agnostos_rolos_den_lynetai(k: Ktirio, typos: str) -> None:
    k.vale("PLAKA", "IfcSlab", PLAKA)
    k.vale("KOLONA_01", "IfcColumn", (1, 1, 0, 1.5, 1.5, 2.83), typos=typos)  # το όνομα δεν μετρά
    d = k.trexe(k.zevgos("PLAKA", "KOLONA_01"))
    assert _plithi(d) == (0, 0, 1)
    assert "άγνωστος ρόλος" in d["den_krithikan"][0]["logos"]


@pytest.mark.parametrize("eidos", ["diplo", "anelegkto"])
def test_diplo_kai_ametrito_den_lynontai(k: Ktirio, eidos: str) -> None:
    k.vale("PLAKA", "IfcSlab", PLAKA)
    k.vale("KOLONA", "IfcColumn", (1, 1, 0, 1.5, 1.5, 2.83))
    assert _plithi(k.trexe(k.zevgos("PLAKA", "KOLONA", eidos=eidos))) == (0, 0, 1)


def test_anoixto_soma_den_lynetai(k: Ktirio) -> None:
    k.vale("PLAKA", "IfcSlab", PLAKA)
    e = k.vale("KOLONA", "IfcColumn", (1, 1, 0, 1.5, 1.5, 2.83))
    fs = e.Representation.Representations[0].Items[0]
    fs.CoordIndex = fs.CoordIndex[:-1]
    d = k.trexe(k.zevgos("PLAKA", "KOLONA"))
    assert _plithi(d) == (0, 0, 1)
    assert "δεν κλείνει" in d["den_krithikan"][0]["logos"]


def test_prokataskevasmeno_den_lynetai(k: Ktirio) -> None:
    k.vale("PLAKA", "IfcSlab", PLAKA)
    e = k.vale("KOLONA", "IfcColumn", (1, 1, 0, 1.5, 1.5, 2.83))
    ps = ifcopenshell.api.pset.add_pset(k.m.f, product=e, name="Pset_ConcreteElementGeneral")
    ifcopenshell.api.pset.edit_pset(k.m.f, pset=ps, properties={"CastingMethod": "PRECAST"})
    assert "προκατασκευασμένο" in k.trexe(k.zevgos("PLAKA", "KOLONA"))["den_krithikan"][0]["logos"]


def test_dilomeno_zevgos_metra_xorista(k: Ktirio) -> None:
    k.vale("PLAKA", "IfcSlab", PLAKA)
    k.vale("KOLONA", "IfcColumn", (1, 1, 0, 1.5, 1.5, 2.83))
    s = k.trexe(k.zevgos("PLAKA", "KOLONA", kathestos="themiti"))["synolo"]
    assert (s["zevgi"], s["dilomena_ekso"]) == (0, 1)


def test_apo_tin_pyli_os_to_bcf_xoris_na_allaksei_to_ifc(k: Ktirio) -> None:
    k.vale("PLAKA", "IfcSlab", PLAKA)
    k.vale("KOLONA", "IfcColumn", (1, 1, 0, 1.5, 1.5, 3))
    k.vale("DOK_1", "IfcBeam", (2, 1, 2.8, 5, 1.25, 3.2))
    k.vale("DOK_2", "IfcBeam", (2, 4, 2.8, 5, 4.25, 3.2))
    ifc, _, ergo = k.arxeia()
    prin = ifc.read_bytes()
    assert main(["elegxos-epikalypseon", str(ifc), str(k.tmp / "p"), "--pyli", "episimi"]) == 1
    args = ["ierarchia-feronta", str(ifc), str(k.tmp / "o"), "--ergo", str(ergo), "--nimata", "1"]
    assert main([*args, "--pyli", str(k.tmp / "p" / "pyli_epikalypseon.json")]) == 1
    assert ifc.read_bytes() == prin
    d = json.loads((k.tmp / "o" / "ierarchia_feronta.json").read_text(encoding="utf-8"))
    assert _plithi(d) == (1, 2, 0)
    # ίδιο κριτήριο και ίδια πλάκα: μία ερώτηση για τα δύο δοκάρια
    (thema,) = bcf.diavase(k.tmp / "o" / "pros_statiko.bcf")
    assert set(thema.guids_stoixeion) == {k.e[x].GlobalId for x in ("PLAKA", "DOK_1", "DOK_2")}
    assert thema.kouti == pytest.approx((1.5, 0.5, 2.3, 5.5, 4.75, 3.7))
    assert "KOLONA" in (k.tmp / "o" / "IERARCHIA_FERONTA.md").read_text(encoding="utf-8")


def test_lathos_eisodos_stamata(k: Ktirio, tmp_path: Path) -> None:
    k.vale("PLAKA", "IfcSlab", PLAKA)
    with pytest.raises(ValueError, match="άλλο IFC"):
        ierarchia(*k.arxeia(sha256_ifc="0" * 64))
    with pytest.raises(ValueError, match="επίσημη"):
        ierarchia(*k.arxeia(vathmida="procheiri"))
    for lathos in ({"allo": 1}, {"seira": ["plaka"]}, {"max_pososto": 25}, {"plaka_se_plaka_m": 0}):
        p = tmp_path / "par.json"
        p.write_text(json.dumps(lathos), encoding="utf-8")
        with pytest.raises(ValueError):
            diavase_parametrous(p)


def test_oi_mikres_kopes_mazi_pernoun_to_orio(k: Ktirio) -> None:
    k.vale("DOKARI", "IfcBeam", (0, 0.05, 2.4, 5, 0.3, 3))
    k.vale("KOLONA_1", "IfcColumn", (-0.2, 0, 0, 0.7, 0.4, 3))  # 14 % η κάθε μία
    k.vale("KOLONA_2", "IfcColumn", (4.3, 0, 0, 5.2, 0.4, 3))
    k.vale("ALLO", "IfcBeam", (0, 0.4, 2.4, 0.3, 5, 3))
    k.vale("TOIXIO", "IfcWall", (0, 4.8, 0, 3, 5.05, 3))
    d = k.trexe(k.zevgos("DOKARI", "KOLONA_1"), k.zevgos("DOKARI", "KOLONA_2"), k.zevgos("ALLO", "TOIXIO"))
    assert _plithi(d) == (1, 2, 0)
    assert d["kopes"][0]["kovetai"]["onoma"] == "ALLO"
    assert {tuple(x["kritiria"]) for x in d["asymfonies"]} == {("synoliko_pososto",)}
    assert d["asymfonies"][0]["pososto_se_oles_tis_kopes"] == pytest.approx(0.28, abs=1e-4)
    # μία ερώτηση για το στοιχείο που κόβεται, όχι μία ανά κολόνα
    (er,) = d["erotiseis"]
    assert er["global_ids"][0] == k.e["DOKARI"].GlobalId
    assert "KOLONA_1" in er["keimeno"] and "KOLONA_2" in er["keimeno"]
    assert er["kouti"] == pytest.approx([-0.5, -0.45, 1.9, 5.5, 0.8, 3.5])
