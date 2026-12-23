# `elegxos-epikalypseon`

Έλεγχος επικαλύψεων (clash detection) πάνω σε όλο το IFC (ΜΕΛ-ΟΛΑ, pagonis-elegxoi#454). **Μόνο ανάγνωση**: το IFC
δεν αλλάζει. Οι διορθώσεις γίνονται μόνο μετά από απόφαση του Γιώργου και μόνο στο WIP.

```powershell
pagonis-bim elegxos-epikalypseon <μοντέλο.ifc> <φάκελος_εξόδου> [--anatheorisi P11] [--parametroi anoxes.json] [--nimata N] [--force]
```

## Κατηγορίες

| Κωδ. | Τι | Μέτρο |
|---|---|---|
| α | **Διπλά στοιχεία**: ίδιο κουτί (± `anoxi_diplou_m`), ίδιος όγκος και ίδια επιφάνεια (± `anoxi_ogkou_diplou`) | όγκος (m³) |
| β | **Συνεπίπεδες όψεις** (z-fighting): τρίγωνα στο ίδιο επίπεδο, με την ίδια φορά, που επικαλύπτονται πάνω από `emvado_min_m2` | εμβαδόν (m²) |
| γ | **Σκληρές συγκρούσεις**: κοινός όγκος πάνω από `ogkos_min_m3` (κατακόρυφες ακτίνες σε κάναβο `vima_m`) | όγκος (m³), βάθος (m) |

## Τι εξαιρείται

- Ζεύγη που **δηλώνει το IFC**: σύνθεση (`IfcRelAggregates` / `IfcRelNests`, γονέας–μέρος), `IfcRelConnectsElements`,
  `IfcRelInterferesElements`, φέρον στοιχείο–κούφωμα (`IfcRelVoidsElement` + `IfcRelFillsElement`).
- **Νόμιμες συνδέσεις** (`nomimes_syndeseis`, π.χ. τοίχος–πλάκα, δοκός–κολόνα, δοκός–πλάκα, κολόνα–πλάκα) όταν το βάθος
  της επικάλυψης (ελάχιστη διάσταση του κοινού όγκου) είναι ≤ `vathos_syndesis_m`. Μετριούνται, δεν είναι ευρήματα.
- Κλάσεις `exairoumenes_klaseis` (κενά, εικονικά, χωρικά στοιχεία).

## Παράμετροι (ΠΑΡ-01)

Όλες έχουν προεπιλογή **«χωρίς πηγή»** και αλλάζουν με JSON στο `--parametroi` (άγνωστο κλειδί ⇒ σφάλμα). Η τιμή που
χρησιμοποιήθηκε γράφεται στο JSON της αναφοράς και στον πίνακα του `ANAFORA.md`.

| Παράμετρος | Προεπιλογή |
|---|---|
| `anoxi_diplou_m` | 0,01 m |
| `anoxi_ogkou_diplou` | 0,02 (σχετική) |
| `anoxi_epipedou_m` | 0,005 m |
| `anoxi_gonias_deg` | 0,5° |
| `emvado_min_m2` | 0,01 m² |
| `ogkos_min_m3` | 0,001 m³ |
| `vathos_syndesis_m` | 0,30 m |
| `vima_m` | 0,05 m |
| `max_simeia` | 4096 σημεία κανάβου ανά ζεύγος (το βήμα μεγαλώνει αν χρειαστεί) |
| `nomimes_syndeseis` | Wall–Slab, Beam–Column, Beam–Slab, Column–Slab |
| `exairoumenes_klaseis` | IfcOpeningElement, IfcVirtualElement, IfcSpatialElement |

## Έξοδος

- `epikalypseis.json` (+ `.sha256`): σύνολα, ανά όροφο, ανά ζεύγος τύπων, ευρήματα με GlobalId και των δύο στοιχείων,
  θέση (m), όγκο ή εμβαδόν, μοναδικό `bcf_guid` (uuid5, ίδιο σε κάθε τρέξιμο για το ίδιο ζεύγος).
- `ANAFORA.md`: πίνακες ανά κατηγορία / όροφο / ζεύγος τύπων και δείγμα ευρημάτων.
- `epikalypseis.bcf`: ένα θέμα ανά εύρημα (α Error, β Warning, γ Clash).

Απαγορεύεται φάκελος `public` και έξοδος πάνω στο IFC· υπάρχουσα αναφορά αντικαθίσταται μόνο με `--force`.
Κωδικός εξόδου: 0 χωρίς ευρήματα, 1 με ευρήματα, 2 σε σφάλμα.
