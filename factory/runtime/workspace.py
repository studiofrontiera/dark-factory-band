"""Local tools the seats use on the repository, sandboxed to one directory.

Each seat only gets the tools its mandate allows (see SEAT_TOOLS).
"""
from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

MAX_OUTPUT = 6000


class Workspace:
    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()

    # -- path guard -------------------------------------------------------
    def _path(self, rel: str) -> Path:
        p = (self.root / rel).resolve()
        if p != self.root and self.root not in p.parents:
            raise ValueError(f"path escapes workspace: {rel}")
        if ".git" in p.relative_to(self.root).parts:
            raise ValueError("the .git directory is off limits")
        return p

    # -- tools ------------------------------------------------------------
    def list_files(self, path: str = ".") -> str:
        base = self._path(path)
        if not base.exists():
            return f"(no such directory: {path})"
        out = []
        for f in sorted(base.rglob("*")):
            rel = f.relative_to(self.root)
            if ".git" in rel.parts or "__pycache__" in rel.parts or f.is_dir():
                continue
            out.append(str(rel))
        return "\n".join(out[:400]) or "(empty)"

    def read_file(self, path: str) -> str:
        p = self._path(path)
        if not p.is_file():
            return f"(no such file: {path})"
        text = p.read_text(errors="replace")
        return text[:20000] + ("\n...(truncated)" if len(text) > 20000 else "")

    def write_file(self, path: str, content: str) -> str:
        p = self._path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)
        return f"wrote {path} ({len(content)} bytes)"

    def append_log(self, path: str, line: str) -> str:
        p = self._path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")
        with p.open("a") as fh:
            fh.write(f"| {stamp} | {line} |\n")
        return f"appended to {path}"

    def _run(self, cmd: list[str], timeout: int = 600) -> str:
        try:
            r = subprocess.run(
                cmd, cwd=self.root, capture_output=True, text=True, timeout=timeout
            )
        except subprocess.TimeoutExpired:
            return f"TIMEOUT after {timeout}s: {' '.join(cmd)}"
        out = (r.stdout + r.stderr)[-MAX_OUTPUT:]
        return f"exit={r.returncode}\n{out}"

    def run_tests(self) -> str:
        """Run the app's test suite (pytest under app/)."""
        if not (self.root / "app").exists():
            return "exit=1\nno app/ directory yet"
        return self._run(["python3", "-m", "pytest", "-q", "app"], timeout=900)

    def offline_check(self, port: str = "8080", health: str = "/health") -> str:
        """Build app/ image and boot it with --network none."""
        return self._run(["bash", "scripts/offline-check.sh", port, health], timeout=1200)

    def git_diff(self) -> str:
        return self._run(["git", "diff", "--stat", "HEAD"]) + "\n" + self._run(
            ["git", "diff", "HEAD", "--", "app", "docs"]
        )

    # -- dispatch ---------------------------------------------------------
    def call(self, name: str, args: dict) -> str:
        fn = getattr(self, name, None)
        if name.startswith("_") or name not in TOOL_SCHEMAS or fn is None:
            return f"unknown tool {name}"
        try:
            return fn(**args)
        except Exception as e:  # report to the model, never crash the seat
            return f"tool error: {type(e).__name__}: {e}"


def _schema(name: str, desc: str, props: dict, required: list[str]) -> dict:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": desc,
            "parameters": {"type": "object", "properties": props, "required": required},
        },
    }


_S = {"type": "string"}
TOOL_SCHEMAS = {
    "list_files": _schema("list_files", "List files in the repo (or a subdirectory).", {"path": _S}, []),
    "read_file": _schema("read_file", "Read a text file from the repo.", {"path": _S}, ["path"]),
    "write_file": _schema("write_file", "Create or overwrite a file in the repo.", {"path": _S, "content": _S}, ["path", "content"]),
    "append_log": _schema("append_log", "Append one table row to a markdown log, e.g. factory/review-log.md.", {"path": _S, "line": _S}, ["path", "line"]),
    "run_tests": _schema("run_tests", "Run the app test suite and return the output.", {}, []),
    "offline_check": _schema("offline_check", "Build app/ as a container and boot it with no network; returns GREEN or RED.", {"port": _S, "health": _S}, []),
    "git_diff": _schema("git_diff", "Show uncommitted changes under app/ and docs/.", {}, []),
}

# What each seat may touch, mirroring mandates/*.md.
SEAT_TOOLS = {
    "planner": ["list_files", "read_file", "write_file"],          # docs/SPEC.md, docs/TICKETS.md only (enforced in prompt + guard)
    "builder": ["list_files", "read_file", "write_file", "run_tests"],
    "reviewer": ["list_files", "read_file", "run_tests", "git_diff", "append_log"],
    "releaser": ["list_files", "read_file", "offline_check", "write_file", "append_log"],
}

# Paths each seat may write to.
SEAT_WRITE_PREFIXES = {
    "planner": ("docs/",),
    "builder": ("app/",),
    "reviewer": ("factory/review-log.md",),
    "releaser": ("factory/",),
}


def seat_tools(seat: str) -> list[dict]:
    return [TOOL_SCHEMAS[n] for n in SEAT_TOOLS[seat]]


def guarded_call(ws: Workspace, seat: str, name: str, args: dict) -> str:
    if name not in SEAT_TOOLS[seat]:
        return f"{seat} is not allowed to use {name}"
    if name in ("write_file", "append_log"):
        path = str(args.get("path", ""))
        if not path.startswith(SEAT_WRITE_PREFIXES[seat]):
            return f"{seat} may only write under {SEAT_WRITE_PREFIXES[seat]}; ask PLANNER to widen scope"
    return ws.call(name, args)


def dumps(obj) -> str:
    return json.dumps(obj, ensure_ascii=False)
