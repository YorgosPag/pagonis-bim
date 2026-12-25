"""Ανάγνωση και ενημέρωση αρχείων BCF (2.1 και 3.0) με τον τυπικό τρόπο: zip + XML.

Επιβεβαιωμένο μόνο ό,τι χρειάζεται: φάκελος ανά GUID θέματος, `markup.bcf` (Topic: Guid, TopicType, TopicStatus,
Labels), αρχεία `*.bcfv` με `Components/Selection/Component@IfcGuid` και (προαιρετικά) κουτί τομής ως έξι
`ClippingPlanes/ClippingPlane` (Location + Direction· η κατεύθυνση δείχνει προς το μέρος που κρύβεται). Η θέση του
σχολίου στο `markup.bcf` (2.1: παιδί του Markup μετά το Topic· 3.0: μέσα σε `Comments`) ΔΕΝ έχει επιβεβαιωθεί από το
επίσημο σχήμα (xsd)· ελέγξτε το άνοιγμα στο BIMcollab / Bonsai πριν από την παραγωγική χρήση.
"""

from __future__ import annotations

import datetime as dt
import uuid
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree as ET

Kouti = tuple[float, float, float, float, float, float]  # xmin, ymin, zmin, xmax, ymax, zmax


@dataclass
class Thema:
    guid: str
    titlos: str
    tipos: str
    katastasi: str
    etiketes: list[str]
    guids_stoixeion: list[str] = field(default_factory=list)
    markup: str = ""  # διαδρομή μέσα στο zip
    perigrafi: str = ""  # Description· μόνο για άνθρωπο, ποτέ πηγή τιμών
    kouti: Kouti | None = None  # κουτί τομής του πρώτου viewpoint που το έχει (m, άξονες IFC)


@dataclass
class NeoThema:
    """Νέο θέμα που γράφει η εντολή (π.χ. «θέλει απόφαση»): markup + ένα viewpoint με τα στοιχεία."""

    guid: str
    titlos: str
    tipos: str
    katastasi: str
    perigrafi: str
    guids_stoixeion: list[str]
    sxetika: list[str] = field(default_factory=list)  # RelatedTopics
    kouti: Kouti | None = None  # κουτί τομής (section box) του viewpoint, σε m και άξονες IFC


def _topos(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _paidia(el: ET.Element, onoma: str) -> list[ET.Element]:
    return [c for c in el if _topos(c.tag) == onoma]


def _keimeno(el: ET.Element, onoma: str) -> str:
    p = _paidia(el, onoma)
    return (p[0].text or "").strip() if p else ""


def ekdosi(z: zipfile.ZipFile) -> str:
    try:
        r = ET.fromstring(z.read("bcf.version"))
    except KeyError:
        return ""
    return str(r.get("VersionId", ""))


def diavase(bcf: Path) -> list[Thema]:
    themata: list[Thema] = []
    with zipfile.ZipFile(bcf) as z:
        for onoma in sorted(z.namelist()):
            if not onoma.endswith("markup.bcf"):
                continue
            m = ET.fromstring(z.read(onoma))
            tl = _paidia(m, "Topic")
            if not tl:
                continue
            t = tl[0]
            et = [(x.text or "").strip() for lb in _paidia(t, "Labels") for x in lb] + [
                (x.text or "").strip() for x in _paidia(t, "Labels")
            ]
            th = Thema(
                guid=str(t.get("Guid", "")),
                titlos=_keimeno(t, "Title"),
                tipos=str(t.get("TopicType", "")),
                katastasi=str(t.get("TopicStatus", "")),
                etiketes=[e for e in et if e],
                markup=onoma,
                perigrafi=_keimeno(t, "Description"),
            )
            fakelos = onoma[: -len("markup.bcf")]
            for v in sorted(z.namelist()):
                if v.startswith(fakelos) and v.endswith(".bcfv"):
                    vp = ET.fromstring(z.read(v))
                    for c in vp.iter():
                        if _topos(c.tag) == "Selection":
                            th.guids_stoixeion += [str(x.get("IfcGuid", "")) for x in c if x.get("IfcGuid")]
                    if th.kouti is None:
                        th.kouti = _kouti_apo_epipeda(vp)
            themata.append(th)
    return themata


def _sxolio(ekd: str, keimeno: str, syggrafeas: str) -> ET.Element:
    s = ET.Element("Comment", {"Guid": str(uuid.uuid4())})
    ET.SubElement(s, "Date").text = dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    ET.SubElement(s, "Author").text = syggrafeas
    ET.SubElement(s, "Comment").text = keimeno
    return s


def _imerominia() -> str:
    return dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _neo_markup(ekd: str, th: NeoThema, syggrafeas: str, vp_guid: str) -> bytes:
    """Markup νέου θέματος. 3.0: RelatedTopics / Viewpoints μέσα στο Topic· 2.1: RelatedTopic στο Topic,
    Viewpoints παιδί του Markup."""
    m = ET.Element("Markup")
    t = ET.SubElement(m, "Topic", {"Guid": th.guid, "TopicType": th.tipos, "TopicStatus": th.katastasi})
    ET.SubElement(t, "Title").text = th.titlos
    ET.SubElement(t, "CreationDate").text = _imerominia()
    ET.SubElement(t, "CreationAuthor").text = syggrafeas
    ET.SubElement(t, "Description").text = th.perigrafi
    if ekd.startswith("3"):
        if th.sxetika:
            rt = ET.SubElement(t, "RelatedTopics")
            for g in th.sxetika:
                ET.SubElement(rt, "RelatedTopic", {"Guid": g})
        vps = ET.SubElement(t, "Viewpoints")
        ET.SubElement(ET.SubElement(vps, "ViewPoint", {"Guid": vp_guid}), "Viewpoint").text = "viewpoint.bcfv"
    else:
        for g in th.sxetika:
            ET.SubElement(t, "RelatedTopic", {"Guid": g})
        ET.SubElement(ET.SubElement(m, "Viewpoints", {"Guid": vp_guid}), "Viewpoint").text = "viewpoint.bcfv"
    out: bytes = ET.tostring(m, encoding="utf-8", xml_declaration=True)
    return out


def _simeio(goneas: ET.Element, onoma: str, x: float, y: float, z: float) -> None:
    s = ET.SubElement(goneas, onoma)
    for k, v in (("X", x), ("Y", y), ("Z", z)):
        ET.SubElement(s, k).text = repr(float(v))


def _kouti_apo_epipeda(vp: ET.Element) -> Kouti | None:
    """Κουτί από έξι επίπεδα τομής παράλληλα στους άξονες (ένα ανά πλευρά)· αλλιώς ``None``."""
    akra: dict[tuple[int, int], float] = {}
    for cp in vp.iter():
        if _topos(cp.tag) != "ClippingPlane":
            continue
        try:
            loc = [float(_keimeno(_paidia(cp, "Location")[0], k)) for k in "XYZ"]
            dir_ = [float(_keimeno(_paidia(cp, "Direction")[0], k)) for k in "XYZ"]
        except (IndexError, ValueError):
            return None
        axones = [i for i, v in enumerate(dir_) if abs(v) > 1e-9]
        if len(axones) != 1:
            return None
        i = axones[0]
        akra[(i, 1 if dir_[i] > 0 else -1)] = loc[i]
    if len(akra) != 6:
        return None
    k = (akra[(0, -1)], akra[(1, -1)], akra[(2, -1)], akra[(0, 1)], akra[(1, 1)], akra[(2, 1)])
    return k if k[0] <= k[3] and k[1] <= k[4] and k[2] <= k[5] else None


def _viewpoint(vp_guid: str, guids_stoixeion: list[str], kouti: Kouti | None = None) -> bytes:
    v = ET.Element("VisualizationInfo", {"Guid": vp_guid})
    sel = ET.SubElement(ET.SubElement(v, "Components"), "Selection")
    for g in guids_stoixeion:
        ET.SubElement(sel, "Component", {"IfcGuid": g})
    if kouti is not None:
        cps = ET.SubElement(v, "ClippingPlanes")
        for i in range(3):
            for proshmo, timi in ((-1, kouti[i]), (1, kouti[i + 3])):
                cp = ET.SubElement(cps, "ClippingPlane")
                loc = [0.0, 0.0, 0.0]
                loc[i] = timi
                d = [0.0, 0.0, 0.0]
                d[i] = float(proshmo)
                _simeio(cp, "Location", *loc)
                _simeio(cp, "Direction", *d)
    out: bytes = ET.tostring(v, encoding="utf-8", xml_declaration=True)
    return out


def neo_arxeio(exodos: Path, themata: list[NeoThema], syggrafeas: str, ekdosi_bcf: str = "3.0") -> Path:
    """Νέο αρχείο BCF μόνο με τα δοσμένα θέματα (ένα viewpoint ανά θέμα, Selection = τα στοιχεία του).

    Γράφεται πρώτα σε προσωρινό και μετά μετονομάζεται: ο αναγνώστης (worker) δεν βλέπει ποτέ μισό zip.
    """
    exodos = Path(exodos)
    exodos.parent.mkdir(parents=True, exist_ok=True)
    tmp = exodos.with_name(exodos.name + ".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("bcf.version", f'<?xml version="1.0" encoding="utf-8"?><Version VersionId="{ekdosi_bcf}"/>')
        for th in themata:
            vp = str(uuid.uuid4())
            z.writestr(f"{th.guid}/markup.bcf", _neo_markup(ekdosi_bcf, th, syggrafeas, vp))
            z.writestr(f"{th.guid}/viewpoint.bcfv", _viewpoint(vp, th.guids_stoixeion, th.kouti))
    tmp.replace(exodos)
    return exodos


_SEIRA_EPEKTASEON = ("TopicTypes", "TopicStatuses", "Priorities", "TopicLabels", "Users", "SnippetTypes", "Stages")


def _epektaseis(data: bytes | None, tipoi: list[str], katastaseis: list[str]) -> bytes:
    """extensions.xml (BCF 3.0) με τους τύπους / καταστάσεις που χρησιμοποιούνται, στη σειρά του σχήματος."""
    r = ET.fromstring(data) if data else ET.Element("Extensions")
    for lista, onoma, timi in (("TopicTypes", "TopicType", tipoi), ("TopicStatuses", "TopicStatus", katastaseis)):
        omada = _paidia(r, lista)
        if not omada:
            thesi = sum(1 for c in r if _topos(c.tag) in _SEIRA_EPEKTASEON[: _SEIRA_EPEKTASEON.index(lista)])
            omada = [ET.Element(lista)]
            r.insert(thesi, omada[0])
        yparxoun = {(c.text or "").strip() for c in omada[0]}
        for x in sorted(set(timi) - yparxoun):
            ET.SubElement(omada[0], onoma).text = x
    out: bytes = ET.tostring(r, encoding="utf-8", xml_declaration=True)
    return out


def grapse(
    bcf: Path,
    exodos: Path,
    allages: dict[str, tuple[str, str]],
    katastasi: str,
    syggrafeas: str,
    *,
    katastaseis: dict[str, str] | None = None,
    nea: list[NeoThema] | None = None,
) -> None:
    """Νέο BCF: σε κάθε θέμα (guid → (markup, κείμενο)) προστίθεται σχόλιο και αλλάζει η κατάσταση (`katastasi`, ή
    ανά θέμα από το `katastaseis`)· τα `nea` γράφονται ως νέα θέματα. Στο 3.0 το extensions.xml συμπληρώνεται με
    όσους τύπους και καταστάσεις χρησιμοποιούνται."""
    katastaseis = katastaseis or {}
    nea = nea or []
    if exodos.exists():
        raise ValueError(f"δεν γράφεται πάνω σε υπάρχον αρχείο: {exodos}")
    with zipfile.ZipFile(bcf) as zi, zipfile.ZipFile(exodos, "w", zipfile.ZIP_DEFLATED) as zo:
        ekd = ekdosi(zi)
        markups = {v[0]: g for g, v in allages.items()}
        epektasi = ekd.startswith("3") and bool(nea or katastaseis or allages)
        tipoi = sorted({th.tipos for th in nea})
        kat = sorted({th.katastasi for th in nea} | {katastaseis.get(g, katastasi) for g in allages})
        for it in zi.infolist():
            data = zi.read(it.filename)
            if it.filename in markups:
                guid = markups[it.filename]
                keimeno = allages[guid][1]
                m = ET.fromstring(data)
                tl = _paidia(m, "Topic")[0]
                tl.set("TopicStatus", katastaseis.get(guid, katastasi))
                sx = _sxolio(ekd, keimeno, syggrafeas)
                if ekd.startswith("3"):
                    cw = _paidia(m, "Comments")
                    if not cw:
                        cw = [ET.Element("Comments")]
                        m.insert(list(m).index(tl) + 1, cw[0])
                    cw[0].append(sx)
                else:
                    thesi = max(
                        [list(m).index(tl)] + [list(m).index(c) for c in _paidia(m, "Comment")],
                    )
                    m.insert(thesi + 1, sx)
                data = ET.tostring(m, encoding="utf-8", xml_declaration=True)
            elif epektasi and it.filename == "extensions.xml":
                data = _epektaseis(data, tipoi, kat)
            zo.writestr(it, data)
        if epektasi and "extensions.xml" not in zi.namelist():
            zo.writestr("extensions.xml", _epektaseis(None, tipoi, kat))
        for th in nea:
            if any(n.startswith(th.guid + "/") for n in zi.namelist()):
                raise ValueError(f"το θέμα {th.guid} υπάρχει ήδη στο BCF")
            vp = str(uuid.uuid5(uuid.NAMESPACE_URL, th.guid + "/viewpoint"))
            zo.writestr(f"{th.guid}/markup.bcf", _neo_markup(ekd, th, syggrafeas, vp))
            zo.writestr(f"{th.guid}/viewpoint.bcfv", _viewpoint(vp, th.guids_stoixeion, th.kouti))
