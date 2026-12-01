# User Manual

Agent Inspector records an agent's work as an append-only event log that can be imported into process-mining tools. It relies on the agent to log each action as it happens. It is not an automatic recorder.

## Start a logged task

Ask the agent to use **Agent Inspector** while doing the task. You can specify a log file and a case ID; otherwise the defaults are:

- Log file: `<workspace>/agent-inspector-logs/actions.csv`
- Case ID: the run ID (a unique ID for the task)
- Resource ID: `main`

A case ID identifies the process instance being tracked (for example, a ticket or request). Use the same case ID for related activities, even across runs. Use a new case ID for an unrelated process instance. The run ID identifies one execution session.

The agent should append `run_started`, then append an `action_started` event before every task operation and a matching terminal event immediately after it. Terminal events are `action_completed`, `action_failed`, and `action_blocked`. At finish, it should append `run_completed`, `run_failed`, or `run_blocked` as appropriate.

## What goes in the log

Each row contains the case ID, activity name, timestamps, resource ID and known role, run ID, event, action ID, target, summary, and structured `data_json`. Action result rows inherit the action's start timestamp and role, so they represent an observed interval. Starts without a result are unresolved and must not be assigned a fabricated end time.

Use stable activity labels such as `read_file`, `run_command`, or `edit_file`; put filenames and changing details in `target` and `data_json`. Record concise factual summaries. Do not put credentials, tokens, private keys, authorization headers, or unnecessary personal information in the log. Sanitize sensitive inputs before calling the helper.

## Helper command

Use Python 3 to invoke the installed helper. A start event and its result must use the same run ID, case ID, action ID, activity name, resource ID, and target:

```sh
python3 /path/to/vibe-to-softminer/scripts/log_action.py \
  --file /workspace/agent-inspector-logs/actions.csv \
  --run-id RUN_ID --case-id CASE_ID \
  --resource-id main --resource-role developer --event action_started \
  --action-id ACTION_ID --activity-name read_file --target src/app.py \
  --summary 'Started reading application entry point' \
  --data '{"purpose":"locate request handling"}'
```

After the operation, append its outcome with the same identifiers:

```sh
python3 /path/to/vibe-to-softminer/scripts/log_action.py \
  --file /workspace/agent-inspector-logs/actions.csv \
  --run-id RUN_ID --case-id CASE_ID \
  --resource-id main --event action_completed \
  --action-id ACTION_ID --activity-name read_file --target src/app.py \
  --summary 'Read application entry point' \
  --data '{"lines_read":120}'
```

Use `--data-file` to supply a UTF-8 JSON object from a file instead of passing JSON on the command line. The helper creates parent directories, initializes the header, quotes CSV values, and serializes concurrent appends on macOS/Linux. It refuses incompatible headers and invalid or duplicate lifecycle events. It does not execute the activity being logged.

## Import into process mining

For interval-based analysis, import only `action_completed`, `action_failed`, and `action_blocked` rows. Map `case_id`, `activity_name`, `start_timestamp`, `end_timestamp`, `resource_id`, and `resource_role` to the process-mining tool's case, activity, start, end, resource, and role fields. Retain `event` as the outcome. Import only `action_completed` when analyzing successful activity alone.

Do not treat `action_started` rows as separate activities. Review unmatched starts separately as unresolved. Exclude `run_*` and `note` rows from interval analysis; they are point-in-time markers. Timestamps represent the agent's observed brackets and include logging/scheduling overhead, rather than precise tool runtime.

## Troubleshooting

- **`incompatible CSV header`:** choose a new log filename. The helper intentionally preserves an existing CSV with a different schema.
- **`result requires exactly one unmatched action_started`:** ensure the start event was written and has not already received a result; use the same run and action IDs.
- **Field mismatch:** the case, activity, resource, or target on the result must match the start. Use the same resource role if supplying it again.
- **Permission or filesystem error:** confirm the parent directory is writable and the Python process can open the file.
- **Helper cannot import `fcntl`:** run it on macOS/Linux or in a POSIX-compatible environment such as WSL.
- **Logging fails during a task:** follow the skill's instruction to stop starting further task operations, report the logging failure, and repair the logger or ask the user how to proceed. Do not silently continue with an incomplete audit trail.
