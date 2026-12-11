# Code navigation and response caching

Reviewed 2026-12-10 on macOS (Apple silicon). A new version or platform needs its own review (`skills/external-skill-intake/SKILL.md`).

## Code navigation

Two tools, used together. Neither replaces `rg` or `ast-grep` for a plain text or pattern search.

### Language-server plugins (exact definitions, references, diagnostics)

First-party Claude Code plugins from the built-in Anthropic directory. Each needs its language server on `PATH`.

```bash
brew install jdtls pyright typescript-language-server   # reviewed: jdtls 1.64.0, pyright 1.1.414, typescript-language-server 6.1.0
claude plugin install jdtls-lsp@anthropic-plugin-directory --scope user
claude plugin install pyright-lsp@anthropic-plugin-directory --scope user
claude plugin install typescript-lsp@anthropic-plugin-directory --scope user
```

- `jdtls` needs a JDK 17 or later. A language server indexes the whole project and can use a lot of memory; turn one off with `claude plugin disable <name>`.
- The plugins load when a session starts, so open a new session after installing.

### Code graph: codebase-memory-mcp 0.13.0 (callers, outlines, architecture)

MIT, one local binary, no hosted service or API key. Its documentation states that it makes no network request of its own accord and collects no telemetry; the optional browser UI can download a model, so the UI stays off.

1. Download `codebase-memory-mcp-darwin-arm64.tar.gz` from the v0.13.0 GitHub release into a new empty folder and check its SHA-256 against the release `checksums.txt`: `c4ec889c02b6d002173090ac12edd4e4070186b09375650bdf42336be63093ba`.
2. Copy the binary to a versioned folder such as `~/.local/opt/codebase-memory-mcp/0.13.0/`. Do not run the bundled `install.sh` or `codebase-memory-mcp install`: they write hooks, skills and config into every agent client they detect.
3. Turn its hooks and UI off, then register the pinned path by hand:

```bash
codebase-memory-mcp config set install_hooks false
codebase-memory-mcp config set ui_enabled false
claude mcp add --scope user codebase-memory -- "$HOME/.local/opt/codebase-memory-mcp/0.13.0/codebase-memory-mcp"
```

- Never run `codebase-memory-mcp update`, `install` or `daemon start --open`. `auto_index` stays `false`: index a repository on purpose with the `index_repository` tool.
- The index lives in the tool's own cache folder, outside the repository. Do not index a client repository whose contract forbids local derived copies.
- The binary needs a local socket, so it does not run inside a shell sandbox that blocks them.
- The release was one day old when reviewed and was checked by checksum only (the signature bundle was not verified).

Measured on this toolkit's repository (indexing took under 3 seconds):

| Question | Graph tool | Without it |
|---|---|---|
| Outline of one 13.8 KB script | 3.1 KB | 13.8 KB to read the file |
| Who calls one function | 0.4 KB | 0.2 KB with `grep` |
| Architecture overview | 3.2 KB | no single command |

So the graph saves context on structure questions and saves nothing on a lookup that one `grep` answers. Vendor benchmarks claim far larger savings on big repositories; those were not reproduced here.

### Not adopted

- **codegraph**: usage telemetry is on by default, and its own benchmark reports about 80% more retrieval context left in the window at the end of a session.
- **Serena**: its application is GPL-3.0-or-later and it overlaps the language-server plugins.

## Response caching

Nothing to install.

- Claude Code caches the prompt prefix by itself: one hour for the main conversation on a subscription within plan usage, five minutes for subagents and on API billing. `promptCacheTtl` and `subagentPromptCacheTtl` (`5m` or `1h`) change that; a one-hour write costs more, so leave the defaults unless subagents are routinely resumed after more than five minutes.
- Fetched pages are cached for 15 minutes and MCP tool discovery is cached; both are on by default.
- Validated task results: `scripts/task_cache.py`.
- MCP tool-call caches were all small, little-used projects when reviewed, and a cached tool call can return stale data. Not adopted.
- LLM response caches sit as a proxy in the model path and see prompts, responses and credentials. Not adopted, for the same reason as the rejected proxies in `SKILL.md`.

## Response length

Reviewed 2026-12-10. Nothing to install.

- Claude Code ships a **Concise** output style: the first sentence states the result, and the lead-in, step narration and closing recap are left out. Errors, failing test output, security warnings and confirmations keep their full content. Set it once at user level so every new session uses it: `"outputStyle": "Concise"` in the user-level Claude Code settings file (match the letter case), or `/output-style concise` for one project. Running sessions keep the style they started with.
- An output style is an instruction, not a guarantee, and standing instructions still apply: a rule that demands a restatement, a full table or a trace on every reply produces that text in any style. Trim those rules first if replies are too long.
- Other agent CLIs have no such setting; ask for brevity in their instruction file.
- Do not cap answers with `CLAUDE_CODE_MAX_OUTPUT_TOKENS`: it cuts a response off mid-answer instead of making it shorter.
- The terse-prose plugins and skills stay rejected (`SKILL.md`): they add nothing over the built-in style.

Where the tokens go, measured over one week of real agent sessions on one machine (532 model calls, from the transcripts' usage fields):

| Kind | Share of tokens | Share of cost at list price ratios |
|---|---|---|
| Cached context re-read on each call | 96.6% | about 64% |
| Context written to the cache | 3.0% | about 25% |
| Output (replies, thinking and tool calls) | 0.3% | about 11% |

An output token costs about five times an input token, but an agent re-sends its whole context on every call, so context dominates. Shorter answers are quicker to read and trim at most about a tenth of the cost; the larger savings are in smaller context (compact command output, fewer always-on instructions, fewer loaded tools, a fresh session per task).
