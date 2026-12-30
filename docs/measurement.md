# Measurement, evidence and limitations

## Inputs

The reader scans regular JSONL rollouts in the two local session directories. It follows byte offsets every three seconds, waits for a newline, retries open errors, counts malformed records and resets on observed truncation or file replacement. It rebuilds from disk on restart and re-evaluates in-memory measurements when usage changes. Reads are incremental during a run. Startup and memory use scale with history. Same-file rewrites that grow between polls, deleted files, incomplete final lines and missing logs can affect coverage.

- The current primary format is `token_usage_record.payload.usage` with response ID, thread ID and model. A repeated response ID is counted once. Neither thread nor turn cumulative totals are summed.
- For older rollouts `event_msg.payload.type = token_count` supplies `info.last_token_usage`. Repeated cumulative totals are skipped. With totals alone, the first observation establishes a reference and subsequent nondecreasing deltas provide estimates. A decrease in input starts another reference. Without totals, consecutive identical snapshots count once. This can merge equal requests, and nonconsecutive replays can still overcount. Primary records through the cutoff take precedence over all legacy snapshots for the same thread across both directories. This can omit earlier legacy-only usage on format upgrades. A legacy snapshot in a live report can disappear when its primary record arrives.
- The one MiB line limit bounds memory use. For larger standard Codex envelopes the reader keeps only the compaction marker and skips message bodies. Oversized unsupported records are omitted. A partial final line waits for a newline. The CLI filters dated records through the inclusive cutoff before applying session changes. File counts and parsing errors refer to the files scanned now. Logs can change after measurement.
- A new session ID inside a rollout starts a new segment to avoid inherited fork history. Missing response IDs fall back to thread, timestamp and counters. `turn_context` provides model context for legacy samples. Compact markers affect the next recorded response. A marker alone provides no token count.
- Desktop rollouts from CLI builds 0.179.0-alpha.5.1 and 0.180.0-alpha.5.1 were inspected on Windows. CLI and editor support is format-based. Remote, ephemeral and logging-disabled sessions can be invisible. Codex does not guarantee this log schema.
- Reports use truncated hashes for session and response IDs, the monitor's home directory and unrecognized model names. Numeric counts, known model labels, technical flags and timestamps are retained. These stable labels can be correlated. Parsing JSONL can transiently decode unrelated fields in memory. No prompts, tool results, file contents, raw session IDs or paths are intentionally stored in reports. Keep reports private and use trusted local paths. An explicit interactive resume preview shows the real session ID locally.

## Accounting

`uncached = input_tokens - cached_input_tokens`. A cache hit ratio is weighted by known input volume. Unknown cache counts do not become zeros. Optional counters sum available measurements only. Reasoning may already be included in output. A cache read measures reuse as reported by Codex. It cannot establish server latency or physical KV state.

Activity means at least one response in the last five minutes. Sessions can overlap, including subagents, without proving concurrent execution. Agent traffic contributes to totals but is excluded from notifications. One watcher per state directory writes a local aggregate snapshot and a 24-hour notification ledger. A 15-minute cooldown applies per session and notification type. Identical events are suppressed. Old drops do not trigger startup alerts. A submitted notification may be hidden by Windows.

## Cache Recovery Advisor

1. Compare the current cache fraction with the median of up to ten preceding fractions from the same session, requiring three. Model switches and compact markers begin a new history. Unknown cache fractions interrupt comparison.
2. Flag a drop when the baseline is at least 70%, the decline at least 30 percentage points, and uncached input at least 2,048. These are engineering thresholds. They are not OpenAI guarantees or a statistical significance test.
3. Compaction, model changes and growth are separate categories that do not open incidents. Growth means input increased at least 25% while the prior positive cached volume held or increased. A long gap plus a drop suggests possible expiry or routing changes. A remaining drop may reflect a changed prefix or settings. None of these proves causation. The gaps table excludes initial, model-transition and post-compaction requests.
4. For recovery, freeze the old baseline. Require two consecutive observations among the next three, each with at least 1,024 cached tokens and a ratio at least the greater of 70% and baseline minus ten percentage points. The JSON checks show actual counts and times. `pending` needs more evidence, `observed` meets the rule, `not_observed` missed the window, `inconclusive` encountered a boundary or missing ratio. Overlapping drops are marked `ongoing` during an open check. Reuse after a model switch or compact marker can involve a different prefix. No claim is made about restoring the original entry.
5. An idle warning requires at least 2,048 cached tokens and 70% reuse on the last observation. It is eligible for one minute starting at the configured idle threshold. The 25-minute default is an early reminder relative to a 30-minute API reference window. Actual Codex policies, routing and request times are unknown. See [OpenAI prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching). Never send filler to preserve a cache.

Assisted mode requires a running assisted watcher, the same Codex home, a matching incident and an interactive confirmation. The only supported action opens the official [interactive resume command](https://learn.chatgpt.com/docs/developer-commands?surface=cli) on the last recorded supported model in the same thread. It never sends the next request. Use it only for an idle thread and check the executable path. Use a trusted PATH. Executables resolved in the working directory are refused. No automated remediation edits Codex files.

## API estimate

Standard text prices per million tokens checked on 2026-12-30 against [OpenAI pricing](https://developers.openai.com/api/docs/pricing) and the [GPT-5.6 Luna model card](https://developers.openai.com/api/docs/models/gpt-5.6-luna). Rates are offline constants in `pricing.py`. Check before comparing with future prices.

| Model | Uncached USD | Cached USD | Output USD |
| --- | ---: | ---: | ---: |
| gpt-6.3-astra | 8 | 0.40 | 40 |
| gpt-6.2-sol | 2 | 0.10 | 10 |
| gpt-6.1-terra | 1 | 0.05 | 5 |
| gpt-6-luna | 0.10 | 0.01 | 0.50 |
| gpt-5.6-luna | 0.20 | 0.02 | 1.20 |

Above 272,000 input tokens including cache hits, the estimate doubles both input rates and multiplies output by 1.5 for the whole request. Add the three products and divide by one million. Unknown models, missing cache or output counts and positive cache writes are excluded. An absent write field assumes no separate write charge. Service tiers, write lifetimes, media, tools, discounts and plan accounting can change actual costs. A subtotal is neither a bill nor a quota measurement.

## Measuring impact

Save private JSON reports for comparable intervals with `analyze --since ... --until ... --json`. Compare uncached input per request, weighted cache ratio and incident counts by model, gap and context size. Check for incomplete data and different workloads. A before/after change can reflect the task mix. Recovery following an alert is observational evidence only. A causal savings claim needs a controlled comparison.
