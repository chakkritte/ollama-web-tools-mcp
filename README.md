# ollama-web-tools-mcp

A Claude Code MCP server that exposes web search and web fetch tools, with support for both **Ollama's hosted API** and **self-hosted SearXNG** instances.

> **Note:** This is an **MCP server** (external process), not a Claude Code plugin (internal skill). It runs as a separate process and communicates with Claude Code over stdio. It cannot be installed via `claude plugin install` — instead, you install it as a Python package and register it in Claude Code's MCP config.

## Installation

### From PyPI

```bash
pip install ollama-web-tools-mcp
ollama-web-tools-configure
```

Restart Claude Code after configuration.

### From GitHub

```bash
pip install git+https://github.com/YOUR_USERNAME/ollama-web-tools-mcp.git
ollama-web-tools-configure
```

### From Local Clone

```bash
git clone https://github.com/YOUR_USERNAME/ollama-web-tools-mcp.git
cd ollama-web-tools-mcp
pip install -e .
ollama-web-tools-configure
```

## First-Time Setup

When you run `ollama-web-tools-configure` for the first time, it will:

1. **Ask you to choose a backend:**
   - **Ollama** — Uses Ollama's hosted `/api/web_search` and `/api/web_fetch` endpoints (requires a free API key).
   - **SearXNG** — Uses your own self-hosted SearXNG instance (no Ollama key needed).
2. **Prompt for credentials:**
   - **Ollama:** Guides you to get a free key from https://ollama.com/settings/keys and paste it. The key is **hidden while typing** (like a password) and is automatically saved to a `.env` file.
   - **SearXNG:** Asks for your instance URL (e.g., `http://localhost:8080`) and optionally an API key if your instance requires authentication.
3. **Detect uv or python** — If you have [uv](https://github.com/astral-sh/uv) installed, it will use it for faster, dependency-free runs. Otherwise, it falls back to `python`.
4. **Write Claude Code config** — Automatically registers the server in `~/.claude/claude_code_config.json`.
5. **Tell you to restart Claude Code** — The tools will appear after restart.

### Pass API key directly (non-interactive)

If you already have your key, you can pass it as an argument to skip the prompt (Ollama backend only):

```bash
ollama-web-tools-configure your_api_key_here
```

The key is masked in output (e.g., `4****O`) and saved to `.env` automatically.

### Using uv

If you have [uv](https://github.com/astral-sh/uv) installed:

```bash
uv run configure.py
```

Or configure manually:

```json
{
  "mcpServers": {
    "ollama-web-tools": {
      "type": "stdio",
      "command": "uv",
      "args": ["run", "/ABSOLUTE/PATH/TO/server.py"]
    }
  }
}
```

## Manual Setup

If you prefer not to use the automatic setup script:

1. Get a free API key at https://ollama.com/settings/keys (Ollama backend only)
2. Add the server to `~/.claude/claude_code_config.json`:
   ```json
   {
     "mcpServers": {
       "ollama-web-tools": {
         "type": "stdio",
         "command": "ollama-web-tools-mcp"
       }
     }
   }
   ```
3. Set environment variables via `.env` file or shell:
   - **Ollama backend:** `OLLAMA_API_KEY`
   - **SearXNG backend:** `SEARCH_BACKEND=searxng` and `SEARXNG_URL`
4. Restart Claude Code.

## Environment

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `OLLAMA_API_KEY` | Yes (Ollama) | — | API key from https://ollama.com/settings/keys |
| `SEARCH_BACKEND` | No | `ollama` | Backend to use: `ollama` or `searxng` |
| `SEARXNG_URL` | Yes (SearXNG) | — | Base URL of your SearXNG instance (e.g., `http://localhost:8080`) |
| `SEARXNG_API_KEY` | No | — | API key for authenticated SearXNG instances |

## Backends

### Ollama (default)

Uses Ollama's hosted web search and fetch APIs.

- `web_search` — Search the web using Ollama's native search API.
- `web_fetch` — Fetch a webpage using Ollama's native fetch API.

### SearXNG

Uses a self-hosted [SearXNG](https://github.com/searxng/searxng) instance.

- `web_search` — Calls SearXNG's `/search?format=json` endpoint and formats results.
- `web_fetch` — Fetches the page directly over HTTP and extracts readable text using a lightweight HTML parser. Because SearXNG does not expose a dedicated page-fetch API, the server fetches the URL directly and strips HTML tags.

#### Quick-start with Docker

To spin up a local SearXNG instance for testing:

```bash
docker run -d -p 8080:8080 searxng/searxng
```

Then point `SEARXNG_URL` to `http://localhost:8080`.

## Tools

- `web_search` — Search the web using the configured backend.
- `web_fetch` — Fetch a webpage using the configured backend.
