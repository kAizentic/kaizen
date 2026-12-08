---
id: project-digest
name: project-digest
provenance: authored
slug: project-digest
description: Distill what the operator is building in Desktop\Projects into the Second Brain. Use when the user says "digest my projects", "update the projects hub", "sync my projects to the vault", "what am I building", "refresh project state", or otherwise wants the vault's project awareness brought current. Reads each active project's decision docs (CLAUDE.md / AGENT.md / AGENTS.md / README / specs) and recent git history, distills the load-bearing decisions and status, and updates the projects hub page — it never mirrors code into the vault. Pairs with distill (sweep) and capture (per-session) as the projects→vault push side of the SOP loop.
version: 1.0.0
category: Automation
status: active
hitl_gate: confirm
unattended: allowed
tags: [projects, digest, sync, second-brain]
inputs:
  - active project decision docs + git history
outputs:
  - updated projects hub page in the vault
tools: [Read, Write, Bash, Glob]
triggers:
  - digest my projects
  - update the projects hub
  - sync my projects
  - what am I building
dependencies: []
composes_with: [capture, distill, apply-insights]
owner: the operator
last_updated: 2026-06-28
---

# Project Digest — Projects → Vault (distilled)

Bring the vault's awareness of active work current by distilling `Desktop\Projects` into `*projects*`. This is the *push* side of the retrieval loop (the MCP connector is the *pull* side). **Distill, never mirror:** capture purpose, load-bearing decisions/invariants, and status — never copy code or dump file trees.

## Source of truth
- Workspace: `~\Desktop\Projects` (multi-project; not one repo; Windows/PowerShell).
- Per project, in priority order: `CLAUDE.md` → `AGENT.md`/`AGENTS.md` → `README.md` → `docs/` and `*-spec.md` → recent `git log` (git repos only). The top-level `Desktop\Projects\CLAUDE.md` is the project index — read it first.
- Skip `_archive/` and any project flagged archived.

## What to extract (per project)
1. **What it is** — one line: purpose + stack.
2. **Load-bearing decisions / invariants** — the rules that constrain the build (architecture contracts, "never do X", canonical-copy rules, scope ceilings). These are the durable signal; prioritize them.
3. **Status** — active / prototype / planning / paused.
4. **Pointers** — repo URL (if git), the authoritative local guide.
5. **Connects-to** — wikilink each decision to the vault insight it echoes (e.g. an evidence-gating rule → *operating principles*; a UI-motion decision → *howto interactive hero banner*; a skill-built artifact → its `*...*` card). This cross-linking is the point — it's what makes captured insight and active work one graph.

## Procedure
1. Read `Desktop\Projects\CLAUDE.md` for the current project roster.
2. For each active project, read its decision docs (above) and, if a git repo, the last ~10–20 `git log --oneline` for recent direction. Don't read source files unless a decision is unclear.
3. **Update `*projects*`** in place: one entry per project (What · Load-bearing decisions · Stack · Status · guide/repo · Connects-to). Append/refresh entries; don't rewrite history wholesale — preserve prior connects-to links the user added.
4. **New or significantly-changed projects** → also drop a one-line note in ``log`` with the date.
5. Keep entries tight. If a project has no decision docs and no git history, record "no decision signal yet" rather than inventing detail.

## Hard rules
- **Distill, never dump.** No code, no file listings, no pasted README. Judgment + links only.
- **Read-only on the projects.** This reads `Desktop\Projects`; it never edits project files. (Vault writes only.)
- **Provenance.** Stamp the hub's `updated:` date and cite `Desktop\Projects\CLAUDE.md` + per-project guides.
- **Content sensitivity.** If a project doc contains credentials/financials, reference its location — never copy the secret into the vault.
- **No invention.** A decision must be traceable to a doc or commit; if uncertain, mark `[verify]`.

## Cadence
On demand ("digest my projects"), or after a meaningful project milestone. Optional: schedule a weekly run. Complements per-session `*capture*` (tactical learnings) — project-digest is the structural/standing view.

## Example
**Input:** `kAizen/` gained a new `evaluation/` contract since the last digest.
**Action:** update its `*projects*` entry — note the "run evaluation harness before merging extraction/scoring changes" invariant, link it to *operating principles* (#3 evidence), bump the hub `updated:` date, and add a dated line to ``log``. No code copied.

---
Pairs with `*distill*` (sweep) and `*capture*` (per-session). Maintains `*projects*`. See `*sop implementation plan*` Phase 3.
