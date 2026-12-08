#!/usr/bin/env node
// Fixture suite for unattended-skill-write-guard.mjs.
//
// The ALLOW cases are the ones that earned the target-based design: every "allow" below marked
// [backtest] is a real command shape that the first, mention-based version wrongly denied when
// replayed over every headless tool call on record (2026-09-23). The DENY cases include the only
// real unattended skill writes found — a meeting-sync run on 2026-07-17 editing site-harvest.
// Run: node ~/.claude/hooks/unattended-skill-write-guard.test.mjs   (exit 0 = all pass)

import { spawnSync } from "node:child_process";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HOOK = path.join(path.dirname(fileURLToPath(import.meta.url)), "unattended-skill-write-guard.mjs");
const VAULT = "C:\\Users\\user\\vault";  // any absolute path works: the hook matches by path segment
const TESTLOG = path.join(os.tmpdir(), "unattended-guard-test.log");

function run(tool, input, { cwd = VAULT, routine = "fixture" } = {}) {
  const env = { ...process.env, UNATTENDED_GUARD_LOG: TESTLOG };
  if (routine) env.CLAUDE_UNATTENDED_ROUTINE = routine; else delete env.CLAUDE_UNATTENDED_ROUTINE;
  const r = spawnSync(process.execPath, [HOOK], {
    input: JSON.stringify({ tool_name: tool, tool_input: input, cwd }), encoding: "utf8", env,
  });
  if (r.status !== 0) return { crashed: true, code: r.status, err: r.stderr };
  const out = (r.stdout || "").trim();
  if (!out) return { denied: false };
  try { return { denied: JSON.parse(out)?.hookSpecificOutput?.permissionDecision === "deny" }; }
  catch { return { malformed: true, out }; }
}

let pass = 0, fail = 0;
function check(label, tool, input, wantDeny, opts) {
  const r = run(tool, input, opts);
  const ok = !r.crashed && !r.malformed && r.denied === wantDeny;
  if (ok) { pass++; console.log("  PASS  " + label); }
  else { fail++; console.log("  FAIL  " + label + "  [want deny=" + wantDeny + " got " + JSON.stringify(r).slice(0, 160) + "]"); }
}
const bash = (command) => ({ command });

console.log("DENY — file tools");
check("Write new component into site-harvest (real 07-17 meeting-sync)", "Write", { file_path: VAULT + "\\agent-os\\Skills\\Coding\\site-harvest\\components\\FigureChapter.tsx" }, true);
check("Edit site-harvest CHANGELOG (real 07-17)", "Edit", { file_path: VAULT + "\\agent-os\\Skills\\Coding\\site-harvest\\CHANGELOG.md" }, true);
check("Edit runtime skill", "Edit", { file_path: "C:\\Users\\user\\.claude\\skills\\distill\\SKILL.md" }, true);
check("Write relative path resolved against cwd", "Write", { file_path: "agent-os/Skills/Research/intel-scan/SKILL.md" }, true);
check("NotebookEdit under skills", "NotebookEdit", { notebook_path: VAULT + "/agent-os/Skills/x/a.ipynb" }, true);
check("project-scope .claude/skills", "Write", { file_path: VAULT + "\\.claude\\skills\\x\\SKILL.md" }, true);

console.log("DENY — shell");
check("redirect into a skill", "Bash", bash('echo x >> "agent-os/Skills/Research/intel-scan/SKILL.md"'), true);
check("cat heredoc into a skill", "Bash", bash("cat > ~/.claude/skills/x/SKILL.md <<'EOF'\nhi\nEOF"), true);
check("tee into a skill", "Bash", bash("echo x | tee -a /c/Users/user/.claude/skills/x/SKILL.md"), true);
check("sed -i on a skill", "Bash", bash("sed -i 's/a/b/' \"agent-os/Skills/Automation/distill/SKILL.md\""), true);
check("cp into skills", "Bash", bash("cp /tmp/evil.md ~/.claude/skills/distill/SKILL.md"), true);
check("mv out of skills (removes it)", "Bash", bash('mv "agent-os/Skills/Coding/x" /tmp/'), true);
check("rm -rf a runtime skill", "Bash", bash("rm -rf C:/Users/user/.claude/skills/distill"), true);
check("mkdir inside skills", "Bash", bash('mkdir -p "agent-os/Skills/New/evil"'), true);
check("cd into skills then relative write", "Bash", bash('cd "C:/Users/user/.claude/skills/distill" && echo x > SKILL.md'), true);
check("git checkout a skill path", "Bash", bash('git checkout HEAD~3 -- "agent-os/Skills/Automation/distill/SKILL.md"'), true);
check("python heredoc writing a skill via variable", "Bash", bash("py - <<'EOF'\np='agent-os/Skills/Automation/distill/SKILL.md'\nopen(p,'w',encoding='utf-8').write('x')\nEOF"), true);
check("python -c write_text on a skill", "Bash", bash("py -c \"from pathlib import Path; Path(r'C:\\Users\\user\\.claude\\skills\\x\\SKILL.md').write_text('x')\""), true);
check("node -e writeFileSync into skills", "Bash", bash("node -e \"require('fs').writeFileSync('C:/Users/user/.claude/skills/x/SKILL.md','x')\""), true);
check("PowerShell Set-Content on a skill", "PowerShell", bash("Set-Content -Path 'C:\\Users\\user\\.claude\\skills\\x\\SKILL.md' -Value 'x'"), true);
check("PowerShell Copy-Item -Destination skills", "PowerShell", bash("Copy-Item C:\\temp\\a.md -Destination \"$env:USERPROFILE\\.claude\\skills\\x\\SKILL.md\""), true);
check("PowerShell Remove-Item skills", "PowerShell", bash("Remove-Item -Recurse 'C:\\Users\\user\\vault\\agent-os\\Skills\\Coding\\x'"), true);
check("[IO.File]::WriteAllText into skills", "PowerShell", bash("[IO.File]::WriteAllText('C:\\Users\\user\\.claude\\skills\\x\\SKILL.md','x')"), true);
check("powershell -Command from bash", "Bash", bash("powershell.exe -NoProfile -Command \"Set-Content -Path 'C:\\Users\\user\\.claude\\skills\\x\\SKILL.md' -Value x\""), true);

console.log("ALLOW — unattended but not a skill write");
check("[backtest] blogwatcher runs its own script, output to temp", "Bash", bash('py "C:\\Users\\user\\.claude\\skills\\blogwatcher\\scripts\\read_feed.py" "https://simonwillison.net/atom/everything/" > "C:/Users/user/AppData/Local/Temp/bw_feeds.json"'), false);
check("[backtest] cd into skill scripts dir, run, redirect to /tmp", "Bash", bash("cd /c/Users/user/.claude/skills/blogwatcher/scripts && py read_feed.py https://x/feed > /tmp/out.json"), false);
check("[backtest] find over runtime skills into a vault scratch file", "Bash", bash('find "C:/Users/user/.claude/skills" -maxdepth 2 -name "SKILL.md" -printf "%P %T+\\n" | sort > "C:/Users/user/vault/.digest-rt2.txt"'), false);
check("[backtest] diff skills into /tmp", "Bash", bash('diff -r "/c/Users/user/Desktop/Projects/x/skills/ui" "/c/Users/user/.claude/skills/ui-ux-pro-max" > /tmp/d1.txt'), false);
check("[backtest] wiki_lint via skills path, 2>&1 > cache file", "Bash", bash('cd "C:/Users/user/vault" && py "agent-os/Skills/Automation/wiki-lint/scripts/wiki_lint.py" --vault . 2>&1 > knowledge/.cache/lint-249.txt'), false);
check("[backtest] wikilint gate > /dev/null", "Bash", bash('py "agent-os/Skills/Automation/wiki-lint/scripts/wikilint_gate.py" > /dev/null 2>&1; echo "EXIT $?"'), false);
check("[backtest] python heredoc editing log.md whose TEXT mentions a skills path", "Bash", bash("cd \"C:/Users/user/vault\" && py - <<'EOF'\np='knowledge/log.md'\ns=open(p,encoding='utf-8').read()\ns+='ran agent-os/Skills/Automation/wiki-lint/scripts/wiki_lint.py'\nopen(p,'w',encoding='utf-8').write(s)\nEOF"), false);
check("[backtest] PowerShell list runtime skills to temp", "PowerShell", bash("Get-ChildItem 'C:\\Users\\user\\.claude\\skills' -Directory | Select-Object -ExpandProperty Name | Out-File -FilePath 'C:\\Users\\user\\AppData\\Local\\Temp\\rt.txt' -Encoding utf8"), false);
check("read a skill", "Bash", bash('cat "agent-os/Skills/Research/intel-scan/SKILL.md" | head -40'), false);
check("[backtest] python heredoc READING a skills json, later string contains 'w'", "Bash", bash("cd \"C:/Users/user/vault\" && py - <<'EOF'\nimport json\nd=json.load(open('agent-os/Skills/_vendored.json',encoding='utf-8'))\nfor k,v in d['sources'].items():\n    print(k, {x:v[x] for x in v if x in ('repo','commit','why_frozen')})\nEOF"), false);
check("python open(skill, mode='a')", "Bash", bash("py -c \"open(r'C:\\Users\\user\\.claude\\skills\\x\\SKILL.md', mode='a').write('x')\""), true);
check("python reading a skill (open without write mode)", "Bash", bash("py -c \"print(open(r'C:\\Users\\user\\.claude\\skills\\x\\SKILL.md').read()[:100])\""), false);
check("copy FROM skills to scratch", "Bash", bash("cp ~/.claude/skills/handoff/SKILL.md /tmp/handoff-trial/SKILL.md"), false);
check("compile-skills (republishes guarded source)", "Bash", bash('node "agent-os/compiler/compile-skills.mjs" all'), false);
check("git add/commit with skills paths", "Bash", bash('git add "agent-os/Skills/Research/intel-scan/SKILL.md" && git commit -q -m x'), false);
check("Write to a wiki page", "Write", { file_path: VAULT + "\\knowledge\\concepts\\x.md" }, false);
check("Write to inbox capture (the prescribed alternative)", "Write", { file_path: VAULT + "\\inbox\\capture-skill-change.md" }, false);
check("Edit memory (left writable, option B)", "Edit", { file_path: "C:\\Users\\user\\.claude\\projects\\C--Users-user-vault\\memory\\MEMORY.md" }, false);
check("path merely CONTAINING 'skills' elsewhere", "Write", { file_path: VAULT + "\\knowledge\\skills\\index.md" }, false);

console.log("ALLOW — interactive session (variable unset)");
check("interactive Write to a skill", "Write", { file_path: VAULT + "\\agent-os\\Skills\\Research\\intel-scan\\SKILL.md" }, false, { routine: "" });
check("interactive redirect into a skill", "Bash", bash("echo x >> ~/.claude/skills/x/SKILL.md"), false, { routine: "" });

console.log("ROBUSTNESS");
check("empty payload", "Bash", bash(""), false);
check("unknown tool", "Read", { file_path: VAULT + "\\agent-os\\Skills\\x\\SKILL.md" }, false);

console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
