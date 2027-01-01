"""Self-contained HTML or a terminal table from the same redacted rows."""

from html import escape


def rows(plan, observed, events):
    changes = {x["label"]: x for x in events}

    def rank(item):
        return (
            min((rule.get("minute_of_day", 1440) for rule in item[1]), default=1440),
            item[0],
        )

    for name, schedule in sorted(plan.items(), key=rank):
        job = observed.get(name, {})
        change = changes.get(name)
        last = job.get("last_exit")
        value = "—"
        if change:
            value = (
                f"+{change['runs_delta']}"
                if change["event_type"] == "run"
                else change["event_type"].replace("_", " ")
            )
        elif job.get("runs") is not None:
            value = "unchanged"
        if job.get("runs") is None:
            value = "—"
        yield (
            name,
            ", ".join(s["label"] for s in schedule),
            job.get("state", "unobserved"),
            value,
            str(last) if last is not None else "—",
        )


def render(report, html=False):
    table = list(rows(report["plan"], report["jobs"], report["events"]))
    heads = ("Job", "Trigger", "State", "Counter change", "Last exit")
    note = (
        "A counter increase records a launch. Check the output separately to confirm delivery."
    )
    if not html:
        return (
            "\n".join(
                [
                    report["observed_at"],
                    "  |  ".join(heads),
                    *["  |  ".join(row) for row in table],
                    f"Skipped files: {report['skipped']}",
                    note,
                ]
            )
            + "\n"
        )
    body = []
    for row in table:
        cells = "".join(
            f'<td data-label="{h}">{escape(x)}</td>' for h, x in zip(heads, row, strict=True)
        )
        body.append(f"<tr>{cells}</tr>")
    title = "Sample timeline" if report["demo"] else "Task timeline"
    return f"""<!doctype html>
<html lang="en"><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>{title}</title>
<style>
*{{box-sizing:border-box}}body{{margin:0 auto;max-width:1140px;padding:6vw 4vw;background:#f6f5ef;color:#152d33;font:16px/1.6 system-ui,sans-serif}}
header{{border-top:4px solid;padding-top:18px;color:#00685f;font-weight:650;letter-spacing:.1em;font-size:13px}}
h1{{font:normal clamp(36px,6vw,72px)/1.1 Georgia,serif;margin:.4em 0}}p{{color:#415c61}}
table{{width:100%;border-collapse:collapse;text-align:left;margin:36px 0;overflow-wrap:anywhere}}
th,td{{border-bottom:1px solid #bfcac8;padding:15px 10px}}th{{font-size:14px;background:#193d40;color:#fff}}
td:first-child{{font-weight:650;max-width:310px}}td:nth-child(4){{color:#00685f;font-weight:650}}
@media(max-width:720px){{thead{{display:none}}table,tbody,tr,td{{display:block}}tr{{border-top:2px solid;margin-bottom:24px}}td{{padding:7px 0}}td:first-child{{font-size:18px;max-width:none}}td:not(:first-child)::before{{content:attr(data-label);display:inline-block;min-width:48%;color:#516368;font-size:14px;font-weight:400}}}}
</style>
<header>LAUNCHD  /  LOCAL REPORT</header>
<h1>{title}</h1><p>{escape(report["observed_at"])} &nbsp; · &nbsp; {len(table)} jobs &nbsp; · &nbsp; {report["skipped"]} files skipped</p>
<table><thead><tr>{"".join(f"<th>{x}</th>" for x in heads)}</tr></thead>
<tbody>{"".join(body)}</tbody></table>
<p>{note}</p></html>"""
