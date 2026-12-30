"""Cache Recovery Advisor. All evidence comes from ordinary recorded requests."""

from statistics import median

from .reader import digest, utc


ACTIONS = {
    "compact": "Compaction recorded. Continue with the compacted thread. Avoid pasting the old transcript.",
    "model": "Model changed. Keep the selected model stable for related work if it fits the task.",
    "growth": "Input grew while cached volume held. Narrow the next file read or filter tool output.",
    "gap": "Possible expiry or routing change. Reuse the same thread and model for related work.",
    "drop": "Check for recent prefix, tool or instruction changes. Keep stable instructions unchanged.",
}


def evaluate(items, idle=1500):
    """Yield the observation and any incident opened on that response."""
    previous = pending = None
    history = []
    for item in items:
        ratio = item.ratio
        delta = item.time - previous.time if previous else None
        switch = bool(previous and previous.model != item.model)
        boundary = switch or item.compact
        if pending:
            if boundary or ratio is None:
                pending["status"] = "inconclusive"
                pending = None
            else:
                checks = pending["checks"]
                checks.append(dict(at=utc(item.time), ratio=ratio, cached=item.cached, input=item.input))
                if len(checks) >= 2 and all(c["ratio"] >= pending["target"] and c["cached"] >= 1024
                                            for c in checks[-2:]):
                    pending["status"] = "observed"
                    pending = None
                elif len(checks) == 3:
                    pending["status"] = "not_observed"
                    pending = None

        base = median(history) if len(history) >= 3 else None
        fall = (base is not None and base >= .70 and ratio is not None
                and base - ratio >= .30 - 1e-12 and item.uncached >= 2048)
        reason = "start" if not previous else "same"
        if item.compact:
            reason = "compact"
        elif switch:
            reason = "model"
        elif previous and item.cached is not None and previous.input and (
                item.input >= previous.input * 1.25 and item.cached >= previous.input * .90):
            reason = "growth"
        elif fall:
            reason = "gap" if delta >= idle else "drop"

        incident = None
        if fall:
            incident = dict(id=digest((item.sid, item.key))[:12], session=item.sid, at=utc(item.time),
                            model=item.model, previous_model=previous.model, reason=reason,
                            model_changed=switch, gap_seconds=round(delta, 3), baseline=base,
                            ratio=ratio, input=item.input, cached=item.cached, uncached=item.uncached,
                            action=ACTIONS[reason], status="pending", checks=[], target=max(.70, base-.10))
            if pending:
                incident["status"] = "ongoing"
            else:
                pending = incident
        if boundary or ratio is None:
            history.clear()
        if ratio is not None:
            history = (history + [ratio])[-10:]
        previous = item
        yield item, reason, incident, delta
