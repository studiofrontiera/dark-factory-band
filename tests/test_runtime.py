"""Offline tests for the factory runtime: tool guards and the seat handoff loop.

BAND and the LLM are replaced by in-memory fakes; this checks our own logic only.
"""
import asyncio
import json
from pathlib import Path

import pytest

from factory.runtime.seat import SeatBrain
from factory.runtime.workspace import Workspace, guarded_call

REPO = Path(__file__).resolve().parents[1]


def test_workspace_blocks_escape(tmp_path):
    ws = Workspace(tmp_path)
    assert "escapes" in ws.call("read_file", {"path": "../etc/passwd"})
    assert "off limits" in ws.call("write_file", {"path": ".git/config", "content": "x"})


def test_seat_write_scopes(tmp_path):
    ws = Workspace(tmp_path)
    assert "may only write" in guarded_call(ws, "planner", "write_file", {"path": "app/x.py", "content": ""})
    assert "not allowed" in guarded_call(ws, "planner", "run_tests", {})
    assert "wrote" in guarded_call(ws, "builder", "write_file", {"path": "app/x.py", "content": "x=1"})
    assert "may only write" in guarded_call(ws, "builder", "write_file", {"path": "docs/SPEC.md", "content": ""})


class ScriptedLLM:
    """Returns pre-scripted assistant messages, one per call."""

    def __init__(self, script):
        self.script = list(script)
        self.seen = []

    def chat(self, messages, tools=None):
        self.seen.append([t["function"]["name"] for t in tools or []])
        return self.script.pop(0)


def call(name, **args):
    return {"role": "assistant", "content": None,
            "tool_calls": [{"id": name, "type": "function",
                            "function": {"name": name, "arguments": json.dumps(args)}}]}


class FakeRoom:
    def __init__(self, log):
        self.log = log

    def schemas(self):
        return [{"type": "function", "function": {"name": "band_send_message", "parameters": {}}}]

    async def call(self, name, args):
        self.log.append((name, args))
        return "ok"

    async def say(self, text, mentions):
        self.log.append(("say", text))


def test_planner_writes_spec_then_hands_off(tmp_path):
    ws = Workspace(tmp_path)
    llm = ScriptedLLM([
        call("write_file", path="docs/SPEC.md", content="# SPEC\n"),
        call("band_send_message", content="@BUILDER T1 ready", mentions=["BUILDER"]),
    ])
    brain = SeatBrain("planner", REPO, llm, ws)
    log = []
    end = asyncio.run(brain.handle("room1", "@PLANNER brief: todo API", FakeRoom(log)))
    assert end == "handed_off"
    assert (tmp_path / "docs/SPEC.md").read_text() == "# SPEC\n"
    assert log == [("band_send_message", {"content": "@BUILDER T1 ready", "mentions": ["BUILDER"]})]
    # planner never sees build/test tools
    assert "run_tests" not in llm.seen[0] and "band_send_message" in llm.seen[0]


def test_plain_text_reply_is_relayed(tmp_path):
    llm = ScriptedLLM([{"role": "assistant", "content": "need clarification"}])
    brain = SeatBrain("reviewer", REPO, llm, Workspace(tmp_path))
    log = []
    assert asyncio.run(brain.handle("r", "@REVIEWER ?", FakeRoom(log))) == "said"
    assert log == [("say", "need clarification")]
