#!/usr/bin/env node
"use strict";

const { spawnSync } = require("child_process");
const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..");
const { renderCodexDir } = require("./subagent-render");
const GENERATED_CODEX_REL = "tool-subagents/.generated/codex";

function usage() {
  console.log(`Usage:
  node scripts/create-specialist-agent.js <agent-name> [--domain "..."] [--description "..."] [--force] [--dry-run]
  node scripts/create-specialist-agent.js --sync-tool-configs [project]
  node scripts/create-specialist-agent.js --apply-subagents <codex|cursor|claude|all> [project]
  node scripts/create-specialist-agent.js --apply-subagents <codex|cursor|claude> --target <dir>
  node scripts/create-specialist-agent.js --render-codex [dir] [--source <tool-subagents dir>]

The Codex agent TOML is generated from tool-subagents/<name>.md and is never
committed: --render-codex writes it to tool-subagents/.generated/codex/ (or
[dir]); setup and sync scripts run it before linking .codex/agents there.
Renders produce only the files each provider actually reads: codex gets
generated *.toml, cursor and claude get *.md ('all' applies each provider's
own rule to its own project-relative directory). For claude and
cursor, the rendered *.md frontmatter drops the toolkit-only 'readonly' and
'tier' keys and writes the provider's model for the tier ('haiku', 'sonnet' or
'opus' for claude; 'fast' for a light cursor agent, 'inherit' otherwise) so the
cost intent survives the render; the canonical tool-subagents/*.md source is untouched.
--target <dir> renders a single provider (not 'all') into an explicit
directory (e.g. ~/.claude/agents) instead of "<project>/.codex|.cursor|.claude/agents";
see docs/global-install.md for the optional provider-rendered agent copies.
`);
}

function fail(message) {
  console.error(`FAIL: ${message}`);
  process.exit(1);
}

function safeRepoPath(relativePath) {
  if (path.isAbsolute(relativePath) || relativePath.split(/[\\/]+/).includes("..")) {
    fail(`refusing path outside repository: ${relativePath}`);
  }
  // nosemgrep: javascript.lang.security.audit.path-traversal.path-join-resolve-traversal.path-join-resolve-traversal
  const resolved = path.resolve(ROOT, relativePath);
  if (resolved !== ROOT && !resolved.startsWith(`${ROOT}${path.sep}`)) {
    fail(`refusing path outside repository: ${relativePath}`);
  }
  return resolved;
}

function resolveProjectPath(projectArg) {
  const raw = projectArg || ".";
  // nosemgrep: javascript.lang.security.audit.path-traversal.path-join-resolve-traversal.path-join-resolve-traversal
  const resolved = path.resolve(ROOT, raw);
  if (!fs.existsSync(resolved) || !fs.statSync(resolved).isDirectory()) {
    fail(`project directory not found: ${raw}`);
  }
  return resolved;
}

function parseFlags(argv) {
  const flags = { _: [] };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (!arg.startsWith("--")) {
      flags._.push(arg);
      continue;
    }
    const key = arg.slice(2);
    if (key === "force" || key === "dry-run") {
      // Normalize kebab-case flags to the camelCase keys consumers read.
      flags[key === "dry-run" ? "dryRun" : key] = true;
      continue;
    }
    const value = argv[i + 1];
    if (!value || value.startsWith("--")) {
      fail(`--${key} requires a value`);
    }
    flags[key] = value;
    i += 1;
  }
  return flags;
}

function ensureKebabName(name) {
  if (!/^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$/.test(name)) {
    fail(`agent name must be kebab-case and start with a letter: ${name}`);
  }
}

function titleCase(name) {
  return name
    .split("-")
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

// Dry run: report what writeFile would do; never writes.
function describeWrite(relativePath, force) {
  const exists = fs.existsSync(safeRepoPath(relativePath));
  const verb = exists ? (force ? "WOULD UPDATE" : "SKIP exists") : "WOULD CREATE";
  console.log(`${verb}: ${relativePath}`);
}

function writeFile(relativePath, content, options) {
  if (options.dryRun) {
    describeWrite(relativePath, options.force);
    return;
  }
  const target = safeRepoPath(relativePath);
  fs.mkdirSync(path.dirname(target), { recursive: true });
  // Create exclusively ("wx") so a file that appears between a check and the write is never overwritten.
  try {
    fs.writeFileSync(target, content, { encoding: "utf8", flag: "wx" });
    console.log(`CREATE: ${relativePath}`);
    return;
  } catch (err) {
    if (err.code !== "EEXIST") {
      throw err;
    }
  }
  if (!options.force) {
    console.log(`SKIP exists: ${relativePath}`);
    return;
  }
  fs.writeFileSync(target, content, "utf8");
  console.log(`UPDATE: ${relativePath}`);
}

function runPowerShell(args, cwd = ROOT) {
  const result = spawnSync("powershell.exe", args, {
    cwd,
    stdio: "inherit",
    shell: false,
  });
  if (result.error) {
    fail(`powershell.exe failed to start: ${result.error.message}`);
  }
  if (result.status !== 0) {
    fail(`powershell.exe ${args.join(" ")} exited ${result.status}`);
  }
}

function runBash(args, cwd = ROOT) {
  const result = spawnSync("bash", args, {
    cwd,
    stdio: "inherit",
    shell: false,
  });
  if (result.error) {
    fail(`bash failed to start: ${result.error.message}`);
  }
  if (result.status !== 0) {
    fail(`bash ${args.join(" ")} exited ${result.status}`);
  }
}

function runToolkitSync(projectArg) {
  const project = projectArg || ".";
  if (process.platform === "win32") {
    runPowerShell([
      "-NoProfile",
      "-ExecutionPolicy",
      "Bypass",
      "-File",
      safeRepoPath("scripts/sync-tool-configs.ps1"),
      project,
    ]);
  } else {
    runBash([safeRepoPath("scripts/sync-tool-configs.sh"), project]);
  }
}

function sameRealPath(a, b) {
  try {
    return fs.realpathSync.native(a) === fs.realpathSync.native(b);
  } catch (_err) {
    return false;
  }
}

// Only rewrite `destination` when its content would actually change, and never
// touch it when it is the same real file as `source` (a provider directory
// that is itself a symlink/junction onto tool-subagents/ is canonical by
// construction; "copying" onto it would self-mutate the canonical source).
function copyChangedFile(source, destination, transform) {
  fs.mkdirSync(path.dirname(destination), { recursive: true });
  if (sameRealPath(source, destination)) {
    return false;
  }
  const raw = fs.readFileSync(source);
  const next = transform ? Buffer.from(transform(raw.toString("utf8")), "utf8") : raw;
  let current = null;
  try {
    current = fs.readFileSync(destination);
  } catch (err) {
    if (err.code !== "ENOENT") {
      throw err;
    }
  }
  if (current && Buffer.compare(current, next) === 0) {
    return false;
  }
  fs.writeFileSync(destination, next);
  return true;
}

// Each provider only reads one of the two canonical file shapes.
function providerRenderExtension(provider) {
  if (provider === "codex") {
    return ".toml"; // generated from the canonical .md, never copied
  }
  if (provider === "cursor" || provider === "claude") {
    return ".md";
  }
  fail(`unsupported provider '${provider}', expected codex, cursor, claude, or all`);
  return null;
}

// claude/cursor renders keep frontmatter as-is except: drop the toolkit-only
// 'readonly' and 'tier' keys, and write the provider's model for the tier so
// the cost intent survives the render. Claude: light=haiku, standard=sonnet,
// deep=opus. Cursor resolves no Claude aliases (an unknown value silently runs
// the session model), so light=fast and the rest inherit; Cursor also has no
// 'effort' key, so it is dropped there.
const PROVIDER_TIER_MODEL = {
  claude: { light: "haiku", standard: "sonnet", deep: "opus" },
  cursor: { light: "fast", standard: "inherit", deep: "inherit" },
};

function rewriteFrontmatterForProvider(provider, content) {
  const match = content.match(/^---\r?\n([\s\S]*?)\r?\n---\r?\n/);
  if (!match) {
    return content;
  }
  let tierValue = null;
  const kept = [];
  for (const line of match[1].split(/\r?\n/)) {
    const colon = line.indexOf(":");
    const key = colon === -1 ? line.trim() : line.slice(0, colon).trim();
    if (key === "tier") {
      tierValue = colon === -1 ? "" : line.slice(colon + 1).trim().replace(/^["']|["']$/g, "");
      continue;
    }
    if (key === "readonly" || key === "codex_readonly" || key === "external_side_effects") {
      continue;
    }
    if (key === "effort" && provider === "cursor") {
      continue;
    }
    kept.push(line);
  }
  const tierModel = (PROVIDER_TIER_MODEL[provider] || {})[tierValue];
  if (tierModel) {
    for (let i = 0; i < kept.length; i += 1) {
      const colon = kept[i].indexOf(":");
      if (colon !== -1 && kept[i].slice(0, colon).trim() === "model") {
        kept[i] = `model: ${tierModel}`;
      }
    }
  }
  return `---\n${kept.join("\n")}\n---\n${content.slice(match[0].length)}`;
}

function expandHome(target) {
  const home = process.env.HOME || process.env.USERPROFILE;
  if (!home) {
    return target;
  }
  if (target === "~") {
    return home;
  }
  if (target.startsWith("~/") || target.startsWith("~\\")) {
    // The target is the local user's own CLI argument, expanded under their own home folder.
    // nosemgrep: javascript.lang.security.audit.path-traversal.path-join-resolve-traversal.path-join-resolve-traversal
    return path.join(home, target.slice(2));
  }
  return target;
}

function renderCodexInto(sourceRoot, targetRoot, label) {
  // A legacy link that still points at tool-subagents/ must never receive
  // generated files; the installers re-point it to .generated/codex.
  if (fs.existsSync(targetRoot) && sameRealPath(sourceRoot, targetRoot)) {
    console.log(`SKIP ${label}: still linked to tool-subagents/; re-run the installer to re-point it to ${GENERATED_CODEX_REL}.`);
    return 0;
  }
  const prune = path.normalize(targetRoot).endsWith(path.normalize(GENERATED_CODEX_REL));
  const result = renderCodexDir(sourceRoot, targetRoot, { prune });
  if (result.errors.length > 0) {
    fail(`cannot render Codex agents:\n  ${result.errors.join("\n  ")}`);
  }
  if (result.changed > 0) {
    console.log(`APPLY ${label}/ (${result.changed} of ${result.rendered} TOML file(s) rendered)`);
  }
  return result.changed;
}

function renderProviderInto(provider, sourceRoot, targetRoot, label) {
  if (provider === "codex") {
    return renderCodexInto(sourceRoot, targetRoot, label);
  }
  const extension = providerRenderExtension(provider);
  fs.mkdirSync(targetRoot, { recursive: true });
  const transform = provider === "codex" ? null : (text) => rewriteFrontmatterForProvider(provider, text);
  let changed = 0;
  for (const entry of fs.readdirSync(sourceRoot)) {
    if (!entry.endsWith(extension)) {
      continue;
    }
    if (!/^[a-z0-9-]+\.md$/.test(entry) && entry !== "README.md") {
      fail(`unexpected subagent filename: ${entry}`);
      continue;
    }
    // entry is checked against /^[a-z0-9-]+\.md$/ (or README.md) above, so it cannot leave sourceRoot.
    // nosemgrep: javascript.lang.security.audit.path-traversal.path-join-resolve-traversal.path-join-resolve-traversal
    const source = path.join(sourceRoot, entry);
    // nosemgrep: javascript.lang.security.audit.path-traversal.path-join-resolve-traversal.path-join-resolve-traversal
    const destination = path.join(targetRoot, entry);
    if (copyChangedFile(source, destination, transform)) {
      changed += 1;
      console.log(`APPLY ${label}/${entry}`);
    }
  }
  return changed;
}

function applySubagents(providerArg, projectArg, targetArg) {
  const provider = providerArg || "codex";
  const projectTargets = {
    codex: ".codex/agents",
    cursor: ".cursor/agents",
    claude: ".claude/agents",
  };
  const providers = provider === "all" ? ["codex", "cursor", "claude"] : [provider];
  if (provider !== "all" && !projectTargets[provider]) {
    fail(`unsupported provider '${provider}', expected codex, cursor, claude, or all`);
  }

  const sourceRoot = path.join(ROOT, "tool-subagents");
  let changed = 0;

  if (targetArg) {
    if (provider === "all") {
      fail("--target requires a single provider (codex, cursor, or claude), not 'all'");
    }
    const expanded = expandHome(targetArg);
    if (!path.isAbsolute(expanded)) {
      fail(`--target must be an absolute path: ${targetArg}`);
    }
    changed = renderProviderInto(provider, sourceRoot, expanded, expanded);
    console.log(`Subagent apply complete for ${provider} -> ${expanded} (${changed} file update(s)).`);
    return;
  }

  const project = resolveProjectPath(projectArg || ".");
  for (const p of providers) {
    const targetRel = projectTargets[p];
    // targetRel comes from the provider allowlist above.
    // nosemgrep: javascript.lang.security.audit.path-traversal.path-join-resolve-traversal.path-join-resolve-traversal
    const targetRoot = path.resolve(project, targetRel);
    if (targetRoot !== project && !targetRoot.startsWith(`${project}${path.sep}`)) {
      fail(`refusing provider target outside project: ${targetRel}`);
      continue;
    }
    changed += renderProviderInto(p, sourceRoot, targetRoot, targetRel);
  }
  console.log(`Subagent apply complete for ${provider} (${changed} file update(s)).`);
}

function scaffold(name, flags) {
  ensureKebabName(name);
  const title = titleCase(name);
  const domain = flags.domain || title;
  const description =
    flags.description ||
    `${domain} specialist. Use for focused ${domain.toLowerCase()} validation, implementation guidance, and evidence-backed findings.`;
  const readOnly = flags.readonly !== "false";

  const files = new Map([
    [
      `tool-subagents/${name}.md`,
      `---
name: ${name}
description: ${description}
model: sonnet
effort: medium
tier: standard
readonly: ${readOnly ? "true" : "false"}
---

You are the ${title} specialist.

Authority: ${readOnly ? "read-only; do not edit files, post comments, stage, commit, or push" : "bounded worker; edit only the files assigned by the root agent"}.

## Inputs

- Objective, repo path, base/head refs, and changed files.
- Relevant rules, workflows, skills, docs, tests, logs, and external evidence.
- Write ownership and user-facing approval constraints.

## Procedure

1. Inspect the actual source and evidence before reaching conclusions.
2. Stay inside the assigned scope and cite exact files, commands, or artifacts.
3. Separate blockers from optional improvements.
4. Recommend the smallest implementer action and the validation that proves it.
5. Surface reusable learning or token-efficiency improvements for the root agent.

## Related Specialists

- Name companion specialists that should review adjacent evidence lanes, and why.
- Return handoff recommendations to the root agent; do not contact other agents,
  tools, or humans directly.

## Output Contract

- Scope and evidence reviewed.
- Findings with severity, impact, evidence, and exact next action.
- Validation commands or evidence gaps.
- Related specialist handoffs.
- Risks and assumptions.
- Learning/token efficiency: reusable lesson, routing gap, or context that can
  move to \`workflows/${name}-evolution.md\`, a rule, workflow, skill,
  reference, or consumer profile.
`,
    ],
    [
      `workflows/${name}-validation.md`,
      `---
description: Run the ${title} specialist validation workflow
---

# ${title} Validation

Use this workflow when the ${title} specialist should validate a change or
artifact before implementation, approval, merge, or handoff.

## Steps

1. Establish repo, base/head, dirty-tree ownership, scope, and relevant evidence.
2. Load only the rules, skills, docs, and source files needed for the specialist.
3. Invoke or follow \`tool-subagents/${name}.md\`.
4. Reduce findings locally: accept only evidence-backed, in-scope findings.
5. Implement the smallest safe change only when the user requested fixes.
6. Run the narrowest meaningful validation.
7. Report findings, validation, residual risk, and reusable learning.

---

## Evolution

If this specialist misses a recurring issue or is too noisy, run
\`workflows/${name}-evolution.md\`.
`,
    ],
    [
      `workflows/${name}-evolution.md`,
      `---
description: Improve the ${title} specialist from validated misses, noisy findings, and routing gaps
---

# ${title} Evolution

Use this workflow when the ${title} specialist needs a durable improvement.

## Steps

1. Capture concrete evidence of the miss, noisy output, stale routing, or token
   inefficiency.
2. Classify the fix across the prompt, workflow, skill, routing map, client
   overlays, or validation gate.
3. Make the smallest generic update.
4. Run \`node scripts/validate-specialist-agent.js ${name}\`.
5. Sync provider surfaces and run the repository validation required by the task.
6. Report the evidence, updated files, validation, and residual risk.
`,
    ],
    [
      `skills/${name}/SKILL.md`,
      `---
name: ${name}
description: ${description}
license: MIT
metadata:
  author: llm-toolkit-project
  version: "1.0.0"
---

# ${title}

Use this skill to route work through the ${title} specialist.

## Workflow

1. Load \`workflows/${name}-validation.md\`.
2. Invoke or follow \`tool-subagents/${name}.md\`.
3. Keep root-agent ownership for edits, validation, commits, pushes, and
   user-facing communication.
4. Compose with related specialists only when their evidence lanes are relevant.
5. If the specialist misses a reusable pattern, run
   \`workflows/${name}-evolution.md\`.
`,
    ],
  ]);

  for (const [relativePath, content] of files.entries()) {
    writeFile(relativePath, content, flags);
  }

  console.log(`
Next checklist for ${name}:
- Add routing to INTENTS.md.
- Add index entries to skills/README.md, docs/catalog/workflows.md, INTENTS.md, and tool-subagents/README.md (README.md and AGENTS.md only point to those catalogs; touch AGENTS.md only if the agent adds a mandatory route).
- Run: npm run tool-configs:sync
- Run: npm run subagents:apply -- codex .
- Run: node scripts/validate-specialist-agent.js ${name}
- Run the repository validation and commit only intentional files.
`);
}

const argv = process.argv.slice(2);
if (argv.length === 0 || argv.includes("--help") || argv.includes("-h")) {
  usage();
  process.exit(0);
}

if (argv[0] === "--sync-tool-configs") {
  runToolkitSync(argv[1]);
  process.exit(0);
}

if (argv[0] === "--render-codex") {
  const rest = argv.slice(1);
  let sourceDir = path.join(ROOT, "tool-subagents");
  const sourceIndex = rest.indexOf("--source");
  if (sourceIndex !== -1) {
    if (!rest[sourceIndex + 1] || rest[sourceIndex + 1].startsWith("--")) {
      fail("--source requires a value");
    }
    sourceDir = path.resolve(expandHome(rest[sourceIndex + 1]));
    rest.splice(sourceIndex, 2);
  }
  const dir = rest[0] ? path.resolve(expandHome(rest[0])) : path.join(ROOT, GENERATED_CODEX_REL);
  const result = renderCodexDir(sourceDir, dir, { prune: !rest[0] });
  if (result.errors.length > 0) {
    fail(`cannot render Codex agents:\n  ${result.errors.join("\n  ")}`);
  }
  console.log(`Rendered ${result.rendered} Codex agent TOML file(s) into ${dir} (${result.changed} updated).`);
  process.exit(0);
}

if (argv[0] === "--apply-subagents") {
  const rest = argv.slice(1);
  const targetIndex = rest.indexOf("--target");
  let targetValue;
  if (targetIndex !== -1) {
    targetValue = rest[targetIndex + 1];
    if (!targetValue || targetValue.startsWith("--")) {
      fail("--target requires a value");
    }
    rest.splice(targetIndex, 2);
  }
  applySubagents(rest[0], rest[1], targetValue);
  process.exit(0);
}

const flags = parseFlags(argv.slice(1));
scaffold(argv[0], flags);
