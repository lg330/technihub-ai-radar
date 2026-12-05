"""rAIdar by TechniHub - is a scheduled job due? (stdlib only)

GitHub's timer does not fire at fixed minutes (runs drift through the hour), so jobs are run when their data is due,
judged from the generated_at stamp of the file they produce, not from the clock's minute.

  python3 probe/due.py hourly site/data/security.json        due if the file is 50 minutes old or more
  python3 probe/due.py daily  site/data/agents.json 3        due if not yet made today at or after 03:00 UTC
  python3 probe/due.py monthly reports_drafts 4              due from 04:00 UTC on the 1st (until the 3rd) until last month's draft exists
Exit code 0 = due (run it), 1 = not due. A missing or unreadable file counts as due."""
import datetime as dt, json, sys
from pathlib import Path


def stamp(path):
    try:
        d = json.loads(Path(path).read_text())
        t = dt.datetime.fromisoformat(str(d.get("generated_at")).replace("Z", "+00:00"))
        return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)
    except (OSError, ValueError, TypeError, AttributeError):
        return None


def due(kind, path, hour=0, now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    if kind == "hourly":
        t = stamp(path)
        return t is None or now - t >= dt.timedelta(minutes=50)
    if kind == "daily":
        start = now.replace(hour=hour, minute=0, second=0, microsecond=0)
        if now < start: return False
        t = stamp(path)
        return t is None or t < start
    if kind == "monthly":
        if now.day > 3 or now < now.replace(day=1, hour=hour, minute=0, second=0, microsecond=0): return False  # no back-filling old months
        last = (now.replace(day=1) - dt.timedelta(days=1)).strftime("%Y-%m")
        return not (Path(path) / f"{last}.html").exists()
    raise ValueError(kind)


if __name__ == "__main__":
    a = sys.argv[1:]
    ok = due(a[0], a[1], int(a[2]) if len(a) > 2 else 0)
    print(f"{a[0]} job {'due' if ok else 'not due'} ({a[1]})")
    sys.exit(0 if ok else 1)
