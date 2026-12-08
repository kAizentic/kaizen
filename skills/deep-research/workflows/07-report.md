# Stage 8 — Visual Report

**Goal:** render `findings.json` (with the Cost panel from `cost-frame.json`) as a single
self-contained interactive HTML report organized by outcome. Required contents and design direction
are in `references/report-spec.md`.

## Default path — the bundled template (use this unless asked otherwise)

`references/report-template.html` **is the default report design** — a refined, editorial
"intelligence dossier": dark masthead + stat strip, sticky outcome filter with counts, a
confidence sort, and per-outcome sections. It renders findings generically from the inlined
JSON and **auto-structures the "Recommended Offerings" bucket** — it parses the `PACKAGED:` /
`MANAGED TIER:` / `BUYER/USE CASE:` / `DELIVERY:` / `WHY NOW:` labels inside each offering's
`claim` into a labeled spec grid + a "why it wins now" callout + a confidence meter. (So write
offering claims with those labels.) It needs no build toolchain.

1. **Inject the data and write the report.** Copy the template, replace the single
   `__FINDINGS_JSON__` placeholder with the literal contents of `findings.json` — **merging the cost
   framing in first** so the template can render the Cost panel: attach `cost-frame.json` (if present)
   onto the findings object as `cost_frame` before inlining. Write to `<run>/report.html`. Validate
   first (`JSON.parse` both; syntax-check the app `<script>`):
   ```bash
   node -e 'const fs=require("fs");const t=fs.readFileSync(TEMPLATE,"utf8");
     const f=JSON.parse(fs.readFileSync(RUN+"/findings.json","utf8"));
     try{f.cost_frame=JSON.parse(fs.readFileSync(RUN+"/cost-frame.json","utf8"));}catch(e){}
     fs.writeFileSync(RUN+"/report.html",t.replace("__FINDINGS_JSON__",JSON.stringify(f)));'
   ```
   The bundled template renders a **Cost / Economics panel** from `data.cost_frame` when present (see
   `references/report-spec.md`); if a template copy predates the panel, add it or use the richer path.
   Optional: set `findings.json.report_title` to override the masthead headline (defaults to `topic`).
2. **Store in the reports library (every run — required).** Also write the same file to the flat
   reports folder so all reports collect in one place:
   `mkdir -p "output/research" && cp "<run>/report.html" "output/research/<topic-slug>-<YYYY-MM-DD>.html"`
   (use the **run's date** so the filename matches the run folder).
3. **Auto-open in Chrome (required — do not ask first).** Per the user's standing preference, open
   the finished report automatically. The Chrome extension blocks `file://`, so serve the reports
   folder over localhost in the background and navigate a fresh MCP tab to it, then screenshot to
   confirm it rendered:
   ```bash
   cd "output/research" && node -e 'const h=require("http"),f=require("fs"),p=require("path");
     h.createServer((q,r)=>{let u=decodeURIComponent(q.url.split("?")[0]);if(u==="/")u="/index.html";
     f.readFile(p.join(process.cwd(),u),(e,d)=>{if(e){r.writeHead(404);r.end();return;}
     r.writeHead(200,{"Content-Type":u.endsWith(".html")?"text/html":"application/octet-stream"});r.end(d);});
     }).listen(8731,"127.0.0.1",()=>console.log("http://127.0.0.1:8731"));' &
   ```
   Then `navigate` the tab to `http://127.0.0.1:8731/<topic-slug>-<date>.html`. Leave the server
   up; tell the user they can also double-click the file (file:// works outside the extension).
4. **Present** `report.html` as the deliverable. Don't pre-test beyond the render screenshot; fix
   only if something is visibly broken.

## Richer path (optional) — web-artifacts-builder
Only when the user wants a bespoke React build beyond the template, build with
``web-artifacts-builder`` + ``frontend-design`` to the same `report-spec.md` contract, then
bundle to one self-contained file. Heed the Windows/pnpm build notes below. The template path is
preferred by default because it is faster, deterministic, and toolchain-free.

## Optional — persist provenance
If the user wants it kept, distill a short `research-note.md` (topic, exec summary, link to the
run folder) and hand it to ``capture`` for the vault inbox. **Never** write vault pages
directly from this pipeline.

## Build notes (Windows + pnpm) — learned from the first real run
The `web-artifacts-builder` toolchain (pnpm + Parcel) hits several Windows gotchas. To avoid
re-discovering them:
- **Build at a SHORT path** (e.g. `C:\pmmb`), NOT the deep scratchpad path. Parcel's
  extended-length path handling corrupts long paths (`C:\?\C:\…` ENOENT). Keep `node_modules`
  out of the the cloud-sync folder vault regardless.
- **Don't move a pnpm project after install** — it breaks the symlink farm. If you must, re-run
  `pnpm install` at the destination.
- **pnpm needs non-interactive flags:** run installs with `CI=true` (auto-confirms the
  `node_modules` purge), and add a project `.npmrc` with `verify-deps-before-run=false` (so
  `pnpm exec` doesn't run a failing pre-flight install check).
- **Ignored build scripts are fine for a `build`:** the `ERR_PNPM_IGNORED_BUILDS` warning for
  `@swc/core`/`lmdb`/`@parcel/watcher` doesn't block `parcel build` (they ship prebuilt
  binaries; the watcher is only for watch mode).
- **Invoke binaries directly** to bypass pnpm's exec gate:
  `node node_modules/parcel/lib/bin.js build index.html --dist-dir dist --no-source-maps`, then
  `node node_modules/html-inline/bin/cmd.js -i dist/index.html -b dist > bundle.html`.
- **`index.html`:** delete the Vite template's `<link rel="icon" href="/favicon.svg">` line —
  the missing asset breaks the Parcel build (and shows as a harmless favicon 404 at view time).
- **Import data as JSON:** copy `findings.json` into `src/` and `import findings from
  './findings.json'` — Parcel inlines it, keeping the bundle self-contained.
- **Verify render**, not just file size: `file://` is blocked by both the Chrome extension and
  Playwright, so serve the folder (`node`-based static server) and open `http://127.0.0.1:PORT/`.
- **Graceful degradation:** if the toolchain fails, fall back to a hand-built single-file HTML
  (vanilla JS + inlined JSON) — still satisfies "single self-contained interactive HTML."

## Done
The run folder now holds the full, resumable trail: `brief.md` → `expertise-lens.md` →
`query-plan.json` → `findings.json` → `cost-frame.json` → `report.html`.
