# `glb-arthroseis` (ΚΙΝ-01-Α, #338)

```powershell
python -m pagonis_bim glb-arthroseis <φάκελος GLB> <μοντέλο.ifc> <φάκελος εξόδου>
```

Μετά το `glb-klasi`: γράφει στα features με `gid` (string) που είναι πόρτα, παράθυρο, IfcShadingDevice ή έχουν
`PAGONIS_Arthrosi` τα `operationType` (τυποποιημένα πεδία IFC 4.3, όπως είναι), `plaisio` (ObjectPlacement σε
συντεταγμένες κόσμου, Y πάνω, μέτρα) και `arth` (το Pset `PAGONIS_Arthrosi`, άξονες σε συντεταγμένες κόσμου).
Λείπει η πηγή ⇒ το πεδίο δεν γράφεται (Κ-099, τίποτα δεν μαντεύεται). Αναφορά `glb_arthroseis.json` με sha256 του IFC.
Η είσοδος δεν αλλάζει· τα chunks γεωμετρίας μένουν ίδια. Απόφαση: pagonis-elegxoi `docs/adr/0014-arthroseis-kiniton.md`.

## Pset `PAGONIS_Arthrosi` (χωρίς πρόθεμα `Pset_`)
JointType (REVOLUTE / PRISMATIC / ROLL) · AxisLocation · AxisDirection (τοπικό σύστημα) · LowerLimit · UpperLimit
(μοίρες ή μέτρα) · DefaultValue (IfcNormalisedRatioMeasure, 0 = κλειστό) · Mode (ANOIGMA / ANAKLISI) · ParentGlobalId.
Πολλές αρθρώσεις = λίστες ίδιου μήκους (IfcPropertyListValue). Αντικαθιστά το `Pset_PAGONIS_Katastasi` (elegxoi #477/#478).
Τεκμηρίωση του συνόλου: `docs/psets/PAGONIS_Arthrosi.md`. Κανόνας IDS: `ids/ARTHROSEIS.ids` (A01–A06).
Εκκρεμεί το βήμα 1 (φύλλα / κουρτίνα ρολού ως χωριστοί κόμβοι στο GLB), που είναι αλλαγή στον παραγωγό (Claude).
