#!/usr/bin/env python3
from __future__ import annotations

import html.parser
import os
import re
import sys
from abc import ABC, abstractmethod
from typing import Any

from dotenv import load_dotenv

load_dotenv()

import httpx
from mcp.server.fastmcp import FastMCP

OLLAMA_API_KEY = os.environ.get("OLLAMA_API_KEY", "")
SEARCH_BACKEND = os.environ.get("SEARCH_BACKEND", "ollama").lower().strip()
SEARXNG_URL = os.environ.get("SEARXNG_URL", "").rstrip("/")
SEARXNG_API_KEY = os.environ.get("SEARXNG_API_KEY", "")

mcp = FastMCP("ollama-web-tools")


# ---------------------------------------------------------------------------
# HTML-to-text extractor (standard library only)
# ---------------------------------------------------------------------------
class _TextExtractor(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._text_parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style", "nav", "footer", "header", "aside"):
            self._skip += 1
        if tag == "br":
            self._text_parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style", "nav", "footer", "header", "aside"):
            self._skip -= 1

    def handle_data(self, data: str) -> None:
        if self._skip == 0:
            self._text_parts.append(data)

    def get_text(self) -> str:
        raw = "".join(self._text_parts)
        # Collapse excessive whitespace
        return re.sub(r"[ \t]+", " ", re.sub(r"\n+", "\n", raw)).strip()


def _html_to_text(html: str) -> str:
    parser = _TextExtractor()
    parser.feed(html)
    return parser.get_text()


# ---------------------------------------------------------------------------
# Backends
# ---------------------------------------------------------------------------
class BaseBackend(ABC):
    @abstractmethod
    def web_search(self, query: str, max_results: int) -> str:
        ...

    @abstractmethod
    def web_fetch(self, url: str) -> str:
        ...


class OllamaBackend(BaseBackend):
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


class SearxngBackend(BaseBackend):
    def __init__(self, base_url: str, api_key: str = "") -> None:
        self._base_url = base_url
        self._headers: dict[str, str] = {}
        if api_key:
            self._headers["Authorization"] = f"Bearer {api_key}"

    def web_search(self, query: str, max_results: int) -> str:
        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.get(
                    f"{self._base_url}/search",
                    headers=self._headers,
                    params={
                        "format": "json",
                        "q": query,
                        "pageno": 1,
                    },
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPStatusError as e:
            return f"HTTP error from SearXNG API: {e.response.status_code} — {e.response.text}"
        except httpx.RequestError as e:
            return f"Request error: {e}"

        results = data.get("results", [])
        if not results:
            return "No results found."

        lines = []
        for i, result in enumerate(results[:max_results], start=1):
            title = result.get("title", "Untitled")
            url = result.get("url") or result.get("href", "")
            content = result.get("content", "")
            lines.append(f"## {i}. {title}\nURL: {url}\n{content}\n---")

        return "\n".join(lines)

    def web_fetch(self, url: str) -> str:
        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.get(url, headers={"User-Agent": "ollama-web-tools-mcp/1.0"})
                resp.raise_for_status()
                html = resp.text
        except httpx.HTTPStatusError as e:
            return f"HTTP error fetching page: {e.response.status_code} — {e.response.text}"
        except httpx.RequestError as e:
            return f"Request error: {e}"

        text = _html_to_text(html)
        if not text:
            return f"Fetched page but could not extract readable text.\nURL: {url}"

        # Try to extract a title from the raw HTML
        title_match = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
        title = html.parser.unescape(title_match.group(1).strip()) if title_match else "Untitled"

        return f"# {title}\nURL: {url}\n\n{text}"


# ---------------------------------------------------------------------------
# Backend factory
# ---------------------------------------------------------------------------
_BACKENDS: dict[str, type[BaseBackend]] = {
    "ollama": OllamaBackend,
    "searxng": SearxngBackend,
}


def _get_backend() -> BaseBackend:
    backend_name = SEARCH_BACKEND
    if backend_name not in _BACKENDS:
        valid = ", ".join(_BACKENDS.keys())
        raise RuntimeError(f"Unknown SEARCH_BACKEND '{backend_name}'. Valid options: {valid}")

    if backend_name == "ollama":
        if not OLLAMA_API_KEY:
            raise RuntimeError(
                "OLLAMA_API_KEY not set. Get your key at https://ollama.com/settings/keys"
            )
        return OllamaBackend(OLLAMA_API_KEY)

    if backend_name == "searxng":
        if not SEARXNG_URL:
            raise RuntimeError(
                "SEARXNG_URL not set. Point it to your SearXNG instance (e.g., http://localhost:8080)"
            )
        return SearxngBackend(SEARXNG_URL, SEARXNG_API_KEY)

    raise RuntimeError(f"Unhandled backend '{backend_name}'")


# ---------------------------------------------------------------------------
# MCP Tools
# ---------------------------------------------------------------------------
_backend: BaseBackend | None = None


def _ensure_backend() -> BaseBackend:
    global _backend
    if _backend is None:
        _backend = _get_backend()
    return _backend


@mcp.tool()
def web_search(query: str, max_results: int = 5) -> str:
    """Search the web using the configured backend (Ollama or SearXNG)."""
    max_results = min(max_results, 10)
    return _ensure_backend().web_search(query, max_results)


@mcp.tool()
def web_fetch(url: str) -> str:
    """Fetch a webpage using the configured backend (Ollama or SearXNG)."""
    return _ensure_backend().web_fetch(url)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def main():
    try:
        _ensure_backend()
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
    mcp.run()
