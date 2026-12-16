// Κοινά της έγκρισης PR μέσω Telegram (ΡΟΗ-01): κουμπιά, σύνοψη ελέγχων, κλήση του Telegram Bot API.
// Τα χρησιμοποιούν το telegram_pr_minima.mjs (GitHub Actions) και το egkriseis_telegram.mjs (υπολογιστής γραφείου).

export const REPO = 'YorgosPag/pagonis-elegxoi';
/** Τα repositories που εξυπηρετεί το bot, με τον κωδικό τους μέσα στο κουμπί. '' = pagonis-elegxoi (και τα παλιά
 *  κουμπιά, χωρίς κωδικό). ΜΟΝΟ αυτά: κουμπί με άγνωστο κωδικό απορρίπτεται. Νέο repository = νέα γραμμή εδώ (με PR). */
export const APOTHETIRIA = Object.freeze({ '': REPO, b: 'YorgosPag/pagonis-bim' });

/** Ο κωδικός ενός repository για το κουμπί· άγνωστο repository = σφάλμα (ποτέ κουμπί που δεν θα αναγνωριστεί). */
export function kodikosRepo(repo) {
  const kod = Object.keys(APOTHETIRIA).find(k => APOTHETIRIA[k] === repo);
  if (kod === undefined) throw new Error(`άγνωστο repository για εγκρίσεις: ${repo}`);
  return kod;
}
/** Το όνομα της εργασίας του telegram-egkrisi.yml: δεν μετρά στους ελέγχους (δεν κρίνει τον κώδικα). */
export const ERGASIA_TELEGRAM = 'eidopoiisi-telegram';
export const ETIKETES = { anamoni: 'anamoni-egkrisis', egkrithike: 'egkrithike', aporrifthike: 'aporrifthike' };

/** callback_data του κουμπιού: «e» (εγκρίνω) ή «a» (απορρίπτω), [κωδικός repository,] αριθμός PR και η έκδοση (sha)
 *  που είδε ο Γιώργος. Χωρίς κωδικό = pagonis-elegxoi, ώστε τα κουμπιά που έχουν ήδη σταλεί να ισχύουν. */
export const koumpi = (praxi, n, sha, kod = '') => (kod ? `${praxi}:${kod}:${n}:${sha}` : `${praxi}:${n}:${sha}`);

export function diavaseKoumpi(data) {
  const m = /^([ea]):(?:([a-z]):)?(\d{1,7}):([0-9a-f]{40})$/.exec(String(data || ''));
  if (!m) return null;
  const kod = m[2] || '';
  if (!Object.hasOwn(APOTHETIRIA, kod)) return null;
  return { praxi: m[1], n: Number(m[3]), sha: m[4], kod, repo: APOTHETIRIA[kod] };
}

/** «#7» για το pagonis-elegxoi, «#7 (pagonis-bim)» για τα άλλα. */
export const onomaPR = ({ n, kod = '' }) => (kod ? `#${n} (${APOTHETIRIA[kod].split('/')[1]})` : `#${n}`);

export const pliktrologio = (n, sha, kod = '') => ({
  inline_keyboard: [[
    { text: '✅ Εγκρίνω', callback_data: koumpi('e', n, sha, kod) },
    { text: '❌ Απορρίπτω', callback_data: koumpi('a', n, sha, kod) },
  ]],
});

const OK = new Set(['success', 'skipped', 'neutral']);

/** Σύνοψη ελέγχων από check-runs του REST ({name,status,conclusion}) ή statusCheckRollup του gh
 *  (CheckRun {name,status,conclusion} / StatusContext {context,state}).
 *  katastasi: prasino | kokkino | trexei | kanenas */
export function synopsiElegxon(elegxoi, exaireseis = [ERGASIA_TELEGRAM]) {
  const xs = (elegxoi || [])
    .map(c => {
      const onoma = c.name || c.context || '?';
      if (c.state != null && c.status == null) {        // StatusContext
        const s = String(c.state).toLowerCase();
        return { onoma, telos: s !== 'pending' && s !== 'expected', ok: s === 'success' };
      }
      const telos = String(c.status || '').toLowerCase() === 'completed';
      return { onoma, telos, ok: telos && OK.has(String(c.conclusion || '').toLowerCase()) };
    })
    .filter(c => !exaireseis.includes(c.onoma));
  const kokkina = xs.filter(c => c.telos && !c.ok).map(c => c.onoma);
  const trexoun = xs.filter(c => !c.telos).map(c => c.onoma);
  const katastasi = !xs.length ? 'kanenas' : kokkina.length ? 'kokkino' : trexoun.length ? 'trexei' : 'prasino';
  return { katastasi, n: xs.length, kokkina, trexoun };
}

export function keimenoElegxon(s) {
  if (s.katastasi === 'prasino') return `✅ όλοι πράσινοι (${s.n})`;
  if (s.katastasi === 'kokkino') return `❌ δεν πέρασαν: ${s.kokkina.join(', ')}`;
  if (s.katastasi === 'trexei') return `⏳ τρέχουν ακόμη: ${s.trexoun.join(', ')}`;
  return '⚠️ δεν βρέθηκαν έλεγχοι';
}

export const html = s => String(s ?? '').replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');

/** Πελάτης του Telegram Bot API. vasi = άλλη διεύθυνση μόνο για δοκιμές (ψεύτικο API). Το κλειδί δεν μπαίνει ποτέ σε μήνυμα σφάλματος. */
export function telegram(kleidi, vasi = 'https://api.telegram.org') {
  return async (methodos, soma = {}) => {
    let r;
    try {
      r = await fetch(`${vasi}/bot${kleidi}/${methodos}`, {
        method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(soma),
      });
    } catch (e) { throw new Error(`Telegram ${methodos}: δεν απάντησε (${e.cause?.code || e.message})`); }
    const j = await r.json().catch(() => ({}));
    if (!j.ok) throw new Error(`Telegram ${methodos}: ${j.description || `HTTP ${r.status}`}`);
    return j.result;
  };
}

export const ora = (d = new Date()) => d.toLocaleString('el-GR', { timeZone: 'Europe/Athens', dateStyle: 'short', timeStyle: 'short' });
