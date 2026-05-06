#!/usr/bin/env python3
"""Configure ollama-web-tools-mcp for Claude Code."""

import getpass
import json
import os
import sys
from pathlib import Path


def get_config_path():
    """Return the path to Claude Code's config file."""
    home = Path.home()
    return home / ".claude" / "claude_code_config.json"


def load_config(config_path):
    """Load existing config or return a fresh dict."""
    if config_path.exists():
        try:
            with open(config_path, "r") as f:
                return json.load(f)
        except json.JSONDecodeError:
            print(f"WARNING: {config_path} exists but is invalid JSON. It will be overwritten.")
            return {}
    return {}


def save_config(config_path, config):
    """Save config back to disk, creating parent dirs if needed."""
    config_path.parent.mkdir(parents=True, exist_ok=True)
    with open(config_path, "w") as f:
        json.dump(config, f, indent=2)
    print(f"Saved configuration to {config_path}")


def mask_key(key: str) -> str:
    """Mask an API key, showing only the first and last character."""
    if len(key) <= 2:
        return key
    return key[0] + "****" + key[-1]


def prompt_choice(prompt: str, options: list[str], default: int = 0) -> int:
    """Prompt user to select an option by number."""
    print()
    for i, opt in enumerate(options, start=1):
        marker = " (default)" if i - 1 == default else ""
        print(f"  {i}) {opt}{marker}")
    print()
    while True:
        choice = input(f"{prompt} [{default + 1}]: ").strip()
        if not choice:
            return default
        if choice.isdigit() and 1 <= int(choice) <= len(options):
            return int(choice) - 1
        print(f"Please enter a number between 1 and {len(options)}.")


def prompt_non_empty(prompt_text: str) -> str:
    """Prompt until a non-empty string is provided."""
    while True:
        value = input(prompt_text).strip()
        if value:
            return value
        print("Value cannot be empty.")


def prompt_api_key() -> str:
    """Interactively prompt for the Ollama API key."""
    print("=" * 50)
    print("Step 1: Ollama API Key")
    print("=" * 50)
    print()
    print("This tool requires an Ollama API key to search and fetch the web.")
    print()
    print("If you don't have one yet, you can get a free key here:")
    print("  https://ollama.com/settings/keys")
    print()
    print("Steps to create a key:")
    print("  1. Go to https://ollama.com/settings/keys")
    print("  2. Sign in or create a free Ollama account")
    print("  3. Click 'Create new key'")
    print("  4. Copy the key and paste it below")
    print()

    while True:
        key = getpass.getpass("Paste your OLLAMA_API_KEY here: ").strip()
        if key:
            break
        print("API key cannot be empty. Please paste your key.")

    print()
    print(f"API key entered: {mask_key(key)}")
    print()
    return key


def prompt_searxng_url() -> tuple[str, str]:
    """Interactively prompt for SearXNG URL and optional API key."""
    print("=" * 50)
    print("Step 1: SearXNG Configuration")
    print("=" * 50)
    print()
    print("Enter the URL of your SearXNG instance.")
    print("Example: http://localhost:8080 or https://searxng.example.com")
    print()

    url = prompt_non_empty("SearXNG URL: ")
    if not url.startswith("http://") and not url.startswith("https://"):
        url = "http://" + url

    print()
    print("If your SearXNG instance requires authentication, enter the API key.")
    print("Leave empty if no authentication is required.")
    print()
    key = getpass.getpass("SearXNG API key (optional): ").strip()

    print()
    print(f"SearXNG URL: {url}")
    if key:
        print(f"API key: {mask_key(key)}")
    print()
    return url, key


def main():
    # Load existing config to check for previously saved credentials
    config_path = get_config_path()
    existing_config = load_config(config_path)
    existing_env = (
        existing_config
        .get("mcpServers", {})
        .get("ollama-web-tools", {})
        .get("env", {})
    )

    print()
    print("=" * 50)
    print("  ollama-web-tools-mcp Setup")
    print("=" * 50)
    print()

    # --- Backend selection ---
    print("=" * 50)
    print("Step 1: Choose Search Backend")
    print("=" * 50)
    backend_index = prompt_choice(
        "Select backend",
        ["Ollama (cloud API)", "SearXNG (self-hosted)"],
        default=0,
    )
    backend = "ollama" if backend_index == 0 else "searxng"
    print(f"\nSelected backend: {backend}")

    # --- Backend-specific configuration ---
    env_vars: dict[str, str] = {}

    if backend == "ollama":
        api_key = os.environ.get("OLLAMA_API_KEY", "").strip()

        # Fall back to existing config if not in shell environment
        if not api_key:
            api_key = existing_env.get("OLLAMA_API_KEY", "").strip()

        # Accept API key from command-line argument
        cli_key = sys.argv[1] if len(sys.argv) > 1 else ""
        if cli_key and not api_key:
            api_key = cli_key.strip()
            print(f"Using API key from command line: {mask_key(api_key)}\n")
        elif not api_key:
            api_key = prompt_api_key()
        else:
            print(f"OLLAMA_API_KEY is already set: {mask_key(api_key)}\n")

        env_vars["SEARCH_BACKEND"] = "ollama"
        env_vars["OLLAMA_API_KEY"] = api_key
    else:
        url = os.environ.get("SEARXNG_URL", "").strip()
        key = os.environ.get("SEARXNG_API_KEY", "").strip()

        # Fall back to existing config if not in shell environment
        if not url:
            url = existing_env.get("SEARXNG_URL", "").strip()
        if not key:
            key = existing_env.get("SEARXNG_API_KEY", "").strip()

        if not url:
            url, key = prompt_searxng_url()
        else:
            print(f"SEARXNG_URL is already set: {url}\n")
            if key:
                print(f"SEARXNG_API_KEY is already set: {mask_key(key)}\n")

        env_vars["SEARCH_BACKEND"] = "searxng"
        env_vars["SEARXNG_URL"] = url
        if key:
            env_vars["SEARXNG_API_KEY"] = key

    # --- Server command ---
    print("=" * 50)
    print("Step 2: Server Configuration")
    print("=" * 50)
    print()

    # Always use the exact Python interpreter that ran this script.
    # This avoids PATH issues (e.g. conda envs launched from outside the
    # activated shell) and skips the slow venv creation that "uv run"
    # triggers on every server start.
    command = sys.executable
    args = ["-m", "ollama_web_tools_mcp"]
    print(f"Using '{command} -m ollama_web_tools_mcp' to run the server.\n")

    # Load and update config
    config = load_config(config_path)

    if "mcpServers" not in config:
        config["mcpServers"] = {}

    config["mcpServers"]["ollama-web-tools"] = {
        "type": "stdio",
        "command": command,
        "args": args,
    }

    if env_vars:
        config["mcpServers"]["ollama-web-tools"]["env"] = env_vars

    save_config(config_path, config)

    print()
    print("=" * 50)
    print("  Setup Complete!")
    print("=" * 50)
    print()
    print("Restart Claude Code to use the new tools.")
    print("You should see 'web_search' and 'web_fetch' appear as available tools.")
    print()


if __name__ == "__main__":
    main()
