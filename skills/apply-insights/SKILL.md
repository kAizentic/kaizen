---
id: apply-insights
name: apply-insights
provenance: authored
slug: apply-insights
description: Bridge the open Claude Code project to the Second Brain. Use when the user asks "what do I know that's relevant here", "apply my insights to this project", "how can I use my vault on this", "what should I build/improve/optimize here", "ideas for this project from my notes", or otherwise wants their captured knowledge brought to bear on the project currently open. Reads the project in the working directory, retrieves related insights from the vault via the MCP connector (semantic search), and presents a menu of concrete build / improve / optimize / de-risk options — each tied to specific vault pages with tradeoffs — then hands the chosen one off to the right existing skill. Presents options; does not auto-execute large changes.
version: 1.2.0
category: Research
status: active
hitl_gate: confirm
tags: [insights, retrieval, vault, project]
inputs:
  - the open project + vault knowledge (via MCP semantic search)
  - "optional seed: an intel-scan opportunity, intent-scout graduation, or projects-hub entry handed off into this run"
outputs:
  - a menu of build/improve/optimize options tied to vault pages
tools: [Read, Grep]
triggers:
  - what do I know thats relevant here
  - apply my insights to this project
  - ideas from my notes
dependencies: []
composes_with: [grill-with-docs, to-prd, softdev-workflows, tdd, prototype, design-patterns, studio, site-synth, capture, project-digest, web-research, intel-scan, intent-scout, distill, deep-research]
owner: the operator
last_updated: 2026-08-25
---

# Apply Insights — Project ↔ Vault Synthesis

The active synthesis layer of the Second Brain loop: take the project open in Claude Code, pull what the vault actually knows that bears on it, and turn that into a *choice* of next moves. Retrieval (the MCP connector) gets the insight into the room; this skill makes it actionable. **Presents options with tradeoffs — the human picks; it does not silently rebuild the project.**

> **⛔ This skill is useless without retrieval. You MUST call the `obsidian` MCP connector's tools BEFORE writing a single option. Do not reason from memory or training knowledge. If an option is not backed by content you pulled from the vault *this session*, it does not go in the output.** The #1 failure mode is skipping the search and giving generic advice — don't.

Requires vault retrieval. Preferred path is the **`obsidian` MCP connector**; if its tools are absent this skill **degrades, it does not stop** (see the fallback below). What it must never do is reason from memory — no retrieval means no options.

**The connector is served by Obsidian itself** (`mcp-tools-istefox` → `http://127.0.0.1:27200/mcp`), so it is down whenever Obsidian is not running — and MCP tools bind at session start, so launching Obsidian mid-session does not rescue the current one.

**Fallback when the `obsidian` tools are missing from this session — use it before giving up.**
```
node "<VAULT_ROOT>/library/scripts/vault-search.mjs" "<query>" --limit 5 --json
```
It posts to the same endpoint over plain HTTP, so it works whenever **Obsidian is running**, even when this session's MCP binding is stale — which is the common case (a session that opened while Obsidian was closed can never reach the connector). Measured 2026-09-20: the connector was present in 79% of interactive sessions, so roughly one run in five needs this path. Exit codes: `0` results · `1` none · `3` Obsidian genuinely down.

It also **scopes the search server-side to `knowledge/`**, which the raw tool does not: an operationally-worded query returned ten generated reports out of `output/` and never the concept page that answered it. Prefer the wrapper even when the connector IS available, then use `get_vault_file`/`get_backlinks` on what it returns.

Only if the wrapper exits `3` (Obsidian not running) do you stop: say so, tell the user to start Obsidian, and do not invent options. **Degraded retrieval is still retrieval; no retrieval is a stop.** Note the fallback gives search only — the graph-follow (`get_backlinks`, `get_files_by_tag`) is unavailable on this path, so say the run was search-only.

## Procedure
1. **Read the open project (don't guess).** From the working directory: its `CLAUDE.md`/`AGENT.md`/`AGENTS.md`/README, any `docs/`, specs, recent `git log` (if a repo), and its entry in the vault's `*projects*` if one exists. Extract: purpose, stack, current state, load-bearing decisions, stated goals/TODOs/open questions.
   **Seeded intake:** if this run was handed off from upstream — an `*intel scan*` opportunity, an `*intent scout*` graduated intent, or a projects-hub entry — treat that item as the primary seed: extract its claim and target project, carry its confidence/provenance flags forward into the output, and state up front that the run was seeded by it. Don't make the user restate what the handoff already said.
2. **Retrieve from the vault — MANDATORY tool calls, not optional.** This is the step that gets skipped. You must actually call the **`obsidian`** connector: derive 3–6 queries from the project's domain, problems, stack, and decisions, then issue **at least 3 `search_vault_smart` calls**, and follow the graph with `get_files_by_tag`, `get_backlinks`, and `get_vault_file` to read the most relevant pages in full (`get_backlinks` takes `path`, not `filepath`). Pull concepts, `operating-principles`, summaries, prior captures, relevant skill cards, and the project's `connects-to` links. **Write nothing in Steps 3–4 until this is done.** If you have not called `search_vault_smart` — or `vault-search.mjs` on the fallback path — you have not run this skill; retrieve first.
   **If `get_files_by_tag` or `get_backlinks` is missing from the tool list, the graph-follow is degraded, not optional** — the connector lazy-loads (48 tools, ~16 exposed by default) and drops unpromoted tools out of `tools/list`, so their absence is silent and this skill's own self-check still passes on search alone. Call `activate_tool` with `persist: true` for each missing one, then continue. Both were persisted 2026-08-25; if they are missing again the plugin's `data.json` was reset. Note `activate_tool` **short-circuits without writing** when the tool is already active in-session — a `persist: true` call answering *"already active in the current session"* has saved nothing, so verify against `.obsidian/plugins/mcp-tools-istefox/data.json`'s `promoted` array rather than trusting the reply.
3. **Judge relevance per item — no generic advice.** For each retrieved insight, state *how it bears on this specific project*, and classify it:
   - **reinforces** a current decision · **challenges** an assumption · **suggests** an improvement · **fills** a gap · **flags** a risk.
   Drop anything that's only loosely related; precision beats volume (curated > maximal).
   **Relatedness ≠ authority:** a retrieved page proves the vault holds something *related*, not that it's true *of this project*. The project's own docs are ground truth; an insight minted in one project must be re-verified before it's asserted about another (the reverse-attribution error). Present such items as candidates to verify, never settled facts.
4. **Present a menu of options**, grouped by intent. Lead each with the move, then the backing insight(s), effort, and the tradeoff:
   - **Build** — a new capability an insight enables.
   - **Improve** — refine something existing against a principle/pattern you've captured.
   - **Optimize** — performance, cost, or process.
   - **De-risk** — an insight flags an assumption or risk worth validating first.
   Use a decision table or the strong/weak/assumptions/next structure. Separate **facts** (from vault/docs) from **inference**, and mark `[verify]` where a claim is uncertain or may be stale.
5. **On the user's pick, hand off — don't reimplement.** Route to the existing skill that owns execution:
   - plan/interrogate → `*grill with docs*` (covers the lightweight no-docs grill too) → `*to prd*`
   - implement → `*softdev workflows*` / `*tdd*`
   - design/UI at BUILD scale → `*studio*` / `*site synth*`; smaller design exploration → `*design patterns*` / `*prototype*`
   - small in-place change → do it directly, with approval.
   Offer to `*capture*` the outcome at the end so the loop closes.

## Hard rules
- **Options, not orders.** Human-in-the-loop on anything beyond a trivial edit; surface tradeoffs and let the user choose (operating-principles #5).
- **Offered, not auto-run.** On opening/resuming a project, this skill is *offered* — never fired unprompted. Its output is a build/improve decision menu the operator doesn't always want (the global startup ritual: ground-truth first, then insights).
- **Relatedness ≠ authority (reverse-attribution guard).** The project's own docs outrank any vault page. Never overlay a vault concept from one project onto another as fact — mark it a candidate to verify against the project's docs.
- **Tie every suggestion to this project.** No boilerplate best-practices — if it isn't grounded in the project's actual state + a specific vault insight, cut it.
- **Read-only retrieval; read-mostly on the project.** Analyze and propose; don't mutate the repo without a pick.
- **Facts vs inference.** Cite the vault page behind a claim; flag uncertainty and possibly-stale facts with `[verify]`.
- **Privacy.** For a **client / Cowork** project, do **not** surface `private/` content (the connector can read it; the accepted-risk note in the SOP applies to personal work, not client deliverables). Keep private holdings out of client-facing reasoning and outputs.
- **Retrieve before you reason (the #1 failure mode).** Every option MUST cite ≥1 vault page returned by a tool call *this session*. If you're writing advice without having called `search_vault_smart`, stop and search. No vault citations = you skipped retrieval = start over.
- **Don't duplicate the pipeline.** This skill finds and frames the opportunity; existing skills execute it.

## Before you present (self-check — do not skip)
Confirm all four, or go back and retrieve:
1. You retrieved **≥3 times** this session — `search_vault_smart` via the `obsidian` connector, or `vault-search.mjs` on the fallback path. (The fallback must satisfy this check too, or the skill blocks itself on the degraded path it is supposed to survive.)
2. **Every** option names the specific vault page(s) behind it (e.g. `*operating principles*`, a named summary, a prior capture).
3. Nothing in the output is generic best-practice that could have been written without the vault.
4. The graph-follow actually ran — you called `get_backlinks` and/or `get_files_by_tag`, or you confirmed they were absent and activated them. Search-only retrieval passes checks 1–3 while silently missing half the graph. **On the fallback path the graph-follow is unavailable, not skipped**: say so in the output rather than letting a search-only run read as a full one.
If any fails, you have not done the job — retrieve and rebuild before showing anything.

## Example
See `examples/apply-insights-example.md` — the kAizen worked trace (trigger → retrieval calls → menu → handoff). It doubles as the regression fixture: its four checks are what a faithful run must pass.

---
The consumer of Phase 1 retrieval; sibling to `*project digest*` (push). See `*sop implementation plan*` Phase 5 and `*operating principles*` (#9 strategy↔execution bridge, #11 connected loop).

**Cost Class:** Moderate (SKILL.md + examples + changelog; requires the `obsidian` MCP connector).
