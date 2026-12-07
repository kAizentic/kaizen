// node --test volatile-claims.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { parseMarkers, assess, buildNotice } from './volatile-claims.mjs';

const VAULT_FILE = '<VAULT_ROOT>\\knowledge\\areas\\work.md';
const mk = (attrs) => `Some claim here. <!-- volatile ${attrs} -->`;

test('stale vendor claim fires with line, age and oracle', () => {
  const text = ['# Page', mk('class=vendor checked=2026-08-01 shelf=30d oracle=https://example.com/doc')].join('\n');
  const n = buildNotice(VAULT_FILE, text, '2026-09-25');
  assert.match(n, /L2 \[vendor, checked 2026-08-01, 55d old > 30d shelf, oracle: https:\/\/example.com\/doc\]/);
  assert.match(n, /"Some claim here\."/);
  assert.match(n, /SEARCH THE WEB for the PRIMARY source/);
});

test('fresh claim stays silent (the silent branch is asserted, not assumed)', () => {
  const text = mk('class=vendor checked=2026-09-21 shelf=30d oracle=https://example.com');
  assert.equal(buildNotice(VAULT_FILE, text, '2026-09-25'), null);
});

test('exactly at shelf life is still fresh; one day past is stale', () => {
  const m = parseMarkers(mk('class=situation checked=2026-09-18 shelf=7d oracle=ask'))[0];
  assert.equal(assess(m, '2026-09-25').status, 'fresh');
  assert.equal(assess(m, '2026-09-26').status, 'stale');
});

test('judgment with shelf=none never goes stale by age', () => {
  const m = parseMarkers(mk('class=judgment checked=2020-01-01 shelf=none'))[0];
  assert.equal(assess(m, '2026-09-25').status, 'fresh');
});

test('malformed marker is reported loudly, never treated as fresh', () => {
  for (const attrs of ['class=vendor checked=soon shelf=30d', 'class=vibes checked=2026-09-01 shelf=30d', 'class=vendor checked=2026-09-01 shelf=monthly', 'class=vendor checked=2027-01-01 shelf=30d']) {
    const n = buildNotice(VAULT_FILE, mk(attrs), '2026-09-25');
    assert.ok(n && /MALFORMED/.test(n), `expected MALFORMED for: ${attrs}`);
  }
});

test('a page with no markers produces nothing', () => {
  assert.equal(buildNotice(VAULT_FILE, '# Plain page\nNo markers.', '2026-09-25'), null);
});
