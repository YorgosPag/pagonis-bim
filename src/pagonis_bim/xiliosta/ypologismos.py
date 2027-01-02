"""Σχετική αξία κάθε ιδιοκτησίας και πίνακες χιλιοστών (ADR-0011).

    W0 = κ_πρόσοψης · κ_μεγέθους · κ_ποιότητας
         · [ Σ(A · κ_ορόφου) + κ_μέσος · (A_ημιυπ · κ_ημιυπ + A_εξώστη · κ_εξώστη) ]
    κ_μέσος = Σ(A · κ_ορόφου) / ΣA
    W  = W0 + A_θέσης · κ_θέσης   (και A_αποθήκης · κ_αποθήκης: ξεχωριστή γραμμή ή μέσα στην κατοικία)
    m  = N · W / ΣW   → μεγαλύτερο υπόλοιπο στα δεκαδικά ψηφία της παραμέτρου `dekadika`, ώστε Σm = N

Η διανομή των αποθηκών χρησιμοποιεί το W0, που δεν περιέχει αποθήκες: έτσι δεν υπάρχει κύκλος.
Πράξεις με κλάσματα· στρογγυλοποίηση μόνο στην εμφάνιση (`PSIFIA`) και στα τελικά χιλιοστά.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from fractions import Fraction
from typing import Any

from .eisodos import elegxe_anafores
from .parametroi import KATO_APO_ISOGEIO, OROFOI, Parametros, klasma, rythmiseis
from .stroggylopoiisi import grafi, megalytero_ypoloipo, monades, se_meridio

SIMANSI = (
    "ΠΡΟΤΑΣΗ ΠΡΟΣ ΕΛΕΓΧΟ ΑΠΟ ΣΥΜΒΟΛΑΙΟΓΡΑΦΟ. Δεν είναι τελικός πίνακας: ισχύει μόνο ό,τι υπογραφεί στη συστατική πράξη."
)
EKDOSI_SXHMATOS = 3  # 3: δεκαδικά, `dekadika` σε κάθε πίνακα· το 2 είναι το πακέτο της σελίδας (pagonis-elegxoi)
PSIFIA = 6
VASEIS = {
    "mikto": "μικτό εμβαδόν κλειστών χώρων, με εξωτερικούς τοίχους (IPMS 3.1 χωρίς τους ανοιχτούς χώρους)",
    "katharo": "καθαρό εμβαδόν δαπέδου· μόνο προσωρινός πίνακας",
}
_KLEIDI_PROSVASIS = {
    "esoteriki": "k_apothikis_esoteriki",
    "akalyptos": "k_apothikis_akalyptos_epi_se",
    "dromos": "k_apothikis_dromos_epi_se",
}


def _ar(x: Fraction) -> float:
    return round(float(x), PSIFIA) + 0.0


def dianomi(w0: Mapping[str, Fraction], synolo: Fraction, elaxisto: Fraction) -> dict[str, Fraction]:
    """Μοιράζει `synolo` τ.μ. ανάλογα με το W0, με ελάχιστο ανά κατοικία. Όποια πέφτει κάτω από το ελάχιστο παίρνει
    το ελάχιστο και οι υπόλοιπες ξαναμοιράζονται ό,τι μένει. ValueError αν δεν φτάνουν για όλες."""
    if not w0:
        raise ValueError("καμία κατοικία δεν συμμετέχει στη διανομή")
    if any(w <= 0 for w in w0.values()):
        raise ValueError("η διανομή θέλει θετική αξία για κάθε κατοικία")
    if elaxisto * len(w0) > synolo:
        raise ValueError(
            f"{_ar(synolo)} τ.μ. δεν φτάνουν για {len(w0)} αποθήκες με ελάχιστο {_ar(elaxisto)} τ.μ. η καθεμία"
        )
    sto_elaxisto: set[str] = set()
    while True:
        eleftheres = {k: w for k, w in w0.items() if k not in sto_elaxisto}
        menei = synolo - elaxisto * len(sto_elaxisto)
        athroisma = sum(eleftheres.values(), Fraction(0))
        meridia = {k: menei * w / athroisma for k, w in eleftheres.items()}
        mikra = {k for k, m in meridia.items() if m < elaxisto}
        if not mikra:
            return {k: meridia.get(k, elaxisto) for k in w0}
        sto_elaxisto |= mikra


class _Ypologismos:
    def __init__(self, d: dict[str, Any]) -> None:
        self.d = d
        self.p: dict[str, Parametros] = rythmiseis(d.get("parametroi", {}))
        self.ktiria = {k["kodikos"]: k for k in d["ktiria"]}
        self.evrimata: list[dict[str, str]] = []

    def timi(self, onoma: str) -> Fraction:
        return klasma(self.p[onoma].timi)

    def evrima(self, eidos: str, antikeimeno: str, pedio: str, keimeno: str) -> None:
        e = {"eidos": eidos, "antikeimeno": antikeimeno, "pedio": pedio, "keimeno": keimeno}
        if e not in self.evrimata:
            self.evrimata.append(e)

    def leipei(self, antikeimeno: str, pedio: str, keimeno: str) -> None:
        self.evrima("leipei", antikeimeno, pedio, keimeno)

    def pedio(self, x: dict[str, Any], pedio: str, keimeno: str) -> Any:
        """Η τιμή του πεδίου, ή None με γραμμή «λείπει». Το 0 είναι τιμή, όχι έλλειψη."""
        if x.get(pedio) is None:
            self.leipei(x["kodikos"], pedio, keimeno)
        return x.get(pedio)

    def se(self, ktirio: str) -> Fraction | None:
        se = self.ktiria[ktirio].get("se")
        if se is None:
            self.leipei(ktirio, "se", "λείπει ο συντελεστής εμπορικότητας του δρόμου (επίσημοι πίνακες)")
            return None
        return klasma(se)

    def k_orofou(self, ktirio: str, orofos: int) -> Fraction | None:
        se = self.se(ktirio)
        if se is None:
            return None
        klimaka = self.p["k_orofou"].timi
        orio = max((o for o in klimaka if klasma(o) <= se), key=klasma)
        kleidi = KATO_APO_ISOGEIO if orofos < 0 else str(min(orofos, int(OROFOI[-1])))
        return klasma(klimaka[orio][kleidi])

    def _dikos_i_genikos(self, x: dict[str, Any], onoma: str) -> tuple[Fraction, str]:
        """Συντελεστής της ίδιας της ιδιοκτησίας, αν δόθηκε, αλλιώς η γενική παράμετρος· μαζί με την πηγή του."""
        if onoma in x:
            return klasma(x[onoma]["timi"]), str(x[onoma]["pigi"])
        return self.timi(onoma), self.p[onoma].pigi

    def katoikia(self, k: dict[str, Any]) -> dict[str, Any]:
        """Ανάλυση του W0 μιας κατοικίας. `_w0` = None αν λείπει οτιδήποτε."""
        kod = k["kodikos"]
        ktirio = self.pedio(k, "ktirio", "λείπει το κτίριο της κατοικίας")
        prosopsi = self.pedio(k, "prosopsi", "λείπει η πρόσοψη (δρόμοι ή ακάλυπτος)")
        hmi = self.pedio(k, "hmiypaithrioi_m2", "λείπει το εμβαδόν ημιυπαίθριων (γράψε 0 αν δεν έχει)")
        exo = self.pedio(k, "exostes_m2", "λείπει το εμβαδόν εξωστών (γράψε 0 αν δεν έχει)")
        if not k.get("epipeda"):
            self.leipei(kod, "epipeda", "λείπουν οι όροφοι και τα εμβαδά της κατοικίας")
        epipeda = []
        plires = True
        kleisto = zygismeno = Fraction(0)
        for e in k.get("epipeda", []):
            a = None if e.get("kleisto_m2") is None else klasma(e["kleisto_m2"])
            if a is None:
                self.leipei(
                    kod, "kleisto_m2", f"όροφος {e['orofos']}: λείπει το εμβαδόν ({VASEIS[self.d['vasi_emvadou']]})"
                )
            if "k_orofou" in e:
                ko: Fraction | None = klasma(e["k_orofou"]["timi"])
                pigi = str(e["k_orofou"]["pigi"])
            else:
                ko = None if ktirio is None else self.k_orofou(ktirio, e["orofos"])
                pigi = self.p["k_orofou"].pigi
            epipeda.append(
                {
                    "orofos": e["orofos"],
                    "kleisto_m2": None if a is None else _ar(a),
                    "k_orofou": None if ko is None else _ar(ko),
                    "k_orofou_pigi": pigi,
                    "ginomeno": None if a is None or ko is None else _ar(a * ko),
                }
            )
            if a is None or ko is None:
                plires = False
            else:
                kleisto += a
                zygismeno += a * ko
        k_meg, pigi_meg = self._dikos_i_genikos(k, "k_megethous")
        k_poi, pigi_poi = self._dikos_i_genikos(k, "k_poiotitas")
        ap: dict[str, Any] = {
            "kodikos": kod,
            "ktirio": ktirio,
            "epipeda": epipeda,
            "kleisto_m2": None,
            "k_mesos": None,
            "hmiypaithrioi_m2": None if hmi is None else _ar(klasma(hmi)),
            "exostes_m2": None if exo is None else _ar(klasma(exo)),
            "anoixtoi_isodynamo_m2": None,
            "prosopsi": prosopsi,
            "k_prosopsis": None if prosopsi is None else _ar(klasma(self.p["k_prosopsis"].timi[prosopsi])),
            "k_megethous": _ar(k_meg),
            "k_megethous_pigi": pigi_meg,
            "k_poiotitas": _ar(k_poi),
            "k_poiotitas_pigi": pigi_poi,
            "w0": None,
            "_w0": None,
            "_kleisto": None,
        }
        if plires and epipeda:
            k_mesos = zygismeno / kleisto
            ap |= {"kleisto_m2": _ar(kleisto), "k_mesos": _ar(k_mesos), "_kleisto": kleisto}
            if ktirio is not None and prosopsi is not None and hmi is not None and exo is not None:
                anoixtoi = klasma(hmi) * self.timi("k_hmiypaithriou") + klasma(exo) * self.timi("k_exosti")
                k_pros = klasma(self.p["k_prosopsis"].timi[prosopsi])
                w0 = k_pros * k_meg * k_poi * (zygismeno + k_mesos * anoixtoi)
                ap |= {"anoixtoi_isodynamo_m2": _ar(anoixtoi), "w0": _ar(w0), "_w0": w0}
        return ap

    def apothiki(self, a: dict[str, Any]) -> dict[str, Any]:
        kod = a["kodikos"]
        emvado = self.pedio(
            a, "emvado_m2", "λείπει το εμβαδόν της αποθήκης από το σχέδιο (ο στόχος δεν το αντικαθιστά)"
        )
        k: Fraction | None = None
        se: Fraction | None = None
        if "k_apothikis" in a:
            k, pigi = klasma(a["k_apothikis"]["timi"]), str(a["k_apothikis"]["pigi"])
        else:
            pigi = ""
            orofos = self.pedio(a, "orofos", "λείπει ο όροφος της αποθήκης")
            if orofos is not None and orofos >= 0:
                self.leipei(kod, "k_apothikis", "αποθήκη πάνω από το υπόγειο: ο συντελεστής της δίνεται ρητά, με πηγή")
            elif orofos is not None:
                prosvasi = self.pedio(a, "prosvasi", "λείπει από πού μπαίνει κανείς στην αποθήκη")
                if prosvasi is not None:
                    onoma = _KLEIDI_PROSVASIS[prosvasi]
                    pigi = self.p[onoma].pigi
                    if onoma.endswith("_epi_se"):
                        se = self.se(a["ktirio"])
                        k = None if se is None else self.timi(onoma) * se
                    else:
                        k = self.timi(onoma)
        w = None if emvado is None or k is None else klasma(emvado) * k
        return {
            "kodikos": kod,
            "ktirio": a["ktirio"],
            "katoikia": a["katoikia"],
            "emvado_m2": None if emvado is None else _ar(klasma(emvado)),
            "se": None if se is None else _ar(se),
            "k_apothikis": None if k is None else _ar(k),
            "k_apothikis_pigi": pigi,
            "w": None if w is None else _ar(w),
            "_w": w,
        }

    def theseis(self) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        """Οι θέσεις με την αξία τους, και αν μετρούν τελικά (`thesi_metra`)."""
        epilogi = self.p["thesi_metra"].timi
        demenes = [t for t in self.d["theseis"] if t["katoikia"] is not None]
        metroun, logos = epilogi != "pote", f"παράμετρος thesi_metra = {epilogi}"
        if epilogi == "auto":
            ana: dict[str, Counter[tuple[str, int]]] = {k["kodikos"]: Counter() for k in self.d["katoikies"]}
            for t in demenes:
                oximata = self.pedio(t, "oximata", "λείπει πόσα αυτοκίνητα χωρά η θέση")
                ana[t["katoikia"]][(t["eidos"], oximata or 0)] += 1
            metroun = len({frozenset(c.items()) for c in ana.values()}) > 1
            logos = (
                "auto: οι κατοικίες δεν έχουν ισοδύναμες θέσεις, άρα η θέση αλλάζει την αξία"
                if metroun
                else "auto: όλες οι κατοικίες έχουν ισοδύναμες θέσεις (ή καμία), άρα η αξία τους δεν μπαίνει"
            )
        ap = []
        for t in self.d["theseis"]:
            onoma = f"k_thesis_{t['eidos']}"
            k = self.timi(onoma)
            w: Fraction | None = Fraction(0)
            emvado = t.get("emvado_m2")
            if metroun and t["katoikia"] is not None:
                emvado = self.pedio(t, "emvado_m2", "λείπει το εμβαδόν της θέσης")
                w = None if emvado is None else klasma(emvado) * k
            ap.append(
                {
                    "kodikos": t["kodikos"],
                    "katoikia": t["katoikia"],
                    "eidos": t["eidos"],
                    "oximata": t.get("oximata"),
                    "emvado_m2": None if emvado is None else _ar(klasma(emvado)),
                    "k_thesis": _ar(k),
                    "k_thesis_pigi": self.p[onoma].pigi,
                    "w": None if w is None else _ar(w),
                    "_w": w,
                }
            )
        me_thesi = {t["katoikia"] for t in demenes}
        return ap, {
            "metroun": metroun,
            "logos": logos,
            "katoikies_xoris_thesi": sorted({k["kodikos"] for k in self.d["katoikies"]} - me_thesi),
        }

    def k_anelkystira(self, k: dict[str, Any]) -> tuple[Fraction | None, int | None, str]:
        """(συντελεστής, όροφος χρήσης, πηγή ή λόγος εξαίρεσης)."""
        if "exairesi_anelkystira" in k:
            return Fraction(0), None, f"εξαίρεση: {k['exairesi_anelkystira']['logos']}"
        epipeda = k.get("epipeda", [])
        orofos: int | None = k.get("orofos_anelkystira")
        if orofos is None and len(epipeda) == 1:
            orofos = epipeda[0]["orofos"]
        if "k_anelkystira" in k:
            return klasma(k["k_anelkystira"]["timi"]), orofos, str(k["k_anelkystira"]["pigi"])
        if orofos is None:
            if epipeda:
                self.leipei(
                    k["kodikos"],
                    "orofos_anelkystira",
                    "κατοικία σε περισσότερα επίπεδα: σε ποιον όροφο παίρνει ανελκυστήρα;",
                )
            return None, None, ""
        if orofos < 0:
            self.leipei(k["kodikos"], "k_anelkystira", "υπόγειο: δεν υπάρχει συντελεστής ανελκυστήρα, δίνεται ρητά")
            return None, orofos, ""
        if orofos == 0:
            if not self.p["k_anelkystira_isogeio"].allaxe:
                self.evrima(
                    "proeidopoiisi",
                    k["kodikos"],
                    "k_anelkystira_isogeio",
                    f"ισόγειο με την προεπιλογή {_ar(self.timi('k_anelkystira_isogeio'))}, που ισχύει μόνο με βατό "
                    "δώμα· δήλωσε στο parametroi την τιμή (0 αν δεν είναι βατό), με πηγή",
                )
            return self.timi("k_anelkystira_isogeio"), orofos, self.p["k_anelkystira_isogeio"].pigi
        timi = self.timi("k_anelkystira_protos") + (orofos - 1) * self.timi("k_anelkystira_vima")
        return timi, orofos, self.p["k_anelkystira_vima"].pigi

    def pinakas(self, kodikos: str, titlos: str, grammes: list[dict[str, Any]]) -> dict[str, Any]:
        """Πίνακας από γραμμές με `kodikos`, `eidos`, `_varos` (και ό,τι άλλο εξηγεί το βάρος)."""
        n, dekadika = int(self.p["n"].timi), int(self.p["dekadika"].timi)
        meridia = megalytero_ypoloipo({g["kodikos"]: g["_varos"] for g in grammes}, monades(n, dekadika))
        monada = monades(1, dekadika)
        exodos = []
        for g in grammes:
            m = meridia[g["kodikos"]]
            exodos.append(
                {
                    **{k: v for k, v in g.items() if not k.startswith("_")},
                    "varos": _ar(m.varos),
                    "akrives": _ar(m.akrives / monada),
                    "akeraio": se_meridio(m.akeraio, dekadika),
                    "ypoloipo": _ar(m.ypoloipo / monada),
                    "xiliosta": se_meridio(m.teliko, dekadika),
                }
            )
        ana_varos: dict[Fraction, list[str]] = {}
        for g in grammes:
            ana_varos.setdefault(g["_varos"], []).append(g["kodikos"])
        for idia in ana_varos.values():
            if len({meridia[k].teliko for k in idia}) > 1:
                self.evrima(
                    "proeidopoiisi",
                    kodikos,
                    "xiliosta",
                    f"ίδια αξία αλλά {grafi(se_meridio(1, dekadika), dekadika)} διαφορά από τη στρογγυλοποίηση: "
                    + ", ".join(f"{k} = {grafi(se_meridio(meridia[k].teliko, dekadika), dekadika)}" for k in idia),
                )
        return {
            "kodikos": kodikos,
            "titlos": titlos,
            "n": n,
            "dekadika": dekadika,
            "athroisma_varon": _ar(sum((g["_varos"] for g in grammes), Fraction(0))),
            "athroisma": se_meridio(sum(m.teliko for m in meridia.values()), dekadika),
            "_monades": {k: m.teliko for k, m in meridia.items()},
            "grammes": exodos,
        }


def _dianomes(
    y: _Ypologismos, katoikies: list[dict[str, Any]], apothikes: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    ap = []
    for x in y.d["dianomes"]:
        ktirio = x["ktirio"]
        onoma = f"dianomi {ktirio}"
        if x.get("emvado_m2") is None:
            y.leipei(onoma, "emvado_m2", "λείπει το διαθέσιμο εμβαδόν αποθηκών του κτιρίου")
        mesa = [k for k in katoikies if k["ktirio"] == ktirio and k["kodikos"] not in x["exairountai"]]
        stoxoi: dict[str, Fraction] = {}
        if x.get("emvado_m2") is not None and all(k["_w0"] is not None for k in mesa):
            try:
                stoxoi = dianomi({k["kodikos"]: k["_w0"] for k in mesa}, klasma(x["emvado_m2"]), y.timi("s_min"))
            except ValueError as e:
                y.evrima("provlima", onoma, "emvado_m2", str(e))
        grammes = []
        for k in mesa:
            sxediou = [a["emvado_m2"] for a in apothikes if a["katoikia"] == k["kodikos"]]
            stoxos = stoxoi.get(k["kodikos"])
            pragmatiko = None if not sxediou or None in sxediou else round(sum(sxediou), PSIFIA)
            grammes.append(
                {
                    "katoikia": k["kodikos"],
                    "w0": k["w0"],
                    "stoxos_m2": None if stoxos is None else _ar(stoxos),
                    "sxediou_m2": pragmatiko,
                    "apoklisi_m2": None
                    if stoxos is None or pragmatiko is None
                    else round(pragmatiko - _ar(stoxos), PSIFIA),
                }
            )
        ap.append(
            {
                "ktirio": ktirio,
                "emvado_m2": None if x.get("emvado_m2") is None else _ar(klasma(x["emvado_m2"])),
                "s_min_m2": _ar(y.timi("s_min")),
                "exairountai": list(x["exairountai"]),
                "grammes": grammes,
            }
        )
    return ap


def _pinakes(
    y: _Ypologismos, katoikies: list[dict[str, Any]], apothikes: list[dict[str, Any]], theseis: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Π1, Π2 και Π3. Καλείται μόνο όταν δεν λείπει τίποτα."""
    xorista = y.p["apothikes_xiliosta"].timi == "xorista"
    grammes: list[dict[str, Any]] = []
    for k in katoikies:
        w_theseon = sum((t["_w"] for t in theseis if t["katoikia"] == k["kodikos"]), Fraction(0))
        dikes = [a for a in apothikes if a["katoikia"] == k["kodikos"]]
        w_apothikon = Fraction(0) if xorista else sum((a["_w"] for a in dikes), Fraction(0))
        grammes.append(
            {
                "kodikos": k["kodikos"],
                "eidos": "katoikia",
                "ktirio": k["ktirio"],
                "demeni_me": None,
                "w0": k["w0"],
                "w_apothikon": _ar(w_apothikon),
                "w_theseon": _ar(w_theseon),
                "_varos": k["_w0"] + w_apothikon + w_theseon,
            }
        )
        if xorista:
            grammes += [
                {
                    "kodikos": a["kodikos"],
                    "eidos": "apothiki",
                    "ktirio": a["ktirio"],
                    "demeni_me": a["katoikia"],
                    "w0": None,
                    "w_apothikon": a["w"],
                    "w_theseon": 0.0,
                    "_varos": a["_w"],
                }
                for a in dikes
            ]
    p1 = y.pinakas("P1", "Π1 Συνιδιοκτησία οικοπέδου", grammes)
    p1["ana_ktirio"] = {
        kt: se_meridio(sum(p1["_monades"][g["kodikos"]] for g in grammes if g["ktirio"] == kt), p1["dekadika"])
        for kt in y.ktiria
    }
    for g in p1["grammes"]:
        if g["xiliosta"] == 0:
            y.evrima(
                "provlima",
                g["kodikos"],
                "xiliosta",
                f"χωριστή ιδιοκτησία με 0 στα {p1['n']} (ακριβές {g['akrives']}): "
                "περισσότερα δεκαδικά (dekadika) ή apothikes_xiliosta = mazi",
            )
    pinakes = [p1]
    for ktirio in y.ktiria:
        dikes_tou = [g for g in grammes if g["ktirio"] == ktirio]
        if dikes_tou:
            pinakes.append(y.pinakas(f"P2-{ktirio}", f"Π2 Κοινόχρηστα κτιρίου {ktirio}", dikes_tou))
        else:
            y.evrima("proeidopoiisi", ktirio, "katoikies", "κτίριο χωρίς ιδιοκτησίες: δεν βγαίνει πίνακας Π2")
    arxikes = {k["kodikos"]: k for k in y.d["katoikies"]}
    for an in y.d["anelkystires"]:
        gr = []
        for k in (k for k in katoikies if k["ktirio"] == an["ktirio"]):
            ka, orofos, pigi = y.k_anelkystira(arxikes[k["kodikos"]])
            assert ka is not None  # τα ελλιπή έχουν ήδη σταματήσει στην `ypologise`
            gr.append(
                {
                    "kodikos": k["kodikos"],
                    "eidos": "katoikia",
                    "ktirio": k["ktirio"],
                    "kleisto_m2": k["kleisto_m2"],
                    "orofos_anelkystira": orofos,
                    "k_anelkystira": _ar(ka),
                    "k_anelkystira_pigi": pigi,
                    "_varos": k["_kleisto"] * ka,
                }
            )
        try:
            pinakes.append(y.pinakas(f"P3-{an['kodikos']}", f"Π3 Ανελκυστήρας {an['kodikos']}", gr))
        except ValueError as e:
            y.evrima("provlima", an["kodikos"], "anelkystires", f"κανείς δεν πληρώνει τον ανελκυστήρα: {e}")
    return pinakes


def _dimosia(x: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in x.items() if not k.startswith("_")}


def ypologise(d: dict[str, Any], evrimata_eisodou: Sequence[dict[str, str]] = ()) -> dict[str, Any]:
    """Όλος ο υπολογισμός. ValueError για λάθος είσοδο· ό,τι απλώς λείπει γίνεται εύρημα και `katastasi` «ellipes».

    `evrimata_eisodou`: όσα βρήκε η ανάγνωση του IFC (`symplirose`)· ό,τι λείπει εκεί κάνει ελλιπές και το αποτέλεσμα.
    """
    lathi = elegxe_anafores(d)
    if lathi:
        raise ValueError("; ".join(lathi))
    if not d["katoikies"]:
        raise ValueError("καμία κατοικία στην είσοδο")
    y = _Ypologismos(d)
    y.evrimata += evrimata_eisodou
    katoikies = [y.katoikia(k) for k in d["katoikies"]]
    apothikes = [y.apothiki(a) for a in d["apothikes"]]
    theseis, thesi_metra = y.theseis()
    me_anelkystira = {a["ktirio"] for a in d["anelkystires"]}
    for k in d["katoikies"]:
        if k.get("ktirio") in me_anelkystira:
            y.k_anelkystira(k)
    dianomes = _dianomes(y, katoikies, apothikes)
    if d["vasi_emvadou"] == "katharo":
        y.evrima("proeidopoiisi", "είσοδος", "vasi_emvadou", "ΠΡΟΣΩΡΙΝΟΣ πίνακας: καθαρά εμβαδά αντί για μικτά")
    ellipes = any(e["eidos"] == "leipei" for e in y.evrimata)
    pinakes: list[dict[str, Any]] = []
    sygkrisi: dict[str, Any] | None = None
    if not ellipes:
        pinakes = _pinakes(y, katoikies, apothikes, theseis)
        n, dekadika = int(y.p["n"].timi), int(y.p["dekadika"].timi)
        emvada = megalytero_ypoloipo({k["kodikos"]: k["_kleisto"] for k in katoikies}, monades(n, dekadika))
        sygkrisi = {
            "titlos": "Μόνο για σύγκριση: μοιρασιά των κατοικιών με σκέτο εμβαδόν κλειστών χώρων, όχι με αξία",
            "xiliosta": {k: se_meridio(m.teliko, dekadika) for k, m in emvada.items()},
        }
    if ellipes:
        katastasi = "ellipes"
    elif any(e["eidos"] == "provlima" for e in y.evrimata):
        katastasi = "provlima"
    else:
        katastasi = "prosorino" if d["vasi_emvadou"] == "katharo" else "protasi"
    return {
        "ekdosi_sxhmatos": EKDOSI_SXHMATOS,
        "simansi": SIMANSI,
        "katastasi": katastasi,
        "ergo": d["ergo"],
        "vasi_emvadou": {"kodikos": d["vasi_emvadou"], "perigrafi": VASEIS[d["vasi_emvadou"]]},
        "evrimata": y.evrimata,
        "parametroi": {
            k: {"timi": _json(p.timi), "pigi": p.pigi, "perigrafi": p.perigrafi, "allaxe": p.allaxe}
            for k, p in y.p.items()
        },
        "ktiria": [{"kodikos": k["kodikos"], "se": _json(k.get("se"))} for k in d["ktiria"]],
        "katoikies": [_dimosia(k) for k in katoikies],
        "apothikes": [_dimosia(a) for a in apothikes],
        "katoikies_xoris_apothiki": sorted(
            {k["kodikos"] for k in d["katoikies"]} - {a["katoikia"] for a in d["apothikes"]}
        ),
        "theseis": [_dimosia(t) for t in theseis],
        "thesi_metra": thesi_metra,
        "pinakes": [_dimosia(p) for p in pinakes],
        "simeiosi_p2a": "Τα κοινά όλου του συγκροτήματος (Π2α) μοιράζονται με τα ίδια χιλιοστά του Π1.",
        "simeiosi_p4": "Π4 Θέρμανση: δεν βγαίνει εδώ. "
        "Μόνο αν είναι κεντρική, από τη μελέτη θέρμανσης (π.δ. 27.9/7.11.1985).",
        "dianomes_apothikon": dianomes,
        "sygkrisi_me_emvado": sygkrisi,
    }


def _json(x: Any) -> Any:
    if isinstance(x, dict):
        return {k: _json(v) for k, v in x.items()}
    return x if x is None or isinstance(x, (str, bool, int)) else float(x)
