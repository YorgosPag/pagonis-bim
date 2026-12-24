"""Τεστ ΘΚΕ-03 (#345, #349): συνθετικά IFC από αξονικά κουτιά (μέτρα)· ETICS πάνω στον τοίχο, προφίλ βυθισμένο 5 εκ."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.geom
import ifcopenshell.util.element as uel
import numpy as np
import pytest

from pagonis_bim.diakosmitika import efarmose
from pagonis_bim.entoles import diakosmitika as entoli

BYTHOS = 0.05  # βύθιση προφίλ στην ETICS (μέτρα)
Kouti = tuple[np.ndarray, np.ndarray]


def _kouti(el: ifcopenshell.entity_instance) -> Kouti:
    s = ifcopenshell.geom.settings()
    s.set("use-world-coords", True)
    sh: Any = ifcopenshell.geom.create_shape(s, el)
    v = np.array(sh.geometry.verts).reshape(-1, 3)
    return v.min(axis=0), v.max(axis=0)


class Skini:
    """IFC με στοιχεία-κουτιά: δίνεις τις γωνίες lo / hi σε κόσμο (μέτρα)."""

    def __init__(self) -> None:
        api = ifcopenshell.api
        self.f = api.run("project.create_file", version="IFC4")
        api.run("root.create_entity", self.f, ifc_class="IfcProject", name="P")
        api.run("unit.assign_unit", self.f)  # mm: οι παράμετροι σε μέτρα πρέπει να μετατρέπονται σωστά
        model = api.run("context.add_context", self.f, context_type="Model")
        self.ctx = api.run(
            "context.add_context",
            self.f,
            context_type="Model",
            context_identifier="Body",
            target_view="MODEL_VIEW",
            parent=model,
        )

    def kouti(
        self,
        klasi: str,
        onoma: str,
        lo: tuple[float, float, float],
        hi: tuple[float, float, float],
        typos: str | None = None,
        gonia: float = 0.0,
    ) -> str:
        api = ifcopenshell.api
        d = np.subtract(hi, lo)
        kata_y = d[1] > d[0]
        mikos, pachos = (d[1], d[0]) if kata_y else (d[0], d[1])
        e = api.run("root.create_entity", self.f, ifc_class=klasi, name=onoma, predefined_type=typos)
        rep = api.run(
            "geometry.add_wall_representation",
            self.f,
            context=self.ctx,
            length=float(mikos),
            height=float(d[2]),
            thickness=float(pachos),
        )
        api.run("geometry.assign_representation", self.f, product=e, representation=rep)
        th = np.radians(gonia + (90.0 if kata_y else 0.0))
        m = np.eye(4)
        m[:2, :2] = [[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]]
        api.run("geometry.edit_object_placement", self.f, product=e, matrix=m, is_si=True)
        # μεταφορά ώστε το κάτω-αριστερό του κουτιού να πέσει στο lo (ή το κέντρο στο κέντρο, όταν είναι λοξό)
        klo, khi = _kouti(e)
        stoxos = np.add(lo, hi) / 2 - (klo + khi) / 2 if gonia else np.subtract(lo, klo)
        m[:3, 3] = stoxos
        api.run("geometry.edit_object_placement", self.f, product=e, matrix=m, is_si=True)
        return str(e.GlobalId)

    def grapse(self, p: Path) -> Path:
        self.f.write(str(p))
        return p


def _voreia(sk: Skini, x0: float = 0.0, x1: float = 4.0, etics_x1: float | None = None) -> str:
    """Βόρεια όψη: τοίχος y −0,3 → 0, ETICS 10 εκ. y 0 → 0,1 (κοιτά +Y)."""
    sk.kouti("IfcWall", "τοίχος Β", (x0, -0.3, 0), (x1, 0, 3))
    return sk.kouti("IfcCovering", "etics Β", (x0, 0, 0), (etics_x1 or x1, 0.1, 3), "CLADDING")


def _profil(sk: Skini, x0: float, x1: float, y0: float = 0.1 - BYTHOS) -> str:
    """Κορνίζα βάθους 10 εκ., η πίσω πλευρά της BYTHOS μέσα στην ETICS."""
    return sk.kouti("IfcMember", "ΔΙΑΚΟΣΜΗΤΙΚΗ_1", (x0, y0, 1), (x1, y0 + 0.1, 1.2))


def _trexe(tmp: Path, sk: Skini, **allages: Any) -> Any:
    p = sk.grapse(tmp / "eisodos.ifc")
    return efarmose(p, tmp / "exodos.ifc", "v18", tmp / "anafora.json", allages or None)


def test_metakinisi_5_ek(tmp_path: Path) -> None:
    sk = Skini()
    ge = _voreia(sk)
    gp = _profil(sk, 1, 2)
    p = sk.grapse(tmp_path / "eisodos.ifc")
    prin = ifcopenshell.open(str(p))
    e0, p0 = _kouti(prin.by_guid(ge)), _kouti(prin.by_guid(gp))
    ap = efarmose(p, tmp_path / "exodos.ifc", "v18", tmp_path / "anafora.json")
    assert [m["globalid"] for m in ap.metakinithikan] == [gp]
    assert ap.eurimata == [] and ap.adynata == []
    assert ap.metakinithikan[0]["metatopisi_m"] == pytest.approx(BYTHOS, abs=1e-4)
    assert ap.metakinithikan[0]["opsi"] == "+Y"
    meta = ifcopenshell.open(str(tmp_path / "exodos.ifc"))
    p1, e1 = _kouti(meta.by_guid(gp)), _kouti(meta.by_guid(ge))
    assert np.allclose(e0[0], e1[0]) and np.allclose(e0[1], e1[1])  # η ETICS ίδια
    assert np.allclose(p1[0][[0, 2]], p0[0][[0, 2]])  # μόνο στον κάθετο άξονα
    assert p1[0][1] == pytest.approx(e1[1][1], abs=1e-4)  # η πίσω πλευρά ακουμπά την εξωτερική επιφάνεια
    ps = uel.get_psets(meta.by_guid(gp))["Pagonis_THKE03"]
    assert ps["Apostasi_m"] == 0.0 and "EAD 040083" in ps["Pigi"]
    assert json.loads((tmp_path / "anafora.json").read_text(encoding="utf-8"))["ana_opsi_kai_orofo"]


def _gonia(sk: Skini, anatoliki_y1: float) -> None:
    """Γωνία ΒΑ: βόρειος τοίχος x 0 → 10, ανατολικός x 9,7 → 10· η ανατολική ETICS (x 10 → 10,1) ανεβαίνει ως
    `anatoliki_y1` και καλύπτει την άκρη της βόρειας."""
    _voreia(sk, 0, 10, 10.1)
    sk.kouti("IfcWall", "τοίχος Α", (9.7, -10, 0), (10, -0.3, 3))
    sk.kouti("IfcCovering", "etics Α", (10, -10, 0), (10.1, anatoliki_y1, 3), "CLADDING")


def test_gonia_mono_kathetos_axonas(tmp_path: Path) -> None:
    """Η κορνίζα (x 2 → 10,05) μπαίνει 5 εκ. και στην ανατολική ETICS: μόνο 5 εκ. κατά +Y, όχι 8 μ. κατά X."""
    sk = Skini()
    _gonia(sk, 0.1)
    gp = _profil(sk, 2, 10.05)
    ap = _trexe(tmp_path, sk)
    assert ap.adynata == [] and ap.eurimata == []
    (m,) = ap.metakinithikan
    assert m["globalid"] == gp and m["opsi"] == "+Y"
    assert m["dianysma_m"] == pytest.approx([0.0, BYTHOS, 0.0], abs=1e-4)


def test_gonia_menei_tomi_adynato(tmp_path: Path) -> None:
    """Η ανατολική ETICS προεξέχει ως y 0,3: μετά τη μετατόπιση η άκρη την τέμνει ακόμη ⇒ ΑΔΥΝΑΤΟ, δεν αλλάζει."""
    sk = Skini()
    _gonia(sk, 0.3)
    _profil(sk, 2, 10.05)
    ap = _trexe(tmp_path, sk)
    assert ap.metakinithikan == []
    (x,) = ap.adynata
    assert "τέμνει ακόμη ETICS" in x["logos"]


def test_esoxi_exo_apo_ton_toixo(tmp_path: Path) -> None:
    """Εσοχή: η ETICS κοιτά +Y αλλά είναι νότια από το κέντρο των τοίχων· «έξω» = +Y (από τον τοίχο), όχι −Y."""
    sk = Skini()
    _voreia(sk)
    sk.kouti("IfcWall", "μακρινός τοίχος", (-20, 30, 0), (20, 30.3, 3))  # τραβά το κέντρο των τοίχων βόρεια
    _profil(sk, 1, 2)
    ap = _trexe(tmp_path, sk)
    (m,) = ap.metakinithikan
    assert m["dianysma_m"] == pytest.approx([0.0, BYTHOS, 0.0], abs=1e-4)
    assert ap.eurimata == []


def test_notia_opsi_pros_ta_kato(tmp_path: Path) -> None:
    """Νότια όψη: τοίχος y 0 → 0,3, ETICS y −0,1 → 0· το προφίλ πάει κατά −Y."""
    sk = Skini()
    sk.kouti("IfcWall", "τοίχος Ν", (0, 0, 0), (4, 0.3, 3))
    sk.kouti("IfcCovering", "etics Ν", (0, -0.1, 0), (4, 0, 3), "CLADDING")
    _profil(sk, 1, 2, y0=-0.1 + BYTHOS - 0.1)
    ap = _trexe(tmp_path, sk)
    (m,) = ap.metakinithikan
    assert m["opsi"] == "−Y" and m["dianysma_m"] == pytest.approx([0.0, -BYTHOS, 0.0], abs=1e-4)


def test_apostasi_parametros(tmp_path: Path) -> None:
    """Απόσταση 2 εκ. (ΠΑΡ-01): μετατόπιση 7 εκ., κενό 2 εκ. από την ETICS, η τιμή στο Pset."""
    sk = Skini()
    ge = _voreia(sk)
    gp = _profil(sk, 1, 2)
    ap = _trexe(tmp_path, sk, apostasi_apo_epifaneia_m=0.02)
    assert ap.apostasi_m == 0.02
    assert ap.metakinithikan[0]["metatopisi_m"] == pytest.approx(BYTHOS + 0.02, abs=1e-4)
    meta = ifcopenshell.open(str(tmp_path / "exodos.ifc"))
    assert _kouti(meta.by_guid(gp))[0][1] - _kouti(meta.by_guid(ge))[1][1] == pytest.approx(0.02, abs=1e-4)
    assert uel.get_psets(meta.by_guid(gp))["Pagonis_THKE03"]["Apostasi_m"] == 0.02


@pytest.mark.parametrize(
    ("stisimo", "logos"),
    [
        ("xontri", "λεπτό αξονικό πλακίδιο"),
        ("loxi", "λεπτό αξονικό πλακίδιο"),
        ("xoris_toixo", "δεν βρέθηκε τοίχος"),
        ("orio", "πάνω από το όριο"),
        ("toixos", "τέμνει τοίχο"),
    ],
)
def test_adynato(tmp_path: Path, stisimo: str, logos: str) -> None:
    sk = Skini()
    allages: dict[str, Any] = {}
    if stisimo == "xontri":  # ETICS 60 εκ. > megisto_pachos_etics_m
        sk.kouti("IfcWall", "τοίχος", (0, -0.3, 0), (4, 0, 3))
        sk.kouti("IfcCovering", "etics", (0, 0, 0), (4, 0.6, 3), "CLADDING")
        _profil(sk, 1, 2, y0=0.55)
    elif stisimo == "loxi":  # ETICS στραμμένη 45°: το κουτί της δεν είναι πλακίδιο
        sk.kouti("IfcCovering", "etics", (0, 0, 0), (2.9, 2.9, 3), "CLADDING", gonia=45)
        _profil(sk, 1.4, 1.5, y0=1.4)
    elif stisimo == "xoris_toixo":
        sk.kouti("IfcCovering", "etics", (0, 0, 0), (4, 0.1, 3), "CLADDING")
        _profil(sk, 1, 2)
    elif stisimo == "orio":
        _voreia(sk)
        _profil(sk, 1, 2)
        allages["megisti_metatopisi_m"] = 0.03
    else:  # πτερύγιο τοίχου που προεξέχει από την όψη, εκεί που θα πήγαινε το προφίλ
        _voreia(sk)
        sk.kouti("IfcWall", "πτερύγιο", (1.5, 0.1, 0), (1.7, 0.6, 3))
        _profil(sk, 1, 2)
    ap = _trexe(tmp_path, sk, **allages)
    assert ap.metakinithikan == []
    (x,) = ap.adynata
    assert logos in x["logos"], x["logos"]


def test_agnosti_parametros(tmp_path: Path) -> None:
    sk = Skini()
    _voreia(sk)
    with pytest.raises(ValueError, match="άγνωστες"):
        _trexe(tmp_path, sk, lathos=1)


def test_den_grafei_pano_se_yparxon(tmp_path: Path) -> None:
    sk = Skini()
    _voreia(sk)
    p = sk.grapse(tmp_path / "eisodos.ifc")
    (tmp_path / "exodos.ifc").write_text("x")
    with pytest.raises(ValueError):
        efarmose(p, tmp_path / "exodos.ifc", "v18")


def test_entoli(tmp_path: Path) -> None:
    sk = Skini()
    _voreia(sk)
    _profil(sk, 1, 2)
    p = sk.grapse(tmp_path / "eisodos.ifc")
    a = argparse.Namespace(
        ifc=str(p), ifc_exodos=str(tmp_path / "e.ifc"), ekdosi="v18", json_arxeio=None, apostasi=0.01
    )
    assert entoli.trexe(a) == 0
    exo = ifcopenshell.open(str(tmp_path / "e.ifc"))  # κρατιέται: το στοιχείο ζει όσο ζει το αρχείο
    m = uel.get_psets(exo.by_type("IfcMember")[0])["Pagonis_THKE03"]
    assert m["Apostasi_m"] == 0.01
    assert entoli.trexe(a) == 2  # η έξοδος υπάρχει πια
