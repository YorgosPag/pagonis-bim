# `moufes-kataskevi` — γωνίες, θύρες, οπές και μούφες διέλευσης (ΜΟΥΦ-01)

```
python -m pagonis_bim moufes-kataskevi <μοντέλο.ifc> <νέο.ifc> [--force]
```

Διαβάζει το IFC εισόδου (δεν το αλλάζει ποτέ) και γράφει **νέο** αρχείο με:

- `IfcPipeFitting` BEND σε κάθε αλλαγή διεύθυνσης δύο σωλήνων, με διατομή `συντελεστής × διάμετρος` (`syntelestis_megalyteris_diatomis` στο `src/pagonis_bim/moufes/parametroi.json`, χωρίς πηγή).
- `IfcDistributionPort` + `IfcRelConnectsPorts` σωλήνας → γωνία → σωλήνας και σωλήνας → τερματικό (σχάρα / σιφώνι), μέσα σε `IfcDistributionSystem` (STORMWATER αν δεν υπάρχει ήδη).
- `IfcOpeningElement` + `IfcRelVoidsElement` και μούφα διέλευσης (Pset `Pagonis_MoufaDielefsis`, με σημείωση πυροφραγής: μόνο πληροφορία) σε κάθε διέλευση σωλήνα μέσα από πλάκα ή τοίχο χωρίς οπή.

Γράφει επίσης `moufes_kataskevi.json` (sha256 εισόδου / εξόδου, λίστες γωνιών και διελεύσεων). Δεύτερο τρέξιμο στο αποτέλεσμα δεν προσθέτει τίποτα.

Κανόνες: η έξοδος πρέπει να είναι `.ifc`, όχι μέσα σε repository git και όχι σε φάκελο `public`. Εφαρμογή στο πραγματικό IFC μόνο ως νέα αναθεώρηση, με έγκριση του Γιώργου. Κωδικοί εξόδου: 0 επιτυχία, 2 σφάλμα.

Έλεγχος του αποτελέσματος: `moufes-elegxos <νέο.ifc> <φάκελος>`.
