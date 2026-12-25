# `porta-parametriki` (ΠΟΡΤΑ-ΠΑΡ-01, #510)

```powershell
python -m pagonis_bim porta-parametriki <μοντέλο.ifc> <νέο.ifc> [--rythmiseis porta.json] [--pachos-fyllou-mm 40] [--pachos-kasas-mm 25] [--diakeno-fyllou-mm 3] [--keno-dapedou-mm 8] [--armos-mm 10] [--pomolo-ypsos-mm 1050] [--anoxi-platous-mm 10] [--gonia-anoigmatos-deg 90] [--katalogos katalogos.json] [--mode ANOIGMA] [--gid <GlobalId> …] [--force]
```

Κάνει κάθε **μονόφυλλη ανοιγόμενη εσωτερική πόρτα** παραμετρική πόρτα κατασκευαστή: τύπος `IfcDoorType`, χωριστά
μέρη, κίνηση του φύλλου γύρω από τους μεντεσέδες και έλεγχος τομής. Γράφει **νέο** IFC· το IFC εισόδου μόνο
διαβάζεται (Κ-099). Η πόρτα κρατά GlobalId και θέση· ίδια είσοδος → ίδια GlobalId.

Σειρά: `koufomata-opes` → `koufomata-fora` → `porta-parametriki` → `glb-arthroseis`. Τη φορά δεν την ξαναϋπολογίζει: τη
διαβάζει από το `OperationType` (`SINGLE_SWING_LEFT` / `SINGLE_SWING_RIGHT`) και το `ObjectPlacement` της πόρτας (+Y =
φορά ανοίγματος), όπως τα γράφει η `koufomata-fora`.

Αναφορές: buildingSMART IFC 4.3 (ISO 16739-1): `IfcDoor`, `IfcDoorType`, `IfcDoorTypeOperationEnum`,
`IfcRelDefinesByType`, `IfcRelAggregates`, `Pset_DoorCommon`, `Pset_DoorPanelProperties`,
`Pset_ManufacturerTypeInformation`.

## Τι κάνει

1. **Μέτρηση** (mm, τοπικό πλαίσιο της πόρτας): πλάτος και ύψος από την οπή (`FillsVoids`), αλλιώς από τη γεωμετρία της
   πόρτας· πάχος τοίχου από τον τοίχο-φορέα της οπής, αλλιώς από την οπή, αλλιώς από την πόρτα. Κάθε εφεδρική πηγή
   γράφεται ως προειδοποίηση.
2. **Μέρη** (στο `IfcRelAggregates` της πόρτας, όλα με το `ObjectPlacement` της πόρτας):
   - ΚΑΣΑ (`IfcMember` DOORFRAME): δύο πλαϊνά και πρέκι, **βάθος = πάχος τοίχου**·
   - ΠΕΡΒΑΖΙ +Y και −Y (`IfcMember` DOORCASING), και στις δύο όψεις·
   - ΜΕΝΤΕΣΕΣ 1…n (`IfcDiscreteAccessory` HINGE)·
   - ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_ΠΟΡΤΑΣ (`IfcMember`, με `Pset_DoorPanelProperties`)·
   - ΠΟΜΟΛΟ (HANDLE, και στις δύο όψεις) και ΚΛΕΙΔΑΡΙΑ (LOCK).
3. **Κίνηση**: φύλλο, πόμολο και κλειδαριά έχουν `PAGONIS_Arthrosi` REVOLUTE γύρω από τον κατακόρυφο άξονα των
   μεντεσέδων (`AxisDirection` +Z για LEFT, −Z για RIGHT), `LowerLimit` 0, `UpperLimit` = γωνία ανοίγματος,
   `DefaultValue` 0, κοινό `Mode`, `ParentGlobalId` = η πόρτα. Το φύλλο είναι πρόσωπο με την παρειά +Y του τοίχου και
   ανοίγει προς +Y.
4. **Τύπος**: ένα `IfcDoorType` (DOOR) ανά πλάτος και ύψος φύλλου, βάθος κάσας και `OperationType`, με
   `Pset_DoorCommon.Reference` και `Pset_ManufacturerTypeInformation`, συνδεδεμένο με `IfcRelDefinesByType`.
5. Στην πόρτα: `OverallWidth` / `OverallHeight` της κάσας και Pset `PAG_PortaParametriki` με τις τιμές που
   χρησιμοποιήθηκαν και την πηγή τους.

Η παλιά (σχηματική) γεωμετρία και τα παλιά μέρη της πόρτας φεύγουν μόνο στο νέο αρχείο.

**Παραλείπονται με λόγο**: πόρτες ανελκυστήρα (`PAG_PortaAnelkystira`), εξωτερικές (`Pset_DoorCommon.IsExternal`),
δίφυλλες (`DOUBLE_*`, επόμενο βήμα), χωρίς `OperationType` μονόφυλλης ανοιγόμενης (τρέξε πρώτα `koufomata-fora`), χωρίς
`ObjectPlacement`, ή οπή που δεν χωρά κάσα και φύλλο.

## Ευρήματα

- πλάτος φύλλου εκτός τυποποιημένων πλατών του καταλόγου (πάνω από `anoxi_platous_mm`), με τα δύο κοντινότερα·
- ύψος φύλλου πάνω από το μέγιστο του καταλόγου·
- βάθος κάσας εκτός των ορίων του καταλόγου·
- τομή του φύλλου (με το πόμολο) με κάσα, περβάζια ή τοίχο σε κάποια γωνία ως τη γωνία ανοίγματος (κάτοψη, ανά 1°).

Η πόρτα χτίζεται πάντα με τις μετρημένες τιμές· τα όρια του καταλόγου είναι **έλεγχος**, όχι η τιμή (ΠΑΡ-01).
Κωδικός εξόδου: 0 χωρίς ευρήματα, 1 με ευρήματα, 2 σε σφάλμα.

## Παράμετροι (ΠΑΡ-01)

| Παράμετρος | Προεπιλογή | Πηγή |
|---|---|---|
| `pachos_fyllou_mm` | 40 | χωρίς πηγή |
| `pachos_kasas_mm` | 25 | χωρίς πηγή |
| `diakeno_fyllou_mm` | 3 | χωρίς πηγή |
| `keno_dapedou_mm` | 8 | χωρίς πηγή |
| `armos_mm` | 10 | χωρίς πηγή |
| `pachos_pervaziou_mm`, `platos_pervaziou_mm` | 15, 70 | χωρίς πηγή |
| `mentesedes_plithos`, `mentesedes_ypsos_mm`, `mentesedes_apo_akro_mm` | 3, 100, 250 | χωρίς πηγή |
| `diametros_mentese_mm` | από τον κατάλογο (14) | κατάλογος κατασκευαστή |
| `pomolo_ypsos_mm`, `pomolo_apo_akri_mm`, `pomolo_mikos_mm`, `pomolo_provoli_mm`, `pomolo_diatomi_mm` | 1050, 60, 130, 60, 20 | χωρίς πηγή |
| `klidaria_vathos_mm`, `klidaria_ypsos_mm`, `klidaria_pachos_mm` | 90, 240, 16 | χωρίς πηγή |
| `gonia_anoigmatos_deg` | 90 | χωρίς πηγή |
| `anoxi_platous_mm` | 10 | χωρίς πηγή |
| `mikos_toixou_elegxou_mm` | 2000 | χωρίς πηγή |
| `mode` | ANOIGMA | σύμβαση του `glb-arthroseis` |
| `katalogos` | `katalogoi/eurodoorwood.json` | — |
| `globalid` | όλες οι πόρτες | — |

## Κατάλογος κατασκευαστή

Αρχείο δεδομένων (σχήμα `pagonis-bim/porta-katalogos/1`), κάθε τιμή με πηγή. Προεπιλογή: EURODOORwood Laminate
(https://eurodoorwood.com/featured_item/laminate/, 25/12/2026): πλάτη φύλλου 68 / 73 / 78 / 83 / 88 / 93 / 98 εκ., ύψος
ως 214 εκ., κάσα 7,5–24 εκ., μεντεσέδες βιδωτοί 14 mm AGB. Ό,τι δεν δίνει ο κατάλογος γράφεται στο `leipoun` και η
αντίστοιχη παράμετρος μένει «χωρίς πηγή».

## Αναφορά

`<νέο.ifc>.porta_parametriki.json`: εργαλείο, είσοδος / έξοδος με sha256, κατάλογος, παράμετροι με τιμή και πηγή,
σύνοψη (πόρτες, τύποι, παραλείψεις, εκτός τυποποίησης, ευρήματα, προειδοποιήσεις)· ανά πόρτα οπή, πηγή μέτρησης,
διαστάσεις φύλλου και κάσας, τυποποίηση με τα κοντινότερα πλάτη, μέγιστη γωνία χωρίς τομή, γωνίες τομής, μέρη με
GlobalId, ευρήματα, προειδοποιήσεις· και οι παραλείψεις με λόγο.
