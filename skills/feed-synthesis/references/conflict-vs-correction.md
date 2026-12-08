# The irreducibility test — correction, direction, or neither

Every finding this skill produces routes to exactly one of three places. Getting the
route wrong is the main way the output becomes noise: a page fix dressed as a
trajectory entry inflates `system-trajectory` into a changelog, and a genuine
landscape shift filed as a ledger row gets closed the moment someone edits the page.

## The test, in order

**1. Can it be discharged by editing one page?**
Yes → **CORRECTION.** Route to the opportunity ledger with the tied page named.
This is the overwhelming majority. "The carousel-first default may be wrong" is a
correction: one page holds the claim, and fixing that page discharges it.

**2. Is it already annotated inline on the page?**
Yes → **NEITHER.** Don't re-open it. `distill` catches the same-day case
well and writes the caveat itself. Re-reporting an annotated conflict is the fastest
way to train the reader to skim past this report. Aging that caveat is D7's job.

**3. Would fixing every affected page still leave something unaddressed?**
Yes → **DIRECTION CANDIDATE.** Route to the walled bucket for human graduation.
The test is *irreducibility*: the finding survives the sum of its page fixes.

**4. Otherwise** → correction, or nothing. When genuinely unsure, file it as a
correction. A correction that turns out to be directional gets promoted at review at
no cost; a direction candidate that was really a page fix has already wasted the
scarce slot (cap: 3) and the human attention that goes with it.

## What a real direction candidate looks like

Not "page P cites a stale number," but "the basis on which this whole practice area
is measured has moved." Concretely, the shape to look for:

- **The measurement substrate changed.** Every page in a cluster is still internally
  correct, yet all of them answer a question the field has stopped asking. Fixing
  each page individually leaves the cluster pointed the wrong way.
- **A category appeared or collapsed.** Something the vault models as one thing is now
  two, or vice versa — so the *schema* is wrong, not the values in it.
- **A standing constraint dissolved.** A limit that foreclosed a branch (cost,
  availability, a vendor gap) no longer holds, which re-opens decisions recorded as
  settled across several pages.

## What disqualifies a candidate

- **It names a page.** If you can write "→ `page`" after it, it's a correction.
- **It's a restatement of volume.** "GEO keeps coming up" is not a direction; it is
  the scan's aim reflected back. See `references/stakes-rubric.md` on why recurrence
  is banned from the ranking, and the SKILL's doctrine section on why.
- **It's an intent.** "the operator should pivot toward X" is not this skill's call to
  make. The corpus is evidence about the *world*; what to do about it is
  `intent-scout`'s question and the operator's answer. Report the shift, never the response.
- **It arrived in one item.** A single source announcing a new era is a clip, not a
  landscape shift. Require independent origins and a span across runs — this is the
  one place a cross-run pattern legitimately matters, because irreducibility is about
  *scope*, not frequency.

## Provenance is always `inferred`

A direction candidate carries the same dual flags as `intent-scout`
(`confidence` × `provenance`), and `provenance` is **always `inferred`** here — the
corpus cannot state the operator's direction, only supply evidence someone else might read
as one. That is precisely why the candidate goes to the walled bucket and reaches
*system trajectory* only through an explicit approval at Review.
