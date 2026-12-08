# Stage 0 — Intake & Outcomes

**Goal:** capture exactly what to research, what outcomes to organize around, and how wide to
cast. **Artifact:** `brief.md` in the run folder.

## Steps

1. **Create the run folder.** Slugify the topic; use today's date:
   `output/deep-research/<topic-slug>-<YYYY-MM-DD>/`. If it already exists, this is a resume —
   read whatever artifacts are present and skip completed stages (invariant #6).

2. **Pin the research goal.** Restate the topic as a single sharp sentence. If the user's ask is
   vague ("research AI note-takers"), narrow it with one clarifying question — what *decision*
   will this intelligence inform? The decision shapes the outcomes.

3. **Choose the lens mode.** Decide from the wording and purpose of the ask — never from the
   skill's name:
   - **`pmm`** only if the question is *about* positioning, competitive intel, messaging,
     audience/ICP, or go-to-market.
   - **`subject`** for everything else (pricing a build, a technical landscape, a vendor or
     legal question, a science/market topic that isn't about how to position something).
   State the mode plus a one-line reason to the operator before Stage 1 so a wrong call costs one
   reply. The SME lens applies in both modes.

4. **Set the outcomes.** In `pmm` mode, present the default PMM taxonomy from
   `references/outcome-taxonomy.md` (Positioning · Competitive · ICP/Audience · Messaging ·
   GTM/Channel · Market signals · **Economics/Cost-to-Adopt**). In `subject` mode, derive 3–6
   decision-shaped buckets per the taxonomy's *Subject mode* rules. The user may keep them, drop buckets,
   add buckets, or replace it wholesale. Whatever they choose becomes the organizing spine for the
   query plan, the findings, and the report. Record the final list.
   - **Economics/Cost-to-Adopt is *standing*:** if the decision this research informs involves any
     spend (buy / adopt / build), keep it — it triggers **Stage 6 — Cost Framing**. Drop it only for
     research that informs no spend decision, and record *why* in `brief.md` (honest gap, not a silent
     omission).

5. **Set scope.** Capture: recency window (default: last 12 months), named competitors/products
   to track, geography/segment if relevant, and depth (quick scan vs. deep). Defaults are fine
   if the user doesn't specify — state the defaults you used.

6. **Choose sources for this run.** Default v1 set: **Web (Exa)** + **Internal (vault / Notion /
   Granola)** + **Feeds**. Ahrefs is listed but **off** until a connector exists. The user can
   narrow (e.g. "web only"). Record the active source set; note any requested source whose
   connector is unavailable as a planned gap.

## Write `brief.md`

```markdown
# Research Brief — <topic>
- Goal: <one-sentence goal>
- Decision it informs: <what this intelligence is for>
- Lens mode: <subject | pmm> — <one-line reason>
- Outcomes: <final bucket list>
- Scope: recency <window> · competitors/products <list> · geography/segment <…> · depth <…>
- Sources this run: <web | internal | feeds | …> ; planned gaps: <e.g. Ahrefs (no connector)>
- Run folder: output/deep-research/<slug>-<date>/
- Started: <date>
```

Proceed to Stage 1.
