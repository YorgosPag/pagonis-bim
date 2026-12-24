"""ΚΙΝ-02-Α (#409 β): ρολά από χύμα μέρη κουφώματος — ομάδα ανά γονέα IfcDoor/IfcWindow, ρολό ανά συνεκτικό κομμάτι,
και ο ένας πίνακας ρόλων (ObjectType → ρόλος, αλλιώς Name → ρόλος). Μόνο συνθετικά IFC."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.api.project
import numpy as np
import pytest

from pagonis_bim.rola_arthrosi import Rythmiseis, efarmose, fortose_rythmiseis
from pagonis_bim.rola_arthrosi.rola import kommatia, rolos_merous, typos_stoixeiou


class _Ktirio:
    """Συνθετικό IFC4X3 σε mm· κάθε στοιχείο είναι κουτί (μήκος x, πάχος 0,02 y, ύψος z), θέσεις σε μέτρα."""

    def __init__(self) -> None:
        f = ifcopenshell.api.project.create_file(version="IFC4X3")
        ergo = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcProject", name="Δ")
        ifcopenshell.api.run("unit.assign_unit", f, length={"is_metric": True, "raw": "MILLIMETERS"})
        model = ifcopenshell.api.run("context.add_context", f, context_type="Model")
        self.ctx = ifcopenshell.api.run(
            "context.add_context",
            f,
            context_type="Model",
            context_identifier="Body",
            target_view="MODEL_VIEW",
            parent=model,
        )
        self.orofos = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcBuildingStorey", name="01")
        ifcopenshell.api.run("aggregate.assign_object", f, products=[self.orofos], relating_object=ergo)
        self.f = f

    def stoixeio(
        self, klasi: str, onoma: str, x: float, z: float, dx: float, dz: float, *, pd: str = "SHUTTER", ot: str = ""
    ) -> Any:
        e = ifcopenshell.api.run("root.create_entity", self.f, ifc_class=klasi, name=onoma)
        if hasattr(e, "PredefinedType"):
            e.PredefinedType = pd if klasi == "IfcShadingDevice" else "NOTDEFINED"
        if ot:
            e.ObjectType = ot  # ο ρόλος· το PredefinedType μένει SHUTTER (#414 χωριστά)
        rep = ifcopenshell.api.run(
            "geometry.add_wall_representation", self.f, context=self.ctx, length=dx, height=dz, thickness=0.02
        )
        ifcopenshell.api.run("geometry.assign_representation", self.f, product=e, representation=rep)
        m = np.eye(4)
        m[:3, 3] = [x, 0.0, z]
        ifcopenshell.api.run("geometry.edit_object_placement", self.f, product=e, matrix=m)
        return e

    def rolo(self, x: float, *, kouti: bool = True, ot: bool = False) -> list[Any]:
        """Μέρη ενός ρολού πλάτους 1 m στο x: κουτί 2,20–2,40, 2 οδηγοί, άξονας 2,20–2,25, 3 φυλλαράκια 1,00–2,20."""
        s = self.stoixeio
        t = (lambda v: v) if ot else (lambda v: "")  # με ot: ο ρόλος από το ObjectType, με ουδέτερα ονόματα
        meri = [
            s("IfcShadingDevice", "Μ1" if ot else "ΟΔΗΓΟΣ", x, 0.0, 0.03, 2.2, ot=t("ΟΔΗΓΟΣ")),
            s("IfcShadingDevice", "Μ2" if ot else "ΟΔΗΓΟΣ", x + 0.97, 0.0, 0.03, 2.2, ot=t("ΟΔΗΓΟΣ")),
            s("IfcShadingDevice", "Μ3" if ot else "ΑΞΟΝΑΣ", x + 0.03, 2.2, 0.94, 0.05, ot=t("ΑΞΟΝΑΣ")),
            s("IfcShadingDevice", "Μ4" if ot else "ΦΥΛΛΑΡΑΚΙ_3.1", x + 0.03, 1.4, 0.94, 0.8, ot=t("ΚΟΥΡΤΙΝΑ")),
            s("IfcShadingDevice", "Μ5" if ot else "ΦΥΛΛΑΡΑΚΙ_3.2", x + 0.03, 1.2, 0.94, 0.2, ot=t("ΚΟΥΡΤΙΝΑ")),
            s("IfcShadingDevice", "Μ6" if ot else "ΤΕΛΕΥΤΑΙΟ_ΦΥΛΛΑΡΑΚΙ", x + 0.03, 1.0, 0.94, 0.2, ot=t("ΚΟΥΡΤΙΝΑ")),
        ]
        if kouti:
            meri.append(s("IfcShadingDevice", "Μ7" if ot else "ΚΟΥΤΙ_ΡΟΛΟΥ", x, 2.2, 1.0, 0.2, ot=t("ΚΟΥΤΙ")))
        return meri

    def koufoma(self, klasi: str, onoma: str, meri: list[Any]) -> Any:
        g = ifcopenshell.api.run("root.create_entity", self.f, ifc_class=klasi, name=onoma)
        ifcopenshell.api.run("spatial.assign_container", self.f, products=[g], relating_structure=self.orofos)
        ifcopenshell.api.run("aggregate.assign_object", self.f, products=meri, relating_object=g)
        return g

    def grapse(self, p: Path) -> Path:
        self.f.write(str(p))
        return p


def _psets(p: Path) -> dict[str, dict[str, Any]]:
    import ifcopenshell.util.element as uel

    f = ifcopenshell.open(str(p))
    return {e.GlobalId: uel.get_psets(e).get("PAGONIS_Arthrosi") or {} for e in f.by_type("IfcShadingDevice")}


def test_goneas_me_dyo_rola_dyo_kommatia(tmp_path: Path) -> None:
    k = _Ktirio()
    a, b = k.rolo(0.0), k.rolo(1.5)  # δύο ρολά στο ίδιο κούφωμα, 0,5 m κενό ανάμεσα
    plaisio = k.stoixeio("IfcMember", "ΤΕΛΑΡΟ", -0.1, 0.0, 2.7, 0.05)  # μέρος του κουφώματος που δεν είναι ρολό
    g = k.koufoma("IfcWindow", "Π1", [*a, *b, plaisio])
    ap = efarmose(k.grapse(tmp_path / "a.ifc"), tmp_path / "b.ifc")
    s = ap.anafora["synopsi"]
    assert s == {"rola": 2, "me_arthrosi": 2, "meri_kourtinas": 6, "paraleipsi": 0, "mi_efarmosimo": 0}
    r1, r2 = ap.anafora["rola"]
    assert (r1["gid"], r1["goneas"], r1["kommati"]) == (g.GlobalId, "IfcWindow", 1)
    assert (r2["gid"], r2["kommati"]) == (g.GlobalId, 2)
    assert r1["kouti"] == a[-1].GlobalId and r2["kouti"] == b[-1].GlobalId  # κάθε κουρτίνα με το δικό της κουτί
    assert sorted(r1["kourtina"]) == sorted(m.GlobalId for m in a[3:6])
    assert r1["diadromi_m"] == pytest.approx(1.2)
    assert len(r1["akinita"]) == 3 and all("χωρίς πηγή (Name)" in x["logos"] for x in r1["akinita"])
    assert r1["pigi_rolon"] == ["χωρίς πηγή (Name)"]
    ps = _psets(tmp_path / "b.ifc")
    assert ps[b[3].GlobalId]["ParentGlobalId"] == b[-1].GlobalId
    assert ps[a[-1].GlobalId] == {} and ps[a[0].GlobalId] == {}  # κουτί και οδηγός: τίποτα


def test_goneas_xoris_kouti_paraleipsi_me_logo(tmp_path: Path) -> None:
    k = _Ktirio()
    g = k.koufoma("IfcDoor", "Π2", k.rolo(0.0, kouti=False))
    ap = efarmose(k.grapse(tmp_path / "a.ifc"), tmp_path / "b.ifc")
    assert ap.anafora["synopsi"]["rola"] == 1 and ap.anafora["synopsi"]["me_arthrosi"] == 0
    (x,) = ap.anafora["paraleipseis"]
    assert (x["gid"], x["goneas"], x["kommati"]) == (g.GlobalId, "IfcDoor", 1)
    assert x["logos"].startswith("0 κουτιά") and "IfcShadingDevice/SHUTTER ×6" in x["logos"]


def test_meri_pou_den_einai_shutter_kai_xoris_rolo(tmp_path: Path) -> None:
    """Μέρη του κουφώματος που δεν είναι ρολά (IfcMember, IfcShadingDevice AWNING) δεν μπαίνουν στις ομάδες· μέρος
    ρολού χωρίς ρόλο πάει στο mi_efarmosimo με λόγο, ενώ το ρολό γίνεται κανονικά."""
    k = _Ktirio()
    meri = k.rolo(0.0)
    agnosto = k.stoixeio("IfcShadingDevice", "ΒΙΔΑ", 0.5, 2.2, 0.05, 0.05)
    tenta = k.stoixeio("IfcShadingDevice", "ΤΕΝΤΑ", 0.0, 2.45, 1.0, 0.1, pd="AWNING")
    k.koufoma("IfcDoor", "Π3", [*meri, agnosto, tenta, k.stoixeio("IfcMember", "ΤΕΛΑΡΟ", 0.0, 0.0, 1.0, 0.05)])
    ap = efarmose(k.grapse(tmp_path / "a.ifc"), tmp_path / "b.ifc")
    s = ap.anafora["synopsi"]
    assert (s["rola"], s["me_arthrosi"], s["mi_efarmosimo"]) == (1, 1, 1)
    (x,) = ap.anafora["mi_efarmosimo"]
    assert x["gid"] == agnosto.GlobalId and x["logos"].startswith("κανένας ρόλος")
    assert _psets(tmp_path / "b.ifc")[tenta.GlobalId] == {}


def test_objecttype_proigeitai_tou_name(tmp_path: Path) -> None:
    k = _Ktirio()
    k.koufoma("IfcWindow", "Π4", k.rolo(0.0, ot=True))
    ap = efarmose(k.grapse(tmp_path / "a.ifc"), tmp_path / "b.ifc")
    assert ap.anafora["synopsi"]["me_arthrosi"] == 1
    (r,) = ap.anafora["rola"]
    assert len(r["kourtina"]) == 3 and r["pigi_rolon"] == [
        "ObjectType «ΑΞΟΝΑΣ»",
        "ObjectType «ΚΟΥΡΤΙΝΑ»",
        "ObjectType «ΚΟΥΤΙ»",
        "ObjectType «ΟΔΗΓΟΣ»",
    ]


class _M:
    def __init__(self, onoma: str, ot: str | None = None) -> None:
        self.Name, self.ObjectType = onoma, ot


@pytest.mark.parametrize(
    ("onoma", "ot", "anamenetai"),
    [
        ("ΚΟΥΤΙ_ΡΟΛΟΥ", None, ("kouti", "χωρίς πηγή (Name)")),
        ("ΦΥΛΛΑΡΑΚΙ_3.4", None, ("kourtina", "χωρίς πηγή (Name)")),
        ("ΤΕΛΕΥΤΑΙΟ_ΦΥΛΛΑΡΑΚΙ", None, ("kourtina", "χωρίς πηγή (Name)")),
        ("ΟΔΗΓΟΣ", None, ("akinito", "χωρίς πηγή (Name)")),
        ("ΡΟΛΟ", None, ("akinito", "χωρίς πηγή (Name)")),
        ("ΚΟΥΤΙ_ΡΟΛΟΥ", "ΚΟΥΡΤΙΝΑ", ("kourtina", "ObjectType «ΚΟΥΡΤΙΝΑ»")),  # το ObjectType κερδίζει
        ("ΒΙΔΑ", None, (None, "κανένας ρόλος (ObjectType «», Name «ΒΙΔΑ»)")),
    ],
)
def test_pinakas_rolon(onoma: str, ot: str | None, anamenetai: tuple[str | None, str]) -> None:
    assert rolos_merous(_M(onoma, ot), Rythmiseis()) == anamenetai


def test_kommatia() -> None:
    bb = lambda x0, z0: np.array([x0, 0.0, z0, x0 + 1.0, 0.02, z0 + 1.0])  # noqa: E731
    assert kommatia([bb(0, 0), bb(1, 0), bb(3, 0), bb(1.002, 1.003)], 0.005) == [[0, 1, 3], [2]]
    assert kommatia([bb(0, 0), bb(1.01, 0)], 0.005) == [[0], [1]]
    assert kommatia([], 0.005) == []


def test_rythmiseis_neon_kleidion(tmp_path: Path) -> None:
    js = tmp_path / "r.json"
    js.write_text('{"objecttype": {"ΚΑΣΑ": "kouti"}, "goneis": ["IfcWindow"], "anoxi_synoxis": 0.01}', encoding="utf-8")
    r = fortose_rythmiseis(js)
    assert (r.objecttype, r.goneis, r.anoxi_synoxis) == ((("ΚΑΣΑ", "kouti"),), ("IfcWindow",), 0.01)
    with pytest.raises(ValueError, match="άγνωστοι ρόλοι"):
        Rythmiseis(objecttype=(("Χ", "lathos"),)).elegxos()
    with pytest.raises(ValueError, match="anoxi_synoxis"):
        Rythmiseis(anoxi_synoxis=-1.0).elegxos()


# --- #414: USERDEFINED με ObjectType, τύπος από το IfcShadingDeviceType, κουρτίνα πάνω από το κουτί, χωρίς γεωμετρία


def _rolo_me_meri(k: _Ktirio, onoma: str, meri: list[Any], *, pd: str = "SHUTTER", ot: str = "") -> Any:
    """Ρολό-aggregate: IfcShadingDevice (χωρίς δική του γεωμετρία) με τα μέρη του μέσω IfcRelAggregates."""
    e = ifcopenshell.api.run("root.create_entity", k.f, ifc_class="IfcShadingDevice", name=onoma)
    e.PredefinedType = pd
    if ot:
        e.ObjectType = ot
    ifcopenshell.api.run("spatial.assign_container", k.f, products=[e], relating_structure=k.orofos)
    ifcopenshell.api.run("aggregate.assign_object", k.f, products=meri, relating_object=e)
    return e


def test_userdefined_me_objecttype(tmp_path: Path) -> None:
    k = _Ktirio()
    rolo = _rolo_me_meri(k, "Ρ1", k.rolo(0.0), pd="USERDEFINED", ot="ROLLERSHUTTER")
    _rolo_me_meri(k, "Τ1", k.rolo(3.0), pd="USERDEFINED", ot="AWNING")
    a = k.grapse(tmp_path / "a.ifc")
    ap = efarmose(a, tmp_path / "b.ifc", Rythmiseis(predefined=("USERDEFINED:ROLLERSHUTTER",)))
    assert ap.anafora["synopsi"]["rola"] == 1 and ap.anafora["synopsi"]["me_arthrosi"] == 1
    (r,) = ap.anafora["rola"]
    assert (r["gid"], r["predefined"], r["predefined_apo"]) == (rolo.GlobalId, "USERDEFINED:ROLLERSHUTTER", "στοιχείο")
    # σκέτο USERDEFINED πιάνει κάθε USERDEFINED σκίαστρο (η παλιά συμπεριφορά)
    ap2 = efarmose(a, tmp_path / "c.ifc", Rythmiseis(predefined=("USERDEFINED",)))
    assert ap2.anafora["synopsi"]["me_arthrosi"] == 2


def test_predefined_apo_ton_typo(tmp_path: Path) -> None:
    k = _Ktirio()
    rolo = _rolo_me_meri(k, "Ρ2", k.rolo(0.0), pd="NOTDEFINED")
    t = ifcopenshell.api.run("root.create_entity", k.f, ifc_class="IfcShadingDeviceType", name="Τύπος ρολού")
    t.PredefinedType = "SHUTTER"
    ifcopenshell.api.run("type.assign_type", k.f, related_objects=[rolo], relating_type=t)
    ap = efarmose(k.grapse(tmp_path / "a.ifc"), tmp_path / "b.ifc")
    assert ap.anafora["synopsi"]["me_arthrosi"] == 1
    (r,) = ap.anafora["rola"]
    assert (r["gid"], r["predefined"], r["predefined_apo"]) == (rolo.GlobalId, "SHUTTER", "τύπος")


def test_kourtina_pano_apo_to_kouti(tmp_path: Path) -> None:
    k = _Ktirio()
    kouti_kato = k.stoixeio("IfcShadingDevice", "ΚΟΥΤΙ_ΡΟΛΟΥ", 0.0, 0.0, 1.0, 0.2)  # κουτί κάτω από την κουρτίνα
    _rolo_me_meri(k, "Ρ3", [*k.rolo(0.0, kouti=False), kouti_kato])
    ap = efarmose(k.grapse(tmp_path / "a.ifc"), tmp_path / "b.ifc")
    assert ap.anafora["synopsi"]["me_arthrosi"] == 0
    (x,) = ap.anafora["paraleipseis"]
    assert x["logos"] == "η κουρτίνα δεν είναι κάτω από το κουτί"


def test_meros_xoris_geometria(tmp_path: Path) -> None:
    k = _Ktirio()
    xoris = ifcopenshell.api.run("root.create_entity", k.f, ifc_class="IfcShadingDevice", name="ΦΥΛΛΑΡΑΚΙ_9")
    xoris.PredefinedType = "SHUTTER"
    _rolo_me_meri(k, "Ρ4", [*k.rolo(0.0), xoris])
    ap = efarmose(k.grapse(tmp_path / "a.ifc"), tmp_path / "b.ifc")
    assert ap.anafora["synopsi"]["me_arthrosi"] == 0
    (x,) = ap.anafora["paraleipseis"]
    assert x["logos"] == "κουτί ή μέρος της κουρτίνας χωρίς γεωμετρία"


def test_mi_efarmosimo_grafei_kommati(tmp_path: Path) -> None:
    k = _Ktirio()
    agnosto = k.stoixeio("IfcShadingDevice", "ΒΙΔΑ", 1.6, 2.2, 0.05, 0.05)
    k.koufoma("IfcWindow", "Π5", [*k.rolo(0.0), *k.rolo(1.5), agnosto])
    ap = efarmose(k.grapse(tmp_path / "a.ifc"), tmp_path / "b.ifc")
    (x,) = ap.anafora["mi_efarmosimo"]
    assert x["gid"] == agnosto.GlobalId and x["kommati"] == 2


# --- #419: τα πέντε μικρά του ελέγχου του #417


def _typos(k: _Ktirio, stoixeia: list[Any], pd: str, et: str | None = None) -> None:
    """Δίνει στα στοιχεία κοινό IfcShadingDeviceType με αυτό το PredefinedType και ElementType."""
    t = ifcopenshell.api.run("root.create_entity", k.f, ifc_class="IfcShadingDeviceType", name="Τύπος")
    t.PredefinedType, t.ElementType = pd, et
    ifcopenshell.api.run("type.assign_type", k.f, related_objects=stoixeia, relating_type=t)


@pytest.mark.parametrize(
    ("pd", "ot", "typos", "anamenetai"),
    [
        # το ObjectType μετρά μόνο με USERDEFINED
        ("SHUTTER", "ROLLERSHUTTER", None, ("SHUTTER", "", "στοιχείο")),
        ("NOTDEFINED", "ROLLERSHUTTER", None, ("NOTDEFINED", "", "στοιχείο")),
        ("NOTDEFINED", None, ("SHUTTER", "Χ"), ("SHUTTER", "", "τύπος")),
        # USERDEFINED χωρίς ObjectType: το ElementType του USERDEFINED τύπου
        ("USERDEFINED", None, ("USERDEFINED", "ROLLERSHUTTER"), ("USERDEFINED", "ROLLERSHUTTER", "στοιχείο")),
        ("USERDEFINED", "ΔΙΚΟ", ("USERDEFINED", "ROLLERSHUTTER"), ("USERDEFINED", "ΔΙΚΟ", "στοιχείο")),
        ("USERDEFINED", None, ("SHUTTER", "Χ"), ("USERDEFINED", "", "στοιχείο")),
        ("USERDEFINED", None, None, ("USERDEFINED", "", "στοιχείο")),
        ("NOTDEFINED", None, ("USERDEFINED", "ROLLERSHUTTER"), ("USERDEFINED", "ROLLERSHUTTER", "τύπος")),
    ],
)
def test_typos_stoixeiou(
    pd: str, ot: str | None, typos: tuple[str, str] | None, anamenetai: tuple[str, str, str]
) -> None:
    k = _Ktirio()
    e = ifcopenshell.api.run("root.create_entity", k.f, ifc_class="IfcShadingDevice", name="Ρ")
    if typos:
        _typos(k, [e], *typos)
    e.PredefinedType, e.ObjectType = pd, ot  # μετά την ανάθεση τύπου, που μπορεί να αλλάξει τα πεδία
    assert typos_stoixeiou(e) == anamenetai


def test_userdefined_pairnei_to_elementtype(tmp_path: Path) -> None:
    k = _Ktirio()
    rolo = _rolo_me_meri(k, "Ρ5", k.rolo(0.0), pd="USERDEFINED")
    _typos(k, [rolo], "USERDEFINED", "ROLLERSHUTTER")
    rolo.PredefinedType = "USERDEFINED"
    r = Rythmiseis(predefined=("USERDEFINED:ROLLERSHUTTER",))
    ap = efarmose(k.grapse(tmp_path / "a.ifc"), tmp_path / "b.ifc", r)
    (x,) = ap.anafora["rola"]
    assert (x["gid"], x["predefined"]) == (rolo.GlobalId, "USERDEFINED:ROLLERSHUTTER")


def test_xyma_meri_grafoun_predefined_kai_eidi_apo_ton_typo(tmp_path: Path) -> None:
    k = _Ktirio()
    a, b = k.rolo(0.0), k.rolo(1.5, kouti=False)
    _typos(k, [a[0], *b], "SHUTTER")
    for m in (a[0], *b):
        m.PredefinedType = "NOTDEFINED"
    k.koufoma("IfcWindow", "Π6", [*a, *b])
    ap = efarmose(k.grapse(tmp_path / "a.ifc"), tmp_path / "b.ifc")
    (r,) = ap.anafora["rola"]
    assert (r["kommati"], r["predefined"], r["predefined_apo"]) == (1, "SHUTTER", "στοιχείο, τύπος")
    (x,) = ap.anafora["paraleipseis"]
    assert (x["kommati"], x["predefined"], x["predefined_apo"]) == (2, "SHUTTER", "τύπος")
    assert x["logos"].endswith("μέρη: IfcShadingDevice/SHUTTER ×6")


@pytest.mark.parametrize("lathos", ["USERDEFINED:", "USERDEFINED: ", "SHUTTER:ROLLERSHUTTER"])
def test_akyros_kanonas_predefined(lathos: str) -> None:
    with pytest.raises(ValueError, match="predefined"):
        fortose_rythmiseis(None, predefined=["SHUTTER", lathos])
