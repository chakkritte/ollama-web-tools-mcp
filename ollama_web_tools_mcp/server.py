#!/usr/bin/env python3
from __future__ import annotations

import os
import sys

import httpx
from mcp.server.fastmcp import FastMCP

OLLAMA_API_KEY = os.environ.get("OLLAMA_API_KEY", "")

mcp = FastMCP("ollama-web-tools")


class OllamaBackend:
    BASE_URL = "https://ollama.com/api"

    def __init__(self, api_key: str) -> None:
        self._api_key = api_key
        self._headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

    def web_search(self, query: str, max_results: int) -> str:
        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(
                    f"{self.BASE_URL}/web_search",
                    headers=self._headers,
                    json={"query": query, "max_results": max_results},
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPStatusError as e:
            return f"HTTP error from Ollama web_search API: {e.response.status_code} — {e.response.text}"
        except httpx.RequestError as e:
            return f"Request error: {e}"

        results = data.get("results", [])
        if not results:
            return "No results found."

        lines = []
        for i, result in enumerate(results[:max_results], start=1):
            title = result.get("title", "Untitled")
            url = result.get("url", "")
            content = result.get("content", "")
            lines.append(f"## {i}. {title}\nURL: {url}\n{content}\n---")

        return "\n".join(lines)

    def web_fetch(self, url: str) -> str:
        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(
                    f"{self.BASE_URL}/web_fetch",
                    headers=self._headers,
                    json={"url": url},
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPStatusError as e:
            return f"HTTP error from Ollama web_fetch API: {e.response.status_code} — {e.response.text}"
        except httpx.RequestError as e:
            return f"Request error: {e}"

        title = data.get("title", "Untitled")
        content = data.get("content", "")
        links = data.get("links", [])

        lines = [f"# {title}\nURL: {url}\n\n{content}"]

        if links:
            lines.append(f"\n## Links found ({len(links)}):")
            for link in links[:10]:
                lines.append(f"- {link}")

        return "\n".join(lines)


_backend: OllamaBackend | None = None


def _ensure_backend() -> OllamaBackend:
    global _backend
    if _backend is None:
        if not OLLAMA_API_KEY:
            raise RuntimeError(
                "OLLAMA_API_KEY not set. Get your key at https://ollama.com/settings/keys"
            )
        _backend = OllamaBackend(OLLAMA_API_KEY)
    return _backend


@mcp.tool()
def web_search(query: str, max_results: int = 5) -> str:
    """Search the web using Ollama's hosted API."""
    max_results = min(max_results, 10)
    return _ensure_backend().web_search(query, max_results)


@mcp.tool()
def web_fetch(url: str) -> str:
    """Fetch a webpage using Ollama's hosted API."""
    return _ensure_backend().web_fetch(url)


def main():
    mcp.run()
