# Vibe to Softminer

This repository contains an agent skill and a small Python helper for recording agent activity as a process-mining CSV. The skill currently present is **Agent Inspector**: it asks an AI coding agent to record task runs and individual actions while work is in progress. The helper appends and validates the log rows; it does not automatically observe or intercept agent activity.

## Repository contents

- [`vibe-to-softminer/SKILL.md`](vibe-to-softminer/SKILL.md) — skill instructions and CSV schema guidance.
- [`vibe-to-softminer/scripts/log_action.py`](vibe-to-softminer/scripts/log_action.py) — append-only CSV event writer.
- [`vibe-to-softminer/scripts/test_log_action.py`](vibe-to-softminer/scripts/test_log_action.py) — helper behavior checks.
- [`vibe-to-softminer/agents/openai.yaml`](vibe-to-softminer/agents/openai.yaml) — display metadata and default prompt.
- [`SETUP.md`](SETUP.md) — original project goals and scope notes.

## Requirements

- Python 3.
- macOS or Linux for the helper's `fcntl` file locking.
- An agent environment that supports skill instructions, or the ability to provide `SKILL.md` as agent guidance.

No third-party Python packages are needed by the CSV helper.

## Install and use

See the [Installation Manual](INSTALLATION.md) for installing the skill and the [User Manual](USER_MANUAL.md) for logging a task.

Typical use is to tell the agent to use Agent Inspector, choose a log location, and have it record a `run_started` event followed by start and outcome events for each action. By default, the skill uses `<workspace>/agent-inspector-logs/actions.csv`.

## CSV fields

The CSV includes case and run identifiers, activity and resource identifiers, start and end timestamps, event outcome, target, summary, and sanitized JSON data. Each action has a pending `action_started` row and one terminal row (`action_completed`, `action_failed`, or `action_blocked`). See the skill file for lifecycle, privacy, and process-mining import details.

## Limitations

The skill is an agent-followed logging protocol, not runtime instrumentation. Completeness depends on the agent following the instructions. The helper supports POSIX file locking and is intended for macOS/Linux. It does not create Excel workbooks or monitor other processes.
