# Εντολή `xoneuta` (ΦΩΤ-ΧΩΝ-01, #106)

Διάγνωση των χωνευτών φωτιστικών από το IFC (βήμα 1 του #106). Μόνο ανάγνωση: το IFC δεν αλλάζει.

```bash
python -m pagonis_bim xoneuta <μοντέλο.ifc> <φάκελος εξόδου> [--anatheorisi P04] [--epikalypsi-m 0.040] [--anoxi-sygkrousis-m 0.001] [--force]
```

- Για κάθε `IfcLightFixture`: φορέας (`IfcSlab` που ακουμπά την κορυφή του: εξώστης / στέγαστρο / πλάκα, πάχος),
  εσοχή (`IfcRelVoidsElement`), θήκη σκυροδέτησης (`IfcJunctionBox` / `IfcDiscreteAccessory`) και κατάσταση.
- Σφάλματα: `XWNEYTO_XWRIS_ESOXH`, `XWNEYTO_XWRIS_THIKI`, `THIKI_DEN_XWRAEI` (βάθος θήκης > πάχος − επικάλυψη,
  EN 1992-1-1 §4.4.1), `THIKI_SYGKROUSI_DOKARI` (η θήκη μπαίνει μέσα σε `IfcBeam` περισσότερο από
  `--anoxi-sygkrousis-m` σε κάθε άξονα, προεπιλογή 1 mm, χωρίς πηγή· κοινή παρειά δεν μετρά· πεδίο `dokaria`,
  βήμα 9 του #106), `THYRES_ASYNDETES` (`IfcDistributionPort` του φωτιστικού ή της θήκης
  χωρίς `IfcRelConnectsPorts`· πεδίο `asyndetes_thyres`· στοιχείο χωρίς θύρες δεν ελέγχεται· βήμα 5 του #106). Προειδοποιήσεις στους εξωτερικούς χώρους: `IP_LEIPEI`, `IP_XAMHLO` (< IP44, EN 60529), `IK_LEIPEI`
  (EN 62262).
- Γράφει `xoneuta.json` (σχήμα, sha256 της πηγής), `xoneuta.md` και `xoneuta.json.sha256` (τελευταίο). Ίδιο IFC ⇒ ίδια
  bytes. Αρνείται φάκελο κάτω από `public` και δεν αντικαθιστά αρχεία που υπάρχουν χωρίς `--force`.
- **Φωτιστικό κάτω από πλάκα χωρίς τύπο στήριξης** (`LightFixtureMountingType`): δεν ελέγχεται ως χωνευτό
  (`TYPOS_STIRIKSIS_LEIPEI`, `synopsi.den_elegxthikan`). Το stdout και η αρχή του MD γράφουν «⚠ δεν ελέγχθηκε: N/M …»:
  τότε το 0 σφάλματα **δεν** σημαίνει «εντάξει».
- Αν μια έξοδος είναι το ίδιο αρχείο με το IFC εισόδου, η εντολή σταματά με 2, ακόμα και με `--force`.
- Κωδικός εξόδου: 0 κανένα σφάλμα · 1 βρέθηκε σφάλμα · 2 σφάλμα εισόδου / εξόδου (και αρχείο που δεν είναι IFC).
- Η διόρθωση του μοντέλου (οπή, θήκη, σωλήνες, IP/IK) γίνεται στην πηγή του Claude (`vendor/claude_bim/`), όχι εδώ.
- Κώδικας: `src/pagonis_bim/entoles/xoneuta.py` (λογική στο `src/pagonis_bim/fotistika/xoneuta.py`).
