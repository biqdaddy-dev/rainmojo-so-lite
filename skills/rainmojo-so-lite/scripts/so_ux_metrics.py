"""Owner-side counts, ordered event cohorts, locked ballots and two-arm trial review."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _isolated_mode  # noqa: F401


import csv
import io
import itertools
import math
import re
import secrets
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from statistics import NormalDist


def check(condition):
    if not condition:
        raise ValueError()


def identifier(v):
    check(
        isinstance(v, str)
        and re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", v)
        and not re.search(r"\d{9}", v)
    )
    return v


def integer(v):
    check(type(v) is int and 0 <= v <= 10**15)
    return v


def day(v):
    return date.fromisoformat(v)


def percent(n, d):
    return round(100 * n / d, 6) if d and n is not None else None


FIELDS = {
    "user",
    "session",
    "event",
    "time",
    "seq",
    "stage",
    "store",
    "transaction",
    "currency",
    "refund",
    "dead",
    "scroll",
    "target",
}


def rows(data):
    if "events" in data:
        check(isinstance(data["events"], list))
        return data["events"]
    reader = csv.DictReader(io.StringIO(data["csv"]), strict=True)
    try:
        check(
            reader.fieldnames
            and set(reader.fieldnames) <= FIELDS
            and len(reader.fieldnames) == len(set(reader.fieldnames))
        )
        return list(reader)
    except csv.Error:
        raise ValueError() from None


def ordered(data, stages, start, end):
    sale_sequences = defaultdict(set)
    units, events, sales, refunds = defaultdict(list), {}, {}, set()
    users, sessions, depths = set(), set(), []
    dup = dead = repeat = ambiguous = 0
    for row in rows(data):
        check(set(row) <= FIELDS)
        event, user, session, stage = (
            identifier(row[k]) for k in ("event", "user", "session", "stage")
        )
        check(stage in stages)
        if event in events:
            check(row == events[event])
            dup += 1
            continue
        events[event] = row
        when = datetime.fromisoformat(row["time"].replace("Z", "+00:00"))
        check(when.utcoffset() is not None and start <= when.date() <= end)
        when = when.astimezone(timezone.utc)
        seq = row.get("seq")
        if seq in (None, ""):
            seq = None
        else:
            seq = integer(int(seq) if isinstance(seq, str) else seq)
        users.add(user)
        sessions.add((user, session))
        check(row.get("refund") in (None, "", "true", "false", True, False))
        check(row.get("dead") in (None, "", "true", "false", True, False))
        refund = row.get("refund") in (True, "true")
        if row.get("transaction"):
            key = (identifier(row["store"]), identifier(row["transaction"]))
            check(re.fullmatch("[A-Z]{3}", row["currency"]))
            if refund:
                if key in refunds:
                    dup += 1
                refunds.add(key)
                continue
            check(stage == stages[-1])
            if key in sales:
                check(sales[key][0] == user and sales[key][1] == row["currency"])
                dup += 1
            # The earliest observed purchase owns a duplicated transaction even if input is shuffled.
            group = sale_sequences[key, when]
            if group:
                check(seq is not None and None not in group and seq not in group)
            group.add(seq)
            current = (user, row["currency"], when, event, seq)
            prior = sales.get(key)
            if prior is None or when < prior[2]:
                sales[key] = current
            elif when == prior[2]:
                if seq < prior[4]:
                    sales[key] = current
        else:
            check(not refund)
            key = None
        if row.get("scroll") not in (None, ""):
            depth = float(row["scroll"])
            check(0 <= depth <= 100)
            depths.append(depth)
        unit = user if data["unit"] == "user" else (user, session)
        target = identifier(row["target"]) if row.get("target") else None
        units[unit].append(
            (
                when,
                seq,
                stage,
                event,
                key,
                target,
                session,
                row.get("dead") in ("true", True),
            )
        )
    counts = [0] * len(stages)
    for stream in units.values():
        stream = [r for r in stream if r[4] is None or sales[r[4]][3] == r[3]]
        ties = defaultdict(list)
        for r in stream:
            ties[r[0]].append(r[1])
        if any(
            len(a) > 1 and (None in a or len(set(a)) != len(a)) for a in ties.values()
        ):
            ambiguous += 1
            continue
        index, clicks = 0, {}
        for when, seq, stage, event, key, target, session, is_dead in sorted(stream):
            dead += is_dead
            if target:
                click = (session, target)
                if click in clicks and (when - clicks[click]).total_seconds() <= 1:
                    repeat += 1
                clicks[click] = when
            if index < len(stages) and stages[index] == stage:
                counts[index] += 1
                index += 1
    return {
        "counts": counts,
        "orders": len(sales),
        "refunds": len(refunds),
        "unmatched_refunds": len(refunds - set(sales)),
        "users": len(users),
        "sessions": len(sessions),
        "events": len(events),
        "duplicates": dup,
        "dead_clicks": dead,
        "repeated_clicks_1s": repeat,
        "max_scroll": max(depths, default=None),
        "ambiguous_units": ambiguous,
    }


def funnel(data):
    if data.get("authorized") is not True or any(
        k in data for k in ("video", "replay", "clip")
    ):
        return {
            "status": "blocked",
            "next": "Use permitted, redacted aggregate counts only",
        }
    check(
        data["unit"] in ("user", "session")
        and sum(k in data for k in ("events", "counts", "csv")) == 1
    )
    start, end = map(day, data["period"])
    check(start <= end and isinstance(data["stages"], list))
    stages = [identifier(s) for s in data["stages"]]
    check(2 <= len(stages) == len(set(stages)))
    gaps = []
    if data.get("sampled") is not False:
        gaps.append("sampling")
    if data.get("complete") is not True:
        gaps.append("coverage")
    if "counts" in data:
        values = data["counts"]
        check(isinstance(values, list) and len(values) == len(stages))
        known = [integer(n) for n in values if n is not None]
        check(known == sorted(known, reverse=True))
        if len(known) != len(values):
            gaps.append("missing_step")
        out = {"counts": values, "duplicates": None}
    else:
        out = ordered(data, stages, start, end)
        values = out["counts"]
        if out["ambiguous_units"]:
            gaps.append("sequence")
        if out["unmatched_refunds"]:
            gaps.append("unmatched_refund")
    losses = [
        a - b if a is not None and b is not None else None
        for a, b in itertools.pairwise(values)
    ]
    if not values[0]:
        gaps.append("no_denominator")
    return dict(
        out,
        status="partial" if gaps else "observed",
        source=identifier(data["source"]),
        period=[start.isoformat(), end.isoformat()],
        stages=stages,
        unit=data["unit"],
        gaps=gaps,
        losses=losses,
        paths_known="counts" not in data and not gaps,
        rate_pct=percent(values[-1], values[0]) if not gaps else None,
        cause=None,
        next="Check event coverage and reproduce the step before attributing the loss",
    )


def proportion(x):
    check(type(x) in (int, float) and 0 < x < 1)
    return x


def plan_info(plan):
    for k in ("id", "entry", "metric", "owner", "guardrail"):
        identifier(plan[k])
    start, end = day(plan["start"]), day(plan["end"])
    check(
        start < end
        and plan["stable"] is True
        and plan["stop"] == "fixed"
        and plan["unit"] in ("user", "session")
        and plan["entry"] != plan["metric"]
    )
    integer(plan["cost"])
    check(integer(plan["minimum_per_arm"]) > 0)
    check(proportion(plan["power"]) > 0.5)
    proportion(plan["mde"])
    proportion(plan["split"])
    proportion(plan["srm_alpha"])
    return end + timedelta(days=integer(plan["followup_days"]))


def trial(data):
    result = {
        "winner": None,
        "launch_allowed": False,
        "approval": "separate per run",
        "flags": [],
    }
    if "plan" not in data:
        fields = "id entry metric owner guardrail start end stable stop unit cost minimum_per_arm power mde split srm_alpha followup_days"
        return dict(result, status="plan_required", required=fields.split())
    plan = data["plan"]
    maturity = plan_info(plan)
    result["review_on"] = maturity.isoformat()
    if "groups" not in data:
        return dict(result, status="plan_only")
    flags = result["flags"]
    if data.get("randomized") is not True:
        flags.append("observational")
    if data.get("contamination") is not False:
        flags.append("contamination")
    if data.get("missing") is not False:
        flags.append("missing")
    if data.get("guardrail_ok") is not True:
        flags.append("guardrail")
    if day(data["as_of"]) < maturity:
        flags.append("early")
    a, b = data["groups"]
    n, m = integer(a["n"]), integer(b["n"])
    for g in (a, b):
        for k in ("confirmed", "clicks"):
            if g.get(k) is not None:
                check(integer(g[k]) <= g["n"])
    if min(n, m) < plan["minimum_per_arm"]:
        flags.append("small_sample")
    s = plan["split"]
    if n + m:
        z = abs(n - (n + m) * s) / math.sqrt((n + m) * s * (1 - s))
        prob = math.erfc(z / math.sqrt(2))
        result["srm_p"] = prob
        if prob < plan["srm_alpha"]:
            flags.append("srm")
        if (n + m) * min(s, 1 - s) < 5:
            flags.append("sparse_split")
    result["click_pct"] = [percent(g.get("clicks"), g["n"]) for g in (a, b)]
    if not min(n, m) or any(g.get("confirmed") is None for g in (a, b)):
        flags.append("outcome_unavailable")
        return dict(result, status="inconclusive", difference_pp=None, ci95_pp=None)
    p, q = a["confirmed"] / n, b["confirmed"] / m
    delta = q - p
    z = NormalDist().inv_cdf(0.975)

    def wilson(rate, size):
        denominator = 1 + z * z / size
        center = (rate + z * z / (2 * size)) / denominator
        radius = (
            z
            * math.sqrt(rate * (1 - rate) / size + z * z / (4 * size * size))
            / denominator
        )
        return center - radius, center + radius

    pl, ph = wilson(p, n)
    ql, qh = wilson(q, m)
    low = delta - math.hypot(q - ql, ph - p)
    high = delta + math.hypot(qh - q, p - pl)
    if low <= 0 <= high or abs(delta) < plan["mde"]:
        flags.append("no_clear_effect")
    return dict(
        result,
        rates_pct=[percent(g["confirmed"], g["n"]) for g in (a, b)],
        difference_pp=round(delta * 100, 6),
        ci95_pp=[round(low * 100, 6), round(high * 100, 6)],
        status="inconclusive" if flags else "independent_review",
    )


def blind(data):
    if data.get("locked") is not True:
        return {"status": "lock_required", "verdict": None}
    if data.get("prepare") is True:
        if data.get("redacted") is not True:
            return {"status": "blocked", "verdict": None}
        first, second = data["digests"]
        check(
            first != second
            and all(re.fullmatch("[a-f0-9]{64}", d) for d in (first, second))
        )
        x = secrets.randbelow(2)
        return {
            "status": "organizer_only",
            "organizer_only": {"X": x, "Y": 1 - x},
            "verdict": None,
        }
    votes = data["ballots"]
    check(
        2 <= len(votes) <= 3
        and len({identifier(v["judge"]) for v in votes}) == len(votes)
    )
    for v in votes:
        identifier(v["evidence"])
        check(v["choice"] in ("X", "Y", "tie"))
    if votes[0]["choice"] != votes[1]["choice"] and len(votes) == 2:
        return {"status": "third_required", "verdict": None}
    check(len(votes) == 2 or votes[0]["choice"] != votes[1]["choice"])
    choice, n = Counter(v["choice"] for v in votes).most_common(1)[0]
    return {
        "status": "sealed",
        "verdict": choice if n >= 2 else "tie",
        "business": None,
    }
