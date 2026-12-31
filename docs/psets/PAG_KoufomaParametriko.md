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
| `FixedPanel` | ποιο φύλλο μένει σταθερό, στις σειρές με ένα σταθερό και ένα συρόμενο |
| `SashWidth`, `SashHeight`, `MullionFromFixedSide` | εξωτερικά μέτρα του συρόμενου φύλλου, άξονας του κολονακιού από την πλευρά του σταθερού |
| `FrameRecess`, `FrameOffset` | πόσο κάτω από το δάπεδο είναι η κάσα, πόσο μετακινήθηκε η έξω όψη της (αρνητικό = προς τα έξω) |
| `ClearOpeningWidth`, `ClearOpeningHeight` | καθαρό άνοιγμα με το συρόμενο φύλλο ανοιχτό |
| `GlassThickness`, `GlassVisibleArea` | πάχος υαλοπίνακα, ορατό τζάμι σε m² |
| `GlassComposition` | τζάμια και κενά από έξω, π.χ. «τριπλό, 4-12-4-12-4»· λείπει όταν δεν έχει πηγή |
| `GlassPaneCount` | πλήθος τζαμιών του υαλοπίνακα· λείπει όταν δεν έχει πηγή |
| `ShutterBoxHeight`, `ShutterBoxDepth`, `ShutterBoxSource` | κουτί ρολού |
| `SlatCount`, `SlatSource`, `SlatCatalogueDifference` | φυλλαράκια, πηγή τους, διαφορά από τον κατάλογο |
| `SlatHeight`, `SlatThickness` | ύψος και πάχος τυπικού φυλλαριού |
| `RollCurtainHeight` | ύψος κουρτίνας που τυλίγεται, μαζί με ό,τι μένει στο κουτί |
| `RollDiameterOpen`, `RollDiameterMax`, `RollFitsBox` | διάμετρος με το ρολό ανοιχτό, όριο του κουτιού με τον αέρα του καταλόγου, αν χωρά με αυτόν· χωρίς διάμετρο όταν το ύψος είναι εκτός πίνακα |
| `RollVerdict`, `RollOtherSources` | χωρά, χωρά οριακά, δεν χωρά, εκτός πίνακα· τι λέει κάθε άλλη πηγή |
| `Proposal` | τι είναι πρόταση και τι περιμένει (`protasi` του καταλόγου) |
| `NoSource` | όσα δεν έχουν πηγή |
| `Generator` | εργαλείο και έκδοση |

Όσα δεν αφορούν το κούφωμα λείπουν.

Ο τύπος του υαλοπίνακα (`IfcPlateType`) έχει `GlassComposition`, `GlassPaneCount`, `GlassThickness`, `SpacerSource` (πηγή του αποστάτη) και
`Generator`, μαζί με `Qto_PlateBaseQuantities`: πάχος και εμβαδόν ενός υαλοπίνακα, όσα τζάμια κι αν έχει.
