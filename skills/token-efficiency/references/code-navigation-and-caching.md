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
