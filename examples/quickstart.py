from datetime import UTC, datetime

from mac_task_timeline import normalize_schedule, runtime_events

print(normalize_schedule({"StartCalendarInterval": {"Minute": 15}}))
previous = {"demo.backup": {"runs": 3}}
current = {"demo.backup": {"runs": 5}}
events = runtime_events(previous, current, datetime.now(UTC))
assert events[0]["runs_delta"] == 2
print(events)
