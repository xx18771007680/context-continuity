# Token reduction methodology

## Claim

One observed native compaction event reduced active context by `91.8%`.

## Observed values

| Measurement | Tokens |
| --- | ---: |
| Active context before compaction | 294,828 |
| Active context after compaction | 24,165 |
| Reduction | 270,663 |

Calculation:

```text
1 - (24,165 / 294,828) = 0.9180 = 91.8%
```

## Interpretation

The result measures the reduction in active context carried after one real native compaction event. It demonstrates the scale of historical context removed before subsequent model turns.

It does not prove that a user's total bill, total task tokens, latency, or uncached input fell by the same percentage. Those outcomes also depend on the number of later turns, context regrowth, cache behavior, model pricing, and task shape.

## Evidence boundary

The public repository may include sanitized numeric observations and reproducible calculation steps. It must not include private prompts, transcripts, machine paths, customer information, or raw internal rollout records.
