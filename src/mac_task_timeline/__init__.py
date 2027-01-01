"""Read launchd schedules and compare two explicitly collected snapshots."""

from .core import normalize_schedule, runtime_events

__all__ = ["normalize_schedule", "runtime_events"]
