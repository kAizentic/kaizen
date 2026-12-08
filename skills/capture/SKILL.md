---
id: capture
name: capture
provenance: authored
slug: capture
description: End-of-session capture for the Second Brain. Use whenever the user says "capture this", "capture the session", "save what worked", "log this learning", "drop this in my brain", "note this for the vault", or otherwise wants the reusable insight from the current work session written to their Second Brain inbox. Works from ANY directory (a project repo, Cowork, or the vault itself) — it writes one structured note per reusable nugget to the vault's inbox (a long session can yield several) and stops there; the distill sweep does the distilling later. Trigger it even when the user doesn't say "capture" but clearly wants to preserve a decision, fix, or pattern they just figured out.
version: 1.5.0
category: Automation
status: active
hitl_gate: none
tags: [capture, inbox, second-brain, session]
inputs:
  - the current work session / conversation
outputs:
  - one structured note per reusable nugget in inbox/ (usually 1; several on a dense session)
  - "on explicit approval: a real-run skill example in that skill's vault examples/ (backlog burn-down)"
tools: [Read, Write]
triggers:
  - capture this
  - capture the session
  - save what worked
  - log this learning
  - drop this in my brain
dependencies: []
composes_with: [distill, project-digest, apply-insights]
owner: the operator
last_updated: 2026-09-23
---

# Capture — Frictionless Session → Inbox

Write the *reusable* learning from the current session into the Second Brain inbox as clean, structured notes — one per separable nugget, usually one, occasionally several. This is the write-side counterpart to `distill`: capture is deliberately frictionless and dumb; organization, distillation, and cross-linking happen later in the batch sweep. Do **not** distill into the wiki here.

## Where it writes (fixed path — works from any cwd)
`<VAULT_ROOT>\inbox\`
One file per capture: `YYYY-MM-DD-<short-kebab-slug>.md`. Never overwrite an existing file — if the slug collides, append `-2`.

## Second destination — skill examples (backlog burn-down, approval-gated)
When the operator **explicitly approves** saving a skill run as that skill's example (usually after the
example-backlog Stop-hook nudge fires for a skill that ran this session), write the **real trace** —
never a fabrication — to the skill's **vault source** `examples/<skill>-example.md` (source path
comes from `~/.claude/skills/.example-backlog.json`; never write to the `~/.claude/skills/` runtime
copy, the next sync clobbers it). Shape it as a worked trace: trigger → what the run actually did
(tool calls, decisions) → output → 3–4 explicit regression checks (see apply-insights' kAizen
example). Mention it goes live on the next `sync my skills`, which also drops the skill from the
backlog. This branch fires **only** on explicit approval and only for skills still in the backlog
manifest — see the example-backlog-convention: an absent example is honest; a synthetic one is not.

## Procedure
1. **Reconstruct the session, don't interrogate.** Infer the problem, what was tried, and what actually worked from the conversation/work so far. Ask the user **at most one** clarifying question, and only if the core "what worked" is genuinely unclear. Frictionless is the point.
2. **Identify the reusable nugget.** What would future-you want surfaced while working on something similar? A decision + its rationale, a fix, a pattern, a prompt/snippet, a dead end worth remembering. If there's nothing reusable, say so and write nothing.
3. **Also spot a collaboration-style nugget (when applicable).** Separately ask: did this session reveal something about *how the operator drives an AI through a problem* — a new or reinforced signature move, a do/don't, a working preference (how he framed, interrogated, sequenced, corrected, converged, or drew the automate-vs-judge line)? This is distinct from the technical nugget. If yes, carry it as the collaboration-style field of the note (step 4) — and nowhere else.
   **Then check the reverse, every time step 3 runs — this half is not optional.** Read the fenced `COLLABORATION PROMPT` block in `knowledge/dev-collaboration-style.md` (~40 lines) and ask: did the operator act *against* one of its defaults this session — wanted a question where it says self-answer, wanted polish where it says bare file, took the deferral it says he overrides? If so, record it as a **counter-evidence** line in the same field, naming the default it contradicts. The profile is built from sessions where the AI got corrected, so without this line nothing can ever weaken it; a counter-observation is worth more than another confirmation, never less. Don't manufacture one either.
4. **Write a note per nugget** to the inbox using the template below — one file each, cross-referencing siblings from the same session so the sweep can see they are related. Include the collaboration-style field in exactly one of them (the note whose subject it arose from) when step 3 fired. The note is the single carrier — the sweep reads the nugget straight from it.
5. **Confirm** the path written and stop. Mention that the next `process my inbox` sweep will distill and cross-link the note, and promote any collaboration-style nugget into the curated profile (value-gated).

## Note template
```markdown
---
type: capture
date: <YYYY-MM-DD>
source_project: <repo name or path, or "cowork:<project>">
tags: [capture, <area e.g. claude-code / pmm / ecommerce>]
---
# <Concise title of the learning>

**Problem.** <What you were trying to do; the blocker or question.>

**What worked.** <The approach/decision/fix that resolved it — the keepable part.>

**Reusable artifact.** <Prompt, command, snippet, config, or link to the file/commit. Omit if none.>

**Links.** <Repo/commit/PR, source URL, related vault pages as `wikilinks` if known.>

**Next / open.** <Follow-ups or unresolved bits. Omit if none.>

**Collaboration-style nugget.** <One line on what this session revealed about how the operator drives an AI — a signature move / do-don't / working preference, with a quote or specific action as evidence. Add `Counter-evidence: <default contradicted> — <what he did instead, quoted>` on its own line when step 3's reverse check fired. Omit entirely if step 3 found no real signal in either direction.>
```

## Collaboration-style nuggets — carried in the note, promoted by the sweep
When a session reveals how the operator *works a problem with an AI* (a new/reinforced signature move, a
do/don't, a working preference), record it as the **collaboration-style nugget** field of the inbox
note — and **nowhere else**. Capture does **not** write into
`knowledge/dev-collaboration-style.md`; that page is an evidence-gated corpus that only
`distill` edits. On the next sweep it reads the nugget straight from the note and folds a
genuinely value-adding observation into the matching curated move (dedup, evidence-check,
fact/inference split), or logs-and-drops a merely confirmatory one. The value-gate/QA lives entirely
in the sweep — capture just carries the raw signal, so there is no separate staging write and no
confirm gate.

Only record a nugget when there's a real signal — a pure-execution session with no style tell adds
nothing. Don't manufacture one.

## Hard rules (carry over from the vault contract)
- **Distill, never dump.** A capture is a tight note about the *learning*, not a paste of the whole session or the code. If it reads like a transcript, it's wrong.
- **Knowledge, not tasks.** Active to-dos belong in the user's task tools. Capture the durable lesson, not the chore.
- **Content-based sensitivity.** If the learning touches financials, health, legal/NDA, route it (or flag it in the note) for `private/` during the sweep. **Never write credentials, tokens, or keys into a capture** — reference where they live instead.
- **Provenance.** Always record `source_project` and `date` so the sweep can link it back.
- **One nugget, one note — a session may yield several.** The unit is the *nugget*, not the session. A long session can legitimately produce multiple separable learnings (e.g. a rendering technique, a bug class, and a verification-discipline lesson); write one note per nugget so the sweep can file each on the page where it belongs. Still don't merge unrelated sessions into one note, and don't fragment a single nugget across notes — if two notes would land on the same wiki page and repeat each other, they are one nugget. Bias toward few, dense notes: 1 is normal, 3–5 is a heavy session, a dozen means over-fragmenting.
- **The collaboration-style nugget goes in exactly ONE note**, even when a session produces several — put it in the note whose subject it arose from. Repeating it across notes would make the sweep double-count the evidence.

## Example
**Context:** a Claude Code session in `Desktop\Projects\portfolio` where an MCP server kept failing until you fixed the `--env` syntax.
**Action:** write `inbox\2026-06-25-mcp-env-syntax-fix.md` — Problem: MCP add failed with malformed token; What worked: `claude mcp add <name> -- <cmd>` with `-e KEY=VALUE`, not settings.json; Reusable artifact: the exact command; Links: the project + the commit; tags `[capture, claude-code]`. Confirm the path and note it'll be filed on the next sweep.

---
Pairs with `distill` (the batch sweep that distills these into `knowledge/`). Capture writes; the sweep organizes.
