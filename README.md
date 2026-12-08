# Kaizen

An AI system that researches, keeps watch and turns what you read and watch into knowledge you can
use. It runs on Claude Code, and it has the safeguards to run on a schedule without someone
watching it.

## What you can do with it

- **Keep a knowledge base that maintains itself.** Drop articles, notes and session takeaways into an
  inbox and it files them overnight: duplicates dropped, each item summarized into the right page,
  sensitive material set aside, and any new finding that contradicts an existing page flagged on
  both pages. Feeds you follow arrive the same way, and a weekly review points out which of your
  notes the newest material has proved wrong or out of date.
- **Bring what you know to the work in front of you.** Open a project and it pulls in the notes that
  bear on it, then suggests what to build, fix or rethink, each suggestion tied to the page it came
  from.
- **Get a researched answer you can act on.** Ask about any subject and get a report organized
  around the decisions in front of you. Each claim is scored for how well it is backed, and sources
  that disagree are shown side by side instead of smoothed over.
- **Hear about what matters in AI, and only that.** A daily scan stays quiet unless a development
  crosses a significance bar, then alerts you with a note on what it means.
- **Pick a tool, model or vendor with less guesswork.** It scores how confident it is in each option
  and spends research only on the ones that are uncertain and matter.
- **Turn a talk or a video into something reusable.** Pull a clean transcript from any video or
  podcast, turn an expert's process into a working AI workflow, or work out why the best-performing
  videos in a niche get liked.
- **Size up a brand or a whole website.** Extract a brand's colors, fonts, logo, positioning and
  voice from one link, or read every page of a site.
- **Let the AI run on its own without it going off the rails.** Rules are enforced as code, not left
  as instructions it can forget. A scheduled run can't rewrite its own instructions, and a push that
  would publish credentials or private details is blocked.

## How it's built

Two layers: skills that research, monitor, keep a knowledge base and turn source material into reusable knowledge, and the
build-and-governance toolchain that compiles those skills, gates what ships, and enforces the rules
they run under.

- **Research and intelligence.** `deep-research` turns any subject into a scored report organized
  by the outcomes you care about, with claims, confidence and contradictions. `web-research` runs
  a cited search loop. `ai-pulse` scans for breaking AI developments every day and alerts only
  when something crosses a significance bar. `decision-scout` settles which tool, model or vendor
  to pick by researching only the shaky, high-stakes choices.
- **Turning sources into knowledge.** `transcript-pull` gets a clean transcript from a video or
  podcast, `wisdom` turns an expert's talk or process into a working Claude Code workflow,
  `video-forensics` works out why outlier videos in a niche get liked, `brand-teardown` extracts
  a brand's identity and positioning from a URL, and `site-crawl` reads a whole site.
- **A knowledge base that maintains itself.** `capture` and `blogwatcher` fill an inbox, `distill`
  sweeps it into linked pages and logs every change it makes to an existing page, and
  `project-digest` and `apply-insights` connect it to your code projects. `feed-synthesis` rereads
  the harvested feeds for claims they now contradict, `intent-scout` infers what you are trying to
  do and holds each finding for your approval, and `wiki-lint` and `skill-portfolio-review` check
  the whole thing for broken links, schema drift and rot.
- **Build and governance.** A compiler that turns a versioned source tree of skills into a
  runtime, a deterministic lint engine that gates what ships, 22 enforcement hooks that make rules
  executable rather than advisory, and the architecture decision records behind all of it.
  `skill-builder` authors new skills, `update-pulse` watches upstream dependencies for drift, and
  `secure-push` scans every push with strictness matched to who can read the remote.

This is a published slice of a larger working system. The knowledge base the skills read from and
write to is not included; the skills work against your own notes folder instead (see
[Getting started](#getting-started)).

## Why this exists

Most "agent skill" setups are a folder of prompts. This one is built like software: a single
source of truth, a compile step, a schema enforced by a validator, tests, and written decision
records for the parts that were hard. The interesting problems turned out not to be prompting
problems. They were build, governance and measurement problems.

The same stance runs through the skills that do the work: their output says how sure it is.
`deep-research` scores every claim and keeps contradictions visible instead of averaging them
away. `decision-scout` confidence-scores each option before spending research on it. `ai-pulse`
alerts through a written significance rubric, so most days it says nothing. `video-forensics`
treats a single teardown as a hypothesis and calls a pattern a test candidate only once it recurs
across many videos.

## What's here

| Path | What it is |
|---|---|
| `skills/` | 22 authored skills, listed below. Each also serves as a worked example of the schema. |
| `hooks/` | 22 runtime enforcement hooks: pre-tool guards, background-process registration and reaping, context pressure, just-in-time rule delivery, error reflexes. |
| `compiler/` | Compiles the skill source tree to a runtime; a publish-integrity checker; a resource/MCP topology map builder. |
| `lint-engine/` | `portfolio_lint`: deterministic structural checks over a linked markdown corpus (frontmatter schema, link resolution, orphan detection). |
| `docs/adr/` | 18 architecture decision records: the reasoning, including what was tried and refuted. |
| `docs/skill-schema.md` | The frontmatter contract every skill is validated against. |
| `docs/routines.md` | How scheduled, unattended agent routines are defined and governed. |
| `docs/knowledge-base.md` | The notes-folder layout the knowledge-base skills expect, and how they fit together. |
| `docs/skill-dispatch.md` | The session-start reflex the `skill-dispatch` hook injects. |

## Skills

| Skill | What it does |
|---|---|
| `deep-research` | A multi-stage research pipeline: discovery, claim synthesis with confidence and contradictions, and a self-contained interactive HTML report organized by outcome. See its `SETUP.md`. |
| `web-research` | A disciplined search loop over Exa neural search, ending in a cited answer. Falls back to plain web search without Exa. |
| `ai-pulse` | A daily, significance-gated scan for frontier-model releases, Claude Code changes, agent-skill supply-chain incidents and competitor moves. Most runs surface nothing; a run that does fires an alert. See its `SETUP.md`. |
| `decision-scout` | Confidence-scores each candidate for a tool, model or vendor choice and deep-researches only the low-confidence, high-stakes ones. |
| `transcript-pull` | A clean transcript from any yt-dlp-supported video or audio URL, from captions first and Whisper only when there are none. |
| `wisdom` | Extracts subject-matter expertise from transcripts or documents and turns it into skills and workflow docs. |
| `video-forensics` | Samples outlier videos in a niche, then mines transcript, comments, engagement and a keyframe filmstrip into an evidence-tagged teardown per video. |
| `brand-teardown` | Logo, palette, typography, positioning and voice from one URL, as a brand kit. |
| `site-crawl` | A bounded, domain-locked, robots-respecting crawl of many pages from one site. |
| `capture` | Writes the reusable takeaways from a work session into the inbox, from any project. |
| `distill` | Sweeps the inbox into the knowledge base: dedup, routing, sensitivity, contradiction markers on both pages, and a ledger of every edit to an existing page. |
| `project-digest` | Summarizes each code project's decisions and recent history into the knowledge base. |
| `apply-insights` | Retrieves the notes relevant to the open project and proposes build, fix or rethink options, each tied to its source page. |
| `blogwatcher` | Watches a list of blogs and feeds and drops a clip into the inbox for each new post. |
| `feed-synthesis` | A weekly reread of everything the feeds harvested, flagging standing notes the newer material contradicts or has made stale. |
| `intent-scout` | Infers what you are trying to do with the system from how you use it, researches each inferred goal, and holds every finding until you approve it. |
| `wiki-lint` | Deterministic checks over the knowledge base: broken links, orphan pages, index drift, frontmatter schema, one-sided contradictions, and a pre-commit gate. |
| `skill-portfolio-review` | Deterministic checks over the skill library: duplicate triggers, dangling dependencies, orphans, unused skills, and the skill-listing budget. |
| `skill-builder` | Builds, audits and improves skills from transcripts, notes or workflow descriptions. |
| `skill-pipeline-sync` | Validates and compiles the skill source tree into the runtime, idempotently. |
| `update-pulse` | Compares every pinned third-party skill against its upstream and flags drift with a deterministic verdict. |
| `secure-push` | A scan-gated commit and push. Credentials always block; on a public remote, personal data, private names and internal paths block too, and history is scanned. |

## Getting started

Requires Claude Code and Node 18+. Python 3 is needed for `lint-engine/`, `wiki-lint`,
`skill-portfolio-review`, `blogwatcher`, `video-forensics` and `site-crawl`.

**Skills.** Copy the folders under `skills/` into `~/.claude/skills/`, then ask for what you want
in Claude Code ("deep research on X", "run ai pulse", "get the transcript of <url>").

Some skills need extra tools:

| Needs | Used by |
|---|---|
| The [Exa](https://exa.ai) MCP server (optional; plain web search is the fallback) | `web-research`, `deep-research`, `ai-pulse`, `decision-scout` |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | `transcript-pull`, `video-forensics` |
| [crawl4ai](https://github.com/unclecode/crawl4ai) | `site-crawl` |
| A browser MCP (Playwright) | `brand-teardown` |

Paths in the skills use placeholders: `<VAULT_ROOT>` for your notes folder, with `inbox/`,
`knowledge/` and `output/` inside it. Point them at your own folder. `deep-research` and
`ai-pulse` each have a `SETUP.md` covering what to map and what works without it. The nine
knowledge-base skills share one layout, described in [docs/knowledge-base.md](docs/knowledge-base.md).

**Hooks.** Copy `hooks/` into `~/.claude/hooks/` and register the ones you want in
`~/.claude/settings.json` under the event each is written for. Most name their event in the
header comment (for example, `herestring-guard.mjs` is a `PreToolUse` hook on Bash).

**Your own skill source tree.** `compiler/compile-skills.mjs all` reads skills from a
`Skills/<Category>/<skill>/` folder beside `compiler/`, validates each against
`docs/skill-schema.md`, and publishes the runtime to `~/.claude/skills/` (or
`$CLAUDE_SKILLS_DIR`), swapping each skill in atomically so a half-built copy is never loaded.

## The idea the whole thing rests on

**A rule written in prose is a request. A rule enforced by a hook is a constraint.**

The system accumulated written rules faster than it followed them. The fix was to stop writing
rules and start compiling them: every rule that mattered got demoted to prose *or* promoted to an
executable gate. `hooks/herestring-guard.mjs` is the clearest case: a documented rule that was
violated four times as prose, then zero times across 276 subsequent operations once it became a
hook. `hooks/shell-edit-guard.mjs` and `hooks/inbox-glob-delete-guard.mjs` are the same pattern,
each with its own test suite.

The skills follow it too. `hooks/unattended-skill-write-guard.mjs` stops a scheduled, unattended
run from editing any skill, so a routine like `ai-pulse` can read and report but never rewrite the
instructions it runs on. `secure-push` turns "don't publish private material" into a scan that
blocks the push.

The ADRs numbered 0009 and up are mostly about a harder version of the same question: how do you
tell whether a change to an agent system actually improved it? They cover shadow ablation and
sealed audits (0012), randomised promotion with a behavioural metric (0013–0014), variance
reduction and sequential allocation (0015), and why a redundancy cluster, not a single item, is
the correct unit of ablation on a densely linked corpus (0017).

## Running the tests

```bash
node hooks/shell-edit-guard.test.mjs
node hooks/inbox-glob-delete-guard.test.mjs
node hooks/bg-launch-guard.test.mjs
node hooks/immutable-sources-guard.test.mjs
node hooks/rule-delivery.test.mjs
node hooks/context-guard.test.mjs
node hooks/volatile-claims.test.mjs
node hooks/unattended-skill-write-guard.test.mjs
node skills/secure-push/scripts/credential-scan.test.mjs
node skills/secure-push/scripts/patch-notes.test.mjs
py skills/wiki-lint/tests/test_gate_signature_stability.py
py skills/wiki-lint/tests/test_opp_fold_drift.py
py skills/wiki-lint/tests/test_promotion_gate_checks.py
py skills/wiki-lint/tests/test_vault_health_sweep_parse.py
py skills/wiki-lint/tests/test_vault_health_unmeasurable.py
```

All fifteen are self-contained. The guards assert against synthetic tool payloads, the scanner
and patch-notes suites build throwaway git repositories in a temporary directory, and the
`wiki-lint` suites build throwaway notes folders. Each suite
includes the case where the check must stay **silent**, which is the branch a blocking-only test
never exercises. Exit code 0 is pass.

## License

Source-available, not open source. See [LICENSE](LICENSE). You may read, study, and evaluate
this code. You may not redistribute it or use it commercially without permission.
