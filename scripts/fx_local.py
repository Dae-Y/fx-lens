"""WSL/Linux local setup. No dependencies, Git operations or shell exports."""
from __future__ import annotations

import getpass
import http.client
import json
import os
from pathlib import Path
import re
import stat
import sys
import warnings

MODEL = "gpt-6-luna"
API_KEY = re.compile(r"sk-[A-Za-z0-9_-]{20,512}")


class ConfigError(Exception):
    pass


def config_path(*, create: bool = False) -> Path:
    if os.getenv("CI") or os.getenv("GITHUB_ACTIONS"):
        raise ConfigError("Local setup is disabled in CI.")
    home = Path.home().resolve()
    folder = home / ".config" / "fx-lens"
    if folder.resolve() != folder or any((p / ".git").exists() for p in (folder, *folder.parents)):
        raise ConfigError("Use a private, non-symlink configuration directory outside Git.")
    if create:
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not folder.is_dir():
        raise ConfigError("No local configuration yet. Run the key command when needed.")
    state = folder.stat()
    if state.st_uid != os.getuid() or state.st_mode & 0o077:
        raise ConfigError("Check ownership and set ~/.config/fx-lens to mode 700.")
    return folder / ".env"


def write_key() -> None:
    path = config_path(create=True)
    if path.exists() or path.is_symlink():
        raise ConfigError("Configuration already exists. Use your private editor to rotate the key.")
    if not sys.stdin.isatty():
        raise ConfigError("Run interactively in your own WSL terminal.")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        token = getpass.getpass("OpenAI project key (hidden): ").strip()
    if not API_KEY.fullmatch(token):
        raise ConfigError("Unrecognised key format. Nothing was written.")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write("OPENAI_API_KEY=" + token + "\n")
        handle.write("OPENAI_MODEL=" + MODEL + "\n")
    print("Saved to ~/.config/fx-lens/.env (local only). No API call.")


def read_config() -> tuple[str, str]:
    """Read only the two literal fields from the fixed external path."""
    path = config_path()
    if not path.is_file() or path.is_symlink():
        raise ConfigError("Expected a private regular file at ~/.config/fx-lens/.env.")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "r", encoding="utf-8") as handle:
        state = os.fstat(handle.fileno())
        if (not stat.S_ISREG(state.st_mode) or state.st_nlink != 1
                or state.st_uid != os.getuid() or stat.S_IMODE(state.st_mode) != 0o600
                or state.st_size > 4096):
            raise ConfigError("Check local file type, owner, size and permissions (600).")
        fields: dict[str, str] = {}
        for line in handle:
            line = line.strip()
            if line and not line.startswith("#"):
                name, _, value = line.partition("=")
                if name not in ("OPENAI_API_KEY", "OPENAI_MODEL") or name in fields:
                    raise ConfigError("Unexpected or duplicate field in local configuration.")
                fields[name] = value.strip()
    key, model = fields.get("OPENAI_API_KEY", ""), fields.get("OPENAI_MODEL", MODEL)
    if not API_KEY.fullmatch(key) or not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,63}", model):
        raise ConfigError("Invalid local settings. Check the two fields in the example.")
    return key, model


def smoke() -> None:
    """One optional billable call. No retries, redirects, request logs or response dumps."""
    key, model = read_config()
    if model != MODEL:
        raise ConfigError("The optional connection check supports only the starter model.")
    body = json.dumps({
        "model": model, "input": "Return only the two letters OK.",
        "reasoning": {"effort": "none"}, "max_output_tokens": 64, "store": False,
    })
    conn = http.client.HTTPSConnection("api.openai.com", timeout=25)
    try:
        conn.request("POST", "/v1/responses", body, {
            "Content-Type": "application/json", "Authorization": "Bearer " + key,
        })
        reply = conn.getresponse()
        if reply.status != 200:
            hint = {
                401: "check project key", 403: "check permissions or model access",
                404: "check model access", 429: "check credits and limits",
            }.get(reply.status, "check API status and model settings")
            raise ConfigError(f"HTTP {reply.status}. Please {hint}. No retry.")
        result = json.loads(reply.read(65536))
        if not isinstance(result, dict) or result.get("status") != "completed":
            raise ConfigError("The API did not report a completed response.")
        print("Responses API request completed. One usage-based request.")
    finally:
        conn.close()


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] not in ("key", "check", "smoke"):
        print("Usage: python3 scripts/fx_local.py key | check | smoke")
        return 2
    try:
        if sys.argv[1] == "key":
            write_key()
        elif sys.argv[1] == "check":
            read_config()
            print("Local file, permissions and format OK. No API call.")
        else:
            smoke()
    except ConfigError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except (EOFError, KeyboardInterrupt, getpass.GetPassWarning):
        print("Secure input cancelled or unavailable.", file=sys.stderr)
        return 1
    except Exception:
        print("Local I/O, TLS or API failure. Details suppressed for privacy.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
