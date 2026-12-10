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
Small open-weight coding models (TBD at kickoff), via free API tiers or local runtime. Exact models and harnesses are listed in the submission.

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
- `factory/` review log, handoff, metrics
- `room-export/` BAND Desktop room export
- `scripts/offline-check.sh` clean-container, no-network boot check
- `video/` link to the demo video
