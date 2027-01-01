"""Calendar rules and observed counters. A plan is never proof of execution."""

from datetime import datetime

_FIELDS = {
    "Month": (1, 12),
    "Day": (1, 31),
    "Weekday": (0, 7),
    "Hour": (0, 23),
    "Minute": (0, 59),
}
_DAYS = ("Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def _calendar(item):
    if not isinstance(item, dict):
        raise ValueError("invalid calendar entry")
    for name, (low, high) in _FIELDS.items():
        if name in item and (type(item[name]) is not int or not low <= item[name] <= high):
            raise ValueError("invalid calendar field: " + name)
    # An omitted launchd field is a wildcard, including hour and minute.
    clock = ":".join(f"{item[k]:02d}" if k in item else "*" for k in ("Hour", "Minute"))
    prefix = []
    if "Month" in item:
        prefix.append(f"month {item['Month']}")
    if "Day" in item:
        prefix.append(f"day {item['Day']}")
    if "Weekday" in item:
        prefix.append(_DAYS[item["Weekday"]])
    rule = {"kind": "calendar", "label": " ".join([*prefix, clock])}
    if "Hour" in item and "Minute" in item:
        rule["minute_of_day"] = item["Hour"] * 60 + item["Minute"]
    for field in _FIELDS:
        if field in item:
            rule[field.lower()] = item[field]
    return rule


def normalize_schedule(plist: dict) -> list[dict]:
    """Extract trigger metadata only. Unknown keys and command arguments stay out."""
    if not isinstance(plist, dict):
        raise ValueError("expected a dictionary")
    entries = plist.get("StartCalendarInterval", [])
    rules = [_calendar(x) for x in (entries if isinstance(entries, list) else [entries])]
    if "StartInterval" in plist:
        seconds = plist["StartInterval"]
        if type(seconds) is not int or seconds < 1:
            raise ValueError("invalid StartInterval")
        rules.append({"kind": "interval", "seconds": seconds, "label": f"every {seconds}s"})
    if plist.get("RunAtLoad"):
        rules.append({"kind": "run_at_load", "label": "on load"})
    if plist.get("KeepAlive"):
        rules.append({"kind": "keepalive", "label": "keep alive"})
    if plist.get("WatchPaths") or plist.get("QueueDirectories"):
        rules.append({"kind": "event", "label": "file event"})
    return rules or [{"kind": "other", "label": "other / on demand"}]


def runtime_events(previous: dict, current: dict, at: datetime) -> list[dict]:
    """Compare counters, keeping resets and unavailable values separate from new runs."""
    events = []
    for label, now in sorted(current.items()):
        before = previous.get(label)
        runs = now.get("runs")
        old = before.get("runs") if before else None
        for x in (runs, old):
            if x is not None and (type(x) is not int or x < 0):
                raise ValueError("invalid run counter")
        delta = 0
        if before is None:
            kind = "baseline"
        elif old is not None and runs is not None and runs < old:
            kind = "reset"
        elif old is not None and runs is not None and runs > old:
            kind = "run"
            delta = runs - old
        elif any(now.get(k) != before.get(k) for k in ("state", "pid", "last_exit", "runs")):
            kind = "state_change"
        else:
            continue
        events.append(
            {
                "observed_at": at.isoformat(timespec="seconds"),
                "label": label,
                "event_type": kind,
                "runs_delta": delta,
                "runs_before": old,
                "runs_after": runs,
            }
        )
    return events
