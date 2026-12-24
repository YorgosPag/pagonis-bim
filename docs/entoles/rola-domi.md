# `rola-domi` (ΚΙΝ-02-Γ, #415)

```powershell
python -m pagonis_bim rola-domi <μοντέλο.ifc> <νέο.ifc> [--rythmiseis rola.json] [--typos SHUTTER] [--onoma "Ρολό {goneas} {i}"] [--onoma-kourtinas "Κουρτίνα {rolo}"] [--fyllo-objecttype ΦΥΛΛΑΡΑΚΙ] [--kourtina-objecttype ΚΟΥΡΤΙΝΑ] [--kouti-objecttype ΚΟΥΤΙ] [--force]
```

Γράφει τα ρολά ως **ένα `IfcShadingDevice` ανά ρολό** (PredefinedType `SHUTTER`) με **`IfcRelAggregates`** προς τα
μέρη τους (κουτί, κουρτίνα, οδηγοί, άξονας), σε **νέο** IFC. Έτσι η δομή του IFC λέει τι ανήκει σε κάθε ρολό και το
`rola-arthrosi` το διαβάζει ως «ρολό με μέρη», χωρίς να μαντεύει ομάδες από θέση ή όνομα.
Το IFC εισόδου μόνο διαβάζεται (Κ-099: η αλλαγή γίνεται σε αντίγραφο, ποτέ στο αρχικό).

Αναφορές: buildingSMART IFC4 ADD2 TC1 / IFC4X3 (ISO 16739-1): `IfcShadingDevice`, `IfcShadingDeviceTypeEnum`
(SHUTTER), `IfcRelAggregates`, `ObjectType` με `USERDEFINED`.

## Τι κάνει

Για κάθε κούφωμα (`IfcDoor` / `IfcWindow`, ρύθμιση `goneis`) με χύμα μέρη-ρολά (η ομαδοποίηση #409 β του
`rola-arthrosi`: ένα συνεκτικό κομμάτι = ένα ρολό):

1. νέο `IfcShadingDevice` με PredefinedType `--typos`, όνομα από το `--onoma`, θέση σχετική με το κούφωμα (χωρίς δική
   του γεωμετρία), μέρος του κουφώματος με `IfcRelAggregates`· ένα κούφωμα με 2 ρολά παίρνει 2 σκίαστρα·
2. τα μέρη του κομματιού μεταφέρονται κάτω από το νέο ρολό με `IfcRelAggregates`· η γεωμετρία τους δεν αλλάζει·
3. κάθε μέρος με ρόλο παίρνει `PredefinedType` = `USERDEFINED` και `ObjectType` = τον ρόλο του από τον πίνακα
   `objecttype` (ΚΟΥΤΙ / ΚΟΥΡΤΙΝΑ / ΟΔΗΓΟΣ / ΑΞΟΝΑΣ / ΡΟΛΟ). Από εκεί και πέρα ο ρόλος διαβάζεται από το `ObjectType`.
   Μέρος που έχει ήδη `ObjectType` του ρόλου του το κρατά. Αλλιώς η κουρτίνα και το κουτί παίρνουν τις ρητές τιμές
   `--kourtina-objecttype` / `--kouti-objecttype` (#429), και τα ακίνητα το κλειδί με το οποίο αρχίζει το `Name` τους·
4. **κόμβος κουρτίνας (#428):** όταν τα μέρη με ρόλο κουρτίνα είναι πάνω από ένα (φυλλαράκια), μπαίνει ανάμεσα στο
   ρολό και σε αυτά ένα `IfcShadingDevice` USERDEFINED με `ObjectType` «ΚΟΥΡΤΙΝΑ», χωρίς γεωμετρία, θέση σχετική με
   το ρολό, όνομα `--onoma-kourtinas`, GlobalId ντετερμινιστικό από το ρολό. Τα φυλλαράκια παίρνουν `ObjectType`
   `--fyllo-objecttype` (προεπιλογή ΦΥΛΛΑΡΑΚΙ). Σύμβαση: **γονέας → ρολό → κουρτίνα → φυλλαράκια**· στο 3D το
   `goneas` των φυλλαρακιών είναι η κουρτίνα. Κουρτίνα που είναι ήδη ένα στοιχείο δεν παίρνει κόμβο.

Τα μέρη **κρατούν την κλάση τους** (π.χ. `IfcShadingDevice`, `IfcMember`) και δεν γίνονται `IfcBuildingElementPart`:
η αλλαγή κλάσης θα έδινε νέο στοιχείο (νέο GlobalId, χαμένα Pset / υλικά / συνδέσεις), ενώ ο ρόλος λέγεται ήδη με
`USERDEFINED` + `ObjectType` και η σχέση με το ρολό με `IfcRelAggregates`.

## Ρολά που έχουν ήδη μέρη (#429)

Ρολό που είναι ήδη σκίαστρο με μέρη (`idi_domimena`) δεν ξαναφτιάχνεται και δεν παίρνει `Pset_ShadingDeviceCommon`. Τα
μέρη του δηλώνονται όπως στα νέα (`ObjectType`, κόμβος κουρτίνας), και ό,τι άλλαξε γράφεται στο `yparxonta`. Δεύτερη
εκτέλεση στο αποτέλεσμα δεν αλλάζει τίποτα.

## Παράλειψη ασαφών ρολών (#429)

Κομμάτι ή ρολό που δεν έχει **ακριβώς ένα κουτί και κουρτίνα** (π.χ. δύο ρολά που ακουμπούν) δεν αλλάζει καθόλου. Το
ίδιο και ρολό που τα πολλά φυλλαράκια του έχουν ήδη δικό τους `PAGONIS_Arthrosi`: ένας κόμβος από πάνω θα έγραφε την
άρθρωση δύο φορές. Ο λόγος γράφεται στο `paraleipseis` και το πλήθος στο `plithos_paraleipseon`. Οι παραλείψεις
γράφονται ξανά σε κάθε εκτέλεση, μέχρι να διορθωθεί το μοντέλο.

## Τυπικό Pset (ΚΙΝ-05, #428)

Κάθε νέο ρολό παίρνει το τυπικό **`Pset_ShadingDeviceCommon`** του buildingSMART (IFC4 / IFC4X3) με:

- `ShadingDeviceType` = `--typos-skiasis` (προεπιλογή `MOVABLE`, από το PEnum_ShadingDeviceType). Το ρολό είναι κινητό
  σκίαστρο κατά τον ορισμό του.
- `MechanicalOperated` = `--mixaniko nai|oxi`, **μόνο αν δοθεί**. Από τη γεωμετρία δεν φαίνεται αν το ρολό έχει μοτέρ,
  και μια προεπιλογή θα ήταν τιμή χωρίς πηγή που μοιάζει με γνώση.

Έλεγχος: `ids/ROLA.ids` (IDS 1.0, γενικό, χωρίς δεδομένα έργου):

- **R01:** κάθε `IfcShadingDevice` SHUTTER έχει `Pset_ShadingDeviceCommon.ShadingDeviceType`.
- **R02:** η κουρτίνα (ObjectType `ΚΟΥΡΤΙΝΑ`, μέρος ρολού SHUTTER με IfcRelAggregates) έχει `PAGONIS_Arthrosi` με
  JointType `ROLL` και όρια.
- **R03:** το κουτί, οι οδηγοί, ο άξονας και το τυλιγμένο ρολό **δεν** έχουν `PAGONIS_Arthrosi`.
- **R04:** τα φυλλαράκια μέσα στον κόμβο κουρτίνας **δεν** έχουν `PAGONIS_Arthrosi` (η άρθρωση μία φορά, στον κόμβο).

Τρέχει με `ifctester` (IfcOpenShell, LGPL), όπως τα άλλα IDS. Πριν από το `rola-domi`, τα χύμα μέρη που είναι
σημειωμένα SHUTTER κοκκινίζουν στο R01: δεν είναι ρολά, είναι μέρη ρολού.

## Εφεδρική αναγνώριση = εύρημα

Η αναγνώριση από όνομα ή θέση είναι **μόνο εφεδρική**. Όποτε χρησιμοποιείται γράφεται εύρημα στο `evrimata` της
αναφοράς (`<νέο.ifc>.rola_domi.json`):

| `eidos` | Πότε |
|---|---|
| `omada_apo_thesi` | το κούφωμα έχει πάνω από ένα ρολό και χωρίστηκαν από τη θέση (συνεκτικά κομμάτια) |
| `rolos_apo_name` | ο ρόλος του μέρους βγήκε από το `Name` (κανονικές εκφράσεις), όχι από το `ObjectType` |
| `xoris_objecttype` | ρόλος από `Name` χωρίς κλειδί του πίνακα στην αρχή του ονόματος: το `ObjectType` δεν γράφτηκε |
| `xoris_rolo` | μέρος χωρίς ρόλο: μένει ως έχει μέσα στο ρολό |
| `xoris_geometria` | μέρος ρολού χωρίς γεωμετρία: μένει χύμα στο κούφωμα |

## Παράμετροι (ΠΑΡ-01, όλες «χωρίς πηγή»)

| Παράμετρος | Προεπιλογή | Τι ορίζει |
|---|---|---|
| `--typos` | `SHUTTER` | PredefinedType του νέου ρολού (IfcShadingDeviceTypeEnum)· πρέπει να το αναγνωρίζει το `predefined` |
| `--onoma` | `Ρολό {goneas} {i}` | όνομα του νέου ρολού (`{goneas}` = Name του κουφώματος, `{i}` = αύξων αριθμός) |
| `--typos-skiasis` | `MOVABLE` | `Pset_ShadingDeviceCommon.ShadingDeviceType` του νέου ρολού (#428) |
| `--mixaniko` | — (δεν γράφεται) | `Pset_ShadingDeviceCommon.MechanicalOperated`: `nai` = μοτέρ, `oxi` = χειροκίνητο (#428) |
| `--onoma-kourtinas` | `Κουρτίνα {rolo}` | όνομα του κόμβου κουρτίνας (`{rolo}` = όνομα του ρολού, #428) |
| `--fyllo-objecttype` | `ΦΥΛΛΑΡΑΚΙ` | `ObjectType` των φυλλαρακιών κάτω από τον κόμβο· όχι κενό, όχι κλειδί κουρτίνας (#428) |
| `--kourtina-objecttype` | `ΚΟΥΡΤΙΝΑ` | `ObjectType` της κουρτίνας (κόμβος ή ένα σώμα)· κλειδί του `objecttype` με ρόλο `kourtina` (#429). **Πρέπει να συμφωνεί** με το `--rolos-komvou` της `glb-arthroseis` (κοινή προεπιλογή, #445)· αλλιώς τα φυλλαράκια δεν παίρνουν `arth` |
| `--kouti-objecttype` | `ΚΟΥΤΙ` | `ObjectType` του κουτιού· κλειδί του `objecttype` με ρόλο `kouti` (#429) |
| `--rythmiseis` | — | το αρχείο ρυθμίσεων του `rola-arthrosi` (κριτήρια ρόλων, `objecttype`, `goneis`, `anoxi_synoxis`) |

Έξοδος: ποτέ το ίδιο αρχείο με την είσοδο, ποτέ κάτω από `public`, άρνηση αν υπάρχει ήδη έξοδος ή αναφορά (εκτός
με `--force`). GlobalId ντετερμινιστικά (uuid5 από το GlobalId του κουφώματος): ίδια είσοδος → ίδιο αποτέλεσμα.

## Αλυσίδα

`rola-domi` → `rola-arthrosi` (ρολό με μέρη, ρόλοι από `ObjectType`) → `glb-klasi` → `glb-arthroseis`.
