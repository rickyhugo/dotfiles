#!/usr/bin/env python3
"""Rank the Claude subscriptions T3 knows by the usage they have left.

T3 polls each provider instance's usage for its own display and keeps the
result in ~/.t3/caches/<providerInstanceId>.json. This reads those files, so
it costs no tokens and no API call. The numbers are as old as `checked`.

usage: limits.py [--model MODEL] [--self INSTANCE]
"""

import argparse
import glob
import json
import os
import sys
from datetime import datetime, timedelta, timezone

CACHE_DIR = os.path.expanduser("~/.t3/caches")
STALE_AFTER = timedelta(minutes=30)
RETIRED_AFTER = timedelta(days=1)
SHARED_WINDOWS = ("five_hour", "seven_day")


def parse_time(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def applies_to(window_id, model):
    """A window with a model family suffix counts only for that family."""
    for base in SHARED_WINDOWS:
        if window_id == base:
            return True
        if window_id.startswith(base + "_"):
            return window_id[len(base) + 1 :] in model
    return True


def read_instance(path, model, now):
    with open(path) as handle:
        cache = json.load(handle)
    limits = cache.get("usageLimits")
    if not cache.get("enabled") or not limits:
        return None
    if cache.get("auth", {}).get("status") != "authenticated":
        return None
    checked = parse_time(limits["checkedAt"])
    if now - checked > RETIRED_AFTER:
        return None

    left, tightest, blocked_until = 100.0, None, None
    for window in limits.get("windows", []):
        if not applies_to(window["id"], model):
            continue
        resets = parse_time(window["resetsAt"])
        if resets <= now:
            continue
        window_left = 100.0 - window["usedPercent"]
        if window_left <= 0 and (blocked_until is None or resets > blocked_until):
            blocked_until = resets
        if tightest is None or window_left < left:
            left, tightest = window_left, (window["label"], resets)

    return {
        "instance": os.path.splitext(os.path.basename(path))[0],
        "name": cache.get("displayName", ""),
        "left": max(left, 0.0),
        "tightest": tightest,
        "blocked_until": blocked_until,
        "checked": checked,
    }


def local(moment):
    return moment.astimezone().strftime("%a %H:%M")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", default="claude-fable-5-2")
    parser.add_argument(
        "--self",
        dest="own",
        default="",
        help="this session's instance: ranked last among the usable ones",
    )
    args = parser.parse_args()
    now = datetime.now(timezone.utc)

    rows = []
    for path in sorted(glob.glob(os.path.join(CACHE_DIR, "claudeAgent*.json"))):
        try:
            row = read_instance(path, args.model, now)
        except (OSError, ValueError, KeyError) as error:
            print(f"skipped {path}: {error!r}", file=sys.stderr)
            continue
        if row:
            rows.append(row)
    if not rows:
        print(f"no usable usage data under {CACHE_DIR}", file=sys.stderr)
        return 1

    usable = [row for row in rows if not row["blocked_until"]]
    out = [row for row in rows if row["blocked_until"]]
    usable.sort(key=lambda row: (row["instance"] == args.own, -row["left"]))
    out.sort(key=lambda row: row["blocked_until"])

    print(f"model {args.model}, now {local(now)}")
    print(
        f"{'rank':<5}{'instance':<20}{'name':<10}{'left':<6}"
        f"{'tightest window':<24}{'resets':<11}checked"
    )
    for rank, row in enumerate(usable + out, start=1):
        blocked = row["blocked_until"]
        label, resets = row["tightest"] or ("none open", None)
        age = now - row["checked"]
        checked = f"{int(age.total_seconds() // 60)}m ago"
        if age > STALE_AFTER:
            checked += " STALE"
        if row["instance"] == args.own and not blocked:
            checked += " (self, ranked last)"
        place = "-" if blocked else str(rank)
        left = "out" if blocked else "%.0f%%" % row["left"]
        until = blocked or resets
        print(
            f"{place:<5}{row['instance']:<20}{row['name']:<10}{left:<6}"
            f"{label:<24}{local(until) if until else '-':<11}{checked}"
        )
    if not usable:
        print(f"all out; first back: {out[0]['instance']} at {local(out[0]['blocked_until'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
