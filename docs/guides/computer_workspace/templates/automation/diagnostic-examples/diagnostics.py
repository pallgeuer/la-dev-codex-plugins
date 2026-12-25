"""Pure examples for counter observations, sample summaries and time budgets."""

import json
import math
import statistics


def compare_counters(before, after):
    """Report differences on observed keys without assigning reset accounting."""
    for snapshot in (before, after):
        for key, value in snapshot.items():
            if not isinstance(key, str) or type(value) is not int or value < 0:
                raise ValueError("Counters need string names and nonnegative integer values")

    result = {}
    for key in sorted(set(before) | set(after)):
        if key not in before:
            result[key] = {"state": "appeared", "change": None}
        elif key not in after:
            result[key] = {"state": "missing", "change": None}
        else:
            change = after[key] - before[key]
            if change < 0:
                state = "decreased"
            elif change > 0:
                state = "increased"
            else:
                state = "unchanged"
            result[key] = {"state": state, "change": change}
    return result


def finite_number(value):
    """Accept real numeric observations with a finite float representation."""
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def summarize_samples(values):
    """Report valid sample counts and statistics using the lower p95 rank."""
    usable = []
    skipped = 0
    for value in values:
        if finite_number(value):
            usable.append(value)
        else:
            skipped += 1
    if not usable:
        return {"samples": 0, "skipped": skipped, "summary": None}

    usable.sort()
    size = len(usable)
    midpoint = size // 2
    median = usable[midpoint] if size % 2 else statistics.mean(usable[midpoint - 1 : midpoint + 1])
    return {
        "samples": size,
        "skipped": skipped,
        "summary": {
            "min": usable[0],
            "median": median,
            "mean": statistics.mean(usable),
            "p95": usable[95 * (size - 1) // 100],
            "max": usable[-1],
        },
    }


def summarize_records(lines, field):
    """Summarize newline-terminated records and flag an optional partial tail."""
    incomplete_tail = False

    def samples():
        nonlocal incomplete_tail
        for line_number, line in enumerate(lines, start=1):
            if incomplete_tail:
                raise ValueError("An unterminated item may occur only at the end of the record stream")
            if not line.endswith("\n"):
                incomplete_tail = True
                continue
            try:
                record = json.loads(line)
            except ValueError as error:
                raise ValueError("Invalid completed record on line {}".format(line_number)) from error
            if not isinstance(record, dict):
                raise ValueError("Expected a JSON object on line {}".format(line_number))
            yield record.get(field)

    result = summarize_samples(samples())
    result["incomplete_tail"] = incomplete_tail
    return result


def recording_budget(started, deadline, now, required):
    """Check a budget against the actual window in one monotonic clock domain."""
    if not all(finite_number(value) for value in (started, deadline, now, required)):
        raise ValueError("Recording window and required duration must be finite")
    if started < 0 or deadline < started or now < started or required < 0:
        raise ValueError("Invalid recording window or required duration")
    return {"remaining": max(0, deadline - now), "fits": now <= deadline and deadline - now >= required}
