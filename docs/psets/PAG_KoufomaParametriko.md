# Σύνολο ιδιοτήτων `PAG_KoufomaParametriko` (ADR-0035)

Μπαίνει στον `IfcWindowType` / `IfcDoorType` που γράφει η εντολή [`koufoma-parametriko`](../entoles/koufoma-parametriko.md).
Λέει με ποιες τιμές χτίστηκε το κούφωμα και από πού είναι η καθεμία. Μήκη στη μονάδα του αρχείου.

| Ιδιότητα | Σημασία |
|---|---|
| `Family` | οικογένεια |
| `Manufacturer`, `Series`, `Profiles`, `Source` | κατασκευαστής, σειρά, κωδικοί διατομών, κατάλογος και σελίδα |
| `Status` | ΣΕ ΕΛΕΓΧΟ |
| `FrameWidth`, `FrameHeight`, `FrameDepth` | μέτρα κάσας |
| `PanelCount`, `HingeSide`, `OuterPanel` | φύλλα, πλευρά μεντεσέδων, ποιο φύλλο είναι έξω στο συρόμενο |
| `GlassThickness`, `GlassVisibleArea` | πάχος υαλοπίνακα, ορατό τζάμι σε m² |
| `ShutterBoxHeight`, `ShutterBoxDepth`, `ShutterBoxSource` | κουτί ρολού |
| `SlatCount`, `SlatSource`, `SlatCatalogueDifference` | φυλλαράκια, πηγή τους, διαφορά από τον κατάλογο |
| `RollDiameterOpen`, `RollDiameterMax`, `RollFitsBox` | διάμετρος με το ρολό ανοιχτό, όριο του κουτιού, αν χωρά |
| `NoSource` | όσα δεν έχουν πηγή |
| `Generator` | εργαλείο και έκδοση |

Όσα δεν αφορούν το κούφωμα λείπουν.
