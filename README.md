# Mac Task Timeline

[简体中文](README.zh-CN.md) · Python 3.11+ · MIT · Release candidate

Which jobs were scheduled, and which ones actually launched? Inspect local launchd property lists, compare two observations and open an offline HTML report. The command never loads, unloads or runs a job.

## Try the sample

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
mac-task-timeline demo
mac-task-timeline demo --html sample.html
python examples/quickstart.py
```

Open sample.html in a browser. The demo uses four fictional jobs. It works offline after installation and requires no access to launchd. For offline installation replace the install line with `python -m pip install --no-index --no-deps /path/to/mac_task_timeline-0.1.0rc1-py3-none-any.whl`. Source builds require Hatchling.

| Job | Trigger | Change | Last exit |
| --- | --- | --- | --- |
| sample.morning | 08:30 | +1 | 0 |
| sample.backup | Sun 23:15 | reset | 0 |
| sample.export | *:15 | baseline | 1 |
| sample.index | every 900s | unchanged | 0 |

## Observe your own Mac

```sh
mac-task-timeline scan "$HOME/Library/LaunchAgents"
mac-task-timeline scan "$HOME/Library/LaunchAgents" --live --save snapshot-a.json
# Wait for a normal scheduled run before taking the next sample.
mac-task-timeline scan "$HOME/Library/LaunchAgents" --live --previous snapshot-a.json --save snapshot-b.json --html changes.html
```

Use a private working directory. Each output must have a new filename. Use `--json` instead of `--html` for stdout. There is no automatic background process. Uninstall with `python -m pip uninstall mac-task-timeline`; any saved files remain yours.

### What the columns mean

- **Trigger** comes from the plist. A missing calendar field is a wildcard. For example, `*:15` means the fifteenth minute of each hour. Multiple triggers can coexist. Rules are displayed as configured and do not predict an exact next start time.
- **State** is sampled only with `--live`. The command calls `/bin/launchctl print` for each accepted label in the current user's GUI domain with a three-second per-job timeout. Missing or inaccessible jobs show unavailable. The status parser is best effort.
- **Counter change** compares the same label across observations. Baseline is a first reading, reset a decreased counter. A positive difference counts observed starts. Reloads between observations can obscure runs. Removed jobs are absent from the current inventory.
- **Last exit** reflects the last reported process exit. The report cannot prove the intended file was created or a message arrived.

### Data boundaries

Scan inspects top-level `*.plist` files only. It skips symbolic links, malformed files, files above 2 MB and duplicate or unsupported labels. Supported labels use ASCII letters, digits, underscore, period and hyphen and start with an alphanumeric character or underscore. The demo and offline scans are portable. Live observations require macOS.

Reports contain job names, trigger summaries, counts, timestamps and status fields. Snapshots may contain process IDs. Commands, arguments, environment variables and raw launchctl responses are excluded from reports. Treat live reports as private.

[Example](examples/quickstart.py) · [Tests](CONTRIBUTING.md) · [Security](SECURITY.md) · [License](LICENSE)
