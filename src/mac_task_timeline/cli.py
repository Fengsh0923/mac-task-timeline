import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from .core import normalize_schedule, runtime_events
from .observe import create_file, load_jobs, observe, read_snapshot
from .report import render


def demo():
    definitions = {
        "sample.morning": {"StartCalendarInterval": {"Hour": 8, "Minute": 30}},
        "sample.backup": {"StartCalendarInterval": {"Hour": 23, "Minute": 15, "Weekday": 0}},
        "sample.index": {"StartInterval": 900},
        "sample.export": {"StartCalendarInterval": {"Minute": 15}},
    }
    plan = {name: normalize_schedule(v) for name, v in definitions.items()}
    jobs = {
        name: {"state": "waiting", "runs": count, "last_exit": 0}
        for name, count in zip(plan, (5, 1, 16, 2), strict=True)
    }
    jobs["sample.export"]["last_exit"] = 1
    previous = {key: {**jobs[key], "runs": n} for key, n in zip(plan, (4, 3, 16), strict=False)}
    return plan, previous, jobs


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Read-only launchd timeline. No automatic monitoring."
    )
    sub = parser.add_subparsers(dest="command", required=True)
    example = sub.add_parser("demo", help="show four fictional jobs")
    scan = sub.add_parser("scan", help="read a directory of plists")
    scan.add_argument("directory", type=Path)
    scan.add_argument(
        "--live", action="store_true", help="query your macOS GUI domain using launchctl print"
    )
    scan.add_argument("--previous", type=Path, help="compare with a prior snapshot")
    scan.add_argument("--save", type=Path, help="create a new snapshot file")
    for cmd in (example, scan):
        group = cmd.add_mutually_exclusive_group()
        group.add_argument("--html", type=Path, help="create a new self-contained HTML file")
        group.add_argument(
            "--json", action="store_true", help="send structured results to stdout"
        )
    args = parser.parse_args(argv)
    sample = args.command == "demo"
    try:
        skipped = 0
        if sample:
            plan, prev, jobs = demo()
        else:
            if (args.save or args.previous) and not args.live:
                parser.error("snapshot options require --live")
            if args.save and args.html and args.save.resolve() == args.html.resolve():
                parser.error("choose distinct output files")
            plan, skipped = load_jobs(args.directory)
            prev = read_snapshot(args.previous) if args.previous else {}
            jobs = observe(plan) if args.live else {}
        at = datetime.now().astimezone()
        stamp = at.isoformat(timespec="seconds")
        report = dict(
            schema=1,
            demo=sample,
            observed_at=stamp,
            skipped=skipped,
            plan=plan,
            jobs=jobs,
            events=runtime_events(prev, jobs, at),
        )
        if not sample and args.save:
            create_file(
                args.save,
                json.dumps(dict(schema=1, observed_at=stamp, jobs=jobs), indent=2) + "\n",
            )
        if args.html:
            create_file(args.html, render(report, html=True))
        elif args.json:
            print(json.dumps(report, indent=2))
        else:
            print(render(report), end="")
        return 0
    except FileExistsError:
        print("Output exists. Choose a new file.", file=sys.stderr)
    except (OSError, ValueError, RecursionError):
        print(
            "Check the directory, snapshot format, output path and macOS availability.",
            file=sys.stderr,
        )
    return 2
