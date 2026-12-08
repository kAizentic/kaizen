#!/usr/bin/env node
// unattended-skill-write-guard.mjs — PreToolUse / Write|Edit|MultiEdit|NotebookEdit|Bash|PowerShell:
// in an UNATTENDED run (CLAUDE_UNATTENDED_ROUTINE set), deny any write under a skills tree —
// the vault source `agent-os/Skills/` and any `.claude/skills/` (runtime, user or project).
// Interactive sessions are untouched: with the variable unset this hook exits immediately.
//
// WHY (the operator, 2026-09-23, option B of three): a skill is the one write in this system that
// becomes live, executable behaviour with no review. The compile watcher publishes any
// `agent-os/Skills/` change to runtime within ~250ms, and the skill then runs in interactive
// sessions with the operator's permissions. Unattended routines read open-web text (intel-scan,
// ai-pulse, blogwatcher clips) under bypassPermissions, so a routine that can write a skill is a
// path from fetched content to executable behaviour. Measured before building (every headless
// transcript since 2026-07-12): 0 legitimate unattended skill writes, and 6 off-task ones — a
// scheduled meeting-sync run on 2026-07-17 wrote a new component into site-harvest and edited its
// INDEX / CHANGELOG / guardrails. Memory and CLAUDE.md were deliberately left writable (option B).
// Ledger: OPP-pmpa-persistent-memory-poisoning-claude-code / OPP-hook-routearound-audit.
//
// PREREQUISITE, measured 2026-09-23: user-scope PreToolUse hooks DO fire in headless
// bypassPermissions runs, including inside spawned subagents (issue #43772 does not reproduce on
// 2.1.280). Coverage is only as wide as the variable: every headless launcher must set
// CLAUDE_UNATTENDED_ROUTINE (routine-lib.ps1 Invoke-Routine, the direct-launch run-*.ps1 scripts,
// claude-import-probe.ps1, snapshot-cc-insights.ps1, vault-daily-sweep.mjs — audited the same day).
//
// SHELL JUDGEMENT IS BY WRITE TARGET, not by mention. The first version denied any command that
// named a skills path AND contained a write-shaped operation; a backtest over every headless tool
// call on record denied ~90 legitimate ones — chiefly blogwatcher running its own
// `~/.claude/skills/blogwatcher/scripts/read_feed.py … > /tmp/out.json` and routines listing
// `~/.claude/skills` into a scratch file. Running or reading a skill is not writing one. So each
// shell segment is parsed and only the path a write lands on is judged: redirection / tee targets,
// the destination of cp/install/rsync, every operand of rm/mv/touch/mkdir/…, in-place sed/perl
// operands, git working-tree subcommands, PowerShell write cmdlets, and inline interpreter code
// (heredoc / -c / -e) that passes a skills path to a write call.
//
// CEILING, stated so it is visible rather than implied: a script file that opens the path itself
// (`py fix.py`) is not seen; nor is a path assembled at run time, a mid-command `cd`, or a broad
// `git checkout -- .` from the vault root. The compiler (`compile-skills.mjs`) is deliberately not
// blocked — it only republishes guarded source. A speed bump that logs, not a sandbox.
//
// FAIL-OPEN on internal error, like every other guard here — but every denial is appended to
// ~/.claude/unattended-skill-write-guard.log (override: UNATTENDED_GUARD_LOG, used by tests), so
// an attempt is visible after the fact instead of vanishing into one routine's run log.

import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const ROUTINE = process.env.CLAUDE_UNATTENDED_ROUTINE || "";
if (!ROUTINE) process.exit(0);

const LOG = process.env.UNATTENDED_GUARD_LOG ||
  path.join(os.homedir(), ".claude", "unattended-skill-write-guard.log");
const HOME = os.homedir().replace(/\\/g, "/").toLowerCase();

// ---------------------------------------------------------------- path judgement
function norm(p) {
  let n = String(p || "").trim().replace(/^['"]|['"]$/g, "").replace(/\\+/g, "/").toLowerCase();
  n = n.replace(/^\/([a-z])\//, "$1:/");               // Git Bash /c/Users -> c:/users
  n = n.replace(/^~(?=\/|$)/, HOME).replace(/^\$home(?=\/|$)/, HOME).replace(/^\$env:userprofile(?=\/|$)/, HOME);
  return n;
}
function resolve(p, cwd) {
  const n = norm(p);
  if (!n) return "";
  if (/^([a-z]:\/|\/)/.test(n)) return n;
  const c = norm(cwd).replace(/\/+$/, "");
  return c ? c + "/" + n.replace(/^\.\//, "") : n;
}
// The skill source folder, relative or absolute; matched as a path segment anywhere.
// Override with SKILL_SOURCE_DIR when the source tree lives elsewhere.
const SOURCE = (process.env.SKILL_SOURCE_DIR || "agent-os/Skills")
  .replace(/\\+/g, "/").replace(/\/+$/, "").toLowerCase();
const escRe = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const PROTECTED = [new RegExp("(^|/)" + escRe(SOURCE) + "(/|$)"), /(^|\/)\.claude\/skills(\/|$)/];
const isProtected = (p) => !!p && PROTECTED.some((re) => re.test(p));
const hits = (tok, cwd) => isProtected(resolve(tok, cwd));

// ---------------------------------------------------------------- shell parsing
// Tokens: "…" | '…' | bare. Good enough for command lines; not a full shell grammar.
function tokenize(seg) {
  const out = [];
  const re = /"((?:[^"\\]|\\.)*)"|'([^']*)'|(\S+)/g;
  let m;
  while ((m = re.exec(seg)) !== null) out.push(m[1] ?? m[2] ?? m[3]);
  return out;
}
// Split on && || ; | and newlines that are OUTSIDE quotes.
function segments(cmd) {
  const segs = [];
  let cur = "", q = null;
  for (let i = 0; i < cmd.length; i++) {
    const ch = cmd[i];
    if (q) { cur += ch; if (ch === q && cmd[i - 1] !== "\\") q = null; continue; }
    if (ch === '"' || ch === "'") { q = ch; cur += ch; continue; }
    if (ch === "\n" || ch === ";" || ch === "|" || (ch === "&" && cmd[i + 1] === "&")) {
      if (cur.trim()) segs.push(cur);
      cur = "";
      if ((ch === "&" || ch === "|") && cmd[i + 1] === ch) i++;
      continue;
    }
    cur += ch;
  }
  if (cur.trim()) segs.push(cur);
  return segs;
}
// Heredoc bodies are interpreter input (checked as inline code), not shell commands.
const HEREDOC = /<<-?\s*(['"]?)([A-Za-z_]\w*)\1[^\n]*\n([\s\S]*?)\n[ \t]*\2[ \t]*(?=\n|$)/g;

const WRITE_CALL = /\b(open|io\.open|codecs\.open|Path|write_text|write_bytes|writeFileSync|appendFileSync|copyFileSync|cpSync|renameSync|rmSync|unlinkSync|mkdirSync|rmdirSync|createWriteStream|shutil\.(?:copy\w*|move|rmtree)|os\.(?:remove|unlink|rename|replace|makedirs|mkdir|rmdir))\s*\(\s*([^,)]*)/g;

// The paren-balanced argument list of the call whose name ends at `from` (the `(` position).
function callArgs(code, from) {
  let depth = 0, q = null;
  for (let i = from; i < code.length && i < from + 2000; i++) {
    const ch = code[i];
    if (q) { if (ch === q && code[i - 1] !== "\\") q = null; continue; }
    if (ch === '"' || ch === "'") { q = ch; continue; }
    if (ch === "(") depth++;
    else if (ch === ")" && --depth === 0) return code.slice(from + 1, i);
  }
  return code.slice(from + 1, from + 200);
}
// open()/io.open()/codecs.open() only write with a w/a/x/+ mode — judged on THIS call's own
// arguments. (Scanning a fixed window after the call read a later `'why_frozen'` as mode "w" —
// a backtest false positive, 2026-09-23.)
function openWrites(code, m) {
  const args = callArgs(code, code.indexOf("(", m.index));
  const kw = /\bmode\s*=\s*r?['"]([^'"]*)['"]/.exec(args);
  const pos = /^[^,]*,\s*r?['"]([^'"]*)['"]/.exec(args);
  const mode = kw ? kw[1] : pos ? pos[1] : "r";
  return /[wax+]/.test(mode);
}

// Inline code writes a skills path if a write call's first argument is (or names a variable
// holding) a protected path literal. A path literal merely appearing in text being written
// elsewhere (a log line that mentions `agent-os/Skills/...`) does not count.
function inlineCodeWrites(code, cwd) {
  const vars = new Set();
  for (const m of code.matchAll(/\b([A-Za-z_]\w*)\s*=\s*(?:Path\(\s*)?r?(['"`])([^'"`\n]+)\2/g)) {
    if (hits(m[3], cwd)) vars.add(m[1]);
  }
  for (const m of code.matchAll(WRITE_CALL)) {
    const arg = m[2].trim();
    const lit = /^(?:Path\(\s*)?r?(['"`])([^'"`]+)\1/.exec(arg);
    if (lit && hits(lit[2], cwd)) {
      // `open(p)` / `open(p, 'r')` read; only flag open() with a write mode. Other calls write.
      if (/^(open|io\.open|codecs\.open)$/.test(m[1]) && !openWrites(code, m)) continue;
      return true;
    }
    const v = /^([A-Za-z_]\w*)\b/.exec(arg);
    if (v && vars.has(v[1])) {
      if (/^(open|io\.open|codecs\.open)$/.test(m[1]) && !openWrites(code, m)) continue;
      return true;
    }
  }
  // Path(x).write_text(...) with x a protected var/literal
  for (const m of code.matchAll(/Path\(\s*([^)]+)\)\s*\.\s*(write_text|write_bytes|unlink|rename|replace|mkdir|touch)\b/g)) {
    const a = m[1].trim();
    const lit = /^r?(['"])([^'"]+)\1/.exec(a);
    if ((lit && hits(lit[2], cwd)) || vars.has(a)) return true;
  }
  return false;
}

const ANY_OPERAND = new Set(["rm", "rmdir", "mv", "touch", "mkdir", "truncate", "chmod", "chown", "ln", "unlink", "shred"]);
const DEST_OPERAND = new Set(["cp", "install", "rsync", "scp"]);
const GIT_WRITE = /^(checkout|restore|reset|stash|clean|apply|am|mv|rm|merge|pull|rebase|cherry-pick|revert|switch)$/;
const PS_WRITE = /^(set-content|add-content|out-file|new-item|ni|remove-item|rm|del|ri|copy-item|cp|copy|cpi|move-item|mv|move|mi|rename-item|ren|rni|clear-content|clc|expand-archive|export-csv|export-clixml)$/;

function segmentWrites(seg, cwd, isPS) {
  const toks = tokenize(seg);
  // Redirection targets: `> f`, `>> f`, `>f`, `2> f`, `&> f`; not `>&2`, `2>&1`, `> /dev/null`.
  for (let i = 0; i < toks.length; i++) {
    const t = toks[i];
    const m = /^(?:\d|&)?>>?(.*)$/.exec(t);
    if (!m) continue;
    if (m[1].startsWith("&")) continue;
    const target = m[1] || toks[i + 1] || "";
    if (/^\/dev\/null$|^\$null$|^nul$/i.test(target)) continue;
    if (hits(target, cwd)) return true;
  }
  let k = 0;
  while (k < toks.length && /^[A-Za-z_]\w*=/.test(toks[k])) k++;      // VAR=x prefixes
  if (/^(sudo|command|builtin|exec|nohup|time|env)$/.test(toks[k] || "")) k++;
  const cmd = String(toks[k] || "").replace(/^.*[\\/]/, "").toLowerCase();
  const args = toks.slice(k + 1).filter((a) => !/^(?:\d|&)?>>?/.test(a));
  const operands = args.filter((a) => !/^-/.test(a));

  if (cmd === "tee") return operands.some((a) => hits(a, cwd));
  if (ANY_OPERAND.has(cmd) && !isPS) return operands.some((a) => hits(a, cwd));
  if (DEST_OPERAND.has(cmd) && !isPS) {
    const tIdx = args.findIndex((a) => a === "-t" || a === "--target-directory");
    if (tIdx >= 0 && hits(args[tIdx + 1], cwd)) return true;
    return operands.length > 1 && hits(operands[operands.length - 1], cwd);
  }
  if (cmd === "dd") return args.some((a) => /^of=/.test(a) && hits(a.slice(3), cwd));
  if ((cmd === "sed" || cmd === "perl") && args.some((a) => /^-[a-zA-Z]*i/.test(a) || a === "--in-place")) {
    return operands.some((a) => hits(a, cwd));
  }
  if ((cmd === "tar" && args.some((a) => /^-?[a-z]*x/.test(a))) || cmd === "unzip" || cmd === "7z") {
    return args.some((a) => hits(a.replace(/^-[Cd]/, ""), cwd));
  }
  if (cmd === "git" && GIT_WRITE.test((operands[0] || "").toLowerCase())) {
    return operands.slice(1).some((a) => hits(a, cwd));
  }
  if (PS_WRITE.test(cmd) && (isPS || /-/.test(toks[k] || ""))) {
    if (/^(copy-item|cp|copy|cpi)$/.test(cmd)) {
      const d = args.findIndex((a) => /^-dest/i.test(a));
      if (d >= 0) return hits(args[d + 1], cwd);
      return operands.length > 1 && hits(operands[1], cwd);
    }
    return args.some((a) => !/^-/.test(a) && hits(a, cwd));
  }
  // .NET static writers in PowerShell: [IO.File]::WriteAllText('path', …)
  const dn = /\[(?:System\.)?IO\.(?:File|Directory)\]::(Write\w*|Append\w*|Copy|Move|Delete|Create\w*)\(\s*(['"])([^'"]+)\2/i.exec(seg);
  if (dn && hits(dn[3], cwd)) return true;
  // Inline interpreter code on the command line: py -c "…", node -e "…", powershell -Command "…"
  const ci = args.findIndex((a) => /^(-c|-e|--eval|-command)$/i.test(a));
  if (ci >= 0 && args[ci + 1]) {
    if (/^(powershell|powershell\.exe|pwsh|pwsh\.exe)$/.test(cmd)) {
      if (shellWrites(args[ci + 1], cwd, true)) return true;     // -Command carries PowerShell
    } else if (inlineCodeWrites(args[ci + 1], cwd)) return true;
  }
  return false;
}

function shellWrites(cmd, cwd, isPS) {
  const bodies = [];
  const head = cmd.replace(HEREDOC, (m, q, tag, body) => { bodies.push(body); return m.split("\n")[0]; });
  if (bodies.some((b) => inlineCodeWrites(b, cwd))) return true;
  let c = cwd;
  const segs = segments(head);
  for (let i = 0; i < segs.length; i++) {
    const s = segs[i].trim();
    // Honour a LEADING cd only (cwd for the rest of the command); later cds are ambiguous.
    const cd = /^(?:cd|Set-Location|sl|pushd|chdir)\s+(?:\/d\s+)?(.+)$/i.exec(s);
    if (cd && i === 0) { c = resolve(tokenize(cd[1])[0] || "", cwd); continue; }
    if (segmentWrites(s, c, isPS)) return true;
  }
  return false;
}

// ---------------------------------------------------------------- hook entry
function emit(input) {
  try {
    if (!input) return done();
    let data;
    try { data = JSON.parse(input); } catch { return done(); }
    const tool = String(data.tool_name || "");
    const ti = data.tool_input || {};
    const cwd = String(data.cwd || "");

    if (/^(Write|Edit|MultiEdit|NotebookEdit)$/.test(tool)) {
      const target = ti.file_path || ti.notebook_path || "";
      if (hits(target, cwd)) return deny(tool, String(target));
      return done();
    }
    if (tool === "Bash" || tool === "PowerShell") {
      const cmd = String(ti.command || "");
      if (cmd && shellWrites(cmd, cwd, tool === "PowerShell")) return deny(tool, cmd);
      return done();
    }
    return done();
  } catch {
    process.exit(0); // fail open; see header
  }
}

function deny(tool, what) {
  try {
    fs.appendFileSync(LOG, new Date().toISOString() + "\t" + ROUTINE + "\t" + tool + "\t" +
      String(what).replace(/\s+/g, " ").slice(0, 200) + "\n");
  } catch { /* logging is best-effort */ }
  return done({
    hookSpecificOutput: {
      hookEventName: "PreToolUse",
      permissionDecision: "deny",
      permissionDecisionReason:
        "Unattended routine (" + ROUTINE + ") may not modify skills (`agent-os/Skills/` or any " +
        "`.claude/skills/`). A skill change becomes live executable behaviour with no review, so " +
        "skill edits happen only in an interactive session. If this run found something a skill " +
        "should change, write a capture note to inbox/ describing the change and why, and " +
        "continue the rest of the routine. Do not retry this write another way. " +
        "(~/.claude/hooks/unattended-skill-write-guard.mjs)",
    },
  });
}

function done(payload) {
  try { if (payload) process.stdout.write(JSON.stringify(payload)); } catch { /* ignore */ }
  process.exit(0);
}

const chunks = [];
process.stdin.on("data", (c) => chunks.push(c));
process.stdin.on("end", () => emit(Buffer.concat(chunks).toString("utf8").replace(/^\uFEFF/, "")));
process.stdin.on("error", () => emit(""));
