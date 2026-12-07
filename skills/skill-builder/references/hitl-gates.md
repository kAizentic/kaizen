# HITL gates — consequence rubric for authored skills

Every authored skill declares a `hitl_gate:` in frontmatter, matched to how consequential
and reversible its actions are. This is a **runtime** gate baked into the *generated* skill's
workflow — distinct from skill-builder's own authoring checkpoints (which gate writing the
spec, not running the skill).

Read-only skills declare `none`. Skills that *act* wire the gate that matches their blast
radius. Declaring the field even when it's `none` is the point: it makes "consequential verbs
+ no gate" an auditable, flaggable condition for wiki-lint / skill-portfolio-review.

## Classify by consequence × reversibility
Ask: **what is the worst thing this skill does, and how hard is it to undo?**

| Consequence class | `hitl_gate` | Runtime gate to wire into the skill |
|---|---|---|
| Read-only / reports / trivially reversible | `none` | No gate. (wiki-lint, graincrawl, notcrawl, meeting-sync read side) |
| Writes/edits that are recoverable (local files, staged output) | `confirm` | A "state what will happen → wait for y/n → then act" checkpoint, or a `--dry-run`/preview first. (distill moves; skill-builder writing files) |
| Hard-to-reverse or outward-facing — delete/overwrite w/o backup, publish, deploy, send email/Slack, spend, mutate a source system | `grill` | A **grill-me / grill-with-docs** judgment gate *before* the action: surface the plan, interrogate assumptions, proceed only on explicit approval. (secure-push; a publish/deploy skill) |
| Build-shaped — authors/ships software | `pipeline` | Defer to **softdev-workflows** (grill → PRD → issues → implement → review); the pipeline *is* the HITL. |

**Sizing rule:** pick the gate for the *worst* action, not the average one. Unsure between
two → choose the heavier. A mildly annoying gate beats an irreversible mistake.

## Wiring each gate
- **`none`** — nothing to wire; still declare it.
- **`confirm`** — add an explicit checkpoint step: state the effect, wait for y/n, and prefer a
  reversible-by-default path (dry-run, staging dir, backup) before the irreversible one.
- **`grill`** — at the decision point in the workflow, invoke grill-me (no domain docs) or
  grill-with-docs (when a domain model exists), present the plan, proceed only on explicit
  approval. A non-answer is never approval.
- **`pipeline`** — hand off to softdev-workflows rather than reimplementing build+review inline.

## Cross-checks (consumed by wiki-lint / skill-portfolio-review)
- Every SKILL.md frontmatter carries a `hitl_gate:` ∈ {none, confirm, grill, pipeline}.
- If the workflow prose contains consequential verbs (delete, overwrite, publish, deploy,
  send, push, pay/charge, email) but `hitl_gate: none`, flag for review.
