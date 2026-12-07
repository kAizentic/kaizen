#!/usr/bin/env node
// volatile-claims.mjs - PostToolUse(Read) hook, wired globally.
//
// Check-on-read for claims that can go stale. A vault page marks a changeable claim
// inline, at the end of the claim's line:
//
//   <!-- volatile class=vendor checked=2026-09-21 shelf=30d oracle=https://... -->
//
//   class   vendor | situation | measure | judgment
//   checked YYYY-MM-DD the claim was last confirmed against its oracle
//   shelf   Nd, or "none" (never goes stale by age - judgments)
//   oracle  a URL, a command in backticks-free form, or "ask" (only the operator can settle it)
//
// When a Read touches a vault page carrying a marker past its shelf life, this hook
// injects the stale claims plus the check protocol. It never edits anything.
// The trigger is the READ because the harm is read-time: a stale claim does damage
// when it is pulled into a decision, not when it sits on disk
// (*admission gate beats retirement audit*, 2026-09-21).
//
// Output is ASCII-only (Windows console capture). Fails loud on malformed markers:
// a marker that cannot be parsed is reported, never silently treated as fresh.

import { readFileSync } from 'node:fs';

const VAULT = '<VAULT_ROOT>/';
const MARKER = /<!--\s*volatile\b([^>]*?)-->/g;
const CLASSES = new Set(['vendor', 'situation', 'measure', 'judgment']);

const PROTOCOL = [
  'Protocol: re-check a stale claim ONLY if it is about to drive a decision, recommendation, or deliverable;',
  'if you merely mention it, say it is stale and when it was last checked. Route by class:',
  '- vendor: fetch the named oracle model-free (defuddle parse <url> -m, then grep for the verbatim sentence).',
  '  If there is no oracle, or the oracle no longer contains the claim, SEARCH THE WEB for the PRIMARY source',
  '  (official docs / pricing / changelog). Never settle it from the vault, a summary, or a subagent that can read',
  '  the vault. If the primary is unreachable, report "unreachable" - do not substitute a secondary source.',
  '- situation: ask the operator. The web cannot settle his funding, clients, deal status, or priorities.',
  '- measure: re-run the named command against the live system.',
  '- judgment: no age expiry; red-team only when it is about to block or veto something.',
  'Report each check as: claim as written / evidence (verbatim quote + source + fetch date) / what changes.',
  'Then update the marker (checked=, and oracle= if it moved). If the claim changed, add a dated correction',
  'next to it - never silently overwrite the old value.',
].join('\n');

export function normPath(p) {
  return String(p || '').replace(/\\/g, '/').toLowerCase();
}

export function parseMarkers(text) {
  const out = [];
  const lines = text.split(/\r?\n/);
  lines.forEach((line, i) => {
    for (const m of line.matchAll(MARKER)) {
      const fields = {};
      for (const kv of m[1].trim().split(/\s+/)) {
        const eq = kv.indexOf('=');
        if (eq > 0) fields[kv.slice(0, eq)] = kv.slice(eq + 1);
      }
      const clean = (s) => s.replace(/<!--.*?-->/g, '').replace(/[*_`>|]/g, '').replace(/\s+/g, ' ').trim();
      let claim = clean(line.slice(0, m.index));
      // A claim wrapped across lines leaves a stub before the marker; pull in the line above.
      // Never across a heading or blank line - those end the paragraph the claim lives in.
      if (claim.length < 60 && i > 0 && !/^\s*(#|$)/.test(lines[i - 1])) claim = clean(lines[i - 1] + ' ' + claim);
      out.push({ line: i + 1, fields, claim: claim.length > 140 ? claim.slice(0, 137) + '...' : claim });
    }
  });
  return out;
}

function dayNumber(ymd) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(ymd || '');
  if (!m) return null;
  return Date.UTC(+m[1], +m[2] - 1, +m[3]) / 86400000;
}

export function assess(marker, todayYmd) {
  const { fields } = marker;
  const problems = [];
  if (!CLASSES.has(fields.class)) problems.push(`class="${fields.class ?? ''}"`);
  const checked = dayNumber(fields.checked);
  if (checked === null) problems.push(`checked="${fields.checked ?? ''}"`);
  const shelfRaw = fields.shelf ?? '';
  const shelf = shelfRaw === 'none' ? Infinity : (/^(\d+)d$/.exec(shelfRaw) ? +/^(\d+)d$/.exec(shelfRaw)[1] : null);
  if (shelf === null) problems.push(`shelf="${shelfRaw}"`);
  if (problems.length) return { status: 'malformed', problems };
  const age = dayNumber(todayYmd) - checked;
  if (age < 0) return { status: 'malformed', problems: [`checked=${fields.checked} is in the future`] };
  return { status: age > shelf ? 'stale' : 'fresh', age, shelf };
}

export function localYmd(d = new Date()) {
  const p = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

export function buildNotice(filePath, text, todayYmd) {
  const rel = normPath(filePath).slice(VAULT.length);
  const markers = parseMarkers(text);
  const stale = [];
  const malformed = [];
  for (const mk of markers) {
    const a = assess(mk, todayYmd);
    if (a.status === 'stale') stale.push({ mk, a });
    else if (a.status === 'malformed') malformed.push({ mk, a });
  }
  if (!stale.length && !malformed.length) return null;

  const out = [`VOLATILE CLAIMS in ${rel} (today ${todayYmd}; ${markers.length} marked, ${stale.length} past shelf life` +
    (malformed.length ? `, ${malformed.length} malformed` : '') + '):'];
  for (const { mk, a } of stale) {
    const f = mk.fields;
    out.push(`- L${mk.line} [${f.class}, checked ${f.checked}, ${a.age}d old > ${a.shelf}d shelf, oracle: ${f.oracle || 'none recorded'}] "${mk.claim}"`);
  }
  for (const { mk, a } of malformed) {
    out.push(`- L${mk.line} MALFORMED marker (${a.problems.join(', ')}) - treat the claim as unverified and fix the marker.`);
  }
  out.push(PROTOCOL);
  return out.join('\n');
}

async function main() {
  let raw = '';
  for await (const chunk of process.stdin) raw += chunk;
  let payload;
  try { payload = JSON.parse(raw); } catch { return; }
  if (payload.tool_name !== 'Read') return;
  const filePath = payload.tool_input?.file_path;
  const np = normPath(filePath);
  if (!np.startsWith(VAULT) || !np.endsWith('.md')) return;

  let text;
  try { text = readFileSync(filePath, 'utf8'); } catch { return; }
  if (!text.includes('volatile')) return;

  const notice = buildNotice(filePath, text, localYmd());
  if (!notice) return;
  // \u-escape non-ASCII so the captured stdout stays ASCII; the JSON still decodes to the real text.
  process.stdout.write(JSON.stringify({
    hookSpecificOutput: { hookEventName: 'PostToolUse', additionalContext: notice },
  }).replace(/[\u007f-￿]/g, (c) => '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0')));
}

if (normPath(process.argv[1]).endsWith('volatile-claims.mjs')) {
  main().catch(() => { /* a broken hook must never block a Read */ });
}
