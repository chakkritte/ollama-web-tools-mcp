# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

This is an MCP (Model Context Protocol) server that exposes Ollama's Web Search and Web Fetch REST APIs as MCP tools (`web_search` and `web_fetch`). It is a **Python package** (`ollama_web_tools_mcp`) with a single module, installable via pip.

## Running and Developing

- **Install locally (editable):** `pip install -e .`
- **Run the server:** `python -m ollama_web_tools_mcp` or `ollama-web-tools-mcp`
- **Configure Claude Code:** `python configure.py` (or `ollama-web-tools-configure` after pip install)
- **Smoke test without a real key:** `OLLAMA_API_KEY=dummy python -m ollama_web_tools_mcp`

## Architecture

- **`ollama_web_tools_mcp/server.py`** — Core application using `mcp.server.fastmcp.FastMCP` to register two tools:
  - `web_search(query: str, max_results: int = 5)` — POSTs to `/api/web_search`
  - `web_fetch(url: str)` — POSTs to `/api/web_fetch`
- **`ollama_web_tools_mcp/configure.py`** — Interactive setup script that writes `~/.claude/claude_code_config.json`.
- **Root `server.py` and `configure.py`** — Thin wrappers that import from the package for backward compatibility when running from a git clone.
- **`pyproject.toml`** — Package metadata and entry points (`ollama-web-tools-mcp`, `ollama-web-tools-configure`).
- **Environment variable** `OLLAMA_API_KEY` is mandatory. The server exits immediately on startup if it is missing.
- **`httpx.Client`** — used inside a context manager for each tool invocation, with a 30-second timeout.
- **Error handling** — tools catch `httpx.HTTPStatusError` and `httpx.RequestError` and return human-readable error strings rather than raising, so the MCP client receives graceful failures.

## Important Notes

- There are **no tests, no linting config, and no CI** in this repository.
- The server is a **stdio MCP server** meant to be launched by Claude Code's MCP harness, not run as a persistent daemon.
- `max_results` is silently capped at `10` in `web_search`.
- `web_fetch` limits the "Links found" list to the first 10 items.
