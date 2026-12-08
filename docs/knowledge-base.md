# The knowledge-base skills

Nine of the skills keep a notes folder that maintains itself: `capture`, `distill`, `project-digest`,
`apply-insights`, `blogwatcher`, `feed-synthesis`, `intent-scout`, `wiki-lint` and
`skill-portfolio-review`. They were built against one working notes folder (an Obsidian vault) and
read and write it by path, so they need the same layout in yours.

## The folder they expect

Point `<VAULT_ROOT>` in the skills at your notes folder, and give it these folders:

| Folder | What goes there | Who writes it |
|---|---|---|
| `inbox/` | Captures waiting to be filed: clipped articles, session notes, feed clips | `capture`, `blogwatcher`, and anything else you drop in |
| `sources/` | Raw originals, kept unchanged once filed | `distill` |
| `knowledge/` | The distilled pages: `index.md`, `log.md`, and `concepts/`, `summaries/`, `areas/`, `people/` | `distill`, `project-digest` |
| `knowledge/feeds/` | Feed state and ledgers, such as `blogwatch.md` (the watchlist) and `synthesis.md` | `blogwatcher`, `feed-synthesis`, `intent-scout` |
| `library/` | Reusable assets kept word for word (prompts, templates) | you |
| `private/` | Sensitive material, routed by content | `distill` |
| `output/` | Finished reports and briefings | the skills that write reports |
| `agent-os/Skills/<Category>/<skill>/` | Your skill source tree | you, `skill-builder` |

The skills create a missing state file from their templates on first run (for example,
`blogwatcher` writes an empty watchlist). Start with an empty `inbox/` and `knowledge/index.md`
and let `distill` grow the rest.

## How they fit together

`capture` and `blogwatcher` fill the inbox. `distill` sweeps it: it drops duplicates, files each
item into `sources/` and writes or updates pages in `knowledge/`, and logs every change it makes to
an existing page. `project-digest` adds what your code projects are doing, and `apply-insights`
brings the relevant pages into whatever project you have open. `feed-synthesis` rereads the
harvested feeds each week to find claims they now contradict, and `intent-scout` infers what you
are trying to do with the system and holds each finding until you approve it. `wiki-lint` and
`skill-portfolio-review` check the whole thing for broken links, schema drift and rot.

## Running the checks

`wiki-lint` and `skill-portfolio-review` find the notes folder from their own location by default.
Outside that layout, pass it explicitly:

```bash
python skills/wiki-lint/scripts/wiki_lint.py --vault <path-to-notes> --memory <claude-memory-dir>
```

`skill-portfolio-review` imports the lint engine as a sibling package. Put `lint-engine/` on the
path when you run it:

```bash
PYTHONPATH=lint-engine python skills/skill-portfolio-review/scripts/portfolio_check.py
```
