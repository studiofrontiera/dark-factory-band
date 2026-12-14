"""The seat brain: one LLM tool loop per incoming BAND mention.

Kept free of BAND imports so it can be tested offline. The BAND adapter
(band_adapter.py) feeds it messages and a `room` object that can run the
BAND platform tools (band_send_message, band_send_event, ...).
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any, Protocol

from .llm import LLM
from .workspace import Workspace, guarded_call, seat_tools

SEATS = ("planner", "builder", "reviewer", "releaser")
MAX_STEPS = 24

ROOM_RULES = """\
You are one seat in a four-seat software factory that works in a BAND room.
Seats: @PLANNER, @BUILDER, @REVIEWER, @RELEASER. A human may also be in the room.
- You only hear messages that @mention you. To hand off, call band_send_message
  and @mention the next seat by name in the text and in `mentions`.
- Every handoff names the ticket id, what changed, and how to verify it.
- Use your local tools to read and write the repository. Do the work before you hand off.
- Finish every turn with exactly one band_send_message (handoff, verdict or question).
- Be concise. No small talk.
"""


class Room(Protocol):
    def schemas(self) -> list[dict]: ...
    async def call(self, name: str, args: dict) -> str: ...
    async def say(self, text: str, mentions: list[str]) -> None: ...


def load_mandate(repo: Path, seat: str) -> str:
    return (repo / "mandates" / f"{seat}.md").read_text()


class SeatBrain:
    def __init__(self, seat: str, repo: Path, llm: LLM, ws: Workspace | None = None):
        assert seat in SEATS, seat
        self.seat = seat
        self.repo = Path(repo)
        self.llm = llm
        self.ws = ws or Workspace(repo)
        self.system = ROOM_RULES + "\n\n" + load_mandate(self.repo, seat)
        self.memory: dict[str, list[dict]] = {}

    def _local_names(self) -> set[str]:
        return {t["function"]["name"] for t in seat_tools(self.seat)}

    async def handle(self, room_id: str, incoming: str, room: Room) -> str:
        """Run one turn. Returns how the turn ended (for logs/metrics)."""
        msgs = self.memory.setdefault(room_id, [{"role": "system", "content": self.system}])
        msgs.append({"role": "user", "content": incoming})
        tools = seat_tools(self.seat) + list(room.schemas())
        local = self._local_names()

        for _ in range(MAX_STEPS):
            reply = await asyncio.to_thread(self.llm.chat, msgs, tools)
            calls = reply.get("tool_calls") or []
            msgs.append({k: v for k, v in reply.items() if k in ("role", "content", "tool_calls")} | {"role": "assistant"})
            if not calls:
                text = (reply.get("content") or "").strip()
                if text:
                    await room.say(text, [])
                    return "said"
                msgs.append({"role": "user", "content": "Finish the turn with band_send_message."})
                continue
            ended = False
            for c in calls:
                name = c["function"]["name"]
                try:
                    args = json.loads(c["function"].get("arguments") or "{}")
                except json.JSONDecodeError:
                    args = {}
                if name in local:
                    result = await asyncio.to_thread(guarded_call, self.ws, self.seat, name, args)
                else:
                    result = await room.call(name, args)
                    if name in ("band_send_message", "band_no_reply"):
                        ended = True
                msgs.append({"role": "tool", "tool_call_id": c.get("id", name), "content": str(result)[:8000]})
            if ended:
                return "handed_off"
        await room.say(f"{self.seat.upper()}: step limit reached, escalating to @PLANNER.", [])
        return "step_limit"
