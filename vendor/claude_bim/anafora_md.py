#!/usr/bin/env python3
# Αναφορά .md από το <έξοδος>_ΑΝΑΦΟΡΑ.json του c4d_se_ifc.py
import json
import sys

r = json.load(open(sys.argv[1], encoding='utf-8'))
o = r['exodos']
e = r['eisodos']
g = r.get('elegxos_geometrias', {})
L = []
L.append('# C-03 — Μετατροπή του μοντέλου C4D σε IFC 4.3: %s' % o['arxeio'])
L.append('')
L.append('**Πότε:** %s · **Χρόνος:** %s″ (γεωμετρία %s″, το υπόλοιπο έλεγχοι)' % (r['pote'], r['xronos_s'], r['xronos_geometrias_s']))
L.append('**Είσοδος:** `ΜΟΝΤΕΛΟ_3D\\montelo_3d.json` (md5 %s) + `.bin` (md5 %s) — εξαγωγή %s, %d στοιχεία' % (e['json'], e['bin'], e['xronos_eksagwgis'], e['stoixeia']))
L.append('**Έξοδος:** `%s` — %s, %.1f MB, md5 %s · %d στοιχεία + %d σύνολα (κουφώματα / σκάλες)' % (o['arxeio'], o['schema'], o['bytes'] / 1048576.0, o['md5'], o['stoixeia_ifc'], o['synola']))
L.append('')
L.append('## Έλεγχοι')
L.append('| Έλεγχος | Αποτέλεσμα |')
L.append('|---|---|')
L.append('| Σχήμα IFC (ifcopenshell.validate, IFC4X3_ADD2) | **%d σφάλματα** |' % r['elegxos_sxhmatos']['sfalmata'])
if g:
    L.append('| Γεωμετρία ξαναδιαβασμένη από το IFC (ifcopenshell.geom) ↔ πηγή, %d στοιχεία | επιφάνεια: χειρότερη σχετική διαφορά %s · όγκος κλειστών: %s · πλαίσιο: %s χιλ. |' % (g['stoixeia'], g['emvadon_sxetiko'], g['ogkos_sxetiko'], g['bbox_xil']))
L.append('| Συγκόλληση κορυφών στο 0,01 χιλ. | συνολική επιφάνεια %.2f → %.2f τ.μ. · χειρότερο στοιχείο %.4f %% · %d εκφυλισμένα τρίγωνα (μηδενικού εμβαδού) αφαιρέθηκαν |' % (r.get('emvadon_pigis_mm2', 0.0) / 1e6, r.get('emvadon_ifc_mm2', 0.0) / 1e6, 100 * r.get('xeiroteri_apoklisi_syngollisis', 0.0), r.get('ekfylismena_trigwna', 0)))
L.append('| Κλειστά στερεά / ανοιχτές επιφάνειες | %d / %d (όπως στο C4D) · %d στερεά με κάθετα προς τα μέσα διορθώθηκαν |' % (r['kleista'], r['anoixta'], r['antistrofes']))
L.append('| Χωρίς κατάταξη (IfcBuildingElementProxy) | %d |' % r['proxy_plithos'])
L.append('| Διπλά PGH_ID στο C4D (αντίγραφα αντικειμένων) | %d — πήραν δικό τους σταθερό GlobalId (PGH_ID#n) |' % len(r['dipla_pgh_id']))
L.append('')
L.append('## Στοιχεία ανά όροφο')
L.append(' · '.join('%s: %d' % ({'7': 'RF'}.get(k, '0' + k), v) for k, v in r['orofoi'].items()))
L.append('')
L.append('## Κλάσεις IFC')
L.append('| Κλάση.Τύπος | Πλήθος |')
L.append('|---|---|')
for k, v in r['klaseis'].items():
    L.append('| %s | %d |' % (k, v))
if r['proxy']:
    L.append('')
    L.append('## Χωρίς κατάταξη')
    for p in r['proxy']:
        L.append('- `%s`' % p)
L.append('')
L.append('Βάση: ISO 16739-1:2024 (IFC 4.3 ADD2) · buildingSMART IFC Reference View · ISO 19650-1 / -2 (ονομασία αρχείου: Έργο-Συντάκτης-Τμήμα-Επίπεδο-Τύπος-Ρόλος-Αριθμός) · εγχ. §85 · Κ-085.')
open(sys.argv[2], 'w', encoding='utf-8').write('\n'.join(L) + '\n')
print('\n'.join(L[:20]))
