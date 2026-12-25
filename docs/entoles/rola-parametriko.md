# `rola-parametriko` (ΡΟΛΟ-ΠΑΡ-04, #505)

```powershell
python -m pagonis_bim rola-parametriko <μοντέλο.ifc> <νέο.ifc> [--rythmiseis rolo.json] [--slat-height 0.05] [--slat-thickness 0.012] [--slat-pitch 0.055] [--first-height 0.04] [--bottom-height 0.07] [--guide-width 0.03] [--antistrofi-vathous] [--force]
```

Κάνει το ρολό **παραμετρικό** στο IFC: ένας τύπος `IfcShadingDeviceType` (SHUTTER) με το Pset
[`PAGONIS_Rolo`](../psets/PAGONIS_Rolo.md) και φυλλαράκια **πρώτο / τυπικά / τερματικό**, με πλήθος που βγαίνει από το
ύψος του ανοίγματος. Γράφει **νέο** IFC· το IFC εισόδου μόνο διαβάζεται (Κ-099).

Σειρά: `rola-domi` → (`rola-arthrosi`) → `rola-parametriko` → `glb-arthroseis`. Θέλει τη δομή του `rola-domi`:
γονέας-κούφωμα → ρολό `IfcShadingDevice` SHUTTER → κόμβος κουρτίνας (USERDEFINED, ObjectType ΚΟΥΡΤΙΝΑ) →
φυλλαράκια, με ένα ΚΟΥΤΙ και (προαιρετικά) ΟΔΗΓΟΥΣ κάτω από το ρολό.

Αναφορές: buildingSMART IFC4 ADD2 TC1 / IFC4X3 (ISO 16739-1): `IfcShadingDeviceType`, `IfcRelDefinesByType`,
`IfcRepresentationMap` / `IfcMappedItem`, `IfcRelFillsElement` / `IfcRelVoidsElement`.

## Τι κάνει

1. **Ύψος H** = από τη γραμμή τυλίγματος (κάτω έδρα του κουτιού) ως το κάτω άκρο του ανοίγματος. Πηγή κατά σειρά:
   η οπή που γεμίζει το κούφωμα (`FillsVoids`), αλλιώς η γεωμετρία του κουφώματος-γονέα. Το κάτω άκρο των οδηγών
   είναι **έλεγχος**: διαφορά πάνω από `anoxi_anoigmatos` γράφεται ως εύρημα. Χωρίς οπή και κούφωμα με γεωμετρία το
   ρολό παραλείπεται με λόγο.
2. **Παράμετροι**: μετρημένες από τα σημερινά φυλλαράκια (κατώτερο = τερματικό, ανώτερο = πρώτο, ενδιάμεσα = τυπικά,
   διάμεσοι), εκτός αν δοθούν στις ρυθμίσεις. Πλάτος οδηγού από τα μέρη ΟΔΗΓΟΣ.
3. **Πλήθος** τυπικών `n = max(0, ⌈(H − FirstSlatHeight − BottomBarHeight) / SlatPitch − 1e-6⌉)`, ίδιο με το
   `kourtinaTyligmatos` της σελίδας (pagonis-elegxoi `public/v3/arthroseis.js`). Π.χ. με 0,055 / 0,04 / 0,07:
   H 2,20 → 38 · 1,00 → 17 · 0,99 → 16 · 0,15 → 1 · 0,11 → 0.
4. **Γεωμετρία**: το ρολό σχεδιάζεται εντελώς κατεβασμένο: τερματικό στο κάτω άκρο του ανοίγματος, τυπικά ανά βήμα
   (`IfcMappedItem` του τύπου), πρώτο από πάνω (μόνο όταν μένει ύψος). Τα παλιά φυλλαράκια σβήνονται· τα νέα παίρνουν
   το υλικό, το στιλ και το layer του κατώτερου τυπικού (αν έχει). Διαφορετική εμφάνιση = χωριστός τύπος. Pset που
   είχαν τα παλιά χάνονται: γράφονται στην αναφορά (`chamena_pset`) με προειδοποίηση.
5. **Άρθρωση**: αν ο κόμβος έχει `PAGONIS_Arthrosi` ROLL, `LowerLimit` 0, `UpperLimit` = H και `DefaultValue` = η
   σημερινή θέση της κουρτίνας (0..1). Πριν / μετά στην αναφορά. Αλλιώς τα βγάζει το `rola-arthrosi` από το νέο ρολό.
   Αρνητικό όριο δεν γράφεται ποτέ.
6. **Φορά βάθους** (`DepthDirection`): οριζόντια, κάθετη στο πλάτος, από το κέντρο του κουφώματος προς την κουρτίνα
   (προς τα έξω)· `--antistrofi-vathous` την αντιστρέφει.

Ρολό που έχει ήδη τύπο παραλείπεται με λόγο (η εντολή δεν ξανατρέχει στο ίδιο ρολό). Αναφορά
`<νέο.ifc>.rola_parametriko.json`: σύνοψη, ανά ρολό H, πηγές του κάτω άκρου, παράμετροι, διατομές, πλήθος, παλιά / νέα
GlobalId, άρθρωση πριν / μετά, ευρήματα, προειδοποιήσεις· και οι παραλείψεις με λόγο.

## Παράμετροι (ΠΑΡ-01)

| Παράμετρος | Προεπιλογή | Πηγή |
|---|---|---|
| `slat_height`, `slat_thickness`, `slat_pitch`, `first_height`, `bottom_height`, `guide_width` | μέτρηση από το μοντέλο | γεωμετρία του IFC |
| `slat_profile`, `first_profile`, `bottom_profile` (`[[βάθος, ύψος], …]`, μ.) | ορθογώνιο από τη μέτρηση | χωρίς πηγή (κατάλογος κατασκευαστή όταν δοθεί) |
| `guide_width_xoris_odigo` | 0,025 μ. | χωρίς πηγή |
| `anoxi_anoigmatos` | 0,01 μ. | χωρίς πηγή |
| `megisto` | 2000 τυπικά | όριο της σελίδας (`rolo_parametriko.js`) |
| `antistrofi_vathous` | όχι | χωρίς πηγή |
| `kourtina_objecttype`, `kouti_objecttype`, `odigos_objecttype`, `fyllo_objecttype` | ΚΟΥΡΤΙΝΑ, ΚΟΥΤΙ, ΟΔΗΓΟΣ, ΦΥΛΛΑΡΑΚΙ | σύμβαση του `rola-domi` |
| `onoma_typou`, `onoma_fyllou` | `Ρολό παραμετρικό p{p_mm:g} h{h_mm:g}`, `{komvos} · {eidos}` | χωρίς πηγή |

Ο έλεγχος IDS `ids/ROLA.ids` R05 κοκκινίζει κάθε ρολό χωρίς τύπο με `PAGONIS_Rolo`.
