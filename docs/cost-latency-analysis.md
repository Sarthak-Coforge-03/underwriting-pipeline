# Cost and latency analysis

Measured from one full `uv run underwriting-pipeline run-all` over the three test applications. Every number below comes from that run's printed summary or its trace records (`traces/<case_id>.jsonl`), not from estimates.

## Method

- **Model:** `claude-opus-5-5-fast`, the fast-mode Opus 5.5 deployment on Microsoft Foundry.
- **Cost per call** = input tokens × $8 / 1M + output tokens × $40 / 1M. That's the fast-mode rate, twice standard Opus 5.5 ($4 / $20). A case's cost is the sum over its calls.
- **Latency per case** is wall-clock time from the case's start to its finish. The four agents run one after another, so their durations add up. The record lookup and graph overhead are included, about 35 ms in total across the batch.
- **Output tokens** include Opus 5.5's internal reasoning, which is billed as output. That's why output counts are higher than the visible JSON replies suggest.

## Per case

No retries were needed, so each case made exactly 4 calls.

| Case | Calls | Input tokens | Output tokens | Cost (USD) | Latency (s) | Outcome |
|---|---|---|---|---|---|---|
| MI-001 | 4 | 11,388 | 1,356 | 0.1453 | 7.3 | approve (standard premium) |
| MI-002 | 4 | 13,067 | 2,957 | 0.2228 | 11.0 | decline |
| MI-003 | 4 | 13,585 | 3,106 | 0.2329 | 18.9 | refer |
| **Average** | **4.0** | **12,680** | **2,473** | **0.2004** | **12.4** | |
| **Per 1,000 cases** | | | | **200.36** | **3.44 h** (one after another) | |

The harder the case, the higher the cost. MI-001 is clean. MI-002 and MI-003 carry many discrepancies and new findings, so enrichment, risk scoring and recommendation all write longer, reasoned answers.

## Where the time and money go

Totals over all three cases, by stage:

| Stage | Time (s) | Share of time | Input tokens | Output tokens | Cost (USD) | Share of cost |
|---|---|---|---|---|---|---|
| intake | 14.6 | 39% | 14,061 | 1,711 | 0.1809 | 30% |
| enrichment | 10.5 | 28% | 9,841 | 2,779 | 0.1899 | 32% |
| risk_scoring | 5.9 | 16% | 6,537 | 1,466 | 0.1109 | 18% |
| recommendation | 6.1 | 16% | 7,601 | 1,463 | 0.1193 | 20% |
| **Total** | **37.1** | | **38,040** | **7,419** | **0.6011** | |

- **Input versus output cost:** input is 84% of the tokens but only about half the cost ($0.30). Output is 16% of the tokens and the other half ($0.30), because it costs 5× as much per token.
- **Intake** sends the whole underwriter report. It is the largest input and so the largest share of the time.
- **MI-003's intake call took 10.1 s,** against 2.0–2.5 s for the other two with similar token counts. Same-sized calls varying this much means latency has to be planned for its spread, not its average.

## Verdict

**Real-time: not suitable as built.** A quote shown while a loan officer waits needs an answer within about 3 seconds.
- The measured latency is 7.3–18.9 s per case, 12.4 s on average.
- A single agent call took 1.0–10.1 s, so even one stage can use up the whole budget.
- Real-time would need fewer sequential calls, for example merging risk scoring and recommendation. It would also need a smaller model for intake and enrichment. Neither was measured here.

**Overnight batch: suitable.** The threshold is a decision within hours, usually by the next morning.
- **Time:** 1,000 cases take 3.44 h one after another. An 8-hour overnight window fits about 2,300 cases with no parallelism.
- **Parallelism:** cases are independent, so N parallel workers divide the time by roughly N, within the deployment's rate limits.
- **Cost:** $200.36 per 1,000 cases, or about $0.20 per application.

**What would change the verdict:**
- **Fast mode is a latency-for-cost trade.** Batch work doesn't need its speed. At the standard Opus 5.5 rate the same tokens would cost half as much, about $100 per 1,000 cases, though with slower calls. That figure is calculated, not measured.
- **Lower reasoning effort or a smaller model for intake and enrichment** would cut both cost and time. It would need re-checking against the evidence and citation checks. It isn't measured here.

## Cost of a failure

These figures follow from the retry settings in the code. They weren't measured in this run, which had no failures.

- **Retryable failures:** a stage that keeps failing makes up to 3 attempts, with 1 s and then 2 s waits between them, before the case escalates as a REFER set by code.
- **Cost:** a failed attempt is billed nothing, because it returns no tokens. An escalated case can therefore cost *less* than a normal one, since the stages after the failure never run.
- **Worst-case time:** each call has a 60 s timeout. A stage that times out every time adds up to 3 × 60 s + 3 s = 183 s to its case. That's one more reason this pipeline belongs in a batch rather than in front of a waiting user.
