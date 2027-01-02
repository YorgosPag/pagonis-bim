# `glb-arthroseis` (ΚΙΝ-01-Α, #338)

```powershell
python -m pagonis_bim glb-arthroseis <φάκελος GLB> <μοντέλο.ifc> <φάκελος εξόδου> [--fyllo <κανονική έκφραση>] [--klironomia IfcShadingDevice …] [--rolos-komvou ΚΟΥΡΤΙΝΑ …] [--ola-ta-fyllarakia]
```

Μετά το `glb-klasi`: γράφει στα features με `gid` (string) που είναι πόρτα, παράθυρο, IfcShadingDevice ή έχουν
`PAGONIS_Arthrosi` τα πεδία που διαβάζει το `public/v3/arthroseis.js` του pagonis-elegxoi:

| Πεδίο | Σχήμα | Πηγή |
|---|---|---|
| `operationType` | κείμενο, π.χ. `"SINGLE_SWING_LEFT"` | πόρτα: `OperationType` του IfcDoor ή του τύπου· παράθυρο: `OperationType` του πρώτου IfcWindowPanelProperties του τύπου, αλλιώς του `Pset_WindowPanelProperties` του στοιχείου, του τύπου ή των μερών του (κατά GlobalId) |
| `plaisio` | `{arxi, x, y, z: [x,y,z], platos?, ypsos?}` | ObjectPlacement σε κόσμο του 3D (Y πάνω), μέτρα· OverallWidth / OverallHeight |
| `fora` | `[x, y, z]`, μοναδιαίο, οριζόντιο | μόνο στα ανοιγόμενα φύλλα (IfcMember με Name που ταιριάζει στο `--fyllo`): το +Y του ObjectPlacement του γονέα-κουφώματος (IfcRelAggregates / IfcRelNests) σε κόσμο του 3D (Y πάνω). Γράφεται μόνο όταν ο γονέας έχει τρόπο λειτουργίας με άνοιγμα γύρω από άξονα (πόρτα: `*SWING*`· παράθυρο: `SIDEHUNG*`, `TILTANDTURN*`, `TOPHUNG`, `BOTTOMHUNG`, `PIVOT*`). Αρκεί ένα μέρος του γονέα με τέτοιον τρόπο (π.χ. ένα ανοιγόμενο τζάμι σε πολύφυλλο): τότε το `fora` μπαίνει σε όλα τα ανοιγόμενα φύλλα του, γιατί το GLB δεν ξέρει ποιο τζάμι ανήκει σε ποιο φύλλο (ΚΙΝ-03, #413) |
| `arth` | λίστα, μία εγγραφή ανά άρθρωση: `[{JointType, AxisLocation:[x,y,z], AxisDirection:[x,y,z], LowerLimit, UpperLimit, DefaultValue, Mode, ParentGlobalId?}]` | `PAGONIS_Arthrosi`· άξονες από το τοπικό σύστημα σε κόσμο του 3D (μέτρα)· όρια IfcLengthMeasure σε μέτρα, γωνίες σε μοίρες· `Stops` (στάσεις ανελκυστήρα, ΚΙΝ-06 #435) = στάθμες Y του 3D σε μέτρα, όλη η λίστα σε κάθε άρθρωση |
| `rolo` | `{SlatHeight, SlatThickness, SlatPitch, GuideWidth, SlatProfile: [[βάθος, ύψος], …], DepthDirection: [x,y,z], FirstSlatHeight?, FirstSlatProfile?, BottomBarHeight?, BottomBarProfile?}` | `PAGONIS_Rolo` του τύπου (IfcShadingDeviceType) του ρολού (ΡΟΛΟ-ΠΑΡ-04, #505, docs/psets/PAGONIS_Rolo.md)· μήκη σε μέτρα, `DepthDirection` από το τοπικό σύστημα του ρολού σε κόσμο του 3D. Στο ρολό και σε κάθε IfcShadingDevice κάτω από αυτό ως το κούφωμα (κόμβος κουρτίνας, φυλλαράκια, κουτί, οδηγοί). Τα First* / BottomBar* και τα τέσσερα ή κανένα· ελλιπές σύνολο ⇒ `provlimata`. Το γράφει στο IFC η `rola-parametriko` |

Το `PartitioningType` του παραθύρου και το `PredefinedType` του ρολού δεν είναι τρόπος λειτουργίας: δεν γράφονται.
Λείπει η πηγή ⇒ το πεδίο δεν γράφεται (Κ-099, τίποτα δεν μαντεύεται). Ασυνεπές `PAGONIS_Arthrosi` (π.χ. λίστες με
διαφορετικό μήκος) ⇒ το `arth` δεν γράφεται και το στοιχείο μπαίνει στα `provlimata` της αναφοράς `glb_arthroseis.json`
(με sha256 του IFC).
**Κληρονομιά του `arth` (#428):** στοιχείο χωρίς δικό του `PAGONIS_Arthrosi` παίρνει το `arth` του πλησιέστερου
προγόνου (IfcRelAggregates προς τα πάνω) που το έχει, αν ο πρόγονος είναι κλάσης `--klironomia` **και** κόμβος:
PredefinedType USERDEFINED με ObjectType μέσα στο `--rolos-komvou` (#439). Έτσι τα φυλλαράκια κάτω από τον κόμβο
κουρτίνας του ρολού κινούνται με την άρθρωση που γράφτηκε μία φορά στον κόμβο, ενώ το κουτί, οι οδηγοί και ο άξονας
δεν κληρονομούν ποτέ από το ίδιο το ρολό, ακόμη κι αν βρεθεί άρθρωση εκεί. Η αναζήτηση
σταματά σε κούφωμα (IfcDoor / IfcWindow) και σε πρόγονο άλλης κλάσης με άρθρωση: τα μέρη π.χ. του θαλάμου ανελκυστήρα
δεν παίρνουν δικό τους `arth`. Οι άξονες είναι ήδη σε κόσμο, οπότε το `arth` αντιγράφεται ως έχει.
Η λίστα `pedia` της αναφοράς και του `montelo_3d_index.json` περιέχει τα πεδία που γράφει η εντολή (και το `fora`), ώστε ο
viewer να ξεχωρίζει νέο από παλιό GLB. Τη φορά στο IFC τη γράφει η `koufomata-fora` (#413). Τον άξονα κάθε ανοιγόμενου
φύλλου (`arth` στο φύλλο) τον γράφει στο IFC η `fylla-arthrosi` (#427).

**Πηγή γεωμετρίας (GLB-SHA-02):** η εντολή δεν αλλάζει την πηγή γεωμετρίας του index (`pigi.sha256`)· γράφει μόνο το
`pigi_ifc`. Αν το `glb-klasi` έτρεξε με άλλο IFC από τη γεωμετρία, το `pigi_ifc` του μένει, για να φαίνεται η ασυμφωνία.
Άγνωστη πηγή δηλώνεται στο `glb-klasi --ifc-geometrias`. Αναφορά: `pigi_geometrias`, `idia_pigi`, `proeidopoiiseis`.

## Παράμετροι (ΠΑΡ-01)

| Όρισμα | Προεπιλογή | Σημασία |
|---|---|---|
| `--klironomia` | `IfcShadingDevice` | κλάσεις προγόνου από τις οποίες κληρονομείται το `arth`· κενό = καμία κληρονομιά. «Χωρίς πηγή» |
| `--rolos-komvou` | `ΚΟΥΡΤΙΝΑ` | ObjectType (USERDEFINED) του κόμβου από τον οποίο κληρονομείται το `arth`· ίδιο με το `ids/ROLA.ids` (R02 / R04) και το `rola-domi`. **Πρέπει να συμφωνεί** με το `--kourtina-objecttype` της `rola-domi` (κοινή προεπιλογή, #445)· κόμβος χωρίς γεωμετρία με `PAGONIS_Arthrosi`, μέρη και άλλο ObjectType γράφεται στα `provlimata`. «Χωρίς πηγή» |
| `--fyllo` | `^ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ(_\|\.\|$)` | κανονική έκφραση στο Name των IfcMember που είναι ανοιγόμενα φύλλα· ίδια με το `einaiFyllo` του `fylla_ifc.js` του pagonis-elegxoi. «Χωρίς πηγή» (σύμβαση ονομάτων του έργου) |
| `--ola-ta-fyllarakia` | όχι | κρατά όλα τα φυλλαράκια των ρολών στο GLB |

**Ένα φυλλαράκι ανά κουρτίνα (ADR-0037):** όπου η σελίδα σχεδιάζει μόνη της τη στοίβα, στο GLB μένει ένα φυλλαράκι με `gid`
τη λίστα όλων και `fyllarakia` το πλήθος. Χρειάζεται έγκυρο `PAGONIS_Rolo`, άξονα στην άρθρωση και χωριστό οδηγό σε κάθε
πλευρά. Αλλιώς μένουν όλα. Στην αναφορά, το `rola` έχει `kourtines`, `fyllarakia` και `olokliro` (ποια ρολά έμειναν με όλα
και γιατί).

Η είσοδος δεν αλλάζει. Τα chunks γεωμετρίας αλλάζουν μόνο σε όροφο όπου ενώθηκαν φυλλαράκια. Απόφαση: pagonis-elegxoi `docs/adr/0014-arthroseis-kiniton.md`.

## Pset `PAGONIS_Arthrosi` (χωρίς πρόθεμα `Pset_`)
JointType (REVOLUTE / PRISMATIC / ROLL) · AxisLocation · AxisDirection (τοπικό σύστημα) · LowerLimit · UpperLimit
(μοίρες ή μέτρα) · DefaultValue (IfcNormalisedRatioMeasure, 0 = κλειστό) · Mode (ANOIGMA / ANAKLISI) · ParentGlobalId.
Πολλές αρθρώσεις = λίστες ίδιου μήκους (IfcPropertyListValue). Αντικαθιστά το `Pset_PAGONIS_Katastasi` (elegxoi #477/#478).
Τεκμηρίωση του συνόλου: `docs/psets/PAGONIS_Arthrosi.md`. Κανόνας IDS: `ids/ARTHROSEIS.ids` (A01–A07).
Εκκρεμεί το βήμα 1 (φύλλα / κουρτίνα ρολού ως χωριστοί κόμβοι στο GLB), που είναι αλλαγή στον παραγωγό (Claude).
