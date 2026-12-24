# `koufomata-opes` — κούφωμα ↔ οπή ↔ φορέας (ΚΟΥΦ-ΟΠΗ-01, #357)

```
python -m pagonis_bim koufomata-opes <μοντέλο.ifc> <φάκελος εξόδου> [--anoxi-xil 5] [--afstiro] [--force]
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
| `ektos_orion` | το ορθογώνιο (AABB) του κουφώματος βγαίνει από της οπής του πάνω από την ανοχή (`yperbasi_xil`) |
| `opi_xoris_koufoma` | οπή που δεν τη γεμίζει τίποτα· πληροφορία, όχι λάθος (π.χ. διελεύσεις) |

- Κούφωμα = «σύνολο»: IfcDoor / IfcWindow που δεν είναι μέρος άλλου κουφώματος. Αν δεν έχει δική του γεωμετρία
  (`c4d_se_ifc.py`), τα όρια βγαίνουν από την ένωση των μερών του (IfcRelAggregates).
- Ανοχή: παράμετρος `--anoxi-xil`, προεπιλογή 5 χιλ., **χωρίς πηγή** (τιμή του εισιτηρίου #357, ΠΑΡ-01).
- `lathi` = κουφώματα με πρόβλημα + οπές χωρίς φορέα.

## Έξοδος `koufomata_opes.json`

`pigi_ifc` (όνομα, sha256), `parametroi`, `synolo` (πλήθη), `koufomata` (`gid, ifc, onoma, tag, opi, foreas,
yperbasi_xil, provlimata`), `opes` (`gid, onoma, foreas, foreas_ifc, gemizei, provlimata`). Σταθερή σειρά κατά
GlobalId, χωρίς ώρα: ίδιο IFC → ίδιο αρχείο.

## Σχετικά

- Κανόνας IDS: `ids/KOUFOMATA_OPES.ids` (O01 πόρτες, O02 παράθυρα: `partOf` IFCRELVOIDSELEMENT IFCRELFILLSELEMENT →
  IFCWALL / IFCSLAB). Τα όρια τα ελέγχει μόνο η εντολή.
- `glb-klasi` γράφει `opi` / `foreas` ανά κούφωμα στο index (`koufomata`, βλ. `glb-orofon.md`).
