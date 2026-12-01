# Installation Manual

This manual installs the Agent Inspector skill included in this repository. The skill is instruction-driven: installing it makes its instructions available to an agent, but does not automatically intercept actions.

## Prerequisites

- A local checkout of this repository.
- Python 3 to run the CSV helper.
- macOS or Linux for helper execution (`log_action.py` uses `fcntl` file locking).
- An agent that supports reusable skills, or an agent configuration that can include Markdown instructions.

## Install in a skill-aware agent

1. Copy the `vibe-to-softminer` directory into the agent's skill directory, preserving its contents and layout. The directory must contain `SKILL.md`, `scripts/`, and `agents/`.
2. Restart or refresh the agent so it discovers the skill.
3. Confirm the agent lists **Agent Inspector** and can open its `SKILL.md`.
4. Make the helper executable if desired; alternatively invoke it with `python3`:

   ```sh
   chmod +x /path/to/vibe-to-softminer/scripts/log_action.py
   python3 /path/to/vibe-to-softminer/scripts/log_action.py --help
   ```

Skill discovery paths differ among agent products and versions. Use that product's current skill-install location. The skill can also be used manually by giving the agent `vibe-to-softminer/SKILL.md` as task instructions and ensuring it can invoke the script at its installed path.

## Verify the installation

The help command should show the logging options. To check the helper end to end, create a temporary CSV and write a start/result pair:

```sh
log=/tmp/agent-inspector-install-check.csv
python3 /path/to/vibe-to-softminer/scripts/log_action.py \
  --file "$log" --run-id install-check --case-id install-check \
  --resource-id main --resource-role developer --event action_started \
  --action-id action-1 --activity-name verify_install --target helper \
  --summary 'Started installation check'
python3 /path/to/vibe-to-softminer/scripts/log_action.py \
  --file "$log" --run-id install-check --case-id install-check \
  --resource-id main --event action_completed \
  --action-id action-1 --activity-name verify_install --target helper \
  --summary 'Completed installation check'
```

The resulting file should have a header and two rows. The start row has an empty `end_timestamp`; the result row carries the same start timestamp and a populated end timestamp. Remove the temporary file when finished.

## Updating or removing

To update, replace the installed skill directory with the version from the repository, retaining any logs stored elsewhere. To uninstall, remove only the installed `vibe-to-softminer` skill directory. Existing CSV files are separate and are not removed.

## Platform note

The helper imports Python's `fcntl`, so it does not run natively on Windows. On Windows, use an environment that provides POSIX APIs (such as WSL) or adapt the helper to a Windows locking implementation before use.
