# Σύνολο ιδιοτήτων `PAGONIS_Arthrosi` (ΚΙΝ-01-Α, #338)

Μητρώο των δικών μας συνόλων ιδιοτήτων στο IFC. Το όνομα **δεν** έχει πρόθεμα `Pset_`, γιατί το buildingSMART το κρατά για
τα δικά του σύνολα (IFC 4.3, IfcPropertySet). Η απόφαση είναι στο ADR-0014 του pagonis-elegxoi
(`docs/adr/0014-arthroseis-kiniton.md`). Αντικαθιστά την πρόταση `Pset_PAGONIS_Katastasi` (pagonis-elegxoi #477 / #478).

## Πότε μπαίνει

Μπαίνει μόνο όπου **δεν** φτάνει ο τυποποιημένος τρόπος λειτουργίας του IFC 4.3:

- πατζούρια, ντουλάπια, συρτάρια, βιβλιοθήκες (φύλλα `ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ…` μέσα σε IfcFurniture κ.λπ.)·
- πόρτες και παράθυρα με `OperationType` / `PartitioningType` = `USERDEFINED` (π.χ. ανάκλιση με μη τυποποιημένη γωνία).

Για τις κοινές πόρτες και τα κοινά παράθυρα αρκούν το `IfcDoor.OperationType` / `IfcWindow.PartitioningType` (και τα
`IfcWindowPanelProperties` / `IfcDoorPanelProperties` του τύπου), μαζί με το ObjectPlacement: το +Y είναι η φορά ανοίγματος.

**Ανοιγόμενα φύλλα κουφωμάτων (ΚΙΝ-01-Β, #427):** η εντολή `fylla-arthrosi` (docs/entoles/fylla-arthrosi.md) γράφει
`PAGONIS_Arthrosi` στο IfcMember κάθε ανοιγόμενου φύλλου πόρτας / παραθύρου, **υπολογισμένο** από τα παραπάνω
(ObjectPlacement του κουφώματος + τρόπος λειτουργίας) και την έκταση του φύλλου, όχι από βοηθητική γεωμετρία. Έτσι η
σελίδα παίρνει έτοιμο τον άξονα κάθε φύλλου (`arth`) και σε πολύφυλλα κουφώματα. `REVOLUTE`, όρια σε μονάδα γωνίας,
`Mode` `ANOIGMA` / `ANAKLISI`, `ParentGlobalId` = το κούφωμα· το ανοιγόμενο-ανακλινόμενο έχει δύο αρθρώσεις (λίστες).
Φύλλο που έχει ήδη `PAGONIS_Arthrosi` δεν αλλάζει.

## Ιδιότητες

Τα ονόματα ακολουθούν το URDF και το OpenUSD UsdPhysics.

| Ιδιότητα | Τύπος IFC | Υποχρεωτική | Σημασία |
|---|---|---|---|
| `JointType` | IfcLabel | ναι | `REVOLUTE` (περιστροφή) · `PRISMATIC` (ολίσθηση) · `ROLL` (τύλιγμα, ρολό) |
| `AxisLocation` | IfcPropertyListValue 3 × IfcReal | όχι | σημείο του άξονα, στο τοπικό σύστημα του στοιχείου (μονάδα μήκους του αρχείου) |
| `AxisDirection` | IfcPropertyListValue 3 × IfcReal | όχι | διεύθυνση του άξονα, στο τοπικό σύστημα του στοιχείου |
| `LowerLimit` | IfcPlaneAngleMeasure / IfcLengthMeasure | ναι | κάτω όριο: γωνία στη μονάδα γωνίας του έργου (PLANEANGLEUNIT· χωρίς αυτήν, μοίρες) για REVOLUTE, ή μήκος για PRISMATIC, ROLL· το `glb-arthroseis` τα γράφει σε μοίρες και μέτρα (#365) |
| `UpperLimit` | ίδιο | ναι | άνω όριο |
| `DefaultValue` | IfcNormalisedRatioMeasure | ναι | αποθηκευμένη κατάσταση: 0 = κλειστό, 1 = τελείως ανοιχτό |
| `Mode` | IfcLabel | ναι | τρόπος κίνησης, π.χ. `ANOIGMA` / `ANAKLISI` |
| `ParentGlobalId` | IfcIdentifier | όχι | το σώμα πάνω στο οποίο κινείται· λείπει ⇒ ο γονέας του aggregate |
| `Stops` | IfcPropertyListValue n × IfcLengthMeasure | όχι | μόνο PRISMATIC σε κατακόρυφο άξονα (ανελκυστήρας, ΚΙΝ-06 #435): οι στάθμες των στάσεων, Z του κόσμου του IFC (μονάδα του αρχείου), αύξουσες. **Δεν** μοιράζεται ανά άρθρωση: όλη η λίστα ισχύει για κάθε άρθρωση. Η εξαγωγή τη δίνει ως στάθμες Y του 3D σε μέτρα |

Αν το στοιχείο έχει n αρθρώσεις (π.χ. ανοιγόμενο-ανακλινόμενο), κάθε ιδιότητα είναι λίστα (IfcPropertyListValue) μήκους
n· τα `AxisLocation` / `AxisDirection` έχουν 3·n αριθμούς, ανά τριάδα με τη σειρά των αρθρώσεων (το IfcPropertyListValue
δεν φωλιάζει). Ιδιότητα με μία τιμή (ή μία τριάδα) ισχύει για όλες. Τα όρια ολίσθησης γράφονται ως IfcLengthMeasure στη
μονάδα του αρχείου· η εξαγωγή τα δίνει σε μέτρα.

Οι μοίρες ανοίγματος είναι **παράμετρος** (ΠΑΡ-01): τα όρια του κανονισμού και του κατασκευαστή είναι έλεγχος, όχι η ίδια η τιμή.

## Πού διαβάζεται και πού ελέγχεται

- **Εγγραφή (ρολά):** `rola-arthrosi` (`docs/entoles/rola-arthrosi.md`, #406). Γράφει `ROLL` στην κουρτίνα κάθε ρολού,
  με γραμμή τυλίγματος την κάτω έδρα του κουτιού, σε νέο IFC.
- **Εγγραφή (ανελκυστήρας):** `anelkystiras-thalamos` (`docs/entoles/anelkystiras-thalamos.md`, ΚΙΝ-06 #435). Γράφει
  `PRISMATIC` σε +Z με `Stops` στο `IfcTransportElement` (ELEVATOR), που έχει θέση (κέντρο του δαπέδου στην
  κατώτερη στάση, `AxisLocation` = 0) και σώμα, ώστε να γίνει feature στο 3D. Τα μέρη του θαλάμου είναι στο aggregate και
  κινούνται μαζί του· οι ράγες είναι nested και μένουν ακίνητες.
- **Εξαγωγή:** `glb-arthroseis` (`docs/entoles/glb-arthroseis.md`). Το σύνολο γράφεται στο πεδίο `arth` του feature, με
  `AxisLocation` / `AxisDirection` σε συντεταγμένες κόσμου του 3D (Y πάνω).
- **Έλεγχος IDS:** `ids/ARTHROSEIS.ids`. Κάθε ανοιγόμενο φύλλο έχει OperationType ή `PAGONIS_Arthrosi` (A01–A05), και
  όπου υπάρχει `PAGONIS_Arthrosi` είναι πλήρες (A06)· κάθε ανελκυστήρας έχει PRISMATIC με άξονα και `Stops` (A07). Το IDS 1.0 δεν έχει «ή» ανάμεσα σε απαιτήσεις, γι' αυτό ο κανόνας
  μοιράζεται ανά φορέα. Ο τρόπος λειτουργίας ανά φύλλο παραθύρου (IfcWindowPanelProperties) δεν ελέγχεται από το IDS 1.0·
  τον ελέγχει το τεστ της `glb-arthroseis`. Για τα ρολά: `ids/ROLA.ids` (#428): η άρθρωση ROLL στην κουρτίνα, ποτέ
  στο κουτί, στους οδηγούς ή στον άξονα.
- **Ανάγνωση στο 3D:** `public/v3/arthroseis.js` του pagonis-elegxoi· οι στάσεις του ανελκυστήρα από το
  `public/v3/anelkystiras.js` (`staseisApoArth`).
