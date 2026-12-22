"""Ανάγνωση και ενημέρωση αρχείων BCF (2.1 και 3.0) με τον τυπικό τρόπο: zip + XML.

Επιβεβαιωμένο μόνο ό,τι χρειάζεται: φάκελος ανά GUID θέματος, `markup.bcf` (Topic: Guid, TopicType, TopicStatus,
Labels), αρχεία `*.bcfv` με `Components/Selection/Component@IfcGuid`. Η θέση του σχολίου στο
`markup.bcf` (2.1: παιδί του Markup μετά το Topic· 3.0: μέσα σε `Comments`) ΔΕΝ έχει επιβεβαιωθεί από το
επίσημο σχήμα (xsd)· ελέγξτε το άνοιγμα στο BIMcollab / Bonsai πριν από την παραγωγική χρήση.
"""

from __future__ import annotations

import datetime as dt
import uuid
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree as ET


@dataclass
class Thema:
    guid: str
    titlos: str
    tipos: str
    katastasi: str
    etiketes: list[str]
    guids_stoixeion: list[str] = field(default_factory=list)
    markup: str = ""  # διαδρομή μέσα στο zip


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
            )
            fakelos = onoma[: -len("markup.bcf")]
            for v in sorted(z.namelist()):
                if v.startswith(fakelos) and v.endswith(".bcfv"):
                    vp = ET.fromstring(z.read(v))
                    for c in vp.iter():
                        if _topos(c.tag) == "Selection":
                            th.guids_stoixeion += [str(x.get("IfcGuid", "")) for x in c if x.get("IfcGuid")]
            themata.append(th)
    return themata


def _sxolio(ekd: str, keimeno: str, syggrafeas: str) -> ET.Element:
    s = ET.Element("Comment", {"Guid": str(uuid.uuid4())})
    ET.SubElement(s, "Date").text = dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    ET.SubElement(s, "Author").text = syggrafeas
    ET.SubElement(s, "Comment").text = keimeno
    return s


def grapse(bcf: Path, exodos: Path, allages: dict[str, tuple[str, str]], katastasi: str, syggrafeas: str) -> None:
    """Νέο BCF: σε κάθε θέμα (guid → (markup, κείμενο)) προστίθεται σχόλιο και αλλάζει η κατάσταση."""
    if exodos.exists():
        raise ValueError(f"δεν γράφεται πάνω σε υπάρχον αρχείο: {exodos}")
    with zipfile.ZipFile(bcf) as zi, zipfile.ZipFile(exodos, "w", zipfile.ZIP_DEFLATED) as zo:
        ekd = ekdosi(zi)
        markups = {v[0]: g for g, v in allages.items()}
        for it in zi.infolist():
            data = zi.read(it.filename)
            if it.filename in markups:
                guid = markups[it.filename]
                keimeno = allages[guid][1]
                m = ET.fromstring(data)
                tl = _paidia(m, "Topic")[0]
                tl.set("TopicStatus", katastasi)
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
            zo.writestr(it, data)
