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

    env_vars = {"OLLAMA_API_KEY": api_key}

    # --- Server command ---
    print("=" * 50)
    print("Step 2: Server Configuration")
    print("=" * 50)
    print()

    # Always use the exact Python interpreter that ran this script.
    # This avoids PATH issues (e.g. conda envs launched from outside the
    # activated shell).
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
