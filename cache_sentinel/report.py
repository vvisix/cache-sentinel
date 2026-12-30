from collections import Counter, defaultdict
from dataclasses import asdict

from .advisor import evaluate
from .pricing import estimate
from .reader import utc


def totals(items):
    def add(name):
        values = [getattr(x, name) for x in items if getattr(x, name) is not None]
        return sum(values) if values else None

    known = sum(x.input for x in items if x.cached is not None)
    costs = [v for x in items if (v := estimate(x)) is not None]
    return dict(requests=len(items), input=sum(x.input for x in items), cached=add("cached"),
                uncached=add("uncached"), output=add("output"), reasoning=add("reasoning"),
                cache_write=add("writes"), hit_ratio=add("cached") / known if known else None,
                unknown_cache_input=sum(x.input for x in items if x.cached is None),
                missing_output=sum(x.output is None for x in items),
                missing_reasoning=sum(x.reasoning is None for x in items),
                api_usd_estimate=round(sum(costs), 6) if costs else None,
                unpriced_requests=len(items)-len(costs))


def analyze(reader, since=0, until=float("inf"), idle=1500, events=False, monitor=False):
    groups, models, reasons, gaps = (defaultdict(list) for _ in range(4))
    for item in reader.samples():
        if item.time <= until:
            groups[item.sid].append(item)
    sessions, incidents, measurements, selected = {}, [], [], []
    for sid, items in groups.items():
        subset = [x for x in items if x.time >= since]
        if not subset:
            continue
        last = items[-1]
        sessions[sid] = dict(**totals(subset), last=utc(last.time), model=last.model,
                             last_cached=last.cached, last_ratio=last.ratio, agent=last.agent)
        selected.extend(subset)
        if monitor:
            for item in subset:
                models[item.model].append(item)
            continue
        for item, reason, incident, gap in evaluate(items, idle):
            if item.time < since:
                continue
            models[item.model].append(item)
            reasons[reason].append(item)
            if reason not in ("start", "compact", "model"):
                bucket = "<5m" if gap < 300 else "5-15m" if gap < 900 else "15-60m" if gap < 3600 else "60m+"
                gaps[bucket].append(item)
            if incident:
                incidents.append(incident)
            if events:
                measurements.append(dict(**asdict(item), uncached=item.uncached, ratio=item.ratio,
                                         at=utc(item.time), classification=reason))
    incidents.sort(key=lambda x: x["at"])
    answer = dict(files=len(reader.tails), read_errors=reader.errors,
                  malformed=sum(t.bad for t in reader.tails.values()),
                  first=utc(min(x.time for x in selected)) if selected else None,
                  last=utc(max(x.time for x in selected)) if selected else None,
                  totals=totals(selected), sessions=sessions, sources=dict(Counter(x.source for x in selected)),
                  models={m: totals(v) for m, v in models.items()},
                  categories={k: totals(v) for k, v in reasons.items()},
                  gaps={k: dict(**totals(v), zero=sum(x.cached == 0 for x in v)) for k, v in gaps.items()},
                  incidents=incidents, verification=dict(Counter(i["status"] for i in incidents)))
    if events:
        answer["events"] = sorted(measurements, key=lambda e: e["time"])
    return answer


def rate(value):
    return "n/a" if value is None else f"{value:.2%}"


def display(report, sessions=False):
    t = report["totals"]
    print(f"Cache Sentinel | {report['first']} .. {report['last']}")
    if "mode" in report:
        print(f"{report['mode']} | active in 5m: {len(report['active'])} | {report['active']}")
    print(f"{t['requests']:,} requests | {len(report['sessions'])} sessions | "
          f"cache {rate(t['hit_ratio'])} | {report['read_errors']} read errors | {report['malformed']} invalid")
    print("  ".join(f"{k} {t[k]:,}" if t[k] is not None else f"{k} n/a"
                    for k in ("input", "cached", "uncached", "output", "reasoning")))
    if t["unknown_cache_input"] or t["missing_output"] or t["missing_reasoning"]:
        print("Partial counters. See JSON for coverage.")
    cost = t["api_usd_estimate"]
    print(f"API Standard estimate USD {cost if cost is not None else 'n/a'} | "
          f"{t['unpriced_requests']} unpriced | no quota inference")
    for k, v in report["categories"].items():
        print(f"{k:10} {v['requests']:6} requests | cache {rate(v['hit_ratio']):>7} | uncached {v['uncached']}")
    if sessions:
        for sid, v in report["sessions"].items():
            print(f"{sid}  {v['last']}  {v['model']}  {v['requests']} requests  "
                  f"{rate(v['hit_ratio'])}  uncached {v['uncached']}")
    if report.get("mode") == "monitor":
        return
    print("Recovery checks", report["verification"])
    for i in report["incidents"][-5:]:
        print(f"{i['at']} {i['id']} {i['reason']} {rate(i['baseline'])} -> "
              f"{rate(i['ratio'])} [{i['status']}] {i['action']}")
