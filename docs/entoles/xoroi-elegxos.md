# `xoroi-elegxos` — έλεγχος δωματίων στο IFC (ΧΩΡ-01 φάση β, #241)

```
python -m pagonis_bim xoroi-elegxos <μοντέλο.ifc> [--json αναφορά.json]
    [--athroisma-elaxisto 0.70] [--athroisma-megisto 0.95]
```

Μόνο ανάγνωση. Για κάθε `IfcSpace` με `ObjectType` «ΔΩΜΑΤΙΟ» (το σχήμα της `domatia`) ελέγχει:

| Κωδικός | Εύρημα |
|---|---|
| `XOR-PSET` | λείπει το `Pset_SpaceCommon` |
| `XOR-KATIGORIA` | η `Category` λείπει ή δεν ανήκει στην κλειστή λίστα της `katigoria()` |
| `XOR-QTO` | λείπει το `Qto_SpaceBaseQuantities` ή κάποια από NetFloorArea, GrossFloorArea, Height, NetPerimeter, GrossPerimeter, NetVolume |
| `XOR-ZONI` | δεν ανήκει σε `IfcZone` «ΔΩΜΑΤΙΑ_ΑΚΙΝΗΤΟΥ» |
| `XOR-ORIO` | κανένα `IfcRelSpaceBoundary` προς `IfcSlab` ή `IfcCovering` (όριο δαπέδου, φάση 3· κλάσεις: `KLASEIS_ORIOU_DAPEDOU`, χωρίς πηγή — επιλογή γραφείου, ΠΑΡ-01) |
| `XOR-DIPLO` | δύο δωμάτια με το ίδιο `Name` στον ίδιο όροφο |
| `XOR-ATHROISMA` | Σ `NetFloorArea` των δωματίων της ζώνης ακινήτου / `GrossFloorArea` του χώρου ΝΟΚ (`IfcSpace` με `Name` = κωδικός ακινήτου, π.χ. A-DI / A-ME) εκτός ορίων (προεπιλογή 70–95 %)· λείπει ο χώρος ΝΟΚ ή η ποσότητα → εύρημα επίσης. Το μήνυμα έχει τις τιμές και τα GUID |

Έξοδος: ευρήματα στην οθόνη, sha256 της πηγής, προαιρετικά JSON (νέο αρχείο, ποτέ πάνω σε υπάρχον).
Κωδικός εξόδου 0 = κανένα εύρημα, 1 = υπάρχουν ευρήματα, 2 = σφάλμα.

Τα όρια του `XOR-ATHROISMA` είναι ρύθμιση (παράμετροι εντολής· σταθερές `ATHROISMA_ELAXISTO` / `ATHROISMA_MEGISTO` στο `domatia/elegxos.py`).

Η `domatia` γράφει πλέον τα `Pset_SpaceCommon` (Reference, Category από την `katigoria()`, `IsExternal` = αληθές για ημιυπαίθριο, εξώστη/μπαλκόνι, δώμα κατά το όνομα· αλλιώς ψευδές) και τις
επιπλέον ποσότητες (περίμετρος, καθαρός όγκος) στα νέα δωμάτια. Δεν αλλάζει κανένα υπάρχον στοιχείο.

Δεν περιλαμβάνεται ακόμα: ταξινόμηση Uniclass SL (περιμένει τη λήψη του επίσημου πίνακα).
