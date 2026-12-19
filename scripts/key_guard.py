#!/usr/bin/env python3
"""Local guard for FX Lens on WSL. Scan Git objects without printing content or paths."""
from __future__ import annotations

import os
from pathlib import Path
import re
import subprocess
import sys

SECRET = re.compile(rb"sk-[a-zA-Z0-9_-]{20,}|-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----")
ASSIGN = re.compile(rb"(?im)^[ \t]*(?:export[ \t]+)?OPENAI_API_KEY[ \t]*=[ \t]*[^# \r\n\t]")
SENSITIVE_NAME = re.compile(
    rb"(?i)(?:.*\.env(?:\..+)?|\.envrc(?:\..+)?|\.netrc|credentials.*\.json|.*\.(?:pfx|p12|key|pem))"
)


class Blocked(Exception):
    pass


def git(*args: str, data: bytes = b"") -> bytes:
    return subprocess.run(["git", *args], input=data, check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL).stdout


def check_name(path: bytes) -> None:
    for name in path.split(b"/"):
        if name == b".env.example":
            continue
        if (SENSITIVE_NAME.fullmatch(name) or name.lower() in (b".secrets", b"secrets")
                or SECRET.search(name)):
            raise Blocked("Sensitive filename detected. Review the staged filenames and history locally.")


def inspect_objects(ids: set[bytes]) -> None:
    if not ids:
        return
    with subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        try:
            for oid in ids:
                if not re.fullmatch(rb"[0-9a-f]{40}|[0-9a-f]{64}", oid):
                    raise Blocked("Unexpected Git object ID.")
                proc.stdin.write(oid + b"\n")
                proc.stdin.flush()
                obj, kind, raw_size = proc.stdout.readline().split()
                if obj != oid:
                    raise Blocked("Could not verify object.")
                remaining = int(raw_size)
                tail = b""
                tree = bytearray()
                while remaining:
                    part = proc.stdout.read(min(65536, remaining))
                    if not part:
                        raise Blocked("Incomplete Git object.")
                    remaining -= len(part)
                    if kind == b"tree":
                        tree.extend(part)
                    else:
                        buf = tail + part
                        if SECRET.search(buf) or ASSIGN.search(buf):
                            raise Blocked("Possible credential in Git content or history. Do not push. Review locally.")
                        tail = buf[-1024:]
                if proc.stdout.read(1) != b"\n":
                    raise Blocked("Bad Git object boundary.")
                # Raw tree entries contain mode, name, NUL and the binary object ID.
                pos = 0
                while pos < len(tree):
                    start = tree.index(b" ", pos) + 1
                    end = tree.index(0, start)
                    check_name(bytes(tree[start:end]))
                    pos = end + 1 + len(oid) // 2
        finally:
            proc.stdin.close()
        if proc.wait() != 0:
            raise Blocked("Git object scan failed.")


def index_scan() -> None:
    ids = set()
    for entry in git("ls-files", "--stage", "-z", "--full-name").split(b"\0"):
        if entry:
            meta, name = entry.split(b"\t", 1)
            mode, oid, stage = meta.split()
            check_name(name)
            if stage != b"0":
                raise Blocked("Resolve unmerged files before scanning.")
            if mode != b"160000":
                ids.add(oid)
    inspect_objects(ids)


def push_scan() -> None:
    tips = set()
    for row in sys.stdin.buffer:
        local, oid, remote, _ = row.split()
        if SECRET.search(local) or SECRET.search(remote):
            raise Blocked("Sensitive ref name.")
        if oid.strip(b"0"):
            if not re.fullmatch(rb"[0-9a-f]{40}|[0-9a-f]{64}", oid):
                raise Blocked("Unexpected push input.")
            tips.add(oid)
    if tips:
        # Scan reachable history, including commits where a key was later removed.
        listed = git("rev-list", "--objects", "--no-object-names", "--stdin",
                     data=b"\n".join(tips) + b"\n")
        inspect_objects(tips | set(listed.splitlines()))


def install() -> None:
    if git("rev-parse", "--show-prefix").strip():
        raise Blocked("Install from the repository root.")
    if subprocess.run(["git", "config", "--get", "core.hooksPath"],
                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode != 1:
        raise Blocked("Custom hooksPath detected. Existing configuration was preserved.")
    folder = Path(os.fsdecode(git("rev-parse", "--git-path", "hooks").strip()))
    folder.mkdir(parents=True, exist_ok=True)
    content = Path(__file__).read_bytes()
    targets = [folder / name for name in ("pre-commit", "pre-push")]
    for target in targets:
        if target.is_symlink() or (target.exists() and target.read_bytes() != content):
            raise Blocked("An existing hook differs. Preserved it. Review and integrate manually.")
    for target in targets:
        if not target.exists():
            with target.open("xb") as out:
                out.write(content)
        target.chmod(0o700)
    print("Local pre-commit and pre-push guards installed for this clone only.")


def main() -> None:
    name = Path(__file__).name
    if name == "pre-commit":
        index_scan()
    elif name == "pre-push":
        push_scan()
    elif sys.argv[1:] == ["install"]:
        install()
    elif sys.argv[1:] == ["check"]:
        index_scan()
        print("Index scan passed for known patterns. Review staged filenames before committing.")
    elif sys.argv[1:] == ["history"]:
        inspect_objects(set(git("rev-list", "--objects", "--no-object-names", "--all").splitlines()))
        print("History scan passed for known patterns in reachable local refs.")
    else:
        raise Blocked("Usage: python3 scripts/key_guard.py install | check | history")


if __name__ == "__main__":
    os.environ["GIT_NO_REPLACE_OBJECTS"] = "1"
    try:
        main()
    except Blocked as exc:
        print("FX Lens:", exc, file=sys.stderr)
        sys.exit(1)
    except Exception:
        print("FX Lens: unable to complete scan. Operation stopped.", file=sys.stderr)
        sys.exit(1)
