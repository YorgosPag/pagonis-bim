# `hle-protasi` — πρόταση ηλεκτρολογικών από τα έπιπλα (ΗΛΕ-02, #373)

Διαβάζει τα έπιπλα του IFC (`IfcFurniture`, `IfcFurnishingElement`, `IfcSanitaryTerminal`) και προτείνει πρίζες,
φωτιστικά και διακόπτες με βάση έναν **πίνακα κανόνων** (τύπος επίπλου → σημεία, ύψος σε μέτρα). Το IFC **μόνο
διαβάζεται**· η έξοδος είναι αναφορά JSON με sha256 της πηγής (Κ-099).

```bash
pagonis-bim hle-protasi montelo.ifc --anafora protasi.json
pagonis-bim hle-protasi montelo.ifc --kanones dikoi_mou_kanones.json --anafora protasi.json --force
```

## Παραμετροποίηση (ΠΑΡ-01)
Ο πίνακας είναι παράμετρος: αλλάζεις αριθμό ή ύψος στο αρχείο JSON και ξανατρέχεις, χωρίς αλλαγή κώδικα.
Κλειδί = `PredefinedType` ή `ObjectType` του επίπλου (π.χ. `BED`, `SOFA`, `ΚΟΥΖΙΝΑ`):

```json
{"BED": [{"klasi": "IfcOutlet", "plithos": 2, "ypsos_m": 0.30, "sxolio": "δίπλα στο κρεβάτι"}]}
```

Επιτρεπόμενες κλάσεις: `IfcOutlet`, `IfcLightFixture`, `IfcSwitchingDevice`.

## Πηγή
Οι προεπιλογές είναι **«χωρίς πηγή»**: προσχέδιο προς επιβεβαίωση από αδειούχο ηλεκτρολόγο μελετητή. Η πρόταση δεν
γράφει στο IFC· η εφαρμογή (νέο IFC εξόδου, αναφορά πριν/μετά, sha256) είναι επόμενο βήμα. Έπιπλα χωρίς κανόνα
αναφέρονται στο `epipla_xoris_kanona`, ποτέ σιωπηλά.

## Ζώνες λουτρού
Κάθε σημείο (`simeia`) έχει πεδίο `telikh_thesi` (bool). Για πρίζα (`IfcOutlet`) σε δωμάτιο (`IfcSpace`) που περιέχει
μπανιέρα ή ντουζιέρα (`IfcSanitaryTerminal` με `PredefinedType` `BATH` ή `SHOWER`): `telikh_thesi: false` και το
`sxolio` παίρνει πάντα τη σημείωση «έλεγχος ζωνών λουτρού, ΕΛΟΤ 60364-7-701, από τον μελετητή». Τέτοιο σημείο δεν
προτείνεται ποτέ ως τελική/τοποθετημένη θέση χωρίς τον έλεγχο ζωνών του μελετητή.

Κωδικοί εξόδου: 0 επιτυχία · 2 σφάλμα εισόδου.
