#@@NEO_KTIRIO@@
# KATHOLIKO SCRIPT: ETOIMOI GIA TO EPOMENO KTIRIO (enotita 29 tou egxeiridiou, 12/12/2026, apofasi Giorgou)
# Periexei:
#  NK_SETTINGS : oi stathres tou ktiriou kai oi kanones pou mathame (mia pigi alitheias gia ola ta scripts).
#  NK_PLAN     : oi energeies tis enotitas 29 (30 + 31-35 tis 13/12/2026 + 36-48 tis 13/12/2026 apogeyma + 49-60 vrady + 61-64 dromos 2 + 65-69 parallili C4D, 13/12/2026 23:5x + 70-71 eythygrammisi, 14/12/2026 00:57 + 72-73 erker/toixeia 01:4x + 74 AHX < 35% 02:3x + 75-76 thyres/anelkystiras 14/12/2026 14:0x + 77-85 stegi/kagkela/lampades/typos anoigmatos/imiypaithrios/prostasia/strwseis/json 14:3x-15:5x + 86 eniaia stathmi ypobibasmou 16:46 + 87 eksagwgi gia statiki meleti 17:2x + 88 BIM IFC Blender/Bonsai 17:41 + 89 thermo dwma PIR 7 18:06 + 90 elegxos epikalypsewn 18:09 + 91 pinakas xylotypou 18:39 + 92-96 symvasi skyrodematos, koufwmata, fwtismos/aerismos, H/M ana xwro, fortisi HO 19:48 + 97 plakakia parametrika 21:09 + 98 sxhmatika epipla 21:45 + 99 stiles apoxeteysis 23:37 + 100 thermansi / psyxi 15/12 00:3x) me katastasi (ETOIMO / MERIKO / SXEDIO / PRODIAGRAFI) kai pou ylopoiountai.
#  pgh.nk_plan()              : lista tou NK_PLAN.
#  pgh.nk_elegxos()           : O ELEGKTIS (mono anagnwsi). Trexei stin arxi kathe neou montelou kai meta apo kathe vima:
#                               latinika onomata, kryfes/diples etiketes, ylika me alpha, axrisimopoiita ylika,
#                               antikeimena xwris layer, kwdikoi PGH_ID, kryfa ypoleimmata, koufwmata pou akoumpoun
#                               se toixopoiia i afinoun keno xwris monwsi. Grafei _CLAUDE\elegxos_<imerominia>.txt
#  pgh.nk_shmeiwma(sxolio='') : sto telos kathe syneddrias: arithmoi montelou, LOG apo to proigoumeno simeiwma,
#                               ypenthymisi Ctrl+S. Prosthetei sto _CLAUDE\shmeiwmata_syneddrion.md
# Xrisi: me fortwmeno pgh (synafeia.py, ylika.py), exec tou arxeiou kai meta oi synartiseis.
import c4d, sys
pgh = sys.modules['pgh']
NK_SETTINGS = {
 'KTIRIO': {
  'TOIXOS_EJW': 25.0,
  'ETICS': 10.0,
  'EPISTROFI_MONWSIS': 3.0,
  'MARMARO_PODIAS': 3.0,
  'NEROSTALAKTIS': 3.0,
  'AYTIA_PODIAS': 2.0,
  'KOUTI_ROLOU': 18.3,
  'MONOFYLLO_MEXRI_PLATOS': 100.0,
  'KOUFWMA_THESI': 'eswteriki pareia toixou (opws prosopsi), ektos an yparxoun idi podies',
 },
 'ALLOWED_LATIN': ['LED', 'XPS', 'EPS', 'ETICS', 'PVC', 'DXF'],
 'BHMATA': ['FERWN', 'PLAKES', 'TOIXOPOIIES', 'ANOIGMATA', 'KOYFWMATA', 'QERMOPROSOYH', 'EJWSTES', 'STEGH', 'YDRORROES', 'ELEGXOS', 'RENDER'],
 'KAMERES': [('OPSH_DROMOS_1', 'apo to pezodromio, ypsos matiou 160'), ('OPSH_DROMOS_2', 'gwniaki apo to apenanti pezodromio'), ('POULI', 'pano apo to oikopedo, 45 moires'), ('ESWTERIKO_1', 'saloni typikou orofou'), ('ESWTERIKO_2', 'erker / ejwstis')],
 'ELEGXOS_KENA': {'PAREIA_MIN': 2.5, 'KATO_MIN': 5.5},
 # NOK X6.4 (Nov 2023): keimeno sto _CLAUDE\NOK_X6.4_keimeno.txt (elliniko onoma arxeiou, enotita 29D).
 # Grammi arxis arthrou sto keimeno (gia anafora se kathe nomiko elegxo):
 'NOK_ARTHRA_GRAMMI': {'2': 127, '11': 1268, '12': 1639, '13': 1708, '15': 1817, '16': 1923, '17': 2021, '19': 2379, '25': 2831, '26': 2880},
 # Elegxos 12/12/2026 me tin isxyousa nomothesia (egxeiridio 29 D2): o NOK kwdikopoiithike ston Kwdika Xwrotajias-Poleodomias
 # n.5306/2026 (FEK A 88/08.06.2026). Antistoixia arthrwn NOK -> Kwdika (11,12,13,15 epivevaiwmena, ta alla apo tous titlous):
 'NOK_KWDIKAS': {'2': '197', '11': '206', '12': '207', '13': '208', '15': '210', '16': '211', '17': '212', '19': '214', '26': '223'},
 # Arithmoi kanonwn (metra, tm, pososta) me pigi kai katastasi. 'ISXYEI' / 'KATARGHQHKE' / 'KINDYNOS' (na epivevaiwthei).
 'NOK': {
  'HMAX_ANA_SD': ([(0.4, 10.75), (0.8, 14.00), (1.2, 17.25), (1.6, 19.50), (2.0, 22.75), (2.6, 26.00)], '15 par.1', 'ISXYEI'),
  'HMAX_SD_PANW_2_6': ('10 x SD, max 32.00', '15 par.1z', 'ISXYEI'),
  'PROSAYJHSH_15_8_AB': (1.00, '15 par.8 a/b (isogeio stathmeysi >=50% h pilotis)', 'ISXYEI (odigia 15494/397/11.02.2026)'),
  'PROSAYJHSH_15_8_GD': (None, '15 par.8 g/d', 'MONO meso TPS/EPS (n.5197/2025 arthro 66)'),
  'YPSOS_STEGHS_MAX': (2.00, 'orismos 91 (apo to anwtato epitrepomeno ypsos)', 'ISXYEI'),
  'YPSOS_METRISH': ('ws tin katw epifaneia tis XAMHLOTERHS edrasis tis stegis', 'orismos 90', 'ISXYEI'),
  'EDAFOS_EKSKAFH_EPIXWSH': (1.50, '15 par.4 (2.00 ekskafi an klisi > 20%)', 'ISXYEI'),
  'IDEATO_1_5P_MIN': (7.50, '15 par.5 (1.5 x P, meta klisi 1:1.5)', 'ISXYEI'),
  'EJWSTES_HMIYPAIQRIOI_MAX': (0.40, '11 par.6a (tis epitrepomenis domisis)', 'ISXYEI'),
  'HMIYPAIQRIOI_MAX': (0.20, '11 par.6a', 'ISXYEI'),
  # Anoiktoi hmiypaiqrioi (AHX), egxeiridio enotita 30 (Odigos NOK X6.4 sel.4 kai sel.62, 8 paradeigmata):
  'AHX_ANOIGMA_MIN': (0.35, 'orismos 6: anoixto mikos >= 35% tou perigrammatos, alliws o xwros metra OLOS (11 par.5b) kai stin kalypsi', 'ISXYEI'),
  'AHX_PERIGRAMMA': ('pros kleistous xwrous stin pareia tou toixou tous (par.8); kolones/toixia/akra toixwn panw stin anoixti grammi: eytheia apo tin ejwteriki pareia, platos KLEISTO, oxi zigk-zagk (par.3,4,5,7)', 'Odigos X6.4 sel.62', 'ISXYEI'),
  'AHX_KOYFWMATA': ('koufwmata (parathyro, mpalkonoporta) sti plevra = KLEISTO', 'orismos 6 (Odigos)', 'ISXYEI'),
  'AHX_STOIXEIA_EKTOS_SD': (True, '11 par.6a diefkrinisi: elefthera stoixeia pou orizoun ton AHX kai den anikoun stous kleistous xwrous den metrane - mono an einai AHX', 'ISXYEI'),
  'AHX_STHN_KALYPSH': (True, '12 par.3', 'ISXYEI'),
  'AHX_STON_OGKO': (True, '13 par.2a', 'ISXYEI'),
  'AHX_ANOIGMA_PROS': ('koinoxrhsto / proswpo / aithrio / piso akalypto >= D / plagio >= d / ypoloipo D,d meta apo ktirio ews 9 m; OXI se fwtagwgo < D h plagia se eisoxi me apenanti < D', 'orismos 6 (Odigos sel.4)', 'ISXYEI'),
  'AHX_STHQAIO': ('sthqaio ews ~1.10 h kagkelo den kleinei tin plevra; toixos plirous ypsous tin kleinei', 'apofasi Giorgou 12/12/2026 (o Odigos den to deixnei)', 'KANONAS MAS'),
  'AHX_KANONAS_SXEDIASMOU': ('mia anoixti plevra P, anoixto A (P meion kolones), vathos B: B <= A/0.70 - P', 'apo ton orismo 6', 'ISXYEI'),
  'KLIMAKOSTASIO_KOINO_TM': (30.0, '11 par.6d (40 tm sto epipedo eisodou)', 'ISXYEI'),
  'KLIMAKOSTASIO_IDIOKTHSIAS_TM': (25.0, '11 par.6e', 'ISXYEI'),
  'PATARIA_EKTOS_SD': (False, '11 par.6id', 'KATARGHQHKE (n.5197/2025 arthro 71) - metrane'),
  'SOFITA_EKTOS_SD_MAX': (0.50, '11 par.6ie + orismos 81 (to pera tou 50% metra)', 'KINDYNOS (StE 2025 tin ekrine antisyntagmatiki se ypothesi) - elegxos kai me olokliri sofita'),
  'ETICS_EKTOS_SD': (True, '11 par.6iq (kai epenyseis ews 20 ek. pera tis monwsis)', 'ISXYEI'),
  'PILOTIS_MIN_POSOSTO': (0.50, '11 par.6iz (dapedo +-0.50, pyrhnas ews 40 tm)', 'ISXYEI'),
  'ERKER_MAX_POSOSTO_OPSHS': (0.20, '16 par.5a (ana opsi)', 'ISXYEI'),
  'ERKER_MAX_PROEJOXH': (0.80, '16 par.5b', 'ISXYEI'),
  'ERKER_PANW_APO_DROMO': ('dromos > 8 m kai > 5.00 m apo pezodromio', '16 par.5g', 'ISXYEI'),
  'ERKER_STON_AKALYPTO_MIN_YPSOS': (3.00, '16 par.5d', 'ISXYEI'),
  'ERKER_STI_DOMISI': (False, 'apofasi Giorgou 12/12/2026 15:03: ta erker DEN metrane stin domisi (oute sti sofita). (*) pros dierevnisi: NOK X6.4 11 par.5a/6 kai 12 par.4b deixnoun oti metrane sto SD kai oxi stin kalypsi', 'KANONAS MAS'),
  'DOMISI_PERIGRAMMA': ('esoteriki pareia ejwterikwn toixwn plirwsis (lithoswmata, lwrida 0.25, xwris tis kolones), erker ektos, klimakostasio me tous toixous tou (0.20), mesotoixia ston ajona; egxeiridio 35', '11 par.5a, 6iq, 6d; DYD/992/2025; Egk. 45724/1558/2022', 'KANONAS MAS'),
  'ERKER_GWNIAKA': (True, 'lwrida 0.60-0.95 pera apo tin ejwteriki pareia kolonas tis opsis = erker (egxeiridio 35)', 'KANONAS MAS'),
  'ERKER_EKTOS_KALYPSIS': (True, '12 par.4b', 'ISXYEI'),
  'EJWSTHS_MAX_PROEJOXH': (2.00, '16 par.3 (1/10 P an einai sti rymotomiki)', 'ISXYEI'),
  'APOLHJH_ME_STASH': (4.20, '19 par.2g (apo tin teliki epifaneia tou teleytaiou orofou)', 'ISXYEI'),
  'APOLHJH_XWRIS_STASH': (3.40, '19 par.2g', 'ISXYEI'),
  'XWROS_35TM_DWMA': (False, '19 par.2a', 'KATARGHQHKE (n.5197/2025 arthro 71)'),
  'KALYPSH_MAX': (0.60, '12 par.1', 'ISXYEI'),
  # Prosvasimotita (egxeiridio 54, 14/12/2026): oi times sxediasmou zoun sto scripts/kanones_parametroi.json (NK_SETTINGS['PARAMETROI']).
 'THYRES_PROS_KOINOXRHSTA_KATHARO_MIN': (0.90, 'YA YPEN/DMEAAP/99709/796/2021 (FEK B 5045) arthro 5 par.3g; Kwdikas 5306/2026 arthro 223 (NOK 26)', 'ISXYEI'),
 'THYRES_ESWTERIKES_MIN': (0.85, 'YA 99709/796/2021 (FEK B 5045) arthro 5 par.3g (grafei platos - efarmozoume ws katharo)', 'ISXYEI'),
 'KATOIKIES_METATREPSIMOTHTA': ('eykoli metatrepsimotita twn katoikiwn gia xristes me anapiria, xwris na thigetai o ferwn organismos', 'Kwdikas 5306/2026 arthro 223 par.1', 'ISXYEI'),
 'KTIRIODOMIKOS_PROSVASIMOTHTA': ('arthro 25: parapempei ston NOK (Kwdikas 5306/2026 arthro 223)', 'FEK B 3985/2023', 'ISXYEI'),
 'ANELKYSTHRAS_YPOXREWTIKOS_PANW_APO': (9.00, 'Ktiriodomikos 2023 (FEK B 3985/2023) opws allaxe me YA 7133/234/2025 (FEK B 6995/2025)', 'APO DHMOSIEYMA - na diavastei to FEK'),
  'KTIRIODOMIKOS_ISXYWN': ('YA YPEN/DAOKA/66006/2360/16.06.2023 (FEK B 3985) + YA 7133/234/2025 (FEK B 6995/23.12.2025)', 'o tou 1989 (3046/304/89) KATARGHQHKE', 'ISXYEI'),
 },
 # Kanones/apofaseis ergou pou isxyoun gia KATHE neo ktirio (13/12/2026; timi, pigi, katastasi):
 'KANONES_ERGOU': {
  'NOMOS_KATAGRAFIS': ('NOMOS KATAGRAFIS SE KATHE BHMA: meta apo kathe vima (allagi montelou C4D, DXF / DWG, selidas, dedomenwn NOK, script, kathe apofasi / egkrisi), stin idia apantisi kai prin tin anafora: (1) EGXEIRIDIO, (2) katholiko script neo_ktirio.py NK_PLAN / KANONES_ERGOU + kefalida allagmenou script + kanones_parametroi.json (nea ekdosi), (3) ISTORIKO_CLAUDE.md (xronologio: wra, aytousia frasi, arxeia, md5), (4) imerologio ergou _HMEROLOGIO/YYYY-MM.md (apla ellinika, kwdikos YYYY-MM-DD/NN) kai _KATASTASH_ERGOU.md otan allazei kati anoixto, (5) SYNEXEIA_NEA_SYNEDRIA.md; antigrafo sto scripts/_backup prin; to vima den einai teleiwmeno an den graftoun; i anafora kleinei me grammi Katagrafi; apotyxia eggrafis anaferetai; xwristo xronologio den yparxei (13/12 14:23); vasi ISO 19650-1 par. 12 (CDE: anatheorisi, katastasi, istoriko) kai ISO 9001:2015 par. 7.5.3 (elegxos allagwn, diatirisi)', 'apofasi Giorgou 15/12/2026 15:22 (fwni); egxeiridio 0; json NOMOS_KATAGRAFIS v52', 'ISXYEI'),
  'SOFITA_TOIXOI': ('sofita: to embado tis metra MAZI me tous ejwterikous toixous tis (opws o ypokeimenos me tous toixous); xwris tous thermomonwtikous toixous MONO ws enallaktiko senario Bs*', 'apofasi Giorgou 13/12/2026 15:39, egxeiridio 27', 'ISXYEI'),
  'MERIDIO_SOFITAS': ('sofita: o nomos elegxei to 1/2 sto SYNOLO; gia pososta/times meridio ana mezoneta analogika me to pera apo to 1/2 tou katw epipedou tis; athroisma = osa metroun', 'apofasi Giorgou 13/12/2026 15:36, egxeiridio 27', 'ISXYEI'),
  'SOFITES_ANA_KTIRIO': ('sofita ana ktirio: SOFITES = {ktirio: orofos} (Kolokytha: A 6os, B 5os); kathe sofita elegxetai me to 1/2 tou DIKOU tis ypokeimenou orofou (kleistoi me toixous + hmiypaithrioi tou idiou ktiriou); metra mono to pera; ston mikto orofo to ena ktirio domisi, to allo sofita; Gamma/Delta: oles oi sofites oloklires', 'NOK 11 par.6ie, orismos 81; Giorgos 13/12/2026 16:01-16:05 (sofita kato apo keklimeni stegi), egxeiridio 27', 'ISXYEI'),
  'EKDOSI_SELIDAS': ('selida elegxwn: arithmos ekdosis + imerominia panw dexia, klik = istoriko ekdosewn; pigi ELEGXOI/EKDOSEIS.json (onoma arxeiou sta ellinika), nea eggrafi PRWTI prin apo to perasma (v = ekdosi tis selidas sto Claude, tags NOK/Selida/Emporika)', 'Giorgos 13/12/2026 16:06 "opws oi megaloi", egxeiridio 48', 'ISXYEI'),
  'XWROS_SKALAS': ('eswteriki skala idioktisias: o kleistos xwros tis skalas (<= 25 tm, xwris xwro kyrias xrisis, skala >= 15%) afaireitai olos se oles tis stathmes; mesa se saloni/koyzina mono i skala (platyskalo mono an sxediastei sto DWG: layer A-AREA-STRS, PLT-nn); i skala oxi se allo xwro me onoma', 'NOK 11 par.6e (Kwdikas 206 par.6e), Egk. 74082/2590/2023; apofasi Giorgou 13/12/2026 15:00 (*) pros erwtisi YDOM, egxeiridio 35 B', 'ISXYEI (*)'),
  'KOINOS_TOIXOS_KLIMAKOSTASIOU': ('domisi analogika sta diamerismata tou idiou ktiriou kai orofou; lithosomata kai emporiko = koinoxrista (xiliosta)', 'apofasi Giorgou 13/12/2026 11:26, egxeiridio 35 B', 'ISXYEI'),
  'KWDIKOS_AKINITOU': ('{Ktirio}-{Typos}-{Orofos}.{Thesi:02}, idios me tin efarmogi Pagonis; thesi = katakoryfi stili, idia se olous tous orofous; mezoneta = o katw orofos', 'apofasi Giorgou 13/12/2026 12:00-12:09, egxeiridio 47', 'ISXYEI'),
  'EMBADA_AKINITWN': ('ta embada tou systimatos elegxwn (MHTRWO) antikathistoun ta palia tou prosxediou', 'apofasi Giorgou 13/12/2026 12:0x, egxeiridio 47', 'ISXYEI'),
  'EMPORIKO_EMBADO': ('mikto + ETICS (ETICS_CM 10, GEMISMA_CM 15), xwrista apo ta oria NOK', 'apofasi Giorgou 13/12/2026 10:50-11:05, egxeiridio 43', 'ISXYEI'),
  'PIGI_KATOPSIS': ('kyria DWG A-FPnn (vasi Tekton + egkekrimenes allages me synnefo)', 'apofasi Giorgou 13/12/2026 02:37, egxeiridio 38', 'ISXYEI'),
  'KENTRIKO_DWG': ('XREF stis kyries katopseis A-FPnn; sygkriseis se xexwrista sxedia / XREF montelou', 'apofasi Giorgou 13/12/2026 12:57, egxeiridio 36', 'ISXYEI'),
  'SELIDA_SYNERGATWN': ('xexwristo Firebase project, Spark XWRIS billing, Google Sign-In, prosvasi ana email, aytomato anevasma kathe 10 lepta me arxeio katastasis', 'apofasi Giorgou 13/12/2026 12:16-14:16, egxeiridio 48', 'ISXYEI'),
 },
}
# PARAMETROI KANONWN (egxeiridio 54, Giorgos 14/12/2026 14:04 "oles aytes oi apostaseis na einai parametrikes"):
# oi times zoun MONO sto scripts\kanones_parametroi.json (UTF-8). Kathe script tis diavazei apo NK_SETTINGS['PARAMETROI']
# h apeytheias apo to json (idia anazitisi: <fakelos arxeiou>\_CLAUDE\scripts h <fakelos arxeiou>\..\_CLAUDE\scripts).
# Allagi timis = allagi sto json (me egkrisi + antigrafo + ISTORIKO), oxi sto script.
def _nk_load_parametroi():
    import os, json
    try:
        d = c4d.documents.GetActiveDocument().GetDocumentPath()
        d = d if isinstance(d, unicode) else d.decode('utf-8')
    except Exception:
        d = u''
    for p in (os.path.join(d, u'_CLAUDE', u'scripts', u'kanones_parametroi.json'),
              os.path.join(d, u'..', u'_CLAUDE', u'scripts', u'kanones_parametroi.json')):
        if os.path.exists(p):
            f = open(p, 'rb')
            try:
                return json.loads(f.read().decode('utf-8'))
            finally:
                f.close()
    return None
try:
    NK_SETTINGS['PARAMETROI'] = _nk_load_parametroi()
except Exception:
    NK_SETTINGS['PARAMETROI'] = None
pgh.NK_SETTINGS = NK_SETTINGS
NK_PLAN = [
 ('01', 'Kanonas koufwmatwn: telaro 3 ek. mesa, epistrofi EPS 3 ek., mia marmaropodia me nerostalakti, monofylla ews ~1 m apo to idio diplo me tentoma', 'ETOIMO', 'kouf_antikatastasi.py, kouf_egkopi.py, kouf_egkopi2.py, lampades.py, enotita 28/29'),
 ('02', 'O elegktis: ola ta elegxima mazi', 'ETOIMO', 'pgh.nk_elegxos()'),
 ('03', 'Katharismos protypou koufwmatwn sti vivliothiki (palies etiketes, mple, monofyllo protypo xwris kolona)', 'SXEDIO', 'ALUPLAST_IDEAL_4000.c4d, enotita 17'),
 ('04', 'Prodiagrafi DXF apo Tekton (layers, kleistes polygrammes, diastaseis anoigmatwn)', 'PRODIAGRAFI', 'enotita 29 - syzitisi me ton sxediasti'),
 ('05', 'Arxeio-protypo C4D (skeletos, 20 layers, ylika, vivliothiki koufwmatwn)', 'SXEDIO', 'synafeia.py syn_skeleton/syn_layers + vivliothikes'),
 ('06', 'Kentriko script me stathera bimata kai stasi gia egkrisi meta apo kathe bima', 'MERIKO', 'NK_SETTINGS BHMATA + nk_elegxos meta apo kathe bima'),
 ('07', 'Typikos orofos: enas teleios, antigrafo, meta mono oi diafores', 'SXEDIO', 'enotita 29'),
 ('08', 'Stathero set kamerwn kai fwtismou gia render (kai kameres elegxou ana typo koufwmatos)', 'SXEDIO', 'NK_SETTINGS KAMERES'),
 ('09', 'Aytomati prometrisi ana layer se Excel', 'SXEDIO', 'enotita 20/24'),
 ('10', 'Parametrika fylla emvadou NOK (egxrwma layers pano stis katopseis DXF tou Tekton, synola, senaria)', 'MERIKO', 'nok.py + nok_fylla.py (Python 3 sto workspace) -> _CLAUDE\\FYLLA_NOK'),
 ('11', 'Simeiwma telous syneddrias', 'ETOIMO', 'pgh.nk_shmeiwma()'),
 ('12', 'Instances gia osa epanalamvanontai (koufwmata, kagkela, spot, ydrorroes)', 'SXEDIO', 'enotita 29'),
 ('13', 'Elegxos geometrias (anoixta plegmata, akmes 3+, dipla polygwna, dipla antikeimena; diaperaseis kai aiwroumena ekremoun)', 'MERIKO', 'geometria_elegxos.py -> _CLAUDE\\geometria_elegxos.txt'),
 ('14', 'KENAK apo to montelo (U kai emvada kelyfous ana prosanatolismo)', 'SXEDIO', 'enotita 29'),
 ('15', 'Antallagi me ton statiko (DXF kannavou -> jylotypoi piso)', 'SXEDIO', 'enotita 21/29'),
 ('16', 'Pinakas koufwmatwn (kwdikos K1.. me anoigma, podia, fylla, rolo) pou odigei ton dimiourgo', 'SXEDIO', 'enotita 29'),
 ('17', 'Arxeio parametrwn ktiriou (ypsi orofwn, paxi, ETICS, epistrofi, marmaro)', 'MERIKO', 'NK_SETTINGS KTIRIO'),
 ('18', 'Vivliothiki ylikwn se jexwristo arxeio (onomata, prothemata, kwdikoi, xwris alpha)', 'SXEDIO', 'enotita 28'),
 ('19', 'Texnika mathimata syneddrias (sg/latinika, MCOMMAND_DELETE, tentoma, aktines, paths, konsola)', 'ETOIMO', 'enotita 29'),
 ('20', 'Monofyllo protypo sti vivliothiki (oxi apo diplo, xwris egkopes)', 'SXEDIO', 'me to 03'),
 ('21', 'Portes kai mpalkonoportes apo tin idia seira, me katwfli, kai eswterikes portes se diko tous layer', 'SXEDIO', 'enotita 29'),
 ('22', 'Eswterika teleiwmata lampadwn (sovas, eswteriki podia ana thesi koufwmatos)', 'SXEDIO', 'enotita 29'),
 ('23', 'Render elegxou meta apo kathe bima (kontina ana typo)', 'MERIKO', 'renders kouf_*'),
 ('24', 'Perivallon oikopedou gia render (edafos, pezodromio, geitonikoi ogkoi)', 'SXEDIO', 'enotita 29'),
 ('25', 'Ypenthymisi Ctrl+S kai syntomo simeiwma meta apo kathe gyro', 'ETOIMO', 'pgh.nk_shmeiwma()'),
 ('26', 'Ktirio B stin idia arxi syntetagmenwn: koinos armos sto DXF x -28.1, koini pilotis', 'SXEDIO', 'enotita 29'),
 ('27', 'Oikopedo kai edafos apo to topografiko: pezodromia, rampa, mprostinos kipos, oria', 'SXEDIO', 'enotita 29 (mazi me to 24)'),
 ('28', 'Ypogeio: o anelkystiras jekinaei apo ekei', 'SXEDIO', 'enotita 29'),
 ('29', 'Aytomatoi elegxoi kanonismou ana xwro: stithaia >=1.00, fwtismos, aerismos, platos thyrwn (AmeA), thalamos anelkystira, pyrasfaleia klimakostasiou', 'SXEDIO', 'enotita 29D (pososta kai oria mono apo ton isxyonta kanonismo, me pigi)'),
 ('30', 'Mathimata Kolokytha ws aytomatoi elegxoi: mple parathyra, alpha, diples etiketes, diples marmaropodies, lampades xwris monwsi (etoima sto nk_elegxos 3/4/9/10/11), lojo gyali (ekremei)', 'MERIKO', 'pgh.nk_elegxos()'),
 # 13/12/2026 (Giorgos: "na enimerwsoume plirws kai to katholiko script kai to egxeiridio")
 ('31', 'DWG ana orofo me to protypo layers (NCS/AIA), filtra layers, kentriko arxeio me XREF overlay, layer states, nomiki vasi stin perigrafi kathe layer', 'ETOIMO', 'autocad_orofos.py (+ KENTRIKO), enotita 36'),
 ('32', 'Kleisto patari apothikis (Kwd. 206 par. 6 kth): toixoi 10, porta 0.70x2.20, preki, portaki, Knauf UA 100/40/2 ana <=0.40 se gwnies L50x50x5, OSB/3 18, gypsosanida 12.5', 'ETOIMO', 'patari_c4d.py (PAT_SETTINGS), patari_ypologismos.py, enotita 37'),
 ('33', 'Koinos kwdikos stoixeiou (PAT-nn) idios se arxeio ergou, C4D (onoma + User Data), DWG (layer, etiketa, yperSyndesmos) kai tefxos', 'ETOIMO', 'KLEISTA_PATARIA + autocad_orofos.py + patari_c4d.py, enotita 37'),
 ('34', 'Prwta to montelo, meta ta eggrafa: renders kai geometria apo antigrafo skinis, katopsi/tomes me kopsimo tis geometrias, tefxos PDF', 'ETOIMO', 'render_patari.py, patari_sxedia.py, patari_teuxos.py, enotita 37'),
 ('35', 'Enotita "Pros elegxo" (ti perimenei elegxo/egkrisi, apo poion, arxeio, katastasi), email ston elegkti mono proxeiro', 'ETOIMO', 'ISTORIKO 8a, KATASTASH ERGOY 3a'),
 # 13/12/2026 apogeyma (Giorgos 14:16: 'na kataxwrithei kai sto katholiko script'): enotites 35 B, 38-48
 ('36', 'Kyria sxedia katopsis DWG A-FPnn: vasi Tekton + mono egkekrimenes allages me synnefo anatheorisis; oi elegxoi NOK diavazoun to DWG', 'ETOIMO', 'autocad_katopsi.py, enotita 38'),
 ('37', 'Koines syntetagmenes: topiko systima sxediwn + Helmert 2D se EGSA 87 (shared coordinates), topografiko se DWG', 'ETOIMO', 'georef.py (GEOREF), enotita 39'),
 ('38', 'Elegxos NOK mesa sto AutoCAD: egxrwma layers kai entoli NOK me ta idia keimena kai tin idia nomiki vasi me ti selida', 'ETOIMO', 'autocad_nok.py + autocad_nok.lsp, enotita 40'),
 ('39', 'Thermoprosopsi ana orofo (oria ana plaka, dentro ana orofo, epistrofes lampadwn)', 'ETOIMO', 'etics_orofoi.py (EO_SETTINGS), enotita 41'),
 ('40', 'Elegxos sympiwsis kyriwn DWG me ta DXF tou Tekton: ekdosi 2 = sygkrisi GEWMETRIAS (kalypsi, anoxi 1 xil.), anexartiti apo ti morfi tou protypou (lampades, gemismata, allagi layer); diafores me xontri grammi, morfi protypou se FMT-*', 'ETOIMO (ekd. 2, 14/12/2026 00:17)', 'sygkrisi_dwg_tekton.py + (pgh-batch-cmp), enotita 42'),
 ('41', 'Emporiko embado (mikto + ETICS, ekdosi 2) xwrista apo ta oria NOK', 'ETOIMO', 'nok_fylla.py emporiko(), EMPORIKO, enotita 43'),
 ('42', 'Anafora allagwn se kathe perasma DWG -> selida (kathe allagi katopsis kai kathe noumero, me metonomasies)', 'ETOIMO', 'allages_perasma.py, enotita 44'),
 ('43', 'Katopseis DWG mesa sto C4D apo mia pigi + koumpi ananewsis', 'ETOIMO', 'katopseis_dwg_data.py, katopseis_ananeosi.py, enotita 45'),
 ('44', 'Ejwportes diamerismatwn sto C4D (kopsimo toixou xwris svisimo polygwnwn, DOKIMI/EFARMOGI/ELEGXOS)', 'ETOIMO orofoi 1-4 (A1/A2/A3/A4, 13/12/2026 23:01); 5-6 ekkremei (PORT-01..05)', 'exoporta_c4d.py (EXO_ALL, EXO_IDS, UPPER, THRESH_MODE), exoporta_probe_c4d.py, enotita 46; ISTORIKO 15'),
 ('45', 'Koinos toixos klimakostasiou: domisi analogika sta diamerismata tou idiou ktiriou kai orofou; lithosomata kai emporiko = koinoxrista', 'ETOIMO', 'nok_fylla.py, KOINA_TOIXOI_DOMISI, enotita 35 B'),
 ('46', 'Mitrwo akinitwn: enas kwdikos ana akinito pantou (idios me tin efarmogi Pagonis), etiketes sta DWG, CSV/JSON me ta nea embada', 'ETOIMO', 'AKINITA, nok_fylla.py mitroo(), autocad_katopsi.py --etiketes, enotita 47'),
 ('47', 'Kentriko DWG = XREF stis kyries katopseis A-FPnn; sygkrisi me to montelo ws xexwristo XREF montelou', 'MERIKO', 'autocad_orofos.py kentriko(), enotita 36 - leipoun XREF montelou (ISTORIKO 8 AQ) kai C-TOPO'),
 ('48', 'Idiwtiki selida elegxwn gia tous synergates + aytomato anevasma kathe 10 lepta me arxeio katastasis kai dixtyi asfaleias', 'ETOIMO', 'C:\\pagonis-elegxoi (sygxronismos.mjs), enotita 48'),
 ('49', 'Eswteriki skala mezonetas: xwros skalas me platyskala/diadromous (kanonas A), se oles tis stathmes, kai i skala oxi mesa se louto', 'MERIKO', 'nok_fylla.py skala_xwros(), SKALA_XWROS, enotita 35 B - platyskalo panw epipedou: sxedio DWG (ISTORIKO 8 AK)'),
 ('50', 'Sofita sti selida: diko tis epipedo (roz), grammi ypologismou, meridio ana mezoneta; A-NOK layer A-AREA-NOK-SOFI', 'ETOIMO', 'nok_fylla.py sofita_merides(), autocad_nok.py LAYER_OF, enotita 27'),
 ('51', 'Sofita ana ktirio (SOFITES): kathe ktirio me to 1/2 tou dikou tou ypokeimenou, miktos orofos (domisi + sofita), A-NOK SOFI kai sta dyo', 'ETOIMO', 'nok_fylla.py sofites(), is_sof(), wx_sof(), sofita_merides(); enotita 27'),
 ('52', 'Ekdosi selidas + istoriko ekdosewn (ELEGXOI/EKDOSEIS.json -> ergo.js ekdosi/ekdoseis)', 'ETOIMO', 'nok_fylla.py ekdoseis_selidas(), elegxoi_viewer.html .ver/#vd; enotita 48'),
 ('53', 'Olokliri eswteriki skala + platyskalo afixis (platos = vathos = platos skalas) sto panw epipedo: PROTASI se xwristo sxedio, meta A-FP me kwdiko PLT-nn kai synnefo', 'ISXYEI (13/12/2026 18:46)', 'skales_platyskala.py -> protasi; egkrisi -> ergo SKALES_PLT (polygwna, mm) + SKALES_PLT_KOPES -> autocad_katopsi.py --plt (layer A-AREA-STRS kwdikos 251 + synnefo + kopes) -> nok_fylla plt_polys() enwnei me ti skala; i skala oxi se allo xwro me onoma; platyskalo oxi an anoigei porta; enotita 35 B'),
 ('54', 'Eidopoiisi twn 4 se nea ekdosi tis selidas: OXI email apo to pagonisenerg (Giorgos 13/12/2026 18:5x, to vlepei to logistirio); protasi Telegram bot (dwrean), kwdikos mono me DPAPI', 'ISXYEI (Telegram 13/12/2026 20:05)', 'EIDOPOIISI/eidopoiisi_ekdosis.ps1 (Telegram, token mono DPAPI); egxeiridio 48'),
 ('55', 'Omada ergou sti selida elegxwn: onoma, idiotita, tilefwno, email, fotografia (keno plaisio xwris fotografia)', 'ISXYEI', 'ergo OMADA/OMADA_DIR -> nok_fylla omada_selidas() -> ergo.js omada -> viewer #team; egxeiridio 48'),
 ('56', 'KANONAS GRAFEIOU (Giorgos 13/12/2026 20:23): to grafeio douleyei opws ta megala grafeia tou kosmou; OLA ta sxedia/protypa me vasi ta ISO, tipote proxeiro; prwta vriskoume to sxetiko ISO, meta sxediazoume; elliniki diataxi me pigi tis', 'ISXYEI', 'AUTOCAD/PROTYPO_AR/PRODIAGRAFES (par. 9-11); egxeiridio 49; mnimi (preferences)'),
 ('57', 'Protypo AR fasi 1: omada grammwn ISO 128-2 (1:100 0.18/0.35/0.70, 1:50 0.25/0.50/1.00), onomastika styl + STB 100/50, typoi ISO128-xx.y, lampades sta anoigmata (ISO 7519), gemismata kolones mayro / toixopoiia gkri (ISO 128-3, piso apo tis grammes), toixoi <=0.15 -> A-WALL-INTR, katharismos, styl diastasewn PGH-ISO (ISO 129-1)', 'A-FP00-06 DXF (13/12/2026 23:20, idia noumera); DWG 14/12/2026 00:00 (elegxos epistrofis idios)', 'scripts/autocad_protypo.py, protypo_proepiskopisi.py; PROTYPO_AR/DOKIMI_FASI1; egxeiridio 49'),
 ('58', 'Anafora elegxwn PDF/A-2b (ISO 19005-2) se kathe nea ekdosi: exwfyllo (arithmos ISO 19650 ...-CA-A-0001, katastasi S2, omada), synopsi, kathe orofos me katopsi + pinakes, nomiki vasi, istoriko; arxeio ana ekdosi; fakelos EXAGOGI exw apo to ELEGXOI', 'ETOIMO (13/12/2026 20:55; dianomi pros apofasi)', 'scripts/anafora_elegxon.py + anafora_elegxon.html; egxeiridio 48'),
 ('59', 'Organosi grafeiou opws ta megala grafeia: (1) koino perivallon dedomenwn ISO 19650 (onomata + katastaseis arxeiwn WIP/Shared/Published/Archive) AMESWS; (2) mitrwo sxediwn + diavivastika, (4) BIM/IFC ISO 16739 + elegxos sygkrousewn, (5) vivliothikes grafeiou = amesa; (3) poiotita ISO 9001, (6) sxedio ektelesis ana ergo = ekkremotites', 'APOFASI (13/12/2026 20:33-20:34)', 'PRODIAGRAFES AR par. 12.1'),
 ('60', 'Enaio skyrodema: stoixeia idiou ylikou (kolones, toixeia, dokoi) = ena perigramma + ena gemisma, xwris grammes enwsewn (S-COLS-JNT mi ektypwsimo), xwris epikalypseis; se DWG kai sto montelo/selida', 'A-FP00-06 DXF (13/12/2026 23:20); DWG 14/12/2026 00:00', 'autocad_protypo.py gemismata(); PRODIAGRAFES par. 12.2'),
 ('61', 'Stathera oria akinitwn (area plans, ISO 9836): kleistes polygrammes A-AREA-UNIT 252 / A-AREA-COMN 253 / A-AREA-SEMI 254 / A-AREA-STRS-SPCE 255 (+ A-AREA-STRS 251) me XDATA PGH_AREA (KODIKOS, OROFOS, EPIPEDO, embado, KATASTASI, RING) mesa stis kyries katopseis A-FPnn; o elegxos NOK kai to emporiko metroun panw sta oria, i morfi tou sxediou den allazei noumera; allagi mono me ORI-nn + synnefo + egkrisi; elegxos symfwnias me to egkekrimeno JSON (ORIA_TOL 0.01)', 'ISXYEI (13/12/2026 22:52 / 23:12)', 'oria_syllogi.py, oria_diamerismaton.py, oria_eisagogi.py, oria_kolones.py, oria_koina_oria.py, oria_sygkrisi.py, oria_eikones.py; nok_fylla.py oria_synthesi/oria_orofou/oria_egkekrimena/oria_elegxoi; ergo ORIA_*; AUTOCAD/ORIA_AKINITWN_<ERGO>.json; egxeiridio 50'),
 ('62', 'Kanonas 1: koinoxristos toixos klimakostasiou = MONO o,ti akoumpa ti skala (NOK 11 par. 6d; YPEKA Tefxos Texnikwn Odigiwn NOK 12/2012 s. 13: toixos pou perivallei to klimakostasio); to ypoloipo kommati toixou prosopsis anikei sto diamerisma', 'ISXYEI (13/12/2026 21:56 / 22:52)', 'nok_fylla.py, oria_diamerismaton.py; egxeiridio 35 B, 50'),
 ('63', 'Kolona komvou: kopi stin proektasi tou axona tis mesotoixias (enas axonas mesa stin kolona, mikos kata ton axona <= 0.60; dyo axones = tetartimorio); toixos pros skala i pros ta exw olos sto diamerisma', 'ISXYEI (13/12/2026 22:52)', 'oria_diamerismaton.py, oria_kolones.py; ergo ORIA_ALLAGES (ORI-01, ORI-02); egxeiridio 50'),
 ('64', 'Seira se kathe neo ktirio: PRWTA stathera oria (egkrisi), META i morfi twn sxediwn (protypo AR); kathe allagi morfis pernaei mono an o elegxos dinei AKRIBWS ta idia noumera (ana akinito, emporiko, mitrwo), me dokimi se antigrafa prin ta kyria', 'ISXYEI (13/12/2026 23:12)', 'egxeiridio 49, 50'),
 ('65', 'Dapeda: teliko (plakaki, laminate) kai endodapedio DEN pernoun katw apo kanenan toixo, toixio i kolona - to touvlo pataei stin plaka (R1); katwkasi ejwportas = marmaro 3 ek. +7..+10, apo katw endodapedio +0..+7 (R2); katwkasia eswterikwn thyrwn MAZI me tis eswterikes portes (vivliothiki)', 'ISXYEI (13/12/2026 23:23, orofoi 1-4)', 'egxeiridio 8; dapeda_c4d.py'),
 ('66', 'Diorthwsi dapedwn me ypologismo: probe (C4D, anagnwsi) -> diorthwsi (python3 + shapely ston ypologisti: nea geometria, anafora, katopsi PNG) -> C4D DOKIMI / EFARMOGI (1 anairesi) / ELEGXOS -> anexartitos 2os elegxos', 'ETOIMO (13/12/2026 23:23)', 'dapeda_probe_c4d.py, dapeda_diorthwsi.py, dapeda_c4d.py, dapeda_analysi.py; _CLAUDE/DAPEDA_C4D; egxeiridio 51'),
 ('67', 'Pigi sxediwn: kyria DWG A-FP (onomata xwrwn, toixoi, portes); ta DXF tou Tekton mono arxeio, oute gia onomata', 'ISXYEI (13/12/2026 23:11)', 'egxeiridio 1, 8; ISTORIKO 2'),
 ('68', 'Mia pigi alitheias = to montelo 3D: roi MONODROMI montelo -> katopseis DWG (ISO 19650); sto C4D ta DWG mono ypovathro elegxou; se kathe diafora apofasizei o Giorgos poio isxyei, kai an isxyei to DWG diorthwnetai prwta to montelo; ta stathera oria (61) den allazoun siwpila', 'ISXYEI (13/12/2026 23:29); roi DWG meta ton dromo 2', 'ISTORIKO 2; egxeiridio 52'),
 ('69', 'Sygkrisi montelou <-> kyriwn DWG ana orofo: katalogos diaforwn DIAF-nn (toixoi) / PORT-nn (ejwportes) me stili Apofasi kai sxedia ana orofo; ektos: anoigmata thyrwn, opseis <= 45 ek., lwrides <= 12 ek., dokoi; kwdikoi statheroi se kathe nea ekdosi', 'MERIKO (13/12/2026 23:38; i katigoria PORTA-DWG thelei diorthwsi)', 'symfwnia_montelou_dwg.py -> _CLAUDE/SYMFWNIA_C4D_DWG; egxeiridio 52'),
 ('70', 'PROSORINOS kanonas eythygrammisis montelou <-> katopsewn DWG (ligei me tin taytisi): esoterika + voreia/anatoliki opsi = DWG; dytiki/notia opsi = MONTELO (ejwterikoi toixoi, erker, ejwstes, diakosmitika); gwnies = erwtisi; kleklimenes plakes kai ta stoixeia toy montelou (ydrorroes, siphonia, spot, LED, portes, toixopoiies me senaz, ETICS, xrwmata, dapeda) menoun; kriteria lijis metrisima', 'ISXYEI PROSORINA (14/12/2026 00:18-00:29); ergaleio vimatos B: PROSXEDIO 14/12 01:2x', 'egxeiridio 53; ISTORIKO 15a, 15b; _CLAUDE/PROS_C4D_PARADOSI_0a; scripts/vima_b_protasi.py (zwnes a, tomi +1,10, ORI-nn prosxedio)'),
 ('71', 'Syntonismos parallilwn syneddriwn (ISO 19650): MIA skytali (mia syneddria kathe fora se montelo / DWG / ypologisti), armodiotites ana arxeio (enas syntaktis), grapti paradosi me md5 kai anoixta themata, statheroi kwdikoi (DIAF/PORT/ORI), apofaseis aytolexei me wra', 'ISXYEI (14/12/2026 00:50)', 'ISTORIKO 15a; egxeiridio 53'),
 ('72', 'Erker EKTOS domisis: nomiki vasi Kwdikas 5306/2026 arthro 206 par. 6 ie (kataskeves arthrwn 211, 212, 214) + 211 par. 5 (NOK 11 par. 6 ist + 16 par. 5), StE Ol. 146/2025 sk. 43; PROYPOTHESI: erker entos 211 par. 5 (<= 20% kathe opsis, proexoxi <= 0,80, 5d) - na metraei o elegxos ana opsi', 'KANONAS ISXYEI (vasi vrethike 14/12/2026 01:4x; sti selida apo tin ekdosi 41); elegxos 20% ana opsi: PRODIAGRAFI', 'egxeiridio 34; ISTORIKO 15b; nok_fylla ERKER_STI_DOMISI = False'),
 ('73', 'TOIXEIA (feron organismos) METRANE sti domisi opws oi kolones - kai sti metrisi apo to montelo (model_plan: FERWN/TOIXEIA -> COL) kai sta DWG (kwdikos 60); ektos mono oi toixoi plirwsis (lithoswmata, Kwdikas 206 par. 6ith; Egk. 45724/1558/2022)', 'ETOIMO (ekdosi 41, 14/12/2026 01:48)', 'egxeiridio 35 B; ISTORIKO 15b; scripts/nok_fylla.py model_plan'),
 ('74', 'AHX kato apo 35% (Kwdikas 197 par. 6, 206 par. 5b/5d/6a): protasi H-nn me stoxo >= 36% (ektos zwnis ORIAKO +-1%) - seira: koufwma/preki stin thesi tou (o lampas den metra), stithaio/kagkelo anti toixou, mikrotero vathos (B <= A/0.72 - P), kleisimo; PRIN apo stithaio ELEGXOS KATEYTHYNSIS: dromos/koinoxrhstos h akalyptos me apostasi >= Delta (piso) / delta (plagio) apo to orio (GEOREF.LOCAL_PLOT); ofelos sto B35 = emvado pou ginetai kanonikos AHX oso yparxei perithwrio sto 40%; prwta oi toixoi idioktisiwn/koufwmata sto montelo', 'MERIKO (ergaleio: _CLAUDE/PROSXEDIO_HMIYPAIQRIOI_35/ahx_sim.py; o elegxos kateythynsis den einai aytomatos - ekremei)', 'egxeiridio 30 ST kai 30 B.4; ISTORIKO 15b (02:26-02:3x); PROSXEDIO_HMIYPAIQRIOI_35'),
 ('75', 'Parametrikoi kanones thyrwn / prekiwn / senaz (prosvasimotita AmeA): OLES oi apostaseis sto scripts/kanones_parametroi.json (mia pigi) - thwrakismeni eisodos anoigma 110x220 (katharo >= 90, fyllo 100), eswterikes 100x220 (>= 85, fyllo 90, kai loutra/WC), voithitikes 70x220, preki 20 me edrasi 20 ana pleyra, senaz eswterikwn toixwn sti stathmi twn prekiwn opou o toixos synexizei pio psila; ta scripts diavazoun tis times, allagi timis xwris allagi script', 'ISXYEI (14/12/2026 14:04)', 'egxeiridio 54; NK_SETTINGS PARAMETROI + NOK THYRES_*; ISTORIKO 14/12 13:49-14:05'),
 ('76', 'Anelkystiras opws tha kataskeyastei: EN 81-20/50, EN 81-70 (thalamos >= 110x140), yparkto proion (KLEEMANN Kilkis: Design your Lift / Portal), thalamos me kathrepti, mpoutonieres mesa/ejw, rages, mixanismos, freatio apo to (mellontiko) ypogeio; prwta elegxos ypsous korifis (keklimenes plakes 6ou) kai lakkou', 'SXEDIO (14/12/2026 13:58, meta to v42)', 'ISTORIKO 14/12 13:58'),
 ('77', 'Stegi: keklimena dokaria STATHERIS diatomis (kato pareia parallili, katakoryfo = YPSOS_DIATOMHS/cos klisis, koilada YPSOS_KOILADAS) kai koryfes toixwn/senaz/prekiwn/toixeiwn/kolonwn akrivws stin kato pareia tis orofis (epafi/keno/dieisdysi apo to json EFARMOGH_STHN_OROFH); to ETICS akolouthei tin kato pareia; STOP se stithaio/stepsi/strwseis/ydrorroes/LED/portes', 'ISXYEI (14/12/2026 13:37-13:46; efarmogi 6os 14:27)', 'egxeiridio 55; scripts/vima_a6_2_c4d.py; kanones_parametroi.json DOKARIA_STEGHS + EFARMOGH_STHN_OROFH'),
 ('78', 'Kagkela: gwnies koupastwn kai vasewn me faltsogwnia 45 moires (ejwteriki pareia sto ejwteriko simeio tis gwnias, eswteriki sto eswteriko), xwris egkopi/epikalypsi; ravdos se toixo kovetai stin pareia, ravdos mesa se toixo fevgei', 'ISXYEI (14/12/2026 13:39 / 14:52; efarmogi 15:06)', 'egxeiridio 56; scripts/vima_a6_4_c4d.py'),
 ('79', 'Lampades koufwmatwn dipla se plaino toixo/toixeio/kolona: >= PROTIMWMENO (15) kanonika, AYTOMATO_MIN (10) aytomata, ME_EGKRISH_MIN (5) me synnefo kai egkrisi Giorgou, < 5 oxi (allazei to koufwma); elegxos me lista se montelo kai DWG', 'ISXYEI (14/12/2026 15:0x)', 'egxeiridio 57; kanones_parametroi.json LAMPADES_KOYFWMATWN; efarmogi me Q6-12'),
 ('80', 'Typos anoigmatos ana xwro: diimereysi/ypnos pros mpalkoni/imiypaithrio/veranta/dwma = mpalkonoporta ws to teliko dapedo me rolo; loytro/WC = parathyro me podia PODIA_APO_TELIKO_DAPEDO (160), adiafanes tzami; ypsi podias/senaz podias/prekiou apo to json', 'ISXYEI (14/12/2026 15:14 / 15:19)', 'egxeiridio 58; kanones_parametroi.json KOYFWMATA_ANA_XWRO; vima_a6_5_c4d.py (Q6-06); efarmogi me Q6-12'),
 ('81', 'Imiypaithrios/veranta/dwma pano apo thermaino xwro: anestrammeno dwma me XPS (= dwmatos), plaka ypobibasmeni (stroseis - teliko dapedo + 2), skalopati orofis sti grammi dokariou h psevdorofi, to dapedo tou kyriou xwrou den anevainei; stathmes 0 / -2 / -4, klisi 2%, katwfli <= 2 me grammiko kanali; exwstis provolos me thermodiakopi; elegxos montelou: lista xwrwn me thermaino apo katw', 'ISXYEI (14/12/2026 15:31)', 'egxeiridio 59; kanones_parametroi.json HMIYPAITHRIOS_PANW_APO_QERMAINOMENO; efarmogi me egx. 51 (dapeda) kai statiki meleti'),
 ('82', 'Elegxos montelou (mono anagnwsi): gia kathe ekswteriki epistrwsi orofou f ti yparxei apo katw ston f-1 (mono esoteriko = thermaino -> egx. 59; esoteriko kai ekswteriko mazi = sygkrousi montelou -> dapeda egx. 51; eksostis; keno/pylwti); plegma BHMA, lwrides <= LWRIDA apo to json; trexei meta ta dapeda kai meta apo kathe allagi katopsis me esoxi', 'ISXYEI (14/12/2026 15:43)', 'egxeiridio 59; kanones_parametroi.json HMIYPAITHRIOS_PANW_APO_QERMAINOMENO.ELEGXOS_MONTELOU; scripts ypokeimenoi_probe_c4d.py'),
 ('83', 'Prostasia apo ptwsi: kathe akmi eksosti/imiypaithriou/vatou dwmatos/klimakas se toixo h me kagkelo/tzami/stithaio se olo to mikos, ypsos >= 100 apo teliko dapedo, sympages <= 120, keno ravdwn <= 10, xwris klimaka anodou; aytomatos elegxos kagkela_probe_c4d.py me synnefa', 'ISXYEI (14/12/2026 15:4x)', 'egxeiridio 60; kanones_parametroi.json PROSTASIA_APO_PTWSH; Ktiriodomikos (B 3985/2023) arthro 13'),
 ('84', 'Strwseis kathe stoixeiou ws dedomena (kwdikos synthesis -> ylika, paxi, seira; UserData SYNTHESH sto montelo); tomes 1:50/1:20 kai leptomereies 1:20/1:10/1:5 vgainoun apo to montelo', 'ISXYEI (14/12/2026 15:46) - fylla me tis pinakides', 'egxeiridio 61; kanones_parametroi.json STRWSEIS_STOIXEIWN; ISO 19650 / ISO 16739 / ISO 5455'),
 ('85', 'Nees parametroi mono sto kanones_parametroi.json (oudetero JSON gia Python kai Nestor App); oi palies metaferontai meta ti v42 me elegxo oti den allazei kanena apotelesma', 'ISXYEI (14/12/2026 15:4x) - metafora meta ti v42', 'egxeiridio 62; kanones_parametroi.json PARAMETROI_SE_JSON'),
 ('86', 'Eniaia stathmi ypobibasmou: synexis ekswteriki epifaneia (imiypaithrios + eksostis) me klisi ws tin eleytheri akri -> MIA stathmi plakas se oli tin epifaneia (i megalyteri apaitisi), oxi skalopati mesa; elegxos xamilou simeiou (>= 17.5 me PIR 7 [89], prin 20 me XPS / >= 10 xwris); i monwsi ws ti grammi thermodiakopis; eksostis me thermodiakopi me ypsometriki diafora; o xwros apo katw xamilwnei (anafora ypsous), dokaria opsis kratoun tin kato pareia (statikos); lwrida plakas katw apo toixous orofou; zwnes < 40 enwnontai, lwrides < 70 fevgoun', 'ISXYEI (14/12/2026 16:46)', 'egxeiridio 59 A; kanones_parametroi.json HMIYPAITHRIOS_PANW_APO_QERMAINOMENO.ENIAIA_STATHMH; scripts/ypob_ypologismos.py'),
 ('87', 'Eksagwgi gia statiki meleti (Fespa/Tekton) apo to montelo C4D: katharo DXF ferontos ana orofo (kolones, toixeia, dokaria, plakes se xwrista layers) ws odigoi, PINAKAS YPSOMETRWN sta akra kathe keklimenou dokariou kai keklimenis plakas, tomi stegis, lista allagwn pou thelei statiko (ypobibasmenes plakes, nea anoigmata); xwris eisagwgi me to xeri', 'SXEDIO (14/12/2026 17:2x - otan einai etoimes oles oi katopseis)', 'ISTORIKO 14/12 17:2x; SYNEXEIA ekkremotita 14'),
 ('88', 'BIM se IFC (ISO 16739) me Blender + Bonsai (dwrean, anoixtou kwdika): prwta dokimi se mikro ergo (monokatoikia), meta apofasi; MIA pigi alitheias (C4D h IFC, oxi dyo); metafora me katataxi stoixeiwn apo onomata/layers kai strwseis (egx. 61 -> IfcMaterialLayerSet), organwsi kata ISO 19650; tomes/leptomereies/pinakes posotitwn apo to IFC, fwtorealismoi sto idio Blender', 'SXEDIO (14/12/2026 17:41 - sto stadio Blender, meta ti dokimi)', 'ISTORIKO 14/12 17:41; SYNEXEIA ekkremotita 16'),
 ('89', 'Monwsi imiypaithriou / eksosti / verantas panw apo thermainomeno xwro: PIR 7 ek. KATW apo ti stegawsi (THERMO DWMA; EN 13165, aerosteges alouminio, lambda_D <= 0.022, R_D >= 3.15, CS >= 150 kPa, DIN 4108-10 DAA dh) panw se fragma ydratmwn 0.5, OXI XPS anestrammeno; strwseis apo panw: plakaki+kolla 2, tsimentokonia 5, diaxwristiki, stegawsi 1, PIR 7, fragma 0.5, elafroskyrodema >= 3 -> katw apo to plakaki 17.5 (prin 20); U ~0.28 <= 0.35 (KENAK 2017 arthro 8 Pinakas G.1, zwni G); LIGOTERI monwsi OXI (5 ek. -> U ~0.56); megalytero lambda -> perissotero paxos kai neos ypologismos; panel kenou (VIP) aporrifthike (dyskolia, kostos); 5os ND: dwmatio 4ou 2.75 -> ~2.61 (me XPS 2.585)', 'ISXYEI (14/12/2026 18:06)', 'egxeiridio 59 B; kanones_parametroi.json HMIYPAITHRIOS_PANW_APO_QERMAINOMENO.STRWSEIS / MONWSH_EPILOGH / ENIAIA_STATHMH.STRWSH_MIN_ME_MONWSH; scripts/ypob_ypologismos.py, ypob_sxedio.py, lepti_monwsh.py'),
 ('90', 'Elegxos epikalypsewn kai enwsewn se OLO to montelo (kathe ontotita): KAMIA epikalypsi ektos apo osa apaitei i kataskeyi (EPITREPETAI: plegma ETICS/sova, tainies/membranes stegawsis/fragmatos stis allilokalypseis, oplismos; nea eksairesi mono me egkrisi); kategories: EPIKALYPSH (koinos ogkos, vathos > 0.1, ogkos > 1 cm3), KENO (antikristes epifaneies omorwn 0.1-2 ek., >= 25 cm2), XWRIS_STHRIXH (feromeno stoixeio pou den patai, > 50%), DIPLA (NK_PLAN 13); kryfa xwrista, eisodoi generator ektos; kamia aytomati diorthwsi (DOKIMI -> egkrisi -> EFARMOGI); trexei meta apo kathe vima kai prin NOK/statiki/IFC/fwtorealismous; ISO 19650-2, ISO 16739-1 (IfcRelInterferesElements), BCF; 18:35-18:37: swlines/ydrorroes allilokalyptontai MONO metaxy tous (moufa); o,ti pernaei (ydrorroi, sifwnio, stomio) h xwnevetai (spot, LED, kouti) DEN epikalyptei ton forea: opi/esoxi me xitwnio h thiki (IfcRelVoidsElement), alliws DIELEFSH_XWRIS_OPH; spot kollimeno xwris esoxi = XWNEYTO_XWRIS_ESOXH', 'ISXYEI (14/12/2026 18:09 / 18:37)', 'egxeiridio 63; kanones_parametroi.json ELEGXOS_EPIKALYPSEWN; scripts/epikalypseis_skan_c4d.py + epikalypseis_analysi.py'),
 ('91', 'Pinakas kai katopsi XYLOTYPOU ana skyrodetisi gia to synergeio (apo to montelo): DIELEFSEIS (xitwnia: ydrorroes, apoxeteysi, sifwnia, ydreysi, thermansi/psyxi, symp. klimatistikwn, aerismos, kausaeria, ilektrologika/asthenh, PV, fortisi HO, pyrosvesi; mesa apo dokari/kolona MONO me egkrisi statikou), OPES (freatia, klimakostasia, anelkystiras, thyrides), ESOXES/YPOBIBASMOI (egx. 59, ntouzieres, kanalia katwfliwn), FELIZOL (kanalia LED, NEROSTALAKTES se kathe provolo kai ekswteriko preki, kryfos fwtismos), ENSWMATWMENA (thikes spot, koutia orofis + swlinwseis plakas, agkyria kagkelwn/tzamiwn/tentwn, thermodiakopi provolwn, themeliaki geiwsi, agkyria asfaleias dwmatos, vaseis H/M, anelkystiras, anamones), pyrofragmoi/akoystiki, ypogeio (waterstops, stegana xitwnia), geometria (stathmes, klises, faltsa, armoi); oti leipei apo to montelo grafetai LEIPEI (simera ola ta H/M); FYLLO ELEGXOU prin apo kathe skyrodetisi (epivlepwn, fwtografies, ypografi); ELOT EN 13670, ISO 19650-2, ISO 16739-1; + 19:48 (64 A): seismikos armos A-B, kanalia agkyrwsis (Halfen) me thermodiakopi, pyrofragmos se KATHE dieleysi metaxy idioktisiwn/klimakostasiou, waterstops + lakkos anelkystira, apostates + kathgoria skyrodematos/ekthesis (EN 206), ypografi feronta-diktywn prin apo kathe plaka, xaraksi ISO 4463-1, armoi skyrodetisis, antivelos provolwn, oria swlinwn stin plaka, xekaloupwma/syntirisi, as-built, esoxes prekiwn rolwn, katwflia/podies, thermodiakopi akmwn opsis, kogxes metritwn/grammatokivwtiwn + anamones paroxwn (script: LEIPEI_PROSTHETA)', 'ISXYEI (14/12/2026 18:40 / 19:48) - script 1i ekdosi', 'egxeiridio 64; kanones_parametroi.json PINAKAS_XYLOTYPOU; scripts/xylotypos_pinakas.py'),
 ('92', 'SYMVASI SKYRODEMATOS sto montelo: i PLAKA menei oloklhri (kai panw apo dokaria/kolones/toixeia); apo to DOKARI montelopoieitai MONO i kremasi katw apo tin plaka (anestrammeno: mono to panw tmima); i KOLONA/TO TOIXEIO stamata stin katw pareia dokariou i plakas; dokari se dokari: to kyrio synexizei (egx. 63, kata ti statiki); kathe m3 mia fora, IFC xwris epikalypseis; diorthwsi twn ~600 epikalypsewn plakas x dokariwn/kolonwn me DOKIMI -> egkrisi -> EFARMOGI, oi plakes DEN allazoun; ISO 19650-2, ISO 16739-1', 'ISXYEI (14/12/2026 19:14 / 19:48) - script diorthwsis SXEDIO', 'egxeiridio 65; kanones_parametroi.json SYMBASH_SKYRODEMATOS'),
 ('93', 'KOUFWMATA: seires IDEAL 4000 (PROEPILOGI, Aluplast/Fenplast), IDEAL 7000 (epilogi, triplos), Alumil (megala syromena); fylla apo to platos (<= 80 monofyllo anoigoanaklinomeno, 80-160 difyllo, 160-240 syromeno i trifyllo, > 240 anypsoumeno syromeno); oria MONO apo katalogo/DoP (EN 14351-1), yperbasi = anafora oxi siwpili allagi; skiasi/sita/xeirismos idiotites kathe anoigmatos; elegxos epiplwsis (DIN 18011, ntoulapa 60, kyklos 150); KENAK 2017 zwni G Uw <= 2.40 (EN ISO 10077); yalopinakes: diplos low-e argo warm edge, iliakou elegxou N/D, triplos kat epilogi, asfaleias otan podia < 100 (EN 12600); ypertermansi (skiasi 0.70 N / 0.75 A-D); ixomeiwsi EN ISO 717-1; topothetisi RAL (keno 1-2); EN 12207 klasi 4 / 12208 / 12210 ana ypsos; RC2 (EN 1627); pyrantoxes EN 16034; PINAKAS koufwmatwn/thyrwn apo to montelo; 22:03 (66 A): EPILOGH AGORASTH syromeno / anoigomeno / stathero+anoigoanaklinomeno se kathe anoigma, elegxoi ana epilogi (aerismos >= 5% / fwtismos >= 10%, toxo fyllou x epipla egx. 71, Uw + EN 12207 klasi 4), protimisi stathero+anoigoanaklinomeno; 00:58 (66 B): koufwmata se strogqyla noumera (vima 5, protimisi 10), anoigma toixou = koufwma + 2 x keno topothetisis (1-2) aytomata, yparxonta anoigmata me keno > 2 -> protasi diorthwsis mono me egkrisi', 'ISXYEI (14/12/2026 19:48 / 22:03) - PRODIAGRAFI (oria seirwn, DIN 18011 ekkremoun)', 'egxeiridio 66; kanones_parametroi.json KOYFWMATA_PROTYPA (+ KOYFWMATA_ANA_XWRO)'),
 ('94', 'FWTISMOS / AERISMOS / YPSI: Ktiriodomikos (B 3985/2023) arthro 20 anoigmata fwtismou >= 10% katharou embadou, arthro 21 aerismos >= 5% (mono anoigomena), arthro 7 eleythero ypsos kyrias 2.40 (2.50 me NOK) / bohthitikis 2.20, arthro 11 skales 2.20; EN 17037 (300 lx 50% / 100 lx 95%, iliasmos 1.5 h); fwtismos asfaleias koinoxristwn EN 1838 (1 lx / 0.5 lx / 1 h); meleti aerismou PROS SYZHTHSH; script elegxou ana xwro apo katopseis + koufwmata', 'ISXYEI (14/12/2026 19:48) - script SXEDIO', 'egxeiridio 67; kanones_parametroi.json FWTISMOS_AERISMOS'),
 ('95', 'H/M YPODOMI: YPODOMH PANTA, EXOPLISMOS KAT EPILOGH ana kwdiko akinitou (Nestor App): megalyteroi swlines, vathia koutia, oudeteros se kathe diakopti, kouti+kalwdio se kathe rolo/aisthitira, ermario diktyou, 30% eleythero ston pinaka, anamones PV/mpatarias/fortisis; EN 50174 xwrista diktya, EN 50173-4 asteras; zwnes DIN 18015-3 (15-45 orofi/dapedo, 90-120 pagkos, 10-30 anoigmata); ypsi (prizes 30, diakoptes 105 / prosvasima 85, pagkos 110-115); episkepsima mpouat; KNX/Matter/Zigbee; rola + synagermos EN 50131; programma ana xwro: kouzina (DIN 18015-2), saloni, ypnodwmatio, loutro (HD 60364-7-701 zwnes 0/1/2, 2.25, 0.60, 30 mA), diadromos/eisodos, exwstes (IP44/IP65)', 'ISXYEI (14/12/2026 19:48) - PRODIAGRAFI (H/M leipoun apo to montelo)', 'egxeiridio 68; kanones_parametroi.json HM_YPODOMH'),
 ('96', 'FORTISI HO / APOTHIKES / STATHMEYSI / KOINOXRISTA: isxyei i aysteroteri diataxi - EPBD 2024/1275 arthro 14 (> 3 theseis: proikalwdiwsi >= 50%, kanali se oles, >= 1 simeio), n. 4710/2020 arthro 24; kentrikos pinakas fortisis me dynamiki diaxeirisi fortiou kai metriti ana thesi -> xrewsi sto diamerisma; HD 60364-7-722, IEC 61851-1; apothikes ypogeiou apo ton pinaka tou diamerismatos; theseis me kwdiko akinitou; koinoxrista: eisodos, klimakostasio (EN 1838), anelkystiras (EN 81-20/28), dwma (PV/iliakoi, EN 62305), koinoxristos pinakas me xwristous metrites, kogxi metritwn; PROS SYZHTHSH: 2 theseis podilatou ana diamerisma (EPBD)', 'ISXYEI (14/12/2026 19:48) - PRODIAGRAFI (n. 4710/2020 kai pyrasfaleia stathmeysis na epivevaiwthoun)', 'egxeiridio 69; kanones_parametroi.json FORTISH_HO_KOINOXRHSTA'),
 ('97', 'PLAKAKIA PARAMETRIKA: megethos X x Y (tetragwna i orthogwnia), armos (xil + xrwma), sxedio topothetisis (ISIO / SPASTO_1_2 / SPASTO_1_3, metatopisi <= 1/3 otan i pleyra > 45 ek.), koini arxi kanavou ana katoikia ston akona tis kyrias mpalkonoportas, IDIA mesa kai exw (armoi synexizoun saloni -> ekswstis -> imiypaithrios); MONO sto kanones_parametroi.json PLAKAKIA - kanena karfwto megethos; yfi 10 px/ek. me mia periodo sxediou, etiketa kyviki me megethos = miso tis epanalipsis, thesi stin koini arxi (syntetagmenes kosmou); elegxos xaraksis: kanena akraio kommati < 1/3, dokimi metatopisis misou plakakiou; onoma ylikou den allazei me to megethos (Blender), metonomasia 60X60 -> ESWT MONO me egkrisi; EN 14411 / ISO 13006 (BIa), ISO 10545, EN 12004-1 (C2, S1), EN 13888 (CG2 WA), DIN 51130 (R10 mesa / R11 exw), ELOT TP 1501-03-07-02-00, ISO 4463-1; paradotea: sxedio xaraksis plakidiwn ana katoikia + prometrisi (fyra)', 'ISXYEI (14/12/2026 21:09) - script SXEDIO', 'egxeiridio 70; kanones_parametroi.json PLAKAKIA; scripts/plakakia_c4d.py (SXEDIO)'),
 ('98', 'SXHMATIKA EPIPLA (test-fit): kathe katoikia pairnei koutia epiplwn (X x Y x H) + zwnes xrhshs prin kleidwsoun ta anoigmata; katalogos ana xwro sto json EPIPLA_SXHMATIKA (DIN 18011, London Housing Design Guide, DIN 18040-2): saloni, trapezaria (60 ana thesi), kouzina (pagkos 60, psygeio, panw ntoulapia oxi se toixo me parathyro), ypnodwmatio (krebati 160x205, zwnes 50/60, ntoulapa 220x65 oxi mprosta se parathyro), loutro, eisodos 130 / diadromos 90, exwsths; ksexnioyntai: plynthrio, pinakas, kaloriferi/AC, skoypa, apothikh >= 1 m2; elegxoi: koyti/zwnh x toxo portas-parathyroy, apostaseis 20/15, ypsos epiploy > podia, zwnh x toixos, elaxista plath; arxeio synafeias KOLOKYQA_EPIPLWSH (layer EPIPLWSH, render off), meta DWG A-FURN; dokimh se dyari se PROXEIRO, meta oloi oi typoi; 22:37 (71 A): PORTA LOUTROU/WC oxi dedomeni - dokimi se kathe thesi tou toixou (vima 5, kasa >= 10 apo gwnia) kai 4 fores, oles oi diataxeis (ntouziera gwnia 80x80-120x90, lekani >= 20 apo toixo/antikeimeno, zwnes 75x75 / 75x90, plyntirio proairetika), seira: ligoteres prosoxes > megalyteri ntouziera > ligoteroi ygroi toixoi; metakinisi portas mono me egkrisi (STOP); 23:24: fora pros ta exw ISOTIMH me 3 elegxous (anoixti 90 deg: perasma >= 70 / diadromos >= 90 = SYGKROUSH; fyllo x allo fyllo = SYGKROUSH; panw se kyria diadromi / gwnia xwris oratotita = PROSOXH); 23:37: SYROMENH XWNEYTH isotimh se loutro kai kathe eswteriki porta (kaseta ston toixo, tipota stereomeno panw tis); PLYNTHRIO seira: apothiki/esoxi diamerismatos > loutro (proepilogi, xwris sygkrousi) > kouzina, kai slim 60x45 / niptiras 50x40; 00:xx (71 B): epilogi lysis (filtro, vathmos me vari sto json, 3-4 dipla dipla, kleidwma ston kwdiko akinitou, idios typos = mia apofasi); to arxeio epiplwsis deixnei sto dapedo toxa, kyklo 150, diadromes, simeia ilektrologikwn (fwtistika ws symvola) kai ydraylikwn, zwnes loutrou, iliasmo; layer diastasewn; kwdikous epiplwn + pinaka posotitwn, ypsi, thea, fws ergasias, zwnes syntirisis, ekdosi KYRIOY, enallaktikes ana typo agorasti; exwstes / imiypaithrioi me ton idio kwdiko; 01:10: vasi = 3D kelyfos apo to KYRIO (elegxoi panw tou), DWG orofou ws ypovathro se kleidwmeno layer DWG_A-FPnn (anavei / svinei) gia tis diafores montelou - sxediou, stoxos DWG apo to montelo; 01:14 (71 G): ierarxia dwmatiwn: krevati stin kalyteri thesi (xwris na empodizei fyllo; an empodizei, syndyasmos krevati / komodina / ntoulapa wste na anoigoun ola ta fylla) > parathyra / mpalkonoportes me ola ta fylla > ntoulapa anoigomeni se olo to mikos > meros stathero + meros anoigomeno > oli syromeni; kostos (p.x. mikos ntoulapas) -> dyo lyseis, apofasi Giorgou; 01:21 (71 D): oles oi ntoulapes (ypnodwmatiwn, eisodou, apothikeusis) ws to tavani: ypsos = katharo ypsos sto apotypwma (kato pareia plakas, h dokariou an pernaei dokari), kato swma <= sqrt(H^2 - vathos^2) + patari me dika tou fylla, tapa 1-3; oxi klimatistiko / fws orofis / stomio pano apo ntoulapa; oxi vroxoi endodapedias apo kato (EN 1264); sterewsi ston toixo (EN 14749); se exwteriko toixo keno aerismou (ISO 13788); ektos ta ntoulapia kouzinas; 01:2x (71 B): to arxeio deixnei kai ta fylla ntoulapas (toxa sta anoigomena, rages + velos sta syromena) kai tis portes syskevwn kouzinas, fyllo ntoulapas x epiplo / fyllo portas = sygkrousi; diadromi >= 70 = pyrhnas meta apo diavrwsi 34.9 (oxi enwsi se gwnia); 01:2x (71 E): kouzina se kommatia 60 (ISO 3055 / EN 1116) me onomata syskevwn, dokimi sxhmatwn (eythygrammi, G, parallili, P, xersonisos / nisida >= 100-120), trigwno ergasias pleyra 120-275 synolo <= 790 (NKBA), pagkos neroxyti-estiwn >= 60, dipla sto psygeio >= 40, esties apo plaino toixo >= 30, plyntirio piatwn dipla ston neroxyti, portes syskevwn xwris xtypima, apporofitiras kai stili kouzinas (72), paroxes apo ti diataxi; 01:3x (71 B): kelyfos sto arxeio epiplwsis kata ISO 19650 / EN 17412-1: toixoi, kolones, toixeia, dokaria, dapeda / tavania me stathmes, anoigmata + koufwmata (podies, rola, fora fyllwn), exwstes (plaka, kagkelo), stiles / freatia otan yparxoun; OXI thermoprosopsi, diakosmitika, stegi, ydrorroes, strwseis; C4D R15: antigrafi me script, kleidwmeno layer, sfragida ekdosis KYRIOU (md5); 01:4x (71 B): katopsi meletis: diastaseis ISO 129-1 (eswterikes xwrwn, megethos epiplwn, krisimes apostaseis prasino / kokkino), zwnes imeras / nyxtas / exypiretisis, H/M simeia IEC 60617 (fwtistika, diakoptes, prizes, nero, apoxeteysi, freatia); 02:3x: diagrammisi ylikwn tomis ISO 128-3 (skyrodema skouro, ORTHOBLOCK, mesotoixia, koinoxristo, toyvlo 10, gypsosanida, ETICS, dokaria diakekommena), stathmes + katharo ypsos ISO 7519, kliseis (ntouziera 2%, exwstes 2%), RJ45 / TV, HP + KD + syllektes se texniko ntoulapi me zwni syntirisis 70, thermostates, anixneytis kapnou, thyrotileorasi, exaerismos loutrou, klimatistika me kwno; elegxos: tipota se anoigma / piso apo fyllo / se skyrodema; etiketes koufwmatwn + pinakas; exwstes / imiypaithrioi PANTA (02:38): plaka + kathari epifaneia ews to ETICS, stithaia, diastaseis, klisi 2% pros tin eleytheri akri, katwfli, exwterikes monades me zwni aera makria apo ti zwni nyxtas, oikodomiki grammi, grammi ston pinaka xwrwn; simadia anaptygmatwn se olous tous xwrous (anaptygmata = xwrista fylla); ypomnimata se PINAKES ana eidikotita (xwroi, epipla me kwdikous, ylika, simanseis, fwtismos, prizes, asthenh, ydraulika, koufwmata, pros apofasi) + pinakida ISO 7200; script kat_meletis.py; 03:1x: pinakida ISO 7200 katw dexia megali (logotypo, etaireia, Ergo > Ktirio > Orofos > Akinito, meletitis me AM TEE, ekdosi, katastasi, piges md5), skarifima thesis (axonometriko ktiriou + oikopedo + orofos, kleidi_thesis.py), oxi agorastis / synergeia sta sxedia (GDPR, ISO 19650), diastaseis koufwmatwn; selida HTML (meleti_html.py): menou strwsewn, 2D pan / zoom, 3D kouklospito three.js me tomi ypsous, klik -> plirofories, pinakes; idiwtiki (oxi montelo / DWG); 03:2x: prosvasi se 3 epipeda (endiaferomenos: kouklospito endeiktiki epiplwsi xwris H/M / asfaleia; agorastis meta to prosymfwno: prosopikos syndesmos; grafeio / synergeia: plires); anaptygmata toixwn sti selida (ISO 7519, zwnes DIN 18015-3, ypsi simeiwn), hover + click se katopsi / 3D / anaptygmata; 03:4x: metopa epiplwn (toxo se kathe anoigomeno fyllo ntoulapiou / ntoulapas / syskeyis, panw ntoulapia diakekommena, syrtaria = zwni elxis: kouzina 50, niptiras / TV 35, komodino 30; elegxos zwnis anoigmatos x allo epiplo sto idio ypsos; 3D koumpi anoigma fyllwn); anaptygmata: orizonties diastaseis (alysida ISO 129-1 apo gwnia / pareia anoigmatos) + zoum, filtra kai sta anaptygmata; 3D opseis toixwn A/B/G/D (apothikeymenes opseis, oxi symvola); 3D ypsos toixou opws sto KYRIO (stamata sti doko), themata montelou se kokkini strwsi; strwseis ISO 13567; pyxida vorra sto 3D; 04:0x: eyrimata elegxou = koumpia pou pane sto stoixeio (BCF / ISO 16739), koumpi Deixe sto 3D me apomonosi, endeixi ekdosis, koumpia provolis panta orata; prosvasi ana epipedo (Firebase Auth) prin apo dimosio hosting; 04:1x (48): selida meletis ston idio hosting ws kelyfos xwris dedomena (meleti.html?ergo=&akinito=, meleti_html.py --shell), dedomena se RTDB meletes/ergo/kwdikos (teleia se _) ws keimeno me tous idious kanones prosvasis, fortwsi meta ti syndesi (MELETI_LOAD); hosting / kanones / anevasma = voithos VS Code, syndesmoi = Claude; 04:2x: metrisi me elxeis (koryfi, meso akmis, katheta, akmi) se katopsi, 3D kai anaptygmata; prosorines diastaseis sto perasma (apostasi apo plisiestero toixo / pareia + ypsos); apomonosi me entono portokali kai perigramma, ta ypoloipa 12 tis ekato; 04:4x: ilios kai nyxta sto 3D: vorras apo to topografiko (-theta geoanaforas EGSA 87 + sygklisi mesimvrinwn TM87, Kolokytha -0.51 moires), ilios NOAA me imerominia / ora Europe/Athens kai skies (aorati plaka + exwstis epanw orofou), nyxta endeiktiki (oxi meleti fwtismou, EN 12464-1); 04:3x: zoum me rodela pros ton kersora se 3D, katopsi, anaptygmata; skarifima thesis (aksonometriko ktiriou me orofo / akinito, oikopedo, orofos) stin pinakida kai panta orato pano dexia; hover / klik sto skarifima: akinito (typos, orofos, emvadon perigrammatos, opseis me pragmatiko vorra, meleti nai / oxi), ktirio (orofoi, akinita), klik = ploigisi; diathesimotita apo Nestor App = ekkremotita; 04:5x: kathe grammi pinaka (xwroi, epipla, koufwmata, krisimes apostaseis, ylika, pros apofasi) = syndesmos sto stoixeio me apomonosi (katopsi ta ypoloipa 16 tis ekato, 3D opws to koumpi Deixe sto 3D, anaptygmata -> katopsi), BCF / ISO 16739; krisimes apostaseis me syntetagmenes grammis sta dedomena; 05:0x: koumpi Katopsi meletis stin korifi tis selidas elegxwn ana akinito me meleti (ergo_ergo.py MELETES -> nok_fylla.py -> ergo.js meletes; hosting meleti.html?ergo=&akinito=, topika to arxeio), ekdosi selidas 42; 14:0x (Giorgos 13:50-13:59): prosorines diastaseis apo to SWMA tou stoixeiou (opws Revit), oxi apo kwno / zwni / toxo, oi zwnes xwris diastaseis, ta fylla stin kleisti thesi; stoixeio panw ston toixo (klimatistiko) -> mono kata mikos tou toixou + kato pareia apo teliko dapedo + apostasi ws orofi / doko; menou: koutakia idiou megethous 18x18, kathe eidos diki tou strwsi (ISO 13567): Eksoplismos -> Kouzina / Ygieini / Syskeyes, Fylla -> Ntoulapia / Ntoulapes / Portes syskeywn, Themata montelou -> Dokoi / Toixoi, Ilektrikos pinakas sta Ilektrologika, Katanemitis diktyou sta Asthenh; hover se eyrima -> tonizei ta stoixeia stin katopsi / 3D xwris metakinisi provolis; anixneytis kapnou (EN 14604) kai thyrotileorasi (asthenh) xwrista; to idio hover kai stis grammes twn pinakwn; 14:05 ekkremotita PDF: trexousa provoli + set fyllwn, A3 vasiko / A4 opou xwraei, klimakes ISO 5455, ISO 7200, diagwnia katastasi, strwseis PDF (optional content ISO 32000-2), selidodeiktes, syndesmoi, oxi JavaScript / 3D PDF, PDF/A-2; QR se kathe fyllo pros ti zwntani selida; 14:1x pinakes se syrtari kato apo tin katopsi (koumpi Pinakes, 42%, ypsos me syrsimo 20-80%, kleisimo epistrefei, xwris skrolarisma, to stoixeio xwraei sto orato meros); 14:1x KANONAS GRAFEIOU: ENA symvolo vorra pantou (selida katopsi / 3D / skarifimata, PDF, PNG, DWG): kyklos navy #1f2f5c, velona voreia portokali #e65100 / notia gkri, B navy, pragmatikos vorras apo to topografiko; to palio velaki tis katopsis katargithike; 14:5x: provoli + syrtari se olo to ypsos tou parathyrou kato apo tin kefalida (opws Revit), syrtari 45% me syrsimo 15-75%, pinakida apo kato me skrol; 14:5x KANONAS GRAFEIOU: menou strwsewn ana eidikotita me kwdiko ISO 13567 kai seira NCS (S feron: kolones / toixia O/S / dokaria; A arxitektonika me zwnes diamerismatos; I epiplwsi; Q eksoplismos; F pyroprostasia; P ydraulika; M mixanologika; E ilektrologika; T asthenh), meta metriseis, teleytaio syntonismos (themata montelou ISO 19650); skyrodema pote sta arxitektonika', 'ISXYEI (14/12/2026 21:45 / 22:37 / 23:24 / 23:37 / 15/12 00:xx / 01:14 / 01:21 / 01:2x) - dokimh A2.3 (1 ypnodwmatio)', 'egxeiridio 71 + 71 A; kanones_parametroi.json EPIPLA_SXHMATIKA (+ PORTA_LOUTROU); scripts/epipla_sxhmatika.py + epipla_c4d.py + loutro_porta_meleti.py'),
 ('99', 'STHLES APOXETEYSHS / YDREYSH / FREATIA (ygros pyrhnas): promeleti (01:3x): o arxitektonas orizei theseis stilwn / freatiwn gia olo to ktirio prin ta sxedia pane ston mixanologo (protasi gia egkrisi); kathe loutro / WC / kouzina exei stili se freatio prin apo tin epiplwsi, isia se olous tous orofous; i meleti loutrou (71 A) pairnei to freatio ws stathero empodio, lekani kremasti me proteixio 15, syndesi lekanis-stilis mesa sto proteixio <= 100 otan to endodapedio einai lepto (montelo 9 ek.), lekani >= 20 apo freatio, kladoi 40-50 sto dapedo > 200 = PROSOXH; xwris stili: protasi thesis idias se olous tous orofous gia egkrisi Giorgou + mhxanologou; thyrida, pyrofragi, oxi se toixo ypnodwmatiou; ydreysi = elegxos xwrou (stiles, ntoulapi kolekter); STOP: montelo / DWG mono me egkrisi', 'ISXYEI (14/12/2026 23:37) - protasi A2.3 BA gwnia loutrou', 'egxeiridio 72; kanones_parametroi.json STHLES_APOXETEYSHS; scripts/loutro_porta_meleti.py; TOTEE 2412/86, 2411/86, EN 12056, EN 806'),
 ('100', 'THERMANSH / PSYXH / ZNX: proepilogi endodapedia + atomiki antlia thermotitas aera-nerou ana diamerisma, psyxi me klimatistika aera-aera (2 exwterikes monades); sxhmatika koutia (exwteriki monada me zwnes aera / syntirisis / thoryvou, eswteriki monada / doxeio, syllektis endodapedias, thermostatis ana xwro, klimatistiko eswteriko 2.10-2.20 me kwno aera); elegxoi: thoryvos EN 12102-1 x parathyra ypnodwmatiwn, aeras, psyktiko EN 378 (R290), symphyknwmata se sifwni, opsi / NOK, kradasmoi, varos / agkyria me thermodiakopi, syntirisi, mikos swlinwsewn, iliasmos, xwristi grammi + diakoptis apomonwsis, anypswsi, klimatistiko oxi panw apo krevati / kanape / grafeio; dapedo endodapedias ~9-12 ek. vs montelo 10 ek. = ekkremotita; montelo / DWG mono me egkrisi', 'ISXYEI (15/12/2026 00:3x) - PRODIAGRAFI (oria thoryvou GR ekkremoun)', 'egxeiridio 73; kanones_parametroi.json THERMANSH_PSYXH; EN 378, EN 14511, EN 14825, EN 12102-1, EN 16798-1, EN 1264, EN 12828, KENAK'),
    ('101', 'TYPOS DIAMERISMATOS: grafoume kwdikos - N ypnodwmatia (p.x. A2.3 - 1 ypnodwmatio), kai opou xreiazetai loutra / WC; oxi garsoniera / dyari / triari; xwris xwristo ypnodwmatio = stoudio; se sxedia, pinakes emvadwn, arxeia epiplwsis, keimena pros agorastes kai Nestor App (ekei mono me egkrisi)', 'ISXYEI (15/12/2026 01:2x)', 'egxeiridio 74; kanones_parametroi.json TYPOS_DIAMERISMATOS'),
    ('102', 'SYZHTHSH OXI ENTOLH - TA PROTYPA PRWTA: oti leei o Giorgos se syzitisi (idea, paratirisi, mipws, ti les) einai thema syzitisis, oxi entoli; o Claude apanta prwta ti orizoun ta protypa (ISO / EN / ELOT / DIN, nomothesia) kai pws to kanoun ta megala grafeia, meta ti gnwmi tou; apoklisi apo protypo legetai kathara me protypo kai arthro; to protypo yperisxyei tis prosopikis protimisis, apoklisi mono me rito aitima, grammeni me aitiologisi; energeia mono me rhti egkrisi (xekina / nai, proxwra / kanto); lathi pou to protypo den epitrepei diorthwnontai mesa stin egkekrimeni douleia kai anaferontai', 'ISXYEI (15/12/2026 02:42)', 'egxeiridio 0; kanones_parametroi.json KANONAS_SYZHTHSHS'),
 ('103', 'APORROFISI KOUZINWN: se kathe stoiva kouzinwn katakoryfo freatio ws pano apo ti stegi me xwristo xalybdino agwgo ana kouzina (D150 h 220x90, valvida antepistrofis, kapelo), pyroprostateymeno (PD 41/2018 6.6.1, pinakas 7: ktirio A EI 90) me thyrida, xwrista apo tin apoxeteysi, oxi apo ypnodwmatio (alliws ntoulapa me ixomonwsi), oxi opi se doko / kolona / toixeio; apo aporrofitira ews freatio <= 2.5-3 m kai <= 2 gwnies; oxi apo to klimakostasio, oxi oriziontia ews tin opsi apo kouzina sto vathos; apolixi pano apo ti stegi (NOK 19 par. 2b = Kwdikas 214); aeras anaplirwsis; enallaktiki anakykloforia + DIN 18017-3; megethos 30x60 (A) / 30x50 (B) + apoxeteysi 30x30; 15/12 05:3x: A 16 kouzines 1-4 akrivws i mia panw stin alli (AP-A1..A4), B 9 kouzines 1-3 (AP-B1..B3); AP-A3 panw sti doko 12.5 ek. -> metatopisi, AP-A2 toixos 5ou -> 7.5 ek., ypnodwmatia mezonetwn AP-A1, AP-B1, AP-B2; anwtatoi A5.02 A5.03 B4.02 diko agwgo apo ti stegi; 13:0x diorthwsi (Giorgos 12:57, othones Tekton 5ou / 6ou): eswterikes skales mezonetwn (A-AREA-STRS) - AP-A2, AP-A3, AP-B3 kai stiles ST-K1 / ST-K2 pefton panw se skala -> agwgoi strivoun stin orofi tou teleytaiou orofou me kouzina (0.4 / 1.75 / 2.4 m) h metakinisi skalas; elegxos se olous tous orofous me skales; ptwsi piesis agwgou 15-18 m -> mixanologos; 13:43 APOFASI B4.02 (Giorgos: Nai, proxwra): skala anapodi (ksekina voreia, afiksi notia), fanari 0.15 (apo 0.25), kladoi 0.70, 5 ek. notia, AP-B3 idia thesi se olous tous orofous, metallikoi epipedoi agwgoi 220x90 (EN 1505) se freatio 15 ek. EI, ypnodwmatio -0.1 m2, porta eisodou B4.02 den exei sxediastei (STOP); KANONAS: freatio panw se eswteriki skala mezonetas -> i stili menei isia, metakineitai / anapodogyrizetai i skala, oxi mirror olis tis mezonetas, strofi agwgou mono an den ginetai allios, plastiko mono aporrofitiras -> freatio, fanari >= 0.15, kladoi >= 0.60 (Ktiriodomikos 11 par. 2, protimisi >= 0.70); 13:5x protasi A5.02: freatio 15 ek. ston dytiko toixo, dytiko kommati skalas 15 ek. anatolika (fanari 0.15, klados 0.75); A5.03: freatio 25x60 sti notia gwnia dytika tis dokou, skala 25 ek. voreia', 'PROTASI PROMELETIS (15/12/2026 05:3x) - egkrisi Giorgou + mixanologou; montelo / DWG mono me egkrisi; B4.02 lysi egkrithike 15/12/2026 13:43, A5.02 / A5.03 egkrithikan 14:21 (Nai, se ola); kwdikos kai synnefo; 15:0x sta kyria DXF: APR-01 (B4.02 skala + freatio, A-FP04/05), APR-02 (B4.02 porta eisodou 100x210, A-FP04), APR-03 (A5.02, A-FP05/06), APR-04 (A5.03, A-FP05/06), freatia sto A-FLOR-OPEN, scripts/skales_efarmogi.py meta to h08_efarmogi kai prin to oria_eisagogi; ekkremoun: oria NOK A-AREA-STRS mono me egkrisi, freatia sti domisi (nomiki vasi), kwdikos portas, freatia orofwn 1-4 (A) / 1-3 (B), montelo C4D; 15:10 DWG egine (ObjectDBX DxfIn, elegxos epistrofis idios: ontotites / XDATA / A-AREA / freatia); 15:30 montelo C4D (eniaio perasma, perasma_skan_c4d.py -> perasma_sxedio.py -> perasma_efarmogi_c4d.py, nea energeia PTS): SKALA_MEZ_B +25 voreia, SKALA_MEZ_A dytiko kommati 15 anatolika, opes plakas / dapedwn 6ou, freatia AP_A2 / AP_A3 5os-6os, MP .3 anoigma 152 orofoi 2-5, anatolikos toixos 25 ws tin plaka orofoi 1-5; mi swsmeno, Ctrl+S o Giorgos', 'egxeiridio 75; kanones_parametroi.json APORROFISI_KOUZINWN; scripts/apor_load.py + apor_analysi.py + apor_sxedio.py + apor_mirror_B402.py + apor_skala_B402_anapodi.py + apor_skales_lysi.py; 16:0x oria NOK skalwn: PLT-03/07/04/11/10/14 apo tous idious metasximatismous (ergo SKALES_PLT allagi/hmeromhnia/palio), PLT-11 dytiki pleyra stin pareia loutrou; xwros skalas (SPCE) sto ORIA json; selida ekdosi 43; freatia DEN afairountai (nomiki vasi ekkremei); PORTES sta A-FP: fyllo KLEISTO + toxo sto A-DOOR + katwkasi stis ejwportes, alliws o elegxos vlepei anoixto to dwmatio; 16:21 ylko freatiwn (4 sto 5o-6o) -> GYPSOSANIDA_PYRANTOXH (klwnos GYPSOSANIDA) + UserData YLIKO, scripts/freatia_ylika_c4d.py, 1 anairesi, mi swsmeno'),
 ('104', 'NOMOS KATAGRAFIS SE KATHE BHMA: meta apo kathe vima (allagi montelou C4D, DXF / DWG, selidas, dedomenwn NOK, script, kathe apofasi / egkrisi), stin idia apantisi kai prin tin anafora: (1) EGXEIRIDIO, (2) katholiko script neo_ktirio.py NK_PLAN / KANONES_ERGOU + kefalida allagmenou script + kanones_parametroi.json (nea ekdosi), (3) ISTORIKO_CLAUDE.md (xronologio: wra, aytousia frasi, arxeia, md5), (4) imerologio ergou _HMEROLOGIO/YYYY-MM.md (apla ellinika, kwdikos YYYY-MM-DD/NN) kai _KATASTASH_ERGOU.md otan allazei kati anoixto, (5) SYNEXEIA_NEA_SYNEDRIA.md; antigrafo sto scripts/_backup prin; to vima den einai teleiwmeno an den graftoun; i anafora kleinei me grammi Katagrafi; apotyxia eggrafis anaferetai; xwristo xronologio den yparxei (13/12 14:23); vasi ISO 19650-1 par. 12 (CDE: anatheorisi, katastasi, istoriko) kai ISO 9001:2015 par. 7.5.3 (elegxos allagwn, diatirisi)', 'ETOIMO', 'apofasi Giorgou 15/12/2026 15:22 (fwni); egxeiridio 0; json NOMOS_KATAGRAFIS v52'),
 ('105', 'ANO-01: balkonoporta ypnodwmatiou x.3 anoigma 150 -> 152 (koufwma 150 + 2 x 1, egxeiridio 66 B) sta A-FP01-06 me synnefo (6os: egkrisi Giorgou 16:18); pareies 1 ek. i kathemia, symvolo koufwmatos 150; DWG A-FP01-06 + A-NOK 16:30 AutoCAD (ObjectDBX), elegxos epistrofis DWG->DXF 13/13 idio plithos ontotitwn ana layer/typo kai idia XDATA; montelo C4D orofoi 2-5 (15:30), orofos 1 kai 6 themata montelou', 'ISXYEI (15/12/2026 16:30) - DXF+DWG A-FP01-06; montelo MERIKO', 'scripts/ano01_efarmogi.py, scripts/autocad_ano_plt_epikollisi.txt; apofasi Giorgou 15/12/2026 01:05 + 15:43 + 16:18'),
 ('106', 'LEPTOMEREIES KATASKEYIS: kathe sxedio/selida leptomereias (HTML tomes, 3D, PNG, PDF) apothikevetai PANTA kai ston ypologisti sto _CLAUDE/LEPTOMEREIES/ me kwdiko ISO 19650-2 KOLEVO-PGN-ZZ-ZZ-DR-A-5xxx (51xx koufwmata, 52xx stegnwseis, 53xx toixopoiies/ETICS, 54xx dapeda, 55xx skales), ekdosi P01.. (proxeiro) / C01.. (egkrisi), palia sto _ARXEIO me imerominia, grammi sto MITRWO_LEPTOMEREIWN.md, script sto scripts/leptomereies/; to artifact einai mono gia thea; sta sxedia ta pragmatika ylika (ORTHOBLOCK KEBE seires 240 + BOND 3 mm, xwris katheto armo); arxeia kataskeyastwn (PDF/BIM/DWG) mono me egkrisi sto _CLAUDE/LEPTOMEREIES/_PIGES/<KATASKEYASTIS>/, h selida SP grafei ti katebike kai ti leipei, pinakas pigwn sto MITRWO (megethos, md5); prwti: ALUPLAST 6 PDF 15/12/2026 19:44', 'ISXYEI (15/12/2026 19:4x)', 'egxeiridio 76; kanones_parametroi.json LEPTOMEREIES_KATASKEYIS; scripts/leptomereies/gen.py, page.py, m3d.js; Giorgos 15/12/2026 fwni: Nai, na ginei katholikos kanonas'),
 ('107', 'ORTHOBLOCK KEBE ekswterikoi toixoi: OXI PLUS (xwris EPS stis opes, Giorgos 15/12/2026 19:40); ypopsifia 25 ek. K 250 (lamda 0,1743) / NK 250 (0,1818) / MK 250 (0,2284), ola <= 0,30 -> den prosmetrwntai sto SD (egx. 23); poio apo ta tria ekkremei; sxedia leptomereiwn me K 250', 'MERIKO (15/12/2026 19:5x)', 'egxeiridio 23; scripts/orthoblock.py OB_EKSW_YPOPSIFIA; kanones_parametroi.json ORTHOBLOCK_EKSWTERIKOI'),
    ('108', 'VIVLIOTHIKI STOIXEIWN 3D (katholikos kanonas): (1) ena arxeio ana typo (C4D generator, FBX mono gia mi proxeira), ta eksartimata xwrista; (2) MONO O,TI FAINETAI (ekswteriko perigramma pragmatikwn diatomwn, oxi thalamoi/vides); (3) INSTANCES (render instance/XRef), pote antigrafa; (4) 3 EPIPEDA LEPTOMEREIAS kontino/meso/makrino me diakopti; (5) PARAMETRIKES SXESEIS: stathero to anoigma, ypsos koufwmatos = anoigma - kouti rolou - profil vasis - armoi, allagi stoixeiou -> epanypologismos olwn + anafora prin tin efarmogi (elaxista fwtismou/aerismou/ypsous portas egx. 67), efarmogi mono me egkrisi; (6) DEDOMENA sto stoixeio (kataskeyastis, kwdikos, Uw/Usb, RC, ixos, xrwma, pigi+anoxi, ekdosi, katastasi) -> pinakas koufwmatwn/posotites; (7) EKDOSEIS/KATASTASI ISO 19650: P01 proxeiro / C01 egkekrimeno, PROXEIRO / SE ELEGXO / EGKEKRIMENO, sto ktirio mono egkekrimena, proxeira simadevmena pantou xwris FBX; (8) AYTOMATOS ELEGXOS meta apo kathe allagi (sygkrouseis, ypsi, kanones) me anafora; (9) IFC onomasia/taksinomisi (IfcWindow, IfcDoor, IfcShadingDevice, IfcDiscreteAccessory, IfcCovering; Pset_WindowCommon) gia Blender/Bonsai kai meletites xwris ksanasxedio; (10) STATHERO SIMEIO EISAGWGIS (koufwma: kato aristeri ekswteriki gwnia kasas; rolo: aristeri akri, kato pleyra koutiou, ekswteriki opsi = panw ekswteriki akmi kasas; eksartima: simeio sterewsis; X platos, Y panw, Z mesa arnitiko, ekatosta); (11) ORIO POLYGWNWN (kontino: koufwma <= 20000, rolo <= 10000 ana metro, eksartima <= 2000; meso <= 25%, makrino <= 5% tou kontinou; o elegxos stamata an kseperastei); (12) KOINI VIVLIOTHIKI YLIKWN (ena yliko ana onoma se olo to ergo, xrwma me RAL/NCS/kwdiko kataskeyasti, sta stoixeia mono to onoma, pote antigrafo .1, proxeira ylika me (PROXEIRO)). Vasi: ISO 19650-1/-2, EN 17412-1, ISO 16739-1, ISO 23386/23387, ISO 12006-2, BS 8541-1/-3, NBS BIM Object Standard; (12) ONOMASIA YLIKWN KATHGORIA_YLIKO_DIAFOROPOIHSH (Open/International BIM Object Standard 2.5: Type_Subtype_Differentiator), prothemata FER_ TOIX_ MON_ DAP_ LIQ_ MET_ YAL_ FWT_ YDR_ KOYF_ QYR_ BOHQ_ (BOHQ_ mono sto KYRIO), kwdikos taksinomisis ISO 12006-2 sta dedomena, oxi sto onoma (egkrisi Giorgou 15/12/2026 23:01)', 'KANONAS (15/12/2026 22:0x, efarmogi stin oloklirwsi kathe stoixeiou; ROLO THERMICCO P02 22:18: (2) odigos ena swma ana pleyra, (8) elegxos kleistou swmatos / ogkou / diatomis se kathe ektelesi; YLIKA (12) vima 1 22:54: anagnwsi KYRIO 42 ylika, protasi onomatwn _CLAUDE/YLIKA_PROTASH_ONOMATWN_2026-12-15.md pros egkrisi, vima 2 meta tin egkrisi; 23:1x E2-E4 apo elegxo montelou (ylika_e2e4_probe_c4d.py, ylika_e2e4b_probe_c4d.py): MPLE = eswterikes epifaneies profil -> ANQRAKI, PERIMETRIKO_2 = diaxwristiko, PERIMETRIKO = sfragistiko akris (EN 1279), DAPEDO_1-6 kryfa kai 97 tis ekato kalymmena -> protasi svisimatos; VIMA 2 EGINE 23:19 (egkrisi 23:13, ylika_vima2_c4d.py): KTIRIO_KOLOKYQA/BIBLIOQHKH_YLIKWN/YLIKA_KOLOKYQA_P01.c4d 39 ylika + 7 yfes (tex, latinika), KYRIO mia anairesi: 34 metonomasies, MPLE -> ANQRAKI, 6 DAPEDO + ylika MPLE / DAPEDO svistikan, elegxos OK, Ctrl+S o Giorgos; scripts koufwmata / onomatologia / ylika / kouf_lib enimerwthikan; 23:2x 75 adeies etiketes ylikou (tzamia parapetou, Polygon Selection.1) svistikan, ylika_adeies_etiketes_c4d.py, mia anairesi, etiketes 4202 -> 4127; 23:3x elegxos kalypsis ylikwn (ylika_kalypsi_c4d.py): 75 tzamia parapetou -> YAL_TZAMI_PARAPETWN se olo to antikeimeno, menoun 40 SYSTHMA_TZAMIWN me 204 perimetrikes epifaneies xwris yliko (pithanws lastixa tzamiou) -> KOYF_LASTIXA ws vasi (egkrisi 23:33, ylika_lastixa_tzamiwn_c4d.py, mia anairesi, akalypta 8160 -> 0); neos elegxos olou tou KYRIOY: 0 epifaneies xwris yliko)', 'egxeiridio 77; kanones_parametroi.json VIVLIOTHIKI_KANONAS; scripts/kouf_lib_ideal4000_c4d.py, scripts/rolo_thermicco_c4d.py, scripts/ylika_vivliothiki_probe_c4d.py, scripts/leptomereies/gen_*.py'),
    ('109', 'MITROO KANONWN = MIA PIGI (katholikos kanonas): kathe kanonas mia eggrafi sto scripts/kanones_mitroo.json (kwdikos K-xxx = par egxeiridiou, NK_PLAN, kleidi json, titlos, keimeno, entoli Giorgou, vasi, pedio, ekdosi, katastasi PROXEIROS / EGKEKRIMENOS / KATARGIMENOS = WIP / Published / Archived, istoriko); kathe apofasi grafetai AMESWS ws PROXEIROS (kai oi kanones koufwmatwn, oxi pia sto telos tis syzitisis), EGKEKRIMENOS mono me egkrisi Giorgou, prwta sto mitroo; to egxeiridio (kefalaia kanonwn), to NK_PLAN kai oi parametroi tou kanones_parametroi.json PARAGONTAI aytomata apo to mitroo me simansi mi diorthwneis me to xeri + elegxos taytisis pou stamata se diafora; STADIAKI METAVASI: F1 mitroo + neoi kanones 77/78, F2 metafora kanonwn 1-76 kai NK 1-107 me anafora diplwn / antifasewn, F3 paragwgi + elegxos parallila me ta xeirografa, F4 TELOS: kamia xeirografi dipli eggrafi kanona, ta palia sto _ARXEIO; ISTORIKO / imerologio / KATASTASI / SYNEXEIA einai katagrafes (ixnos elegxou), oxi kanones. Vasi: ISO 19650-1/-2, ISO 9001:2015 7.5.2-7.5.3, ISO/TR 10013:2021', 'KANONAS (15/12/2026 22:1x; F1 ksekinise 22:2x)', 'egxeiridio 78; scripts/kanones_mitroo.json; kanones_parametroi.json MITROO_KANONWN'),
    ('110', 'ORIA SYNEDRIAS (katholikos kanonas, ligotera tokens): mia synedria ana megalo thema; nea synedria otan (a) kleinei to thema, (b) meta apo peripou 3-4 wres entonis doyleias, (g) i synomilia sympthyssetai aytomata - opoio erthei prwto; to leei prwtos o Claude xwris na perimenei erwtisi; keimeno synexeias _CLAUDE/PROS_NEA_SYNEDRIA_<imerominia>_<thema>.md kai sti synomilia gia epikollisi; ti nea synedria tin anoigei o Giorgos (o Claude den mporei); oikonomia: megala scripts, apotelesmata apo clipboard/arxeio, anagnwsi mono twn tmimatwn pou xreiazontai, syntomes apantiseis. Vasi: den yparxei eidiko protypo; ISO 9001:2015 7.5, ISO 19650-2 (paradosi pliroforirias)', 'KANONAS (15/12/2026 22:3x)', 'egxeiridio 79; kanones_mitroo.json K-079; kanones_parametroi.json SYNEDRIES_ORIA'),
    ('111', 'EROTISEIS MONO OPOU TA PROTYPA AFINOUN EPILOGI (katholikos kanonas): (1) kamia epilogi ektos protypwn - o,ti ftanei ws epilogi ston Giorgo einai symfwno me ta diethni protypa kai tin praktiki twn megalwn grafeiwn; (2) opou to protypo apofasizei, oxi erwtisi - o Claude grafei orizei to protypo X kai to vazei stin protasi tou vimatos, efarmogi me tin egkrisi tou vimatos (o kanonas energeia mono me riti egkrisi menei); (3) erwtisi mono otan (a) ta protypa afinoun pragmatiki epilogi (kostos, aisthitiki, emporiki apofasi, protimisi agorasti) me epiloges entos protypwn kai systasi Claude, i (b) xreiazetai stoixeio pou mono o Giorgos kserei kai o Claude den vriskei monos tou se arxeia / montelo / emails; (4) dipla se kathe erwtisi (a) i (b). Prwti efarmogi: ylika E5 OSB (EN 300), E6 onoma proiontos (OBOS 2.5), E7 xrwma me kwdiko kataskeyasti - xwris erwtisi; E2-E4 (b): prwta script anagnwsis', 'KANONAS (15/12/2026 23:0x)', 'egxeiridio 80; kanones_mitroo.json K-080; kanones_parametroi.json EROTISEIS_KANONAS'),
    ('112', 'Q6-15 DIAMERISMA 4 TOY 6OY (pano epipedo A-ME-5.04) = katopsi A-FP06, ektos voreiou / notiou toixou kai ekswstwn: analysi 15/12/2026 23:5x - idia: dytikos toixos Q6-06, toixos loutrou pros saloni, toixoi notia tis skalas, erker, skala; leipoun: D4-01 anatolikos toixos 25 me mpalkonoporta 90 (koyzina -> ekswstis, egx. 58), D4-02 toixos skalas pros BA imiypaithrio me anoigma 140 (apofasi typou), D4-03 toixos loutrou 10 me porta (DWG 70 <-> egx. 54: 100/90/85, xwroun 95 - apofasi), D4-04 eisodos ston notio toixo (apofasi)', 'ANALYSH (15/12/2026 23:5x); D4-04 APOFASH 16/12/2026 00:00: eisodos thwrakismeni 110 x 220 sto notio toixo X 960.9-1070.9 (mono anoigma, porta = STOP); perimenoun 2 apofaseis (D4-03, D4-02); 16/12 00:1x elegxos D4-03: plaka panw apo ta skalia mono ws to 2o (eleythero ypsos 2.20, Ktiriodomikos 11 par. 4: 2.56/2.38/2.19/2.00/1.81), domisi +1.2 tm gia plaka ws to fanari - protasi porta sto notio toixo loutrou menei; NEO D4-05: plaka 6ou sto montelo skepazei skalia 1-4 -> opi kata DWG (perimenei egkrisi); EFARMOSTHKE 16/12/2026 00:3x (vima_d4_6_c4d.py, 26 nea, 1 anairesi, ELEGXOS OK): D4-01 mpalkonoporta 90 + ETICS, D4-02 parathyro 140 podia 100 + ETICS (kagkelo opis 121 pol. efygan), D4-03 porta 100 sto notio toixo loutrou + anatolikos symphags, D4-04 eisodos 110; menoun D4-05 kai egx. 52; 16/12 00:4x PROTASI PORTWN: THYR-01 thwrakismeni 110x220 RC2, THYR-02 eswteriki loutrou 100x220 anoigei pros ta exw, koufwmata apo vivliothiki IDEAL 4000 (parathyro skalas stathero - erwtisi a); DWG A-FP06 16/12/2026 05:4x (d4_6_dwg_efarmogi.py): D4-03 porta loutrou 70 sto anatoliko toixo svistike, THYR-02 100 / fyllo 90 sto notio toixo, D4-04 eisodos 110, synnefa + XDATA, toixoi kai oria idia; nea eksagwgi montelou + elegxoi NOK + selida v44 (anevike 06:09); AutoCAD DWG 08:16, elegxos epistrofis 8/8 idio', 'SYMFWNIA_C4D_DWG/6os_D4_ANALYSH_DWG_MONTELO_2026-12-15.md; kanones_parametroi.json OROFOS6_D4; Q6-15'),
    ('113', 'KOYFWMATA PROSWRINA APO TO MONTELO (K-081, egx. 81): ws na erthoun plhrh stoixeia Fenplast, ta exwterika koufwmata (parathyra, mpalkonoportes, rola) mpainoun se OLO to ktirio apo ta koufwmata pou yparxoun hdh sto KYRIO, me tentwma pou kratei tis diatomes; typos ana xwro egx. 58 (mpalkonoporta me rolo / loutro podia 160 thampo xwris rolo / skala stathero); DOKIMI (apografi anoigmatwn) -> egkrisi -> EFARMOGI -> ELEGXOS; antikathistantai apo ta stoixeia vivliothikis otan egkrithoun', 'EGKEKRIMENO PROSWRINO 16/12/2026 00:44; synexeia stin idia synedria (Giorgos 00:54, ektos grafeiou); APOGRAFI 00:58: 162 anoigmata DWG, 26 me koufwma, 64 xwris toixo sto montelo, 14 sympageis toixoi (egx. 52), proS topothetisi ~52; EFARMOSTHKE 16/12/2026 01:1x (kouf_topothetisi_c4d.py, 1 anairesi, ELEGXOS OK): 53 koufwmata (34 mpalkonoportes difylles, 17 monofylles - kai ta trifylla 2/3+1/3 - parathyro loutrou 6ou, stathero skalas D4-02); anoigmata apo to MONTELO (aktines); 9 xwris pareia, 14 sympageis - anoixta', 'kanones_mitroo.json K-081; kanones_parametroi.json KOYFWMATA_PROSWRINA_APO_MONTELO; PROS_NEA_SYNEDRIA_2026-12-16_KOYFWMATA_KTIRIOY.md'),
    ('114', 'NEA EKSAGWGI MONTELOU GIA TON ELEGXO NOK (egx. 31, 52): mia ektelesi scripts/eksagwgi_nok_c4d.py (MONO ANAGNWSI) = katopsi_montelou + tomi_montelou + stegasi_56 + dapeda_probe; meta nok_fylla, allages_perasma, autocad_nok, katopseis_dwg_data, symfwnia_montelou_dwg; kathe neo onoma dapedou (layer DAPEDA) prwta sti lista EXT/INT tou nok_fylla (16/12: STRWSEIS_YPOB_* kai PLAKAKI_HMIYPAITHRIOY_* = EXT)', 'ETOIMO 16/12/2026 05:45-05:56 (proigoumeni eksagwgi 13/12 02:46); selida v44: Ybridiko B 1740.26 (perithwrio 33.01), B35 1778.33 (+5.07); Mono DWG idia; symfwnia 47 themata, kleisan DIAF-02/10/35/46, PORT-01, KOYF-04/08, nea DIAF-51/52 = freatia APR-03/04 (A-FLOR-OPEN sto DWG)', 'scripts/eksagwgi_nok_c4d.py; scripts/nok_fylla.py kind(); egx. 31, 38, 52; kanones_parametroi.json NOK_EKSAGWGI_MONTELOU'),
    ('115', 'SYGKRISI DIAMERISMATOS ME TO KYRIO DWG (egx. 52): tomi montelou +1,10 kata twn grammoskiasewn tou DWG (HATCH A-WALL-PATT + S-COLS-PATT), diafores ana antikeimeno, ydrorroes xwrista (STOP: protasi symvolou sta DWG); sti selida i Katopsi DWG na deixnei tis grammoskiaseis (load_dwg diavazei mono LINE/ARC)', 'ERGALEIO ETOIMO (16/12/2026 09:3x); Delta4-06 EFARMOSTHKE 16/12/2026 10:05 (orofoi 1-6, svisimo_toixou.py); Delta4-07..15 anoixta', 'scripts/d4_diafores_elegxos.py; PROS_NEA_SYNEDRIA_2026-12-16_D4_DIAFORES; Giorgos 16/12/2026 09:17 + 09:22'),
    ('116', 'APODOSI KOUFWMATWN ANA KLIMAKA (K-082, egx. 82): mia pigi = to montelo (thesi, platos, vathos, fylla, typos anoigmatos); 1:200 anoigma + grammi tzamiou; 1:100 kasa orthogwnio + tzami + podia + fora anoigmatos; 1:50 aplopoiimenes diatomes kasas/fyllwn + odigos rolou + fora; 1:20 kai panw plires profil + armos RAL + epistrofes; xeroulia, menteses, lastixa mono apo 1:20; fora anoigmatos se kathe katopsi apo 1:100 (EN ISO 7519:2025 par. 6.2.2), typos anoigmatos stis opseis; grammes ISO 128-2; idio filtro sti selida', 'ISXYEI (16/12/2026 10:2x) - efarmogi: selida (ekdosi 45) kai script symvolwn DWG apo to montelo', 'egxeiridio 82; kanones_parametroi.json KOYFWMATA_APODOSH_ANA_KLIMAKA; Giorgos 16/12/2026 09:5x'),
    ('117', 'EMPORIKA EMVADA APO TO PRAGMATIKO PERIGRAMMA TOU MONTELOU (K-083, egx. 83): to emporiko perigramma = ekswteriki pareia tou teleiwmenou kelyfous tou montelou me to pragmatiko pachos thermoprosopsis se kathe simeio (10, 11, 3 ek.), oxi stathera 10 ek.; EMPORIKO.ETICS_CM mono efedriko opou den yparxei ETICS; ta ypoloipa tis egx. 43 menoun; ISO 9836, IPMS 1', 'ISXYEI (16/12/2026 10:2x) - efarmogi: nok_fylla emporiko ekdosi 3', 'egxeiridio 83; kanones_parametroi.json EMPORIKO_APO_MONTELO; Giorgos 16/12/2026 10:1x'),
    ('118', 'ENIAIO YFOS SELIDWN (K-084, egx. 84): ena koino arxeio yfous (xrwmata, grammatoseires, megethi, apostaseis, fwteino/skoteino) gia oles tis selides tou grafeiou; idia domika stoixeia; ekdosi yfous se kathe selida; WCAG 2.2 AA, ISO 9241-110; elegxos prin apo kathe anevasma', 'EFARMOGI 16/12/2026 13:1x: yfos_pagonis v1.0.0 sti selida elegxwn (ekdosi 45) kai sti meleti diamerismatos (meleti_html.py + kelyfos); check 0; fasi 2: koina domika stoixeia, pliktra on/off (K-087), pinakas diamerismatwn', 'egxeiridio 84; kanones_parametroi.json YFOS_SELIDWN; Giorgos 16/12/2026 10:1x'),
    ('119', 'OLIKI METAVASI SE BLENDER / BONSAI (IFC) (K-085, egx. 85): meta to ktirio A kai prin to ktirio B; pilotos se ena diamerisma tou A (idia geometria, idioi elegxoi, idia emvada); katholiko script se Python 3 gia Blender; to B kateytheian se Blender/Bonsai me IFC; to Cinema 4D apo-syretai; ws tote isxyei i egx. 18 kai i douleia sto C4D ginetai xwris apwleies pros IFC', 'APOFASI (16/12/2026 10:1x) - efarmogi meta to ktirio A; EKDOSI 2 (16/12/2026 16:1x, Giorgos): AMESWS META TIN H-05 (prwta o pilotos, meta to ypoloipo ktirio A sto Blender); BHMA 0 OK (16/12/2026 19:5x): Blender 5.2.6 LTS + Bonsai 0.9.0-post1 + IfcOpenShell 0.9.0.post1 + Python 3.13; IFC4X3_ADD2 (ISO 16739-1:2024), mm, EPSG:2100; elegxoi se katharh Python panw sto IFC (ifctester / IDS 1.0); karta AMD Radeon HD 5450 katw apo to elaxisto -> GUI Blender oxi, blender -b nai; VS Code: PROS_VSCODE_BLENDER_2026-12-16.md (BLD-00..06), Claude C-01..C-05; json v134 BHMA_0; C-02 yfes OK, C-01 nea eksagwgi OK 20:07 (5080 stoixeia, montelo ametablito), json v137', 'egxeiridio 85; kanones_parametroi.json METAVASI_BLENDER; Giorgos 16/12/2026 10:1x'),
    ('120', 'MONTELO 3D STH SELIDA ELEGXWN (K-086, egx. 86): eksagwgi_3d_c4d.py (C4D, mono anagnwsi) -> montelo_3d_glb.py (workspace) -> glTF 2.0 / GLB (ISO/IEC 12113) ana orofo, makrino LOD (egx. 77.4, 82.6; orio 77.11), syntetagmenes selidas (MODEL_TX), feature id ana trigwno (klik -> kwdikos/onoma/layer/User Data), tomes +1,00 kai katakoryfi me poche; pote se dimosia selida (egx. 48)', 'EFARMOSTIKE (16/12/2026 14:0x) - selida elegxwn 45.1.0: koumpi Provoli Katopsi/3D/Katopsi+3D, idios orofos; vivliothiki MONTELO_3D/elegxoi3d_three-0.170.0.js; selida twn 4: otan mpoun ta montela sti vasi (VS Code)', 'egxeiridio 86; kanones_parametroi.json MONTELO_3D_SELIDA; _CLAUDE\\MONTELO_3D\\DOKIMI_3D.html; Giorgos 16/12/2026 10:1x / 10:28'),
    ('121', 'PLIKTRA ON/OFF (FILTER CHIPS), OXI TIK (K-087, egx. 87): se oles tis selides ta filtra anavei/svinei einai pliktra on/off se eleythero syndyasmo; to patimeno xexwrizei oxi mono me xrwma (check + perigramma, WCAG 1.4.1/1.4.11); aria-pressed; >= 44 px; mia epilogi = omada me ena patimeno', 'EGKEKRIMENOS (16/12/2026 13:1x) - efarmogi sti fasi 2 tou egx. 84', 'egxeiridio 87; kanones_parametroi.json PLIKTRA_ON_OFF; Giorgos 16/12/2026 13:1x'),
    ('122', 'KANONES SELIDWN S1-S14 (K-088, egx. 88): koina domika stoixeia; idia ploigisi + breadcrumb; statheroi syndesmoi (?ergo=&akinito=&orofos=&provoli=); >7 epiloges -> pinakas me filtra; taytotita selidas (ergo, kwdikos ISO 19650, ekdosi, katastasi); prosvasi piso apo syndesi (egx. 48); WCAG 2.2 AA; Core Web Vitals; 360 px - 4K; ellinika / SI / 1.234,56; ektypwsi + PDF/A; preflight prin apo kathe anevasma; mia pigi kwdika; onomata ISO 19650 + SemVer', 'EGKEKRIMENOS (16/12/2026 13:20) - efarmogi stadiaka (fasi 2 egx. 84, S12)', 'egxeiridio 88; kanones_parametroi.json KANONES_SELIDWN; _CLAUDE\\YFOS\\PROTASI_KANONES_SELIDWN.md; Giorgos 16/12/2026 13:1x / 13:20'),
    ('123', 'EKDOSEIS SEMVER (K-089, egx. 89): selides, koino yfos, koini vivliothiki kai katholika scripts me MAJOR.MINOR.PATCH (Semantic Versioning 2.0.0); MAJOR = spaei ti symvatotita, MINOR = nea leitourgia, PATCH = diorthwsi / nea noumera; i selida elegxwn synexizei apo to 45.0.0 (koumpi 3D -> 45.1.0); EKDOSEIS.json v = keimeno, taxinomisi me ta 3 noumera', 'EFARMOSTIKE (16/12/2026 14:0x) - selida 45.1.0; ekdoseis.py, ergo_js_enimerosi.py, anafora_elegxon.py, eidopoiisi_ekdosis.ps1 (Kleidi-Ekdosis)', 'egxeiridio 89; kanones_parametroi.json EKDOSEIS_SEMVER; Giorgos 16/12/2026 13:2x'),
    ('124', 'ENA SIMEIO DIMOSIEYSIS SELIDWN (K-090, egx. 90): kathe selida ergou (elegxoi, meletes, 3D) mono stin idiwtiki selida piso apo syndesi (pagonis-elegxoi, egx. 48); kanena deytero zwntano antigrafo (claude.ai, Drive, HTML me email); o,ti antikathistatai -> Arxeio (PDF/A ana ekdosi, _CLAUDE/EXAGWGI/_ARXEIO); aposyrsi = prwta antigrafo me elegxo sha256, meta diagrafi; ISO 19650-1 par. 12 (CDE)', 'EFARMOSTIKE (16/12/2026 13:4x) - i selida claude.ai v40 aposyrthike (antigrafo EXAGWGI/_ARXEIO/SELIDA_claude-ai_v40_APOSYRTHIKE_2026-12-16)', 'egxeiridio 90; kanones_parametroi.json DIMOSIEYSI_SELIDWN; Giorgos 16/12/2026 13:39'),
    ('125', 'ANOIXTH PLEVRA HMIYPAITHRIOU 35% (K-091, egx. 91): anoixto >= 35% tou perigrammatos (Kwdikas 197 ar. 6; < 35% metra olos, 206 par. 5b), stoxos >= 36%; sthqaio >= 1,00 (sympages <= 1,20) i kagkelo = ANOIXTO (KtK YA 66006/2360/2023 arthro 13); toixos me ta koufwmata tou kai kolones stin anoixti grammi = KLEISTO (Texnikes Odigies NOK YPEKA 2012 arthro 2 par. 6 = N-010); kateythynsi: dromos / koinoxrhsto / akalyptos >= D (pisw) i >= d (plagio), D = 3 + 0,10H, d = 2,50 + 0,05H (Kwdikas 198); gwniako / diamperes: ola ta oria me omorous plagia (197 ar. 64); perigramma KATHARO: pareies toixwn pros ton xwro, anoixti pleyra sti grammi tis opsis, kolones mesa kai kleistes (episima sxhmata Texnikwn Odigiwn YPEKA 2012 sel. 3 = N-010; OXI ajones, OXI ejwterikes pareies); ETICS sto perigramma (*) pros dierevnisi; podia/marmaropodia koufwmatos KAI dokari panw apo ejwteriko dapedo pou vgainei katheta >= 0,20 apo to kleisto DEN kleinoun pleyra (nok_fylla model_plan 16/12/2026); prwta o elegxos kateythynsis, meta i egkrisi', 'EGKEKRIMENOS (16/12/2026 14:14; perigramma 15:1x) - Kolokytha: H-05 37,2%, opsi 5,10 >= d 3,53; H-05 sto montelo 16/12/2026 17:04 (sthqaio 10, panw stepsis teliko dapedo + 100, egkopi stepsis se ydrorroes; DIAF-05 toixos), elegxos OK; diorthwsi d tis 14/12 (0,10H -> 0,05H); SELIDA 45.1.1 (16/12/2026 19:0x): H-05 38,5% (DWG 38,6%) - OLOKLIROTHIKE; elegxos NOMOS or6/11_5b/sthqaio/odigos -> N-001/N-006/N-009/N-010 (vima 7a)', 'egxeiridio 91; kanones_parametroi.json HMIYP_ANOIXTH_PLEVRA; Giorgos 16/12/2026 14:14'),
    ('126', 'MITROO NOMOTHESIAS (K-092, egx. 92): o,ti vrethei me safineia kai asfaleia se episimi pigi (nomos, FEK, egkyklios, StE, YDOM/YPEN/TEE) fylagetai ws arxeio sto ERGA/_NOMOTHESIA (PDF FEK / keimeno arthrou me URL kai imerominia, sha256), grafetai sto MHTRWO_NOMOTHESIAS.json (N-nnn, aytousio keimeno, isxys) kai ginetai kanonas se egxeiridio + mitroo kanonwn (pedio nomothesia) + katholiko script + kwdika elegxou (NOMOS: N-nnn + arthro); ermineia xwris rito keimeno = (*) pros diereynisi, oxi kanonas; elegxos epikairotitas se kathe neo ergo kai prin apo kathe ypovoli; ISO 9001 7.5.3, ISO 15489-1, ISO 19650', 'EGKEKRIMENOS (16/12/2026 14:14); ekdosi 2 (14:3x): LIPSEIS MONO apo episimi kratiki pigi - idiwtikoi odigoi (X6.4), sxolia, sxhmata, forum: oute lipsi oute pigi kanona; antigrafo FEK apo idiwtiko site mono me elegxo ypografis Ethnikou Typografeiou (pdfsig); prwti efarmogi 14:4x (N-001..N-010); ekdosi 3 (14:37): LIPSI MONO apo ton idio ton episimo forea - FEK apo to Ethniko Typografeio (search.et.gr), egkyklioi apo Diavgeia/ypourgeio, StE apo ste; kodiko.gr MONO gia evresi; sto mitroo url forea + megethos + sha256', 'egxeiridio 92; kanones_parametroi.json NOMOTHESIA_MITROO; Giorgos 16/12/2026 14:1x / 14:14'),
    ('127', 'KALYTEROS DROMOS SE XRONO KAI XRIMATA (K-093, egx. 93): se kathe aitima (logismiko, hardware, texniki lysi, roi ergasias) o Claude proteinei prwta ton kalytero dromo se xrono kai xrimata, mesa sta protypa; an to aitima den einai o kalyteros dromos, to leei prin ksekinisei, me kostos se xrono kai xrimata kai twn dyo; times / adeies / ekdoseis apo trexouses episimes piges, oxi apo mnimi; seira: protypa > poiotita > xronos > xrimata > tokens; ISO 9001 6.1 / 7.1, ISO 21502', 'EGKEKRIMENOS (16/12/2026 16:08) - prwti efarmogi: metavasi C4D -> Blender (K-085); ws tote C4D mono me etoimo script DOKIMI / EFARMOGI', 'egxeiridio 93; kanones_parametroi.json KALYTEROS_DROMOS; Giorgos 16/12/2026 16:08'),
    ('128', 'AYTOMATI ROI MONTELOU - ENA KOUMPI (K-094, egx. 94): allagi sto montelo -> eksagwgi -> elegxoi (NOK, IDS, epikalypseis, symfwnia montelou-DWG) -> sygkrisi prin/meta (an allakse kati pou den eprepe: STOP, tipota den dimosieyetai) -> proxeiro neas ekdosis selidas (ola ta kommatia) -> egkrisi Telegram -> aytomato anevasma -> lista diorthwsewn DWG -> aytomati katagrafi; ISO 19650 CDE (elegxos prin apo kathe koinopoiisi), IDS buildingSMART, sxedia apo to montelo; xtizetai sto Blender (Python 3, --background, IfcOpenShell/Bonsai), oxi sto C4D; F1 me ton pilot', 'egxeiridio 94; kanones_parametroi.json ROI_MONTELOU; Giorgos 16/12/2026 17:2x'),
    ('129', 'I NOMOTHESIA APOFASIZEI (K-095, egx. 95): otan i apantisi vgainei apo episimi nomothesia (mitroo, K-092: arthro kai paragrafos) kai einai 100% sigouri (rito keimeno pou kalyptei akrivws tin periptwsi), o Claude tin efarmozei XWRIS erwtisi - kai tis diorthwseis elegxou, oriwn kai sxediwn pou proekyptoun - kai anaferei meta; an xreiazetai ermineia, an oi piges diaferoun i den einai episimes: (*) pros dierevnisi kai protasi; oi diklides menoun (antigrafo, DOKIMI, sygkrisi prin/meta, STOP se apotropo apotelesma); erwtisi mono gia pragmatiki epilogi mesa ston nomo i gia stoixeio pou kserei mono o Giorgos (K-080)', 'egxeiridio 95; kanones_parametroi.json NOMOTHESIA_APOFASIZEI; Giorgos 16/12/2026 17:57'),
    ('130', 'SYMPIESI XRONOU ME PROTYPA (K-096, egx. 96): opou o Claude entopizei xronovora diadikasia (anamones, epanalipseis, xeirokinita vimata, metafores arxeiwn) pou kata ta protypa / tin praktiki twn megalwn ginetai grigorotera kai me idia i kalyteri poiotita, tin proteinei AMESWS xwris na rwtithei: metrisi simera, protypo, kostos stisimatos, kerdos ana fora, kindynos; den diakoptei douleia pou trexei (seira SYMP-nn sti KATASTASH); efarmogi mono me egkrisi (K-080, K-093); diklides menoun', 'EGKEKRIMENOS (16/12/2026 19:2x) - prwtes efarmoges SYMP-01 Blender prwto + keimeno VS Code, SYMP-02 vivliothiki nomothesias, SYMP-03 aytomatismos katagrafis, SYMP-04 asygxroni dimosieysi (anevasma <= 1 min), SYMP-05 elegxos apeytheias ston ypologisti + simeio ekkinisis', 'egxeiridio 96; kanones_parametroi.json SYMPIESI_XRONOU; Giorgos 16/12/2026 19:2x (fwni)'),
]
pgh.NK_PLAN = NK_PLAN
_N = r'''
def nk_plan():
    out = [u'NK_PLAN %d energeies' % len(NK_PLAN)]
    for c, t, s, w in NK_PLAN:
        out.append(u'%s [%s] %s -> %s' % (c, s, t, w))
    return out
def _nk_dir(d):
    import os
    return os.path.join(os.path.dirname(_su(d.GetDocumentPath())), u'_CLAUDE')
def _nk_wbox(objs):
    b = None
    for o in objs:
        if isinstance(o, c4d.PointObject) and o.GetPointCount():
            mg = o.GetMg()
            for q in o.GetAllPoints():
                w = mg * q
                if b is None:
                    b = [w.x, w.x, w.y, w.y, w.z, w.z]
                else:
                    b = [min(b[0], w.x), max(b[1], w.x), min(b[2], w.y), max(b[3], w.y), min(b[4], w.z), max(b[5], w.z)]
    return b
def _nk_path(o):
    r = []
    while o:
        r.append(_su(o.GetName()))
        o = o.GetUp()
    r.reverse()
    return u'/'.join(r)
def _nk_desc(o):
    res = []
    c = o.GetDown()
    while c:
        res.append(c)
        res.extend(_nk_desc(c))
        c = c.GetNext()
    return res
def _nk_hidden(o):
    x = o
    while x is not None:
        if x[c4d.ID_BASEOBJECT_VISIBILITY_RENDER] == 1:
            return True
        x = x.GetUp()
    return False
def _nk_latin(n):
    import re
    s = n
    for a in NK_SETTINGS['ALLOWED_LATIN']:
        s = s.replace(a, u'')
    return re.search(u'[A-Za-z]', s) is not None
def nk_elegxos():
    import os, re, time
    d = c4d.documents.GetActiveDocument()
    A = _sall(d)
    out = []
    det = []
    out.append(u'ELEGKTIS %s | %s | antikeimena %d' % (time.strftime('%Y-%m-%d %H:%M'), _su(d.GetDocumentName()), len(A)))
    lat = [o for o in A if _nk_latin(_su(o.GetName()))]
    mlat = [m_ for m_ in d.GetMaterials() if _nk_latin(_su(m_.GetName()))]
    out.append(u'1 LATINIKA onomata: antikeimena %d, ylika %d' % (len(lat), len(mlat)))
    det.extend([u'  latiniko: ' + _nk_path(o) for o in lat[:200]] + [u'  latiniko yliko: ' + _su(x.GetName()) for x in mlat])
    try:
        out.append(u'2 ' + yl_hidden_tags(apply=False)[0])
    except Exception:
        out.append(u'2 KRYFES ETIKETES: (den fortwthike to ylika.py)')
    dup = 0
    for o in A:
        tg = [t for t in o.GetTags() if t.CheckType(c4d.Ttexture)]
        if len(tg) < 2:
            continue
        sigs = []
        for t in tg:
            mt = t[c4d.TEXTURETAG_MATERIAL]
            ml = t.GetMl()
            sigs.append((_su(mt.GetName()) if mt else u'-', _su(t[c4d.TEXTURETAG_RESTRICTION] or ''), t[c4d.TEXTURETAG_PROJECTION], round(t[c4d.TEXTURETAG_LENGTHX], 4), round(t[c4d.TEXTURETAG_LENGTHY], 4), round(ml.off.x, 3), round(ml.off.y, 3), round(ml.off.z, 3)))
        if len(set(sigs)) < len(sigs):
            dup += 1
            if dup <= 30:
                det.append(u'  diples idies etiketes: ' + _nk_path(o))
    out.append(u'3 ANTIKEIMENA ME IDIES DIPLES ETIKETES: %d' % dup)
    al = []
    for m_ in d.GetMaterials():
        try:
            if m_.CheckType(c4d.Mmaterial) and m_[c4d.MATERIAL_USE_ALPHA]:
                al.append(_su(m_.GetName()) + (u' (xwris yfi)' if m_[c4d.MATERIAL_ALPHA_SHADER] is None else u''))
        except Exception:
            pass
    out.append(u'4 YLIKA ME ALPHA: %d %s' % (len(al), u', '.join(al)))
    try:
        out.append(u'5 ' + yl_unused(apply=False)[0])
    except Exception:
        out.append(u'5 AXRISIMOPOIITA: (den fortwthike to ylika.py)')
    nol = [o for o in A if isinstance(o, c4d.PolygonObject) and o.GetLayerObject(d) is None and not _nk_hidden(o)]
    out.append(u'6 ORATA ANTIKEIMENA XWRIS LAYER: %d' % len(nol))
    det.extend([u'  xwris layer: ' + _nk_path(o) for o in nol[:100]])
    try:
        ids = {}
        miss = 0
        for o in A:
            i = syn_getid(o)
            if not i:
                miss += 1
            else:
                ids[i] = ids.get(i, 0) + 1
        out.append(u'7 KWDIKOI PGH_ID: xwris %d, diploi %d' % (miss, len([k for k in ids if ids[k] > 1])))
    except Exception:
        out.append(u'7 KWDIKOI: (den fortwthike to synafeia.py)')
    hid = [o for o in A if o[c4d.ID_BASEOBJECT_VISIBILITY_RENDER] == 1 and (o.GetUp() is None or not _nk_hidden(o.GetUp()))]
    out.append(u'8 KRYFA (render off): %d %s' % (len(hid), u', '.join([_su(o.GetName()) for o in hid[:12]])))
    TEL = _sg('TELARO')
    EPN = _sg('EPISTROFH_')
    MARM = _sg('LIQ_MARMARO_KABALAS')  # 15/12/2026: koini vivliothiki ylikwn (K-077 ekd. 3)
    wins = []
    for o in A:
        c = o.GetDown()
        ok = False
        while c:
            if _su(c.GetName()) == TEL:
                ok = True
            c = c.GetNext()
        if ok and not _nk_hidden(o):
            wins.append(o)
    polys = [o for o in A if isinstance(o, c4d.PolygonObject) and o.GetPointCount() and not _nk_hidden(o)]
    def mats(o):
        return [_su(t[c4d.TEXTURETAG_MATERIAL].GetName()) for t in o.GetTags() if t.CheckType(c4d.Ttexture) and t[c4d.TEXTURETAG_MATERIAL]]
    RC = {}
    def _rkey(o):
        # to monopati den einai monadiko (idia onomata) -> kleidi me PGH_ID h thesi
        try:
            i = syn_getid(o)
        except Exception:
            i = None
        if not i:
            v = o.GetMg().off
            i = u'%.2f_%.2f_%.2f_%d' % (v.x, v.y, v.z, o.GetPointCount())
        return _nk_path(o) + u'#' + i
    def hit(P0, dv, cand):
        best = None
        for o in cand:
            try:
                k = _rkey(o)
                rc = RC.get(k)
                if rc is None:
                    rc = c4d.utils.GeRayCollider()
                    rc.Init(o, True)
                    RC[k] = rc
                im = ~o.GetMg()
                if rc.Intersect(im * P0, (im.MulV(dv)).GetNormalized(), 400.0, False):
                    dd = min([rc.GetIntersection(i)['distance'] for i in range(rc.GetIntersectionCount())])
                    if best is None or dd < best[0]:
                        best = (dd, _su(o.GetName()))
            except Exception:
                pass
        return best
    KS = NK_SETTINGS['ELEGXOS_KENA']
    bad = []
    for w in wins:
        ds = _nk_desc(w)
        mine = set([_rkey(x) for x in [w] + ds])
        fr = [x for x in ds if _su(x.GetName()) == TEL][0]
        fb = _nk_wbox([fr])
        ext = [fb[1] - fb[0], fb[3] - fb[2], fb[5] - fb[4]]
        da = 0 if ext[0] < ext[2] else 2
        wa = 2 if da == 0 else 0
        ctr = c4d.Vector((fb[0] + fb[1]) / 2, (fb[2] + fb[3]) / 2, (fb[4] + fb[5]) / 2)
        cand = []
        for o in polys:
            cc = o.GetMg() * o.GetMp()
            r = o.GetRad()
            if (cc - ctr).GetLength() < max(r.x, r.y, r.z) + 300 and _rkey(o) not in mine and MARM not in mats(o):
                cand.append(o)
        candM = [o for o in cand if not _su(o.GetName()).startswith(EPN)]
        res = []
        for lab, dv, half in ((u'pareia_a', -1.0, ext[wa] / 2), (u'pareia_b', 1.0, ext[wa] / 2), (u'kato', -1.0, ext[1] / 2)):
            v = [0.0, 0.0, 0.0]
            if lab == u'kato':
                v[1] = dv
            else:
                v[wa] = dv
            D = c4d.Vector(v[0], v[1], v[2])
            hA = hit(ctr, D, cand)
            hM = hit(ctr, D, candM)
            gap = (hM[0] - half) if hM else None
            lim = KS['KATO_MIN'] if lab == u'kato' else KS['PAREIA_MIN']
            if hA and hA[1].startswith(EPN) and hA[0] - half < 0.5:
                continue
            if gap is not None and gap < lim:
                res.append(u'%s akoumpa (keno %.1f, %s)' % (lab, gap, hM[1]))
            elif gap is not None and lab != u'kato':
                res.append(u'%s keno %.1f xwris monwsi' % (lab, gap))
        if res:
            bad.append(u'%s: %s' % (_nk_path(w), u'; '.join(res)))
    out.append(u'9 KOUFWMATA %d, me provlima lampa: %d' % (len(wins), len(bad)))
    det.extend([u'  ' + x for x in bad])
    # 10 (mathima Kolokytha): aplopoiimena mple parathyra pou menoun orata
    MPL = _sg('PARAQYRO_')
    mple = [w for w in wins if _su(w.GetName()).startswith(MPL)]
    out.append(u'10 MPLE APLOPOIIMENA PARATHYRA ORATA: %d %s' % (len(mple), u', '.join([_su(w.GetName()) for w in mple[:12]])))
    # 11 (mathima Kolokytha): diples marmaropodies stin idia pleyra tou idiou koufwmatos
    marbs = []
    for o in polys:
        if MARM in mats(o):
            b = _nk_wbox([o])
            if b:
                marbs.append((o, [(b[0] + b[1]) / 2, (b[2] + b[3]) / 2, (b[4] + b[5]) / 2]))
    dm = []
    for w in wins:
        fr = [x for x in _nk_desc(w) if _su(x.GetName()) == TEL][0]
        fb = _nk_wbox([fr])
        ext = [fb[1] - fb[0], fb[3] - fb[2], fb[5] - fb[4]]
        da = 0 if ext[0] < ext[2] else 2
        wa = 2 if da == 0 else 0
        fc = (fb[2 * da] + fb[2 * da + 1]) / 2
        side = {-1: [], 1: []}
        for o, c in marbs:
            if fb[2 * wa] - 15 <= c[wa] <= fb[2 * wa + 1] + 15 and fb[2] - 15 <= c[1] <= fb[2] + 5 and fb[2 * da] - 45 <= c[da] <= fb[2 * da + 1] + 45:
                side[1 if c[da] > fc else -1].append(_su(o.GetName()))
        for k in (-1, 1):
            if len(side[k]) > 1:
                dm.append(u'%s: %s' % (_nk_path(w), u', '.join(side[k])))
    out.append(u'11 DIPLES MARMAROPODIES (idia pleyra): %d' % len(dm))
    det.extend([u'  diples podies: ' + x for x in dm])
    txt = u'\n'.join(out + [u''] + [u'LEPTOMEREIES:'] + det)
    try:
        f = open(os.path.join(_nk_dir(d), u'elegxos_%s.txt' % time.strftime('%Y-%m-%d')), 'wb')
        f.write(txt.encode('utf-8'))
        f.close()
        out.append(u'arxeio: _CLAUDE\\elegxos_%s.txt' % time.strftime('%Y-%m-%d'))
    except Exception:
        out.append(u'(den grafike to arxeio)')
    return out
def nk_shmeiwma(sxolio=u''):
    import os, time
    d = c4d.documents.GetActiveDocument()
    A = _sall(d)
    npol = sum([o.GetPolygonCount() for o in A if isinstance(o, c4d.PolygonObject)])
    lays = 0
    try:
        L = d.GetLayerObjectRoot().GetDown()
        while L:
            lays += 1
            L = L.GetNext()
    except Exception:
        pass
    hid = [o for o in A if o[c4d.ID_BASEOBJECT_VISIBILITY_RENDER] == 1 and (o.GetUp() is None or not _nk_hidden(o.GetUp()))]
    mark = globals().get('NK_LOG_MARK', 0)
    new = LOG[mark:]
    globals()['NK_LOG_MARK'] = len(LOG)
    lines = [u'', u'### %s | %s' % (time.strftime('%Y-%m-%d %H:%M'), _su(d.GetDocumentName())),
             u'- antikeimena %d, polygwna %d, ylika %d, layers %d, kryfa %d' % (len(A), npol, len(d.GetMaterials()), lays, len(hid)),
             u'- allages (pgh.LOG apo to proigoumeno simeiwma, mia grammi = mia anairesi, Ctrl+Z apo to teleytaio):']
    for e in new:
        lines.append(u'  - ' + (e if isinstance(e, unicode) else repr(e)))
    if sxolio:
        lines.append(u'- sxolio: ' + (sxolio if isinstance(sxolio, unicode) else sxolio.decode('utf-8', 'replace')))
    lines.append(u'- YPENTHYMISI: Ctrl+S apo ton Giorgo.')
    try:
        f = open(os.path.join(_nk_dir(d), u'shmeiwmata_syneddrion.md'), 'ab')
        f.write(u'\n'.join(lines).encode('utf-8') + '\n')
        f.close()
        lines.append(u'(grafike sto _CLAUDE\\shmeiwmata_syneddrion.md)')
    except Exception:
        lines.append(u'(den grafike to arxeio)')
    return lines
'''
exec _N in pgh.__dict__
