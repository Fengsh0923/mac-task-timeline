"""Public contract tests for the mac_task_timeline library.

Uses synthetic
launchd dictionaries and never invokes launchctl.
"""

import unittest
from datetime import UTC, datetime, timedelta, timezone

from mac_task_timeline import normalize_schedule, runtime_events


def _job(runs, state="running", last_exit=0, pid=1234):
    """Build a synthetic runtime job snapshot with the contract fields."""
    return {
        "runs": runs,
        "state": state,
        "last_exit": last_exit,
        "pid": pid,
    }


def _at():
    """Timezone-aware observation timestamp."""
    return datetime(2027, 1, 2, 3, 4, 5, tzinfo=UTC)


class TestNormalizeSchedule(unittest.TestCase):
    def test_calendar_list_with_sunday_has_calendar_items_and_minute_of_day(self):
        plist = {
            "Label": "com.example.calendar",
            "StartCalendarInterval": [
                {"Hour": 9, "Minute": 5, "Weekday": 1, "UnknownKey": "ignored"},
                {"Hour": 23, "Minute": 59, "Weekday": 0},
            ],
            "RunAtLoad": True,
            "UnrelatedPlistKey": {"nested": "ignored"},
        }

        result = normalize_schedule(plist)

        self.assertIsInstance(result, list)
        self.assertTrue(any(x["kind"] == "run_at_load" for x in result))
        result = [x for x in result if x["kind"] == "calendar"]
        self.assertEqual(len(result), 2)
        self.assertTrue(all(isinstance(item, dict) for item in result))
        for item in result:
            self.assertEqual(item.get("kind"), "calendar")
            minute_of_day = item.get("minute_of_day")
            self.assertIsInstance(minute_of_day, int)
            self.assertNotIsInstance(minute_of_day, bool)
            self.assertNotIn("UnknownKey", item)

        self.assertEqual(
            sorted(item["minute_of_day"] for item in result),
            [9 * 60 + 5, 23 * 60 + 59],
        )

    def test_interval_item_has_interval_kind_and_int_seconds(self):
        plist = {
            "Label": "com.example.interval",
            "StartInterval": 300,
            "RunAtLoad": False,
            "UnrelatedPlistKey": "ignored",
        }

        result = normalize_schedule(plist)

        self.assertIsInstance(result, list)
        self.assertEqual(len(result), 1)
        item = result[0]
        self.assertIsInstance(item, dict)
        self.assertEqual(item.get("kind"), "interval")
        seconds = item.get("seconds")
        self.assertIsInstance(seconds, int)
        self.assertNotIsInstance(seconds, bool)
        self.assertEqual(seconds, 300)
        self.assertNotIn("UnrelatedPlistKey", item)


class TestRuntimeEvents(unittest.TestCase):
    def test_unchanged_snapshots_yield_no_events(self):
        previous = {"com.example.job": _job(2)}
        current = {"com.example.job": _job(2)}

        self.assertEqual(runtime_events(previous, current, _at()), [])

    def test_new_job_yields_baseline_event_with_zero_delta(self):
        previous = {}
        current = {"com.example.new": _job(7)}

        events = runtime_events(previous, current, _at())

        self.assertIsInstance(events, list)
        self.assertEqual(len(events), 1)
        event = events[0]
        self.assertIsInstance(event, dict)
        self.assertEqual(event.get("event_type"), "baseline")
        self.assertEqual(event.get("runs_delta"), 0)

    def test_run_count_increase_yields_run_event_with_positive_delta(self):
        previous = {"com.example.job": _job(2)}
        current = {"com.example.job": _job(5)}

        events = runtime_events(previous, current, _at())

        self.assertIsInstance(events, list)
        self.assertEqual(len(events), 1)
        event = events[0]
        self.assertIsInstance(event, dict)
        self.assertEqual(event.get("event_type"), "run")
        self.assertEqual(event.get("runs_delta"), 3)

    def test_counter_reset_never_reports_positive_delta(self):
        previous = {"com.example.job": _job(5)}
        current = {"com.example.job": _job(1)}

        events = runtime_events(previous, current, _at())

        self.assertIsInstance(events, list)
        for event in events:
            self.assertIsInstance(event, dict)
            delta = event.get("runs_delta", 0)
            self.assertIsInstance(delta, int)
            self.assertLessEqual(delta, 0)

    def test_accepts_non_utc_timezone_aware_timestamps(self):
        at = datetime(2027, 6, 1, 8, 0, 0, tzinfo=timezone(timedelta(hours=8)))
        previous = {"com.example.job": _job(2)}
        current = {"com.example.job": _job(4)}

        events = runtime_events(previous, current, at)

        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].get("event_type"), "run")
        self.assertEqual(events[0].get("runs_delta"), 2)


if __name__ == "__main__":
    unittest.main()
