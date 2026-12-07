# 0020 — Fix claims are pre-registered; whether a fix held is derived

- Status: **accepted — implemented (first slice), 2026-09-25.**
- Date: 2026-09-25
- Scope: any change made to correct an instrument, rule, or hook; `open-findings.mjs`; blocking hooks.

## Context

On 2026-09-25 `shell-edit-guard` blocked a legitimate write to `"$TEMP/vc.json"`: the guard reads
the command before the shell expands variables, so the literal `$TEMP` never matched its
temp-folder exemption. The fix was one regex line. Two gaps surfaced around it, both general:

1. **The false positive could only be noticed by the model mid-session.** The guard logged nothing,
   so no later process could ever find it. Every blocking hook here has the same property.
2. **Nothing would ever say whether the fix held.** A fix is a prediction ("this stops happening"),
   and this vault had no place where that prediction was written down or later checked. A fix that
   silently stopped working was indistinguishable from one that worked.

The first proposal was a shared event log every instrument appends to. **That is rejected by
existing doctrine**: `open-findings.mjs` already considered and refused a shared `findings.jsonl`,
because a shared append target needs every instrument changed and then drifts
(*observer board derived from artifacts*,
*coverage defined by construction not enumeration*). This ADR is built to fit it.

## Decision

1. **Each instrument writes its own artifact.** No shared findings file. First adopter:
   `shell-edit-guard` now appends every deny to
   `agent-os/telemetry/shell-edit-guard-denials.jsonl` (`ts, session, rule, target, cwd, command`).
   Its fixture suite redirects the log via `SHELL_EDIT_GUARD_LOG` so tests never write the vault.
2. **A fix ships with a pre-registered claim.** One line appended to
   `agent-os/telemetry/fix-claims.jsonl`: what changed, which artifact to watch, a `match`
   (field + regex) whose appearance means the fix FAILED, and a `watch_days` window. This is the
   one new piece of state, and it is legitimate state: a prediction made at fix time cannot be
   derived later from anything.
3. **The verdict is derived, never stored.** `library/scripts/fix-claims.mjs` judges each claim
   against the watched artifact: `failed` · `watching` · `held` · `unverifiable` · `malformed`.
   `open-findings.mjs` (already in the nightly sweep tail) reads it: **a failed fix is tier 1 by
   construction**, and an `unverifiable` claim is a row, because a clean reading from an instrument
   that never wrote anything is not evidence (*empty set passes every check*).
4. **Authority is set by direction.** Tightening a check, adding a fixture, or refreshing a
   verification date may be applied automatically. **Loosening a guard, deleting a rule, or raising
   the authority of a stored pattern needs the operator's approval**: a system that widens its own
   guards whenever they cause friction will eventually switch them off, each step looking justified.
   Same line as ADR 0009 (a machine check can contradict, never confer) and the unattended
   skill-write guard.

## Considered options

- **One shared event log** for all instruments. Rejected: contradicts the derive-don't-ledger
  doctrine above, for the reason that doctrine was written.
- **A full testing layer** that defines system-level improvement and orchestrates every test type.
  **Deferred, not abandoned.** Priced on 2026-09-25 with *price the measurement before building it*:
  the decisions it would inform are mostly reversible; the operator's in-session correction is the
  strongest cheap check (4 of 9 recorded overturns); the correction rate (~0.16 per attended
  session) is too sparse to measure improvement against; and system-level attribution is refuted
  on this corpus (*attribution fails under redundancy*). It is the ADR 0011–0017
  apparatus again. **Re-open when any of:** the operator stops being the operator (partners, clients, or
  unattended routines run the system without him in the loop, removing the cheap check); fix
  claims show silent failures at a real rate (more than ~2 per month); an outward-facing failure
  traces to an unverified change.

## Consequences

- **Measured at build time.** Guard suite 51/51, including an exact assertion that logged rows
  equal denies. `fix-claims.test.mjs` 6/6, including `unverifiable`-never-`held`. The board reads
  both new sources `ok`. A planted matching denial surfaced as a **tier-1 overdue `FIX FAILED` row**
  and was removed without disturbing real rows. The guard's first real logged deny arrived from a
  concurrent session within minutes of wiring (a heredoc onto `brief.md`), a true positive that
  correctly did not trip the claim.
- **Not yet covered.** The other blocking hooks (`herestring-guard`, the narrow-width gate, the
  unattended skill-write guard) do not log denies yet. Writing a claim when a fix ships is a
  convention, not enforced; if claims stop being written, this board goes quiet without anything
  saying so. That is the first thing to check if fix-claims is ever cited as evidence that fixes hold.
- The block-review row on the board is one rolling 14-day row, not one per block, because most
  blocks are correct.
