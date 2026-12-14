# FACTORY

A generic, four-seat software factory running in one BAND room. Give it any brief; it plans, builds, reviews and ships a service that boots offline.

## Seats
| Seat | Mandate | Owns |
|---|---|---|
| PLANNER | [mandates/planner.md](mandates/planner.md) | SPEC, tickets, re-planning |
| BUILDER | [mandates/builder.md](mandates/builder.md) | code and tests |
| REVIEWER | [mandates/reviewer.md](mandates/reviewer.md) | merge gate, review log |
| RELEASER | [mandates/releaser.md](mandates/releaser.md) | offline container check, handoff |

No mandate mentions the task. The brief is the only task-specific input.

## Flow
brief -> PLANNER (SPEC + tickets) -> BUILDER (code + tests) -> REVIEWER (accept / return) -> RELEASER (offline boot + smoke) -> HANDOFF

Returns loop back: REVIEWER -> BUILDER, RELEASER -> PLANNER.

## Models
Open-weight models through any OpenAI-compatible endpoint (Groq, OpenRouter, a local Ollama or vLLM). Each seat can run its own model (`LLM_MODEL_BUILDER=...`). Exact models are listed in the submission.

## How it runs
- `factory/runtime/seat.py` - the seat brain: one tool loop per BAND mention. The seat reads its mandate, works on the repo with its own tools, and ends every turn with one `band_send_message` that @mentions the next seat.
- `factory/runtime/workspace.py` - repo tools, sandboxed. Each seat only gets the tools and write paths its mandate allows (PLANNER writes `docs/`, BUILDER writes `app/`, REVIEWER only logs verdicts, RELEASER runs the offline check and writes `factory/`).
- `factory/runtime/band_adapter.py` - BAND `SimpleAdapter` that connects a seat brain to a BAND agent.
- `factory/run.py` - starts all four seats as four separate BAND agents.
- `.github/workflows/factory.yml` - run the factory from the browser: add the secrets listed in `.env.example` to the repo, open Actions > Run the factory > Run workflow, then post the brief in the BAND room with @PLANNER. The output is pushed to a `factory-run-N` branch.

Local run: `pip install -r requirements.txt`, fill `.env` from `.env.example`, `python factory/run.py`.

## Factory metrics (filled at the end of the run)
| Metric | Value |
|---|---|
| Tickets planned | |
| Tickets accepted first time | |
| Review returns | |
| Offline checks run / green | |
| Wall-clock from brief to handoff | |

## Repo layout
- `mandates/` generic seat mandates
- `app/` the product the factory built (with its Dockerfile)
- `factory/` runtime code, review log, handoff, metrics
- `tests/` offline tests for the runtime
- `room-export/` BAND Desktop room export
- `scripts/offline-check.sh` clean-container, no-network boot check
- `video/` link to the demo video
