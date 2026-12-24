# `glb-arthroseis` (ΚΙΝ-01-Α, #338)

```powershell
python -m pagonis_bim glb-arthroseis <φάκελος GLB> <μοντέλο.ifc> <φάκελος εξόδου>
```

Μετά το `glb-klasi`: γράφει στα features με `gid` (string) που είναι πόρτα, παράθυρο, IfcShadingDevice ή έχουν
`PAGONIS_Arthrosi` τα πεδία που διαβάζει το `public/v3/arthroseis.js` του pagonis-elegxoi:

| Πεδίο | Σχήμα | Πηγή |
|---|---|---|
| `operationType` | κείμενο, π.χ. `"SINGLE_SWING_LEFT"` | πόρτα: `OperationType` του IfcDoor ή του τύπου· παράθυρο: `OperationType` του πρώτου IfcWindowPanelProperties του τύπου |
| `plaisio` | `{arxi, x, y, z: [x,y,z], platos?, ypsos?}` | ObjectPlacement σε κόσμο του 3D (Y πάνω), μέτρα· OverallWidth / OverallHeight |
| `arth` | λίστα, μία εγγραφή ανά άρθρωση: `[{JointType, AxisLocation:[x,y,z], AxisDirection:[x,y,z], LowerLimit, UpperLimit, DefaultValue, Mode, ParentGlobalId?}]` | `PAGONIS_Arthrosi`· άξονες από το τοπικό σύστημα σε κόσμο του 3D (μέτρα)· όρια IfcLengthMeasure σε μέτρα, γωνίες σε μοίρες |

Το `PartitioningType` του παραθύρου και το `PredefinedType` του ρολού δεν είναι τρόπος λειτουργίας: δεν γράφονται.
Λείπει η πηγή ⇒ το πεδίο δεν γράφεται (Κ-099, τίποτα δεν μαντεύεται). Ασυνεπές `PAGONIS_Arthrosi` (π.χ. λίστες με
διαφορετικό μήκος) ⇒ το `arth` δεν γράφεται και το στοιχείο μπαίνει στα `provlimata` της αναφοράς `glb_arthroseis.json`
(με sha256 του IFC).
Η είσοδος δεν αλλάζει· τα chunks γεωμετρίας μένουν ίδια. Απόφαση: pagonis-elegxoi `docs/adr/0014-arthroseis-kiniton.md`.

## Pset `PAGONIS_Arthrosi` (χωρίς πρόθεμα `Pset_`)
JointType (REVOLUTE / PRISMATIC / ROLL) · AxisLocation · AxisDirection (τοπικό σύστημα) · LowerLimit · UpperLimit
(μοίρες ή μέτρα) · DefaultValue (IfcNormalisedRatioMeasure, 0 = κλειστό) · Mode (ANOIGMA / ANAKLISI) · ParentGlobalId.
Πολλές αρθρώσεις = λίστες ίδιου μήκους (IfcPropertyListValue). Αντικαθιστά το `Pset_PAGONIS_Katastasi` (elegxoi #477/#478).
Τεκμηρίωση του συνόλου: `docs/psets/PAGONIS_Arthrosi.md`. Κανόνας IDS: `ids/ARTHROSEIS.ids` (A01–A06).
Εκκρεμεί το βήμα 1 (φύλλα / κουρτίνα ρολού ως χωριστοί κόμβοι στο GLB), που είναι αλλαγή στον παραγωγό (Claude).
