import io
import json
import os
import plistlib
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

from mac_task_timeline.cli import main
from mac_task_timeline.core import normalize_schedule, runtime_events
from mac_task_timeline.observe import create_file, observe, parse_status, read_snapshot
from mac_task_timeline.report import render


class TimelineTests(unittest.TestCase):
    def test_wildcard(self):
        rule = normalize_schedule({"StartCalendarInterval": {"Minute": 15}})[0]
        self.assertEqual(rule["label"], "*:15")
        self.assertNotIn("minute_of_day", rule)

    def test_bad_calendar_values(self):
        for entry in (None, True, {"Minute": 60}, {"Hour": 24}, {"Day": 0}, {"Weekday": 8}):
            with self.assertRaises(ValueError):
                normalize_schedule({"StartCalendarInterval": entry})

    def test_day_and_month(self):
        s = normalize_schedule({"StartCalendarInterval": {"Month": 2, "Day": 5, "Hour": 4}})[0]
        self.assertEqual(s["label"], "month 2 day 5 04:*")

    def test_event_paths_hidden(self):
        self.assertNotIn("private", str(normalize_schedule({"WatchPaths": ["private"]})))

    def test_unknown_and_interval(self):
        self.assertEqual(normalize_schedule({})[0]["kind"], "other")
        self.assertRaises(ValueError, normalize_schedule, {"StartInterval": False})

    def test_missing_counter(self):
        e = runtime_events({"x": {"runs": None}}, {"x": {"runs": 5}}, datetime.now(UTC))
        self.assertEqual(e[0]["runs_delta"], 0)

    def test_reset(self):
        e = runtime_events({"x": {"runs": 9}}, {"x": {"runs": 0}}, datetime.now(UTC))
        self.assertEqual(e[0]["event_type"], "reset")

    def test_exit_change(self):
        e = runtime_events(
            {"x": {"runs": 1}}, {"x": {"runs": 1, "last_exit": 1}}, datetime.now(UTC)
        )
        self.assertEqual(e[0]["event_type"], "state_change")

    def test_parse(self):
        self.assertEqual(
            parse_status(
                "state = running\n\truns = 8\n\tpid = 22\n\tlast exit code = -9\n\t\truns = 46\n\tkey = private"
            ),
            dict(state="running", pid=22, runs=8, last_exit=-9),
        )
        self.assertIsNone(parse_status("")["runs"])

    @patch("mac_task_timeline.observe.sys.platform", "darwin")
    def test_mac_command(self):
        calls = []

        def run(args, **kwargs):
            calls.append(args)
            return subprocess.CompletedProcess(args, 0, "runs = 4\n")

        self.assertEqual(observe(["com.example"], run=run)["com.example"]["runs"], 4)
        self.assertEqual(calls, [["/bin/launchctl", "print", f"gui/{os.getuid()}/com.example"]])

    @patch("mac_task_timeline.observe.sys.platform", "darwin")
    def test_timeout(self):
        def run(*a, **k):
            raise subprocess.TimeoutExpired("fake", 1)

        self.assertEqual(observe(["sample"], run=run)["sample"]["state"], "unavailable")

    def test_escape(self):
        html = render(
            dict(
                plan={"<job>": [{"label": "<time>"}]},
                jobs={},
                events=[],
                demo=False,
                skipped=0,
                observed_at="now",
            ),
            True,
        )
        self.assertIn("&lt;job&gt;", html)
        self.assertNotIn("<time>", html)

    def test_snapshot(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "test.json"
            create_file(p, '{"schema":1,"jobs":{"demo":{"state":"waiting","runs":3}}}')
            self.assertEqual(read_snapshot(p)["demo"]["runs"], 3)
            self.assertEqual(p.stat().st_mode & 0o077, 0)
            with self.assertRaises(FileExistsError):
                create_file(p, "new")

    def test_bad_snap(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "test.json"
            create_file(p, '{"schema":1,"jobs":{"demo":{"state":"waiting","runs":"7"}}}')
            self.assertRaises(ValueError, read_snapshot, p)

    def test_scan(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            record = {
                "Label": "org.example",
                "ProgramArguments": ["secret_arg"],
                "EnvironmentVariables": {"TEST": "secret_env"},
            }
            for n in ("a", "b"):
                (root / (n + ".plist")).write_bytes(
                    plistlib.dumps(record, fmt=plistlib.FMT_BINARY)
                )
            (root / "bad.plist").write_bytes(b'<?xml version="1.0"?><plist><')
            (root / "link.plist").symlink_to(root / "a.plist")
            out = io.StringIO()
            with (
                patch("mac_task_timeline.cli.observe", side_effect=AssertionError()),
                redirect_stdout(out),
            ):
                self.assertEqual(main(["scan", d, "--json"]), 0)
            self.assertNotIn("secret_", out.getvalue())
            data = json.loads(out.getvalue())
            self.assertEqual(data["skipped"], 3)
            self.assertEqual(len(data["plan"]), 1)
            self.assertFalse(data["jobs"])

    def test_html_does_not_replace(self):
        with tempfile.TemporaryDirectory() as d, redirect_stderr(io.StringIO()):
            p = str(Path(d) / "demo.html")
            self.assertEqual(main(["demo", "--html", p]), 0)
            self.assertEqual(main(["demo", "--html", p]), 2)
