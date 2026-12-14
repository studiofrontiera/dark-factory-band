"""BAND glue: a SimpleAdapter subclass that hands each mention to a SeatBrain.

Built against band-sdk 9.x (checked against band-ai/band-sdk-python 9.3.1 source) (`pip install band-sdk`), following
https://docs.band.ai/advanced/creating-adapters.
"""
from __future__ import annotations

from pathlib import Path

from band.core import AgentToolsProtocol, HistoryConverter, SimpleAdapter
from band.core.delivery import relay_reply
from band.core.types import PlatformMessage

from .seat import SeatBrain


class TextHistory(HistoryConverter[list[str]]):
    def set_agent_name(self, name: str) -> None:
        self.agent_name = name

    def convert(self, raw: list[dict]) -> list[str]:
        return [
            f"{i.get('sender_name', '?')}: {i.get('content', '')}"
            for i in raw
            if i.get("message_type") == "text"
        ]


class _BandRoom:
    """Adapts BAND's room-bound tools to the SeatBrain Room protocol."""

    def __init__(self, tools: AgentToolsProtocol, sender_id: str):
        self.tools = tools
        self.sender_id = sender_id

    def schemas(self) -> list[dict]:
        return list(self.tools.get_openai_tool_schemas())

    async def call(self, name: str, args: dict) -> str:
        return str(await self.tools.execute_tool_call(name, args))

    async def say(self, text: str, mentions: list[str]) -> None:
        # relay_reply posts only if no tool already replied this turn.
        await relay_reply(self.tools, text, mentions=mentions or [self.sender_id])


class SeatAdapter(SimpleAdapter[list[str]]):
    SUPPORTED_CAPABILITIES = frozenset()

    def __init__(self, brain: SeatBrain, **features):
        super().__init__(history_converter=TextHistory(), **features)
        self.brain = brain

    async def on_message(
        self,
        msg: PlatformMessage,
        tools: AgentToolsProtocol,
        history: list[str],
        participants_msg: str | None,
        contacts_msg: str | None,
        *,
        is_session_bootstrap: bool,
        room_id: str,
    ) -> None:
        parts = []
        if is_session_bootstrap and history:
            parts.append("Room history so far:\n" + "\n".join(history[-30:]))
        if participants_msg:
            parts.append(participants_msg)
        parts.append(msg.format_for_llm())
        await tools.send_event(content=f"{self.brain.seat.upper()} working", message_type="thought")
        await self.brain.handle(room_id, "\n\n".join(parts), _BandRoom(tools, msg.sender_id))

    async def on_cleanup(self, room_id: str) -> None:
        self.brain.memory.pop(room_id, None)
