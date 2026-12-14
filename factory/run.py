"""Start the factory: all four seats as separate BAND agents in one process.

Credentials come from environment variables (never commit them):
  BAND_PLANNER_AGENT_ID / BAND_PLANNER_API_KEY, ... for BUILDER, REVIEWER, RELEASER
  LLM_BASE_URL, LLM_MODEL, LLM_API_KEY  (any OpenAI-compatible open-weight endpoint)
Optional: RUN_MINUTES (stop after N minutes; default: run until stopped),
          SEATS=planner,builder (run a subset).
"""
from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from band import Agent  # noqa: E402

from factory.runtime.band_adapter import SeatAdapter  # noqa: E402
from factory.runtime.llm import LLM, LLMConfig  # noqa: E402
from factory.runtime.seat import SEATS, SeatBrain  # noqa: E402


def make_agent(seat: str) -> Agent:
    key = seat.upper()
    agent_id = os.environ[f"BAND_{key}_AGENT_ID"]
    api_key = os.environ[f"BAND_{key}_API_KEY"]
    brain = SeatBrain(seat, REPO, LLM(LLMConfig.from_env(seat)))
    return Agent.create(adapter=SeatAdapter(brain), agent_id=agent_id, api_key=api_key)


async def main() -> None:
    seats = [s for s in os.environ.get("SEATS", ",".join(SEATS)).split(",") if s]
    agents = [make_agent(s) for s in seats]
    print(f"factory online: {', '.join(s.upper() for s in seats)}", flush=True)
    runs = asyncio.gather(*(a.run() for a in agents))
    minutes = float(os.environ.get("RUN_MINUTES", "0") or 0)
    if minutes > 0:
        try:
            await asyncio.wait_for(runs, timeout=minutes * 60)
        except asyncio.TimeoutError:
            print(f"stopping after {minutes} min", flush=True)
    else:
        await runs


if __name__ == "__main__":
    asyncio.run(main())
