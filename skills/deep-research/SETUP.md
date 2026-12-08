# Setting up deep-research

deep-research runs on any subject with only web search. Two optional inputs make it sharper.

## Lens pages (optional)

Stage 1 builds an expertise lens. In `subject` mode it searches your knowledge pages for prior work
on the topic. In `pmm` mode (questions about positioning, competitive intel, messaging, audience or
go-to-market) it also reads the pages listed in `references/expertise-anchors.md`. Map each row of
that table to a page of your own: your principles, your voice and lexicon, your background, your
focus areas, your audience evidence.

Without a vault connector, or without those pages, the run uses the fallback doctrine in the same
file and records the gap in `findings.json`. The report says so; nothing breaks.

## Tools

- Search: `web-research` (Exa) preferred, `WebSearch` otherwise.
- Page extraction: `defuddle` if installed, else `web-research`'s contents call or `WebFetch`.
- Video sources: `transcript-pull`.
- Report: `references/report-template.html` is filled by one `node` command (Stage 8). No build
  toolchain is needed.

## Output

Each run writes to `output/deep-research/<topic-slug>-<date>/`: the brief, the lens, the query plan,
`findings.json`, and `report.html`.
