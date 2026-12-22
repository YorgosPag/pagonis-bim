# `xoroi-elegxos` — έλεγχος δωματίων στο IFC (ΧΩΡ-01 φάση β, #241)

```
python -m pagonis_bim xoroi-elegxos <μοντέλο.ifc> [--json αναφορά.json]
```

Μόνο ανάγνωση. Για κάθε `IfcSpace` με `ObjectType` «ΔΩΜΑΤΙΟ» (το σχήμα της `domatia`) ελέγχει:

| Κωδικός | Εύρημα |
|---|---|
| `XOR-PSET` | λείπει το `Pset_SpaceCommon` |
| `XOR-KATIGORIA` | η `Category` λείπει ή δεν ανήκει στην κλειστή λίστα της `katigoria()` |
| `XOR-QTO` | λείπει το `Qto_SpaceBaseQuantities` ή κάποια από NetFloorArea, GrossFloorArea, Height, NetPerimeter, GrossPerimeter, NetVolume |
| `XOR-ZONI` | δεν ανήκει σε `IfcZone` «ΔΩΜΑΤΙΑ_ΑΚΙΝΗΤΟΥ» |
| `XOR-DIPLO` | δύο δωμάτια με το ίδιο `Name` στον ίδιο όροφο |
| `XOR-ATHROISMA` | το άθροισμα NetFloorArea των δωματίων της ζώνης ακινήτου, προς το GrossFloorArea του χώρου ΝΟΚ (A-DI / A-ME· στις μεζονέτες αθροίζονται οι όροφοι), βγαίνει εκτός 70–95 % (`ATHROISMA_ORIO` στο `domatia/elegxos.py`)· το εύρημα έχει τις τιμές και το GUID της ζώνης |

`Pset_SpaceCommon.IsExternal` γράφεται από την `einai_exoterikos()` (ημιυπαίθριος, εξώστης/μπαλκόνι, δώμα → αληθές· οι υπόλοιποι ψευδές).

Έξοδος: ευρήματα στην οθόνη, sha256 της πηγής, προαιρετικά JSON (νέο αρχείο, ποτέ πάνω σε υπάρχον).
Κωδικός εξόδου 0 = κανένα εύρημα, 1 = υπάρχουν ευρήματα, 2 = σφάλμα.

Η `domatia` γράφει πλέον τα `Pset_SpaceCommon` (Reference, Category από την `katigoria()`, IsExternal) και τις
επιπλέον ποσότητες (περίμετρος, καθαρός όγκος) στα νέα δωμάτια. Δεν αλλάζει κανένα υπάρχον στοιχείο.

Δεν περιλαμβάνεται ακόμα: σύγκριση αθροίσματος εμβαδών δωματίων με τον χώρο ΝΟΚ (χρειάζεται καταγεγραμμένη
αντιστοίχιση ακινήτου–χώρου) και ταξινόμηση Uniclass SL (περιμένει έγκριση λήψης του επίσημου πίνακα).
