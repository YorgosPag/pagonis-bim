#!/usr/bin/env node
// ΡΟΗ-05 (pagonis-elegxoi#71): γέφυρα των hooks της λωρίδας Α προς τα scripts του pagonis-elegxoi.
// Χρήση (στο .claude/settings.json): node "$CLAUDE_PROJECT_DIR/scripts/elegxoi_hook.mjs" <script> [ορίσματα…]
// Βρίσκει το pagonis-elegxoi χωρίς απόλυτη διαδρομή, και μέσα σε git worktree:
//   1. μεταβλητή PAGONIS_ELEGXOI (αν υπάρχει)·
//   2. αλλιώς αδέλφιο του ΚΥΡΙΟΥ checkout (γονέας του `git rev-parse --git-common-dir`).
// Αν δεν το βρει, γράφει καθαρό μήνυμα στο stderr και βγαίνει με 1 (μη σιωπηλή αποτυχία· το hook δεν μπλοκάρει).
import { spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const ONOMA = 'pagonis-elegxoi';

/** Η ρίζα του κύριου checkout: ο γονέας του κοινού .git (ίδιος για κάθε worktree). */
export function rizaKyriouCheckout(apo) {
  const r = spawnSync('git', ['rev-parse', '--path-format=absolute', '--git-common-dir'],
    { cwd: apo, encoding: 'utf8', windowsHide: true });
  if (r.status !== 0 || !r.stdout.trim()) return null;
  return dirname(resolve(r.stdout.trim()));
}

/** Πού είναι το pagonis-elegxoi· null αν δεν βρεθεί. */
export function vresElegxoi({ env = process.env, apo = process.cwd() } = {}) {
  const kati = s => s && existsSync(join(s, 'scripts'));
  if (env.PAGONIS_ELEGXOI) return kati(env.PAGONIS_ELEGXOI) ? resolve(env.PAGONIS_ELEGXOI) : null;
  const riza = rizaKyriouCheckout(apo);
  if (!riza) return null;
  const adelfi = join(dirname(riza), ONOMA);
  return kati(adelfi) ? adelfi : null;
}

function main(argv) {
  const [script, ...orismata] = argv;
  if (!/^[a-z0-9_]+$/i.test(script || '')) {
    process.stderr.write(`elegxoi_hook: άκυρο όνομα script «${script ?? ''}» (μόνο γράμματα, ψηφία, _).\n`);
    return 1;
  }
  const apo = process.env.CLAUDE_PROJECT_DIR || dirname(dirname(fileURLToPath(import.meta.url)));
  const elegxoi = vresElegxoi({ apo });
  if (!elegxoi) {
    process.stderr.write(`elegxoi_hook: δεν βρέθηκε το ${ONOMA} (ούτε PAGONIS_ELEGXOI ούτε αδέλφιο του κύριου checkout του ${apo}). ` +
      `Ο φρουρός / τα hooks της λωρίδας ΔΕΝ έτρεξαν για «${script}».\n`);
    return 1;
  }
  const arxeio = join(elegxoi, 'scripts', `${script}.mjs`);
  if (!existsSync(arxeio)) {
    process.stderr.write(`elegxoi_hook: λείπει το ${arxeio}.\n`);
    return 1;
  }
  const r = spawnSync(process.execPath, [arxeio, ...orismata], { stdio: 'inherit', windowsHide: true });
  if (r.error) { process.stderr.write(`elegxoi_hook: ${r.error.message}\n`); return 1; }
  return r.status ?? 1;
}

const kyrio = resolve(process.argv[1] || '').toLowerCase() === fileURLToPath(import.meta.url).toLowerCase();
if (kyrio) process.exitCode = main(process.argv.slice(2));
