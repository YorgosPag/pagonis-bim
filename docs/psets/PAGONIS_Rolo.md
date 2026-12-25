# Σύνολο ιδιοτήτων `PAGONIS_Rolo` (ΡΟΛΟ-ΠΑΡ-04, #505)

Παράμετροι του παραμετρικού ρολού. Το όνομα **δεν** έχει πρόθεμα `Pset_` (κρατιέται για τα σύνολα του buildingSMART).
Μπαίνει στον **τύπο** `IfcShadingDeviceType` (PredefinedType SHUTTER) και ισχύει για κάθε ρολό που τον έχει
(`IfcRelDefinesByType`). Το γράφει η εντολή `rola-parametriko`· το διαβάζει η `glb-arthroseis` (πεδίο `rolo`) και από
εκεί η σελίδα (pagonis-elegxoi `public/v3/rolo_parametriko.js`).

## Ιδιότητες

Μήκη σε `IfcLengthMeasure` (μονάδα του αρχείου). Διατομές ως `IfcPropertyListValue` επίπεδη λίστα
`βάθος₁, ύψος₁, βάθος₂, ύψος₂, …` (κλειστό πολύγωνο, βάθος κεντραρισμένο στο 0, κάτω ακμή στο 0).

| Ιδιότητα | Τύπος IFC | Υποχρεωτική | Σημασία |
|---|---|---|---|
| `SlatHeight` | IfcLengthMeasure | ναι | ύψος τυπικού φυλλαρακιού |
| `SlatThickness` | IfcLengthMeasure | ναι | πάχος (βάθος) φυλλαρακιού |
| `SlatPitch` | IfcLengthMeasure | ναι | βήμα επανάληψης των τυπικών |
| `GuideWidth` | IfcLengthMeasure | ναι | πλάτος κάθε πλευρικού οδηγού |
| `SlatProfile` | λίστα IfcLengthMeasure | ναι | διατομή του τυπικού, διαστάσεις SlatThickness × SlatHeight |
| `DepthDirection` | λίστα 3 IfcReal | ναι | φορά του βάθους προς τα έξω, στο τοπικό σύστημα του ρολού, κάθετη στη φορά τυλίγματος |
| `FirstSlatHeight` | IfcLengthMeasure | όλα τα τέσσερα ή κανένα | ύψος του πρώτου φυλλαρακιού (στον άξονα τυλίγματος) |
| `FirstSlatProfile` | λίστα IfcLengthMeasure | » | διατομή του πρώτου, ύψος = FirstSlatHeight |
| `BottomBarHeight` | IfcLengthMeasure | » | ύψος του τερματικού (κάτω μπάρα) |
| `BottomBarProfile` | λίστα IfcLengthMeasure | » | διατομή του τερματικού, ύψος = BottomBarHeight |

Ο τύπος έχει και `RepresentationMap` με τη γεωμετρία ενός τυπικού φυλλαρακιού· τα τυπικά του μοντέλου είναι
`IfcMappedItem` της.

## Πλήθος

Για ύψος ανοίγματος H (γραμμή τυλίγματος → κάτω άκρο ανοίγματος):
`τυπικά = max(0, ⌈(H − FirstSlatHeight − BottomBarHeight) / SlatPitch − 1e-6⌉)`. Χωρίς First / BottomBar η σελίδα
μετρά μόνο τυπικά.

## Στο 3D (`glb-arthroseis`, πεδίο `rolo`)

Ίδια ονόματα· μήκη σε μέτρα, διατομές ως `[[βάθος, ύψος], …]`, `DepthDirection` σε κόσμο του 3D (Y πάνω). Γράφεται
στο ρολό και σε κάθε IfcShadingDevice κάτω από αυτό. Ελλιπές First / BottomBar ⇒ δεν περνά κανένα από τα τέσσερα
και το ρολό μπαίνει στα `provlimata`.
