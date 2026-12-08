# AI Pulse — significance rubric

The brain of the gate. Read this every run. It fixes **scope** (what to look at) and the
**materiality bar** (ALERT vs LOG vs DROP). The whole point of the channel is that most runs
end at DROP/LOG and push nothing — a quiet day is a quiet channel.

## Scope — the five things AI Pulse watches (and nothing else)
Anything outside these is DROP. This is a *narrow breaking-news* scan, deliberately not a
priority skim (that's ``intel-scan``).

1. **Frontier-model releases & capability** — a new GA/release from OpenAI, Anthropic,
   Google, xAI, Meta, or a frontier Chinese lab (Moonshot/Kimi, Qwen, DeepSeek) that a
   builder would actually switch to or route around. Not every checkpoint — the ones that
   move the frontier or the price/perf curve.
2. **Model pricing / access / metering changes** — a price cut/hike, a metering-model flip,
   a plan/limit change, a deprecation. The Fable 5 subscription→per-token saga is the
   canonical example: it directly changed the operator's unattended-run cost model.
3. **Claude Code / Cowork ecosystem** — a release, a new capability (skills/plugins/hooks,
   MCP surface, background agents, Cowork GA/surface), a breaking change, or an incident that
   touches how the operator builds. He tracks the changelog closely; the *material* deltas belong here.
4. **Agent-skill supply-chain security** — a named exploit, CVE, scanner, or incident in the
   agent-skill / MCP supply chain. If you install or ship skills and MCP servers, a real incident here is high-stakes for
   you specifically, not just interesting (*skill supply chain security*).
5. **Direct competitor moves** — a second-brain / agentic-memory / "company brain" product
   launching, raising, or shipping something that changes the landscape you build in
   (*competitive landscape*). Track the named set kept on that page, plus new entrants.

## The materiality bar — the ONE test for ALERT
> **Does this force or invite a decision the operator would want to make *now*** — a model to
> switch to, a price to re-plan around, a shipped skill class to patch/guard, a competitor to
> react to — **and is it verified by a second independent origin or a primary source?**

Both halves are required. In-scope-and-true is *necessary but not sufficient* — most true,
in-scope news is LOG, because it doesn't force a **now** decision on something the operator owns.
The stake read-path (`system-trajectory`, `projects`, `ai`, `competitive-landscape`) is how
you tell "moves something he owns" from "interesting."

- **ALERT** — crosses the bar above. Pushes (subject to the per-run/day budget). Always
  `confidence: high` — if it's not verified, it's not an ALERT.
- **LOG** — in scope, real, but doesn't force a now-decision (or is unverified). Clip, no push.
  **This is the majority of survivors.** When genuinely unsure between ALERT and LOG → **LOG.**
- **DROP** — out of scope, hype, incremental, marketing, or an already-seen story. No clip.

## Worked examples (from the operator's real tracked threads)

| Development | Verdict | Why |
|---|---|---|
| Fable 5 flips subscription → per-token pricing, no auto-fallback (Jul) | **ALERT** | Forces a now-decision: his unattended-run routing/cost model changes. Primary source (Anthropic). |
| New frontier model GA'd at half the price of the one he routes to | **ALERT** | Invites a routing switch now; verify GA + pricing from a second origin. |
| Named agent-skill supply-chain exploit that evades static scanners (SkillCloak-class) | **ALERT** | A class he ships; forces a guard/patch decision. Verify the paper/CVE is real, not a blog restatement. |
| A second-brain competitor announces a funding round / GA launch | **ALERT** | Moves the landscape you build in; verify the announcement is primary. |
| Claude Code minor point release (bug fixes, no capability change) | **LOG** | In scope but forces nothing; the release feed already captures it. |
| Another GEO/AI-citation study drops | **LOG** (usually) | intel-scan's lane; only ALERT if it directly overturns a thesis you are building on. |
| A model provider teases a model with no date/price/access | **LOG** | Not yet a decision; becomes ALERT on GA. |
| "Top 10 AI tools 2026" listicle, vendor blog hype, a restated press release | **DROP** | Noise; no primary signal. |
| A story AI Pulse already alerted/clipped earlier today | **DROP** | Seen-URL dedup; never re-alert. |

## Verification gate (only ALERT-class pays this cost)
Before any ALERT can push, spend **one** extra query to verify it. A push is the highest-stakes
surface in the vault; it never rests on a single unconfirmed snippet. LOG/DROP items skip this —
cost > value.

**Go to the primary first.** If a primary source plausibly exists for this claim — the vendor's
own post or changelog, a standards doc, a named CVE record, the paper itself — the verification
query goes to **that**, not to a second outlet reporting it. **Two secondary origins do not
substitute for a reachable primary.** Almost everything in this skill's scope has a primary:
model releases, pricing changes, and Claude Code ships are announced by the vendor; supply-chain
incidents have a CVE or a paper; competitor launches have the company's own post.

**Independence is not domain-distinctness.** Two domains are *not* independent if they trace to
one origin — shared wire copy, a press release both ran, or one citing the other. Before counting
a second origin, check whether it **cites the first or a common source**. If it does, it is an
echo, not corroboration. (Measured precedent: Chinadaily / RuntimeWire / TechNode all carried the
DeepSeek price tease — three domains, one origin, zero corroboration.)

**Stamp what the verification actually was** as `corroboration_class:` on the clip:

| Outcome | `corroboration_class` | Verdict |
|---|---|---|
| Primary source confirmed | `primary` | `confidence: high` — may push |
| No primary exists for this claim class (undisclosed incident, unannounced round, leak) **and** two genuinely independent secondaries agree | `two-secondary` | `confidence: high` — may push. The clip must say **which primary was sought and why it doesn't exist** |
| A primary plausibly exists but could not be reached or confirmed | `primary-unreached` | **downgrade to LOG**, `confidence: low`, no push |
| Single origin, or two origins that turn out to share one | `single-origin` | **downgrade to LOG**, `confidence: low`, no push |

`primary-unreached` is the case the old rule silently passed: a real vendor announcement exists,
two blogs restate it, the gate reads "two independent origins," and the push rests on nobody
having read the announcement. Treat an unreachable primary as a failed verification, not as a
reason to fall back to counting outlets.

### A claim of PERSONAL exposure is a second, separate claim (added 2026-09-22)

Everything above establishes whether a finding is true **in the world**. It says nothing about
whether it is true **of this machine**, and an ALERT that asserts personal exposure is making both
claims at once. The escalation path -- phone toast -> grill seed -> concept page -- currently
carries an inferred second claim at the same weight as a measured one.

**So: when an item's materiality rests on "you are exposed / your tool is affected / your data is
reachable", the exposure claim gets measured locally before it propagates, and the clip states
which of the two claims was verified how.** If the local check cannot be run in the budget, the
item is still publishable -- as a LOG that says the world-claim is confirmed and the personal
claim is *unmeasured*. It must not push as an ALERT on an inferred exposure.

**Measured precedent (2026-07-24, the Tego CLAUDE.md `@import` symlink exfil disclosure).** The
world-claim was real and unfixed -- Anthropic closed it "Informative." The personal claim was
false, at two independently measured layers on Claude Code 2.1.219, inside the affected range:
git `core.symlinks=false` degrades the POSIX-shaped PoC to a regular text file, and out-of-project
`@import` does not resolve, failing closed in the headless mode every unattended routine uses.
"Live, reproducible exfil path in your primary daily tool" came within one fold of reaching
*skill supply chain security* as settled fact. Both layers are now asserted daily by
`routine-health.ps1` rather than assumed, since neither is a control chosen for this purpose.

**The trap that pass generated, worth carrying:** a probe reporting "nothing leaked" on every arm
is indistinguishable from a broken probe, so the local check needs an in-project positive control
and yields `INVALID`, never `PASS`, without one
(*prove the check fires before trusting a zero*).

## Budget (anti-fatigue, non-negotiable)
- **≤ 2 pushes per run**, **≤ 3 pushes per day** (the state file tracks the daily count across
  runs). Over budget: the item still clips as ALERT and toasts locally, but no phone push.
- **0 pushes is the expected, healthy outcome** of most runs. If you're pushing every run, the
  bar has drifted — re-read "the materiality bar" and tighten. A push the operator didn't need costs
  more than a LOG he finds at the next sweep.
