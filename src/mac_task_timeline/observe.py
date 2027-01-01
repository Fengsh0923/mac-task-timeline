"""Local read-only inventory. No shell, no raw launchctl output on disk."""

import json
import os
import plistlib
import re
import subprocess
import sys
from pathlib import Path
from xml.parsers.expat import ExpatError

from .core import normalize_schedule

LABEL = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,254}")
STATES = {
    "running",
    "waiting",
    "not running",
    "scheduled",
    "exited",
    "spawn scheduled",
    "unknown",
    "unavailable",
}


def load_jobs(directory: Path) -> tuple[dict, int]:
    if not directory.is_dir():
        raise ValueError("select an existing plist directory")
    jobs = {}
    skipped = 0
    for path in sorted(directory.glob("*.plist")):
        try:
            if path.is_symlink() or not path.is_file() or path.stat().st_size > 2_000_000:
                raise ValueError("unsupported file")
            data = plistlib.loads(path.read_bytes())
            if not isinstance(data, dict):
                raise ValueError("invalid plist")
            label = data.get("Label")
            if not isinstance(label, str) or not LABEL.fullmatch(label) or label in jobs:
                raise ValueError("invalid or duplicate label")
            jobs[label] = normalize_schedule(data)
        except (
            ExpatError,
            OSError,
            ValueError,
            TypeError,
            plistlib.InvalidFileException,
            OverflowError,
            RecursionError,
        ):
            skipped += 1
    return jobs, skipped


def parse_status(raw: str) -> dict:
    # Restrict matches to the first level of launchctl's indented output.
    status = {"state": "unknown", "runs": None, "last_exit": None, "pid": None}
    for line in raw.splitlines():
        if line.startswith(("\t\t", "        ")):
            continue
        name, sep, value = line.strip().partition(" = ")
        if not sep:
            continue
        if name == "state" and value in STATES:
            status["state"] = value
        elif name in ("runs", "pid", "last exit code") and re.fullmatch(r"-?\d{1,16}", value):
            if name == "last exit code":
                status["last_exit"] = int(value)
            elif int(value) >= 0:
                status[name] = int(value)
    return status


def observe(labels, *, run=subprocess.run):
    if sys.platform != "darwin":
        raise ValueError("--live requires macOS")
    rows = {}
    for label in sorted(labels):
        if not LABEL.fullmatch(label):
            raise ValueError("invalid label")
        try:
            result = run(
                ["/bin/launchctl", "print", f"gui/{os.getuid()}/{label}"],
                capture_output=True,
                text=True,
                errors="replace",
                timeout=3,
                check=False,
            )
            if result.returncode == 0:
                rows[label] = parse_status(result.stdout)
                continue
        except (OSError, subprocess.TimeoutExpired):
            pass
        rows[label] = {"state": "unavailable", "runs": None, "last_exit": None, "pid": None}
    return rows


def read_snapshot(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if (
        not isinstance(data, dict)
        or data.get("schema") != 1
        or not isinstance(data.get("jobs"), dict)
    ):
        raise ValueError("unsupported snapshot")
    for label, row in data["jobs"].items():
        if (
            not LABEL.fullmatch(label)
            or not isinstance(row, dict)
            or not isinstance(row.get("state"), str)
            or row["state"] not in STATES
        ):
            raise ValueError("invalid snapshot entry")
        for key in ("runs", "last_exit", "pid"):
            if row.get(key) is not None and type(row[key]) is not int:
                raise ValueError("invalid counter")
    return data["jobs"]


def create_file(path, content):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(content)
