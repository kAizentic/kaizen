---
id: skill-builder
name: skill-builder
provenance: authored
slug: skill-builder
description: Build, audit, and improve Claude Code Skills from transcripts, notes, documentation, or workflow descriptions. Use when the user wants to turn source material into a reusable Skill.
version: 1.2.0
category: Automation
status: active
tags: [skills, authoring, meta]
hitl_gate: confirm
inputs:
  - transcripts, notes, docs, or a workflow description
outputs:
  - a SKILL.md spec ready for the pipeline
tools: [Read, Write, Edit, Bash]
triggers:
  - build a skill
  - turn this into a skill
  - author a skill from notes
dependencies: []
composes_with: [skill-pipeline-sync, wisdom, skill-creator, softdev-workflows]
owner: the operator
last_updated: 2026-07-11
---

# Skill Builder

## Purpose

Convert source material into a production-ready Claude Code Skill. Source material may include transcripts, workflow notes, existing prompts, process documentation, output examples, or repeated instructions. If the user provides only a brief idea with no source material, treat the conversation as the source and prompt for missing details as needed.

The goal is not to summarize the source — it is to extract a reusable workflow and package it as a focused Skill.

## Scope boundary — hand off, don't absorb

Three skills touch "make this skill better" and they answer **different questions**. This one is the
default entry and therefore catches everything first, so check the boundary before starting.

| Tier | Owner | The question it answers |
|---|---|---|
| Authoring & audit | **`skill-builder`** (this skill) | is this skill well-built, *this repo's way*? |
| Output-quality regression | **`claude plugin eval`** (native CLI) | is the output better with the skill than without? CI-gateable |
| Triggering & description | **`skill-creator`** (vendored) | does it *fire* when it should? |

**Hand off to `skill-creator`** when the ask is about a skill **firing** rather than a skill being
well-written — "it never triggers", "optimize this description", "why didn't it fire", "benchmark
this skill", "run evals on it". Its `improve_description.py` is a train/test-split description
optimizer scoring against held-out queries; nothing here or in the native runner does that.
Native `claude plugin eval` **deliberately excludes triggering from its score**, so a triggering
failure is invisible to it — verbatim from the installed CLI's `--ablation` help, graders marked
with-only are *"a plugin-fired indicator rather than part of the score."*

Two caveats, both load-bearing:
- **This is not a hypothetical gap.** The 2026-08-19 listing-saturation event dropped ~30 skill
  descriptions to name-only and confounded 37 days of usage telemetry. That was a *triggering*
  failure; neither this skill nor native eval would have caught it.
- **Take only the description half.** `skill-creator`'s scripts date to 2026-07-05, predating the
  native runner, so its `run_eval.py` is largely superseded — route output-quality regression to
  `claude plugin eval`, not to it. Worth an `update-pulse` check on whether upstream has re-cut it.

Do **not** absorb `skill-creator`'s capability into this skill: it is ~70 KB of vendored Python, and
owning it would mean diverging from upstream forever.

## Self-Improvement

- When the user gives clear negative feedback ("never do X"): add a MUST NEVER rule immediately.
- When a generated skill is approved: save it to `examples/` as a reference.

## Rules

**MUST:**
- Run the front-half gate (Step 0) before proposing scope — a new skill is not authored until it passes all three, or the user explicitly waives a failing one
- Present a scope summary to the user and wait for confirmation before writing any files
- Offer every genuinely distinct trigger description option the case supports (no preset count)
- Present the drafted SKILL.md to the user for review before finalizing
- Keep SKILL.md under ~150 lines; move long-form content to reference files
- Close every markdown code block opened in any generated SKILL.md
- Declare a Cost Class at the end of every generated skill
- Include at least one example in `examples/` before declaring a skill complete
- Classify the generated skill's consequence class, declare a `hitl_gate:` in its frontmatter, and wire the matching runtime gate into its workflow when it acts consequentially (see `references/hitl-gates.md`)

**MUST NEVER:**
- Write files before the user confirms scope and trigger description
- Put long-form context, style guides, or background docs directly in SKILL.md
- Merge multiple distinct workflows into one Skill
- Load reference files by default — load them only when the workflow step requires it
- Add scripts by default — use them only when the workflow requires execution that prose instructions cannot perform

## Workflow

### Routing

Determine the mode before beginning:
- **Build** — user wants a new skill → run **Step 0** first, then Steps 1–3
- **Audit / Improve** — user brings an existing skill to review or fix → skip to [Audit Mode](#audit-mode)

### Step 0 — Front-half gate (Build mode only)

Before proposing scope, port the front-half gates of `softdev-workflows` onto authoring — the
three questions that guard against systematizing the wrong or unproven outcome (see
*softdev principles scaled to ai system*). A skill is a compression of a *proven* path,
not a bet on an unproven one; these are the align / tracer-bullet / definition-of-done gates the
"just systematize it" instinct tends to skip.

1. **Aligned? — is this the right abstraction and outcome?** Grill the intent one branch deep:
   what job does this skill actually do, what's the domain model, what breaks, and is a *new* skill
   the right unit (vs. extending an existing one, or no skill at all)? If the abstraction is shaky,
   stop here — don't encode it yet.
2. **Proven by hand once? — has the task been done manually, end-to-end, successfully at least
   once?** If it hasn't, the skill is premature abstraction: recommend running the outcome by hand
   first and authoring from that real trace. (A transcript/notes of a real run satisfies this.)
3. **Fixture attached? — what verifies this skill and would catch it regressing?** Decide the
   definition-of-done artifact now, proportionate to Cost Class: at minimum the `examples/` case
   doubles as the regression fixture; for skills with a checkable output (like
   `deslop-regression-fixtures`), name the matched pass/fail pair to add. "Ships with its own
   verification" is the contract, not an afterthought.

**Checkpoint 0 — Gate result:**
> "Front-half gate: [1] alignment — [pass/concern]; [2] proven-by-hand — [pass/not yet]; [3] fixture — [what will verify it]. Any of these you want to waive before I scope the skill?"

If (2) fails, default to recommending a manual run before authoring. Proceed past a failing gate
only on an explicit user waiver, and note the waiver in the scope summary.

### Step 1 — Inspect the source

Glob `.claude/skills/**/*.md` to list existing skills. Read the frontmatter of any that seem related to the requested workflow. Overlapping skills with similar trigger descriptions cause inconsistent activation.

Identify:
- The repeatable task and target user
- Inputs the Skill expects and outputs it should produce
- Decision rules, quality standards, edge cases, anti-patterns
- Dependencies or tools required

**Checkpoint 1 — Confirm scope:**
> "Here's what I found: [summary]. Does this match the Skill you want to build, or should I adjust the scope?"

Wait for confirmation before proceeding.

### Step 2 — Propose the Skill scope

Propose:
- Skill name
- Trigger description options, as many as are genuinely distinct (short and specific)
- Whether it should be user-invoked or auto-triggered
- Proposed Cost Class (Lightweight / Moderate / Heavy)
- **Consequence class + proposed `hitl_gate`** (`none` / `confirm` / `grill` / `pipeline`) and, if the skill acts consequentially, the runtime gate to wire in — classify by its worst/least-reversible action (see `references/hitl-gates.md`)
- Which reference files are needed and why
- Whether any existing skill overlaps — if so, recommend extending rather than creating

If the source contains multiple distinct workflows, recommend splitting into separate Skills.

**Checkpoint 2 — Select trigger and structure:**
> "Here are trigger description options: [options]. Which fits best? Does the proposed structure look right?"

Wait for the user's selection before writing files.

### Step 3 — Create the Skill structure

Create only the files the selected Cost Class requires:

| Cost Class | Files |
|---|---|
| **Lightweight** | `SKILL.md`, `examples/` |
| **Moderate** | above + `references/`, `CHANGELOG.md` |
| **Heavy** | above + `templates/`, `tests/`, `FAILURE_LOG.md` |

Read `examples/example-skill.md` before drafting. Write SKILL.md first; move bulk context to `references/`.

**Checkpoint 3 — Review SKILL.md:**
> "Here's the drafted SKILL.md. Does the process match your workflow? Any steps to add, remove, or reorder?"

Apply feedback, then create the remaining files.

### Audit Mode

1. Read the existing SKILL.md and any linked reference files.
2. Identify the failure layer: scope, trigger, process, context, examples, templates, or tools.
3. Propose targeted patches — change only the smallest relevant artifact.
4. Present proposed changes and wait for confirmation before editing.
5. After applying, update `CHANGELOG.md` and `FAILURE_LOG.md` if they exist; add a regression test to `tests/` if applicable.

## Continuous Improvement Protocol

When a Skill underperforms:
1. Diagnose before editing
2. Patch the smallest relevant artifact
3. Record in `FAILURE_LOG.md`, update `CHANGELOG.md`, add a regression test

## Cost and Token Efficiency

**Cost Class:**
- **Lightweight**: `SKILL.md` only; no required reference files
- **Moderate**: `SKILL.md` plus selected references, templates, or examples
- **Heavy**: large documents, multiple reference files, scripts, APIs, or MCPs

**Before finalizing, confirm:**
- Nothing in `SKILL.md` belongs in a supporting file
- Supporting files are loaded conditionally, not by default
- Trigger description is specific enough to avoid accidental invocation
- Deterministic operations are handled by scripts, not prose instructions

## Definition of Done

A Skill is complete when:
- [ ] Front-half gate (Step 0) passed — aligned, proven-by-hand once, fixture named — or a failing gate was explicitly waived and noted
- [ ] SKILL.md is under ~150 lines
- [ ] All code blocks in SKILL.md are properly closed
- [ ] At least one example exists in `examples/`
- [ ] Cost Class is declared
- [ ] `hitl_gate:` is declared, and a runtime gate is wired if the skill acts consequentially
- [ ] User has reviewed and approved the SKILL.md
