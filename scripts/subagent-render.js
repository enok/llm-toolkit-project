"use strict";
// Renders the Codex agent TOML from the canonical tool-subagents/<name>.md
// source. The TOML is a generated artifact (tool-subagents/.generated/codex/,
// gitignored); it is never committed.

const fs = require("fs");
const path = require("path");

const REQUIRED_TOML_FIELDS = ["name", "description", "model", "model_reasoning_effort", "developer_instructions"];

// The model of each tier per provider. An agent file with no model runs on the
// parent's model in every provider, so each render names one. Same values as
// the client model map in tool-subagents/agent-orchestrator.md.
const DEFAULT_TIER = "standard";
const PROVIDER_TIER_MODEL = {
  claude: { light: "haiku", standard: "sonnet", deep: "opus" },
  cursor: { light: "claude-haiku-5-5", standard: "claude-sonnet-5-6", deep: "claude-opus-5-6" },
  codex: { light: "gpt-6-luna", standard: "gpt-6.2-sol", deep: "gpt-6.3-astra" },
};
// OpenAI recommends starting gpt-6-luna subagents at high effort.
const CODEX_TIER_EFFORT = { light: "high", standard: "medium", deep: "high" };

// The agent's tier, else the tier of its Claude alias, else the default tier.
// `inherit`, an unknown value and a missing model all end at the default.
function modelTier(meta) {
  const claude = PROVIDER_TIER_MODEL.claude;
  if (Object.hasOwn(claude, meta.tier || "")) {
    return meta.tier;
  }
  return Object.keys(claude).find((tier) => claude[tier] === meta.model) || DEFAULT_TIER;
}

function splitFrontmatter(text) {
  const match = text.replace(/\r\n/g, "\n").match(/^---\n([\s\S]*?)\n---\n/);
  if (!match) {
    return { meta: {}, body: text.replace(/\r\n/g, "\n"), hasFrontmatter: false };
  }
  const meta = {};
  for (const line of match[1].split("\n")) {
    const colon = line.indexOf(":");
    if (colon === -1) {
      continue;
    }
    meta[line.slice(0, colon).trim()] = line.slice(colon + 1).trim().replace(/^["']|["']$/g, "");
  }
  return { meta, body: text.replace(/\r\n/g, "\n").slice(match[0].length), hasFrontmatter: true };
}

function tomlBasicString(value) {
  // JSON string escapes are a valid subset of TOML basic-string escapes.
  return JSON.stringify(value);
}

function tomlMultilineBody(body) {
  const escaped = body
    .replace(/\\/g, "\\\\")
    .replace(/"""/g, '\\"\\"\\"')
    .replace(/[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]/g, (ch) => `\\u${ch.charCodeAt(0).toString(16).padStart(4, "0")}`);
  return `"""\n${escaped}"""`;
}

// Returns { toml } or { error } so callers (apply and check) share one path.
function renderCodexToml(mdText, expectedName) {
  const { meta, body, hasFrontmatter } = splitFrontmatter(mdText);
  if (!hasFrontmatter) {
    return { error: "missing YAML frontmatter" };
  }
  if (!meta.name) {
    return { error: "frontmatter is missing name" };
  }
  if (expectedName && meta.name !== expectedName) {
    return { error: `frontmatter name '${meta.name}' does not match file name '${expectedName}'` };
  }
  if (!meta.description) {
    return { error: "frontmatter is missing description" };
  }
  const instructions = body.replace(/^\n+/, "").replace(/\s+$/, "");
  if (!instructions) {
    return { error: "prompt body is empty" };
  }
  const lines = [`name = ${tomlBasicString(meta.name)}`, `description = ${tomlBasicString(meta.description)}`];
  const tier = modelTier(meta);
  lines.push(`model = ${tomlBasicString(PROVIDER_TIER_MODEL.codex[tier])}`);
  lines.push(`model_reasoning_effort = ${tomlBasicString(CODEX_TIER_EFFORT[tier])}`);
  // The Codex file carries only the keys Codex agent files are known to use.
  // `readonly` is emitted only when the .md declares `codex_readonly`; the
  // toolkit-side `readonly` / `external_side_effects` contract stays in the .md.
  if (meta.codex_readonly === "true" || meta.codex_readonly === "false") {
    lines.push(`readonly = ${meta.codex_readonly}`);
  }
  lines.push(`developer_instructions = ${tomlMultilineBody(`${instructions}\n`)}`);
  return { toml: `${lines.join("\n")}\n` };
}

function listAgentSources(sourceRoot) {
  return fs
    .readdirSync(sourceRoot)
    .filter((entry) => entry.endsWith(".md") && entry !== "README.md")
    .sort();
}

// Renders every agent into outDir. Returns { rendered, changed, errors }.
// A ".generated" folder ignores itself: a one-line .gitignore inside it keeps
// the rendered files out of git without a root .gitignore entry.
function ignoreGeneratedDir(outDir) {
  // outDir comes from the toolkit's own installer or the local user's CLI argument.
  // nosemgrep: javascript.lang.security.audit.path-traversal.path-join-resolve-traversal.path-join-resolve-traversal
  let dir = path.resolve(outDir);
  while (path.basename(dir) !== ".generated") {
    const parent = path.dirname(dir);
    if (parent === dir) {
      return;
    }
    dir = parent;
  }
  // nosemgrep: javascript.lang.security.audit.path-traversal.path-join-resolve-traversal.path-join-resolve-traversal
  const marker = path.join(dir, ".gitignore");
  // "wx" creates the marker only if it is missing, in one step (no check-then-write race).
  try {
    fs.writeFileSync(marker, "*\n", { flag: "wx" });
  } catch (err) {
    if (err.code !== "EEXIST") {
      throw err;
    }
  }
}

// Writes only files whose content changes. With dryRun nothing is written.
function renderCodexDir(sourceRoot, outDir, options = {}) {
  const errors = [];
  let rendered = 0;
  let changed = 0;
  if (!options.dryRun) {
    fs.mkdirSync(outDir, { recursive: true });
    ignoreGeneratedDir(outDir);
  }
  for (const entry of listAgentSources(sourceRoot)) {
    const name = entry.replace(/\.md$/, "");
    // entry comes from readdir of sourceRoot (a plain *.md name), not from user input.
    // nosemgrep: javascript.lang.security.audit.path-traversal.path-join-resolve-traversal.path-join-resolve-traversal
    const result = renderCodexToml(fs.readFileSync(path.join(sourceRoot, entry), "utf8"), name);
    if (result.error) {
      errors.push(`tool-subagents/${entry}: ${result.error}`);
      continue;
    }
    rendered += 1;
    // nosemgrep: javascript.lang.security.audit.path-traversal.path-join-resolve-traversal.path-join-resolve-traversal
    const destination = path.join(outDir, `${name}.toml`);
    let current = null;
    try {
      current = fs.readFileSync(destination, "utf8");
    } catch (_err) {
      current = null;
    }
    if (current !== result.toml) {
      changed += 1;
      if (!options.dryRun) {
        fs.writeFileSync(destination, result.toml);
      }
    }
  }
  // options.prune: only for the toolkit's own generated folder (never a folder a user named), drop the
  // TOML of agents whose source was removed or renamed, so Codex stops listing them.
  if (options.prune && !options.dryRun && errors.length === 0) {
    const wanted = new Set(listAgentSources(sourceRoot).map((entry) => entry.replace(/\.md$/, ".toml")));
    for (const file of fs.readdirSync(outDir)) {
      if (file.endsWith(".toml") && !wanted.has(file)) {
        // nosemgrep: javascript.lang.security.audit.path-traversal.path-join-resolve-traversal.path-join-resolve-traversal
        fs.unlinkSync(path.join(outDir, file));
        changed += 1;
      }
    }
  }
  return { rendered, changed, errors };
}

module.exports = { PROVIDER_TIER_MODEL, REQUIRED_TOML_FIELDS, modelTier, renderCodexToml, renderCodexDir, listAgentSources, splitFrontmatter };
