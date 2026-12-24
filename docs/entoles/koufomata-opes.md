# `koufomata-opes` — κούφωμα ↔ οπή ↔ φορέας (ΚΟΥΦ-ΟΠΗ-01, #357)

```
python -m pagonis_bim koufomata-opes <μοντέλο.ifc> <φάκελος εξόδου> [--anoxi-xil 5] [--elegxos-vathous] [--foreis IfcWall,IfcSlab,…] [--afstiro] [--force]
```

**Μόνο ανάγνωση** του IFC (Κ-099: το sha256 της πηγής γράφεται στην έξοδο). Αρνείται φάκελο «public», φάκελο εξόδου
ίδιο με του IFC και υπάρχουσα έξοδο χωρίς `--force`. Κωδικοί εξόδου: 0 = έγινε · 1 = βρέθηκε λάθος (μόνο με
`--afstiro`) · 2 = σφάλμα.

## Τι ελέγχει (ISO 16739-1:2024, IFC 4.3)

Κάθε πόρτα / παράθυρο γεμίζει μία οπή (`IfcRelFillsElement`: κούφωμα → `IfcOpeningElement`) και η οπή κόβει έναν
φορέα (`IfcRelVoidsElement`: οπή → τοίχος / πλάκα), όπως ο κανόνας «Door/Window must fill an opening».

| Πρόβλημα | Σημαίνει |
|---|---|
| `koufoma_xoris_opi` | κούφωμα χωρίς `IfcRelFillsElement` |
| `opi_xoris_forea` | οπή χωρίς `IfcRelVoidsElement` (στο κούφωμα και στην οπή) |
| `foreas_ektos_listas` | η οπή κόβει στοιχείο που δεν είναι στη λίστα φορέων (`--foreis`) |
| `ektos_orion` | το ορθογώνιο του κουφώματος, στους τοπικούς άξονες της οπής, βγαίνει από της οπής πάνω από την ανοχή (`yperbasi_xil`) |
| `opi_xoris_koufoma` | οπή που δεν τη γεμίζει τίποτα· πληροφορία, όχι λάθος (π.χ. διελεύσεις) |

- Κούφωμα = «σύνολο»: IfcDoor / IfcWindow που δεν είναι μέρος άλλου κουφώματος. Αν δεν έχει δική του γεωμετρία
  (`c4d_se_ifc.py`), τα όρια βγαίνουν από την ένωση των μερών του (IfcRelAggregates).
- Ανοχή: παράμετρος `--anoxi-xil`, προεπιλογή 5 χιλ., **χωρίς πηγή** (τιμή του εισιτηρίου #357, ΠΑΡ-01).
- `--elegxos-vathous`: από προεπιλογή ο έλεγχος `ektos_orion` αγνοεί τον άξονα βάθους (το μικρότερο διάσταση της
  οπής, συνήθως το πάχος του φορέα) — ένα κούφωμα που «βγαίνει» ελάχιστα μέσα στο πάχος του τοίχου δεν είναι λάθος.
  Με τη σημαία ελέγχεται και αυτός ο άξονας (#364, ΠΑΡ-01, χωρίς πηγή).
- Τοπικοί άξονες: τα ορθογώνια του κουφώματος και της οπής μετρώνται στο πλαίσιο της οπής (`ObjectPlacement`, που
  στο IFC είναι σχετικό με τον φορέα), όχι στους άξονες του κόσμου. Έτσι ένας τοίχος στις 30° δίνει το ίδιο
  αποτέλεσμα με έναν παράλληλο στον άξονα x, και ο άξονας βάθους είναι πράγματι το πάχος του φορέα.
- `--foreis`: οι κλάσεις που δέχονται οπή κουφώματος (ακριβές όνομα κλάσης), προεπιλογή IfcWall, IfcSlab, IfcRoof,
  IfcCovering, IfcMember (#364, ΠΑΡ-01, χωρίς πηγή). Η ίδια λίστα είναι στο `ids/KOUFOMATA_OPES.ids`· τεστ ελέγχει
  ότι η προεπιλογή και το IDS συμφωνούν.
- `lathi` = κουφώματα με δικό τους πρόβλημα (`koufoma_xoris_opi`, `ektos_orion`) + **μοναδικές** οπές με πρόβλημα
  οπής (`opi_xoris_forea`, `foreas_ektos_listas`). Το πρόβλημα της οπής χρεώνεται στην οπή, μία φορά ανά GlobalId,
  όποιο στοιχείο κι αν τη γεμίζει (#364).

## Έξοδος `koufomata_opes.json`

`pigi_ifc` (όνομα, sha256), `parametroi`, `synolo` (πλήθη), `koufomata` (`gid, ifc, onoma, tag, opi, foreas,
yperbasi_xil, provlimata`), `opes` (`gid, onoma, foreas, foreas_ifc, gemizei, provlimata`). Σταθερή σειρά κατά
GlobalId, χωρίς ώρα: ίδιο IFC → ίδιο αρχείο.

## Σχετικά

- Κανόνας IDS: `ids/KOUFOMATA_OPES.ids` (O01 πόρτες, O02 παράθυρα: `partOf` IFCRELVOIDSELEMENT IFCRELFILLSELEMENT →
  IFCWALL / IFCSLAB / IFCROOF / IFCCOVERING / IFCMEMBER, #364). Τα όρια (`ektos_orion`) τα ελέγχει μόνο η εντολή· το
  IDS 1.0 δεν έχει άρνηση/εξαίρεση στην `applicability` (μόνο στα `requirements`), οπότε η εξαίρεση των κουφωμάτων
  που είναι μέρος άλλου κουφώματος (IfcRelAggregates) γίνεται μόνο εδώ, όχι στο `.ids`.
- `glb-klasi` γράφει `opi` / `foreas` ανά κούφωμα στο index (`koufomata`, βλ. `glb-orofon.md`).
