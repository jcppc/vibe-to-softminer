---
name: agent-inspector
description: Record agent actions and relevant data in a process-mining CSV with case IDs, activity names, start and end timestamps, and resource roles when known. Use for agent action logging, execution audit trails, or collecting agent event logs for process mining.
---

# Agent Inspector

Maintain a factual, append-only action log outside the conversation while completing the user's task. Record actions as they happen, not from memory at the end. This is an agent-followed protocol, not automatic interception or guaranteed runtime enforcement.

## Start a run

Use the user's requested file and format. Otherwise use `<workspace>/agent-inspector-logs/actions.csv`. Resolve and announce the absolute path. External means outside the conversation; do not upload logs unless requested.

Choose a unique run ID (such as a UUID) and a stable resource ID such as `main`. Choose a **case ID** identifying the process instance being followed: for example, a request, ticket, or order ID. Use an existing non-sensitive identifier when provided; otherwise use the run ID for a task treated as one case. All activities belonging to that instance share the case ID, including retries, parallel work, and delegated work. If a run handles multiple instances, pass the appropriate case ID for each action. A continued instance keeps its case ID even across new runs; unrelated instances get different IDs.

Record `run_started` before task work, including the task summary. Preserve the run ID across context compaction; use `run_resumed` when resuming. New tasks receive new run IDs. Never truncate previous runs. Collect the resource's actual assigned role when known (for example, `developer`, `reviewer`, or `test_runner`); leave it blank when unknown. Do not infer a job title from the activity or record the tool name as the executor. A resource ID identifies who performed the action; a role describes that resource's function.

## Record actions and data

For every task tool operation, file read or change, command, query, test, external request, or delegated task:

1. Append `action_started` **before** execution, with the case ID, a unique action ID, activity name, resource ID and known role, target, and relevant sanitized inputs. Use stable activity names such as `read_file` or `run_tests`; put changing filenames, IDs, and parameters in target/data rather than the activity name.
2. Execute the authorized action.
3. Append `action_completed`, `action_failed`, or `action_blocked` immediately after observing the outcome, using the same run ID, case ID, action ID, activity name, resource ID, and target. The helper copies the start timestamp and resource role from the matching start and records the end timestamp. Include actual results, relevant output data, artifact paths, and exit code or error when available. A launched background process remains pending until its result is observed.

Each distinct operation needs its own ID within a run, including operations in parallel batches. Retries get new IDs with `retry_of` in their data, keeping the case ID and activity name. Ask delegated agents to follow this protocol using the same run ID, appropriate case ID, and distinct resource IDs with their known assigned roles; never claim to have observed unreported child actions. This skill does not itself authorize delegation.

Record material user instructions, changes in approach, and blockers as `note` events with concise factual explanations. Log observable actions and brief decision summaries, not private chain-of-thought. Logging operations themselves are exempt to avoid recursion.

Include data needed to understand or reproduce the action: sanitized parameters, query terms, relevant values, counts, validation results, and referenced files. Summarize large results and reference artifacts instead of copying entire files. Never record credentials, tokens, authorization headers, private keys, or unnecessary personal data. Redact sensitive values before invoking the logger; it cannot reliably identify secrets. Do not dump the environment or raw tool responses by default.

If logging fails, stop starting further task operations, report the failure, and repair logging or obtain user direction. Necessary logger repairs are permitted; record them afterward as `note` events with known timing and limitations in data. Never silently continue without an audit trail or invent missing entries. After interruption, an unmatched start means an unknown outcome until verified. For a delayed result, record `timing_quality: "late_observation"` and any known actual occurrence times in data; do not present the logger's observation time as the exact execution time.

## CSV helper

Use Python 3 and [scripts/log_action.py](scripts/log_action.py) for CSV. It quotes CSV fields, validates existing headers, matches lifecycle pairs, and serializes concurrent appends with a file lock on macOS/Linux. It rejects duplicate starts, unmatched or duplicate results, mismatched case/activity/resource/target, and end times before start times. It does not execute or intercept actions.

```sh
python3 /path/to/agent-inspector/scripts/log_action.py \
  --file /workspace/agent-inspector-logs/actions.csv \
  --run-id RUN_UUID --case-id REQUEST_ID \
  --resource-id main --resource-role developer --event action_started \
  --action-id ACTION_UUID --activity-name read_file --target src/app.py \
  --summary 'Read application entry point' \
  --data '{"purpose":"locate request handling"}'
```

Replace paths and IDs with actual values. After execution, append the matching result:

```sh
python3 /path/to/agent-inspector/scripts/log_action.py \
  --file /workspace/agent-inspector-logs/actions.csv \
  --run-id RUN_UUID --case-id REQUEST_ID \
  --resource-id main --event action_completed \
  --action-id ACTION_UUID --activity-name read_file --target src/app.py \
  --summary 'Read application entry point successfully' \
  --data '{"lines_read":120}'
```

`--case-id` defaults to the run ID. `--resource-role` is optional and inherited by the result; if repeated, it must match the start. `--agent-id` and `--action` remain aliases for `--resource-id` and `--activity-name`. `--data` accepts a JSON object; alternatively use `--data-file` pointing to a UTF-8 JSON object file. Use structured tool arguments or correct shell quoting for dynamic values; never interpolate untrusted data into shell commands.

## Process-mining schema and import

The CSV contains these columns:

| Column | Meaning |
| --- | --- |
| `case_id` | Required process instance identifier shared by related activities. |
| `activity_name` | Required stable activity label. Run/note rows default to the event name. |
| `start_timestamp` | Required ISO 8601 UTC timestamp, including timezone and microseconds. |
| `end_timestamp` | ISO 8601 UTC timestamp; required for result rows, blank for pending starts. |
| `resource_id` | Required stable ID of the agent or other known executing resource. |
| `resource_role` | Executing resource's known role; blank when unavailable. |
| `timestamp_utc` | Time this audit row was recorded. |
| `run_id`, `action_id` | Execution session and activity occurrence identifiers. |
| `event` | Lifecycle/outcome marker, such as `action_started` or `action_completed`. |
| `target`, `summary`, `data_json` | Audit context and sanitized structured data. |

For an interval-based process-mining import, select **only** `action_completed`, `action_failed`, and `action_blocked` rows: each contains one activity occurrence with both timestamps. Map the first six columns to case, activity, start, end, resource, and role; retain `event` as the outcome. Filter to `action_completed` only when intentionally analyzing successful actions. Do not import starts alongside results as separate activities. Exclude `run_*` and `note` rows from activity analysis; these are point-in-time audit markers with equal start/end timestamps. Report unmatched starts separately as unresolved; never fabricate an end time or duration.

Timestamps bracket execution as observed by the agent and include logging/scheduling overhead; they are not exact tool-runtime measurements. JSON preserves typed values inside one CSV field. Text cells starting with spreadsheet formula characters receive an apostrophe prefix for safer viewing; use these stored identifiers consistently when importing.

For a requested non-CSV format, preserve equivalent fields and lifecycle behavior using an appropriate writer. The new schema is incompatible with older audit CSV headers. Never overwrite an incompatible existing file: select a clearly named new file and disclose it, or clarify if the exact path is required. Do not fabricate case relationships or execution times to migrate old logs.

## Finish

Append `run_completed` only when work is done, otherwise `run_blocked` or `run_failed`, including outstanding work. Check that every started action has a terminal event or is explicitly reported as unresolved. Link the log in the final response and disclose gaps. Do not describe it as tamper-proof, independently verified, or guaranteed complete.
