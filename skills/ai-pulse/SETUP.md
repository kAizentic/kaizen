# Setting up ai-pulse

ai-pulse is a breaking-news gate: most runs end with nothing pushed. What it treats as material
comes from your own knowledge pages, not from this folder. Point it at yours before the first run.

## What it reads

| Input | Where | What to put there |
|---|---|---|
| Stake pages | `knowledge/areas/system-trajectory.md`, `knowledge/areas/projects.md`, `knowledge/areas/ai.md`, `knowledge/concepts/competitive-landscape.md` | Where you are taking your stack, what is live, the models and tools you depend on, and the competitors you track. These decide whether a true development moves anything you own (ALERT) or is only interesting (LOG). |
| Rubric | `references/significance-rubric.md` | The five watched areas and the ALERT bar. Edit the scope list if your areas differ. |
| State | `knowledge/feeds/ai-pulse.md` | Created from `templates/ai-pulse.md` on the first run: last run, seen URLs, the push budget. |

A missing stake page is not an error. The run reads what exists and judges everything else as LOG,
which is the safe default.

## What it writes

- `inbox/` - one clip per surviving finding; ALERT clips carry a grill seed.
- `output/ai-pulse/<date>.html` - the day's report, ALERTs first.
- `output/ai-pulse/alerts.jsonl` - one line per ALERT, for anything that wants to notify you.

## Search

Exa (`mcp__exa__web_search_exa`) is preferred for recency filtering. Without it the skill falls back
to `WebSearch` / `WebFetch`.

## Notifications (optional)

A phone push needs a connected Remote Control session. If you schedule the skill, have the runner
diff `alerts.jsonl` before and after each run and raise a local notification for new lines; a
headless push can fail silently, and the file is the record either way.
