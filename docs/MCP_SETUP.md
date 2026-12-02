# MCP Setup (Universal Baseline)

Ei guide-ta project-er jonno practical MCP memory/context setup. Sob AI client ek-i config format use kore na, tai ekhane common baseline + client-specific examples deya holo.

## Goals

- AI/agent project context mone rakhbe (`docs/` files + git history + optional memory MCP).
- Secrets hardcode kora hobe na.
- Project-local, portable setup prefer kora hobe.

## Recommended MCP Servers

1. **Filesystem MCP** - project files/docs read/write access.
2. **Git MCP** - git history/diff/log context.
3. **Memory MCP** - durable knowledge graph memory (optional but useful).

> Exact package names/commands client onujayi vary korte pare. Nicher config gulo baseline; apnar local client-e verify kore adapt korun.

## Prerequisites

- **Filesystem / Memory MCP** (npm): Node.js + `npx` PATH-e thakte hobe.
- **Git MCP**: npm-e `@modelcontextprotocol/server-git` package **nei**. Official server-ta Python (`mcp-server-git`), tai `uv`/`uvx` lagbe.
  - `curl -LsSf https://astral.sh/uv/install.sh | sh`
- OpenCode background service shell env inherit kore na. Binary `~/.local/bin`-e install korle service-ke PATH din:
  ```sh
  opencode service set env PATH "$HOME/.local/bin:$PATH"
  opencode service start
  ```


## Project Config Files (included)

- `opencode.jsonc` - OpenCode MCP config baseline.
- `.mcp.json` - common MCP-style config baseline for compatible clients.

## 1) OpenCode (`opencode.jsonc`)

Project root-e `opencode.jsonc` add kora ache. OpenCode config load korle eta use korte parbe (client behavior/version onujayi verify korun).

```jsonc
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "servers": {
      "filesystem": {
        "type": "local",
        "command": ["npx", "-y", "@modelcontextprotocol/server-filesystem", "."]
      },
      "git": {
        "type": "local",
        "command": ["uvx", "mcp-server-git", "--repository", "."],
        "protocol": "legacy"
      },
      "memory": {
        "type": "local",
        "command": ["npx", "-y", "@modelcontextprotocol/server-memory"]
      }
    }
  }
}
```

> Git server-e `protocol: "legacy"` rakha hoyeche. `mcp-server-git` `initialize`-e `2026-07-28` revision accept kore na (server max `2025-11-25`); OpenCode default `auto` probe ei revision-ta select korle handshake fail kore. `legacy` set korle classic `initialize` use hoy — eta server accept kore. Onno client ei field support na korle omit korte hobe.

## 2) Claude Desktop / Claude Code compatible MCP

Claude config location OS/client version onujayi alada hote pare. Common pattern:

- macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
- Windows: `%APPDATA%\Claude\claude_desktop_config.json`
- Linux: `~/.config/Claude/claude_desktop_config.json`

Example:

```json
{
  "mcpServers": {
    "filesystem": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-filesystem", "/absolute/path/to/RADIUS_Universal"]
    },
    "git": {
      "command": "uvx",
      "args": ["mcp-server-git", "--repository", "/absolute/path/to/RADIUS_Universal"]
    },
    "memory": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-memory"]
    }
  }
}
```

## 3) Cursor / VS Code / Other MCP clients

Onno clients `.mcp.json` ba nijeder settings format use korte pare. Project root-er `.mcp.json` baseline hishebe use korun, then client-specific location-e copy/adapt korun.

## Operational Rules

- MCP memory/docs-e secrets, tokens, passwords likhben na.
- Decisions `docs/DECISIONS.md`-e, changes `docs/CHANGELOG.md`-e, patterns `docs/PATTERNS.md`-e rakhen.
- Git MCP useful korte regular meaningful commits rakhen.
- MCP config client-e load na hole client docs onujayi key name/format (`mcp.servers` vs `mcpServers`) adjust korun.

## Quick Verification

- `git status` works in repo root
- `docs/CHANGELOG.md`, `docs/DECISIONS.md`, `docs/PATTERNS.md` exist
- `opencode.jsonc` and `.mcp.json` exist
- MCP client UI/log shows filesystem/git/memory servers connected (client-specific)
