# Mortgage insurance underwriting pipeline: plan

Official plan for this repo. Status on 2 Dec 2026: design agreed, no pipeline code yet.
Diagrams and the full decisions log live in `../pipeline-design.html` (v0.7); this file is the in-repo source of truth.
Rubric tracking and the deliverable checklist are in `plan.local.md`.

---

## 1. Requirements (from the lab brief)

| ID | Requirement |
|---|---|
| R1 | Decide and document the state-sharing pattern (shared state store or message passing) **before** writing orchestration code, including what each agent reads and produces. |
| R2 | Four standalone, individually testable agent functions, `intake_agent`, `enrichment_agent`, `risk_scoring_agent` and `recommendation_agent`, each using an LLM call for its reasoning step. Each has a unit test with a hardcoded, known input. |
| R3 | Wire the four agents together using the chosen pattern. Build up in stages: two agents first, then add one at a time. |
| R4 | Tracing from the start. For each agent: what it received, what it produced, when it ran, duration and token usage. |
| R5 | Run at least 3 different mock applications through the full pipeline and capture their complete traces. |
| R6 | From the traces, calculate cost and total latency per case, and conclude whether that suits a real-time or an overnight batch use case, with reasons. |
| R7 | Deliberately fail one agent (e.g. a timeout in risk scoring on one case). Handle it with retry-then-escalate: no crash, and either recover or clearly flag the case for human review. Never silently produce an incomplete or wrong recommendation. |
| R8 | All agent code, tests and tracing pass through CI. |
| R9 | Submit one PDF of screenshots in the order the brief lists (tracked in `plan.local.md`). |

Constraints: no starter files, datasets or containers are provided, so all mock data is ours. Add failure handling last, once the normal case works end to end.

---

## 2. Scenario

- **Domain:** mortgage insurance (PMI). It pays the lender if a borrower with a small down payment stops paying.
- **Flow:** a lender's underwriter writes a free-text report about a loan. The pipeline reads it, checks it against third-party records, scores the risk, and recommends **approve**, **decline** or **refer** to a human underwriter at the insurer.
- **How it runs:** a command-line batch over report files. There is no queue or server; those were cut to keep the scope down.

---

## 3. Architecture

A **fixed workflow** (prompt chaining with code checks between steps), not a free-roaming agent, following Anthropic's "Building Effective Agents". The order of steps never changes, so code decides it, and each step is one specialised LLM call.

```mermaid
flowchart TD
    start([START]) --> intake[intake_agent]
    intake -->|ok| enrichment[enrichment_agent]
    enrichment -->|ok| risk[risk_scoring_agent]
    risk -->|ok| recommendation[recommendation_agent]
    recommendation --> check[decision_check: code only]
    check --> finalize[finalize]
    intake -.->|retries used up| escalate[escalate: REFER]
    enrichment -.->|retries used up| escalate
    risk -.->|retries used up| escalate
    recommendation -.->|retries used up| escalate
    escalate --> finalize
    finalize --> done([END])
```

- **Orchestration:** LangGraph `StateGraph`. The graph state is the case record (section 4).
- **LLM: adapter pattern.** Agents depend only on the `LlmAdapter` port (`llm/port.py`): `generate_structured(LlmRequest) -> LlmResult` (the parsed reply, the serving model, input and output tokens). Adapters translate vendor failures into neutral errors (`llm/errors.py`), each marked retryable or not, so retry logic never imports a vendor SDK.
  - **The real adapter:** `AnthropicAdapter`, over Claude Opus 5.5 on **Microsoft Foundry**, deployment `claude-opus-5-5-fast`. `llm/factory.py` builds it from `LLM_PROVIDER` (only `anthropic_foundry` for now; adding a client means one builder plus one registry entry). It isn't cached: the entry point builds one adapter per run and injects it.
  - **Settings:** effort explicitly `medium`, SDK `max_retries=0` (our own retry logic is the only one, so every attempt is traced), and a 60-second timeout per attempt. It checks `stop_reason` before reading output; a refusal or a cut-off reply is invalid output.
  - **Refusals:** Foundry has no server-side refusal fallback, so a refusal is retried and then escalates to a human.
- **Structured output:** each agent returns a Pydantic model (`messages.parse`); anything that fails validation counts as invalid output.
- **Runtime:** one Python process started by the CLI. External services: Claude on Microsoft Foundry, and LangSmith.

**Agents are plain functions; nodes are thin adapters.** Each agent function takes only what it reads, plus an injected `LlmAdapter` and services, and returns its result. A small node adapter reads the agent's inputs from the state and writes its result back. This keeps every agent unit-testable without LangGraph (R2).

---

## 4. State and memory (the R1 decision)

**Decision: a shared state store.** The LangGraph state, `CaseState`, is the case record. Each agent reads only the parts it needs and writes exactly one new part.

Why:
1. `recommendation_agent` needs everything that came before it. With message passing, every agent would have to forward data it doesn't use.
2. A referred case needs one record a human underwriter can open and read top to bottom.
3. The record is also the per-step trace (`attempts`), so tracing comes for free from the same structure.

| Agent | Reads | Writes |
|---|---|---|
| `intake_agent` | `report_text` | `applicant`: fields with evidence quotes, plus `flags` (missing, conflicts, pending; numbered F1, F2…) |
| `enrichment_agent` | `applicant` + JSON records | `enrichment`: `verified`, `discrepancies` (numbered D1…), `new_data` (numbered N1…) |
| `risk_scoring_agent` | `applicant`, `enrichment` | `risk`: metrics, zones, signals with citations, points, score, tier |
| `recommendation_agent` | `applicant`, `enrichment`, `risk` | `decision`: outcome, reasons, premium tier, `decided_by` |
| `decision_check` (code) | `decision`, `risk`, `enrichment`, `applicant.flags` | may override `decision` to refer |
| `escalate` (code) | `failed_stage`, `attempts` | `status = escalated`, `decision` = refer |

`CaseState` fields: `case_id`, `status` (`in_progress` / `completed` / `escalated`), `report_text`, `applicant`, `enrichment`, `risk`, `decision`, `failed_stage`, `attempts` (appended by every attempt).
Saved once at the end as `cases/<case_id>.json`. There's no checkpointer, because each command is a single run.

---

## 5. Input: the underwriter's report

- One `.txt` or `.md` file per case in `data/submissions/` (`SUBMISSIONS_DIR`). The file name is the `case_id` (`MI-003.txt` → `MI-003`); a case with both a `.txt` and a `.md` is rejected rather than one being picked silently.
- `run` takes a case ID (`run MI-003`), looked up in that folder; `run-all` runs every case ID found there, sorted.
- Loaded as `Submission(case_id, report_text)` by `submissions/` (repository → service → cached provider, the same shape as `records/`). `report_text` is kept exactly as written, because intake's evidence quotes must match it.
- `SubmissionService` rejects an empty file or one over 50 KB with `InvalidSubmission` before the graph starts.
- The wording and layout are free; `intake_agent` finds the fields.

| Group | Required fields | Optional fields |
|---|---|---|
| Borrower | borrower name, `borrower_id` (the lookup key for every record) | |
| Employment and income | current employer, time at current employer, stated annual income | income type |
| Debts and credit | stated monthly debt payments (excluding the new mortgage) | stated credit score |
| Loan | loan amount, purchase price, proposed monthly housing payment | loan term (default 360 months) |
| Property | property address, property type, occupancy | |
| Funds and remarks | | down payment source, pending documents, other remarks |

- **Missing required field:** the run continues, but `decision_check` won't allow approve. A missing `borrower_id` escalates, since no records can be looked up.
- **Evidence:** every value `intake_agent` extracts carries the exact quote it came from. Code checks the quote is in the report and contains the value. This matters because intake is the only place numbers pass through the LLM.

---

## 6. Agents

| Agent | Purpose | Code before the call | Claude's job | Code checks after |
|---|---|---|---|---|
| `intake_agent` | Turn the free-text report into a structured applicant record | Build the prompt from the report and the expected fields | Extract each field with its quote; list missing fields, internal conflicts and pending documents | Schema + evidence check; code numbers the flags (F1, F2…) |
| `enrichment_agent` | Compare the report with third-party records | Look up credit, employment and valuation records by `borrower_id`; copy verified figures | List **discrepancies** (report says X, record says Y) and **new data** (in the records, not the report), each with a severity and the metric it affects | Schema; each item names a real field; verified numbers never come from the LLM; code numbers the items (D1…, N1…) |
| `risk_scoring_agent` | Turn verified facts into a risk score and tier the decision can rely on | Compute DTI = (housing payment + verified monthly debts) ÷ verified monthly income, and LTV = loan ÷ lower of price and estimated value; place credit score, DTI, LTV and bankruptcy each in its zone | Pick **risk signals** from a fixed list for the open items (flags, discrepancies, new data), each citing the item IDs it rests on, with a one-line reason. No numbers | Schema + citation check; then the scorecard adds the points and sets the score and tier (below) |
| `recommendation_agent` | Propose the outcome | Prompt with the rules, risk result, open discrepancies and flags | Approve, decline or refer, with specific reasons and a premium tier for approvals | Schema |

Plain-code nodes:
- `decision_check`: an approve becomes refer, with `decided_by = "code_override"` and the reason, if any factor is outside the approve zone, a required field is missing, a document is pending, or a high-severity discrepancy or new-data item is open.
- `escalate`: sets `status = escalated` and a refer decision with `decided_by = "code_escalation"` and the reason (e.g. "risk_scoring failed after 3 attempts: timeout").
- `finalize`: sets the final status and timestamps. It has no file I/O; the CLI writes the outputs.

### Decision rules (simplified lab rules, not any real insurer's guidelines)

| Factor | Approve zone | Refer zone | Decline zone |
|---|---|---|---|
| Credit score | 700+ | 620–699 | below 620 |
| Debt-to-income (DTI) | up to 43% | 43–50% | above 50% |
| Loan-to-value (LTV) | up to 95% | 95–97% | above 97% |
| Bankruptcy or foreclosure | none in 7 years | 4–7 years ago | within 4 years |
| Discrepancies and new data | none high-severity | any high-severity unresolved | n/a |

### Risk score: Claude labels, code scores

Code owns every number; Claude only picks risk signals. A 0–100 score from the LLM wouldn't be calibrated or reproducible, and it meant checking the LLM's arithmetic against ours. Judging what an open item implies (two credit inquiries in October may mean new debt that isn't on the credit report yet) is the reasoning step R2 asks for. The points are starting values, to be tuned at M3 against the 3 cases.

- **Zone points:** credit score, DTI, LTV and bankruptcy each score 0 in the approve zone, 20 in the refer zone and 40 in the decline zone.
- **Signal points:** Claude picks only from this list. Each signal type counts once, however many items it cites.

| Signal | Meaning | Points |
|---|---|---|
| `income_overstated` | Stated income is above the verified income | 15 |
| `undisclosed_public_record` | A bankruptcy, foreclosure or other public record the report doesn't mention | 15 |
| `undisclosed_debt` | Verified monthly debts are above the stated ones | 10 |
| `tenure_misstated` | Time at the current employer doesn't match the employment record | 10 |
| `recent_job_change` | The current job started less than 12 months ago | 10 |
| `possible_new_debt` | Recent credit inquiries or new accounts that may add payments not yet on the credit report | 10 |
| `late_payments` | Late payments in the credit history | 10 |
| `credit_score_mismatch` | The stated credit score differs from the bureau's | 5 |
| `pending_document` | A document the decision depends on hasn't arrived | 5 |

- **Score** = zone points + signal points, capped at 100. **Tier:** low below 20, moderate 20–49, high 50 and up.
- **Citation check:** every signal cites at least one item, and every cited ID (F…, D…, N…) exists. Anything else is invalid output and is retried.
- **Expected with the mock data:**
  - MI-001: 0 from zones; low.
  - MI-002: all four factors in the decline zone (160, capped at 100); high, whatever signals Claude picks.
  - MI-003: 40 from zones (credit 684 and DTI 47.0% in the refer zone), plus signals such as `income_overstated` and `recent_job_change`; high once signals add 10 or more.
- **What the score drives:** the tier goes into the recommendation prompt and sets the premium tier. The outcome still rests on the zones and open high-severity items through `decision_check`, so the score never overrides them.

---

## 7. Data layer

- Three JSON record sources, one folder each in `data/mock/`: `credit_reports/`, `employment/`, `valuations/`. Each holds one `<borrower_id>.json` per borrower (e.g. `credit_reports/B-1003.json`), so a lookup reads one file and a missing file means `RecordNotFound`.
- Folder paths come from `get_settings()` in `config.py` (pydantic-settings, `@lru_cache(maxsize=1)`), overridable through `.env` (see `.env.example`).
- Data access is split in two layers, and neither imports the pipeline (agents, graph), so a FastAPI layer could reuse both as-is:
  - `data_access/`: generic and domain-free. `RecordModel`, `RecordNotFound`, `InvalidRecordId` and the repositories: "load a validated model by ID from wherever it's stored".
  - Feature packages, `records/` (third-party records) and `submissions/` (section 5): their own models, rules and wiring. They depend on `data_access/` and never on each other.
- **Models** (`records/models.py`): `CreditReport`, `EmploymentRecord`, `PropertyValuation`, matching the JSON field for field. `EmploymentRecord.employer` is the current job and `previous_employers` lists earlier ones; both use the same `Employer` model (`end_date` is `None` while the job is current). All models are frozen with `extra="forbid"`, and lists are tuples, so a shared instance can't be changed and a typo in the data is an error.
- **Base class** (`data_access/repositories/base.py`): `Repository[RecordT]`. Its `get(record_id)` holds the rules every storage shares: it rejects IDs outside `[A-Za-z0-9-]` with `InvalidRecordId`, and raises `RecordNotFound` when nothing is found. A subclass implements only `_find()`. Implementations: `JsonFileRepository` (one `<id>.json` per record) for real runs, `InMemoryRepository` for tests. Moving to SQL means adding one subclass.
- **Services** (`records/services.py`): one per source (`CreditReportService.get_credit_report`, `EmploymentService.get_employment_record`, `ValuationService.get_property_valuation`), each taking its repository in `__init__`. Agents depend on services, not storage; source-specific rules go here.
- **Providers** (`records/providers.py`): getters wrapped in `@lru_cache(maxsize=1)` (e.g. `get_credit_report_service()`) that build the repositories from `get_settings()` and return the same repository and service instances for the whole process, the way you'd reuse one REST client. Tests clear them with `.cache_clear()`.
- An unknown `borrower_id` raises `RecordNotFound`. That's not retryable, so the case escalates.

---

## 8. Tracing and observability (R4, R5)

1. **Trace record (the rubric trace).** Every agent attempt appends one record to `state.attempts`. Fields:
   - `case_id`, `stage`, `attempt`
   - `started_at`, `duration_ms`, `model`
   - `input` and `output` (full), `input_tokens`, `output_tokens`, `cost_usd`
   - `outcome`, `error`

   The CLI prints a trace table (with input and output summaries) and writes the full records to `traces/<case_id>.jsonl`.
2. **LangSmith.** LangGraph traces each graph run itself, node by node with inputs and outputs, so each agent node's `AttemptRecord` (tokens, cost) shows there too. Each Claude call shows as an `llm` step under its node, with the model name and token usage: the adapter traces it with langsmith's `@traceable(run_type="llm")`. Not `wrap_anthropic`, which doesn't patch `messages.parse`, the call the adapter makes (checked in langsmith 0.16.6). LangSmith's own cost column may be empty or wrong for a Foundry deployment name; `AttemptRecord` costs are the ones to trust. Switched on from `Settings` (`LANGSMITH_TRACING`, `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT`) through `langsmith.tracing_context`, off by default and in CI. Each run is named and tagged with its `case_id`.
3. **OpenTelemetry.** Spans and logs go to `traces/otel.jsonl` through a file exporter. Once a tracer provider is registered, the Anthropic SDK adds its own `anthropic.messages.create` span to each call, with the model, effort, stop reason and output tokens. It doesn't record input tokens (checked in SDK 2.14.0), so each attempt span sets `gen_ai.usage.input_tokens` and the cost itself.

Cost per step = `input_tokens` × $8 / 1M + `output_tokens` × $40 / 1M: the fast-mode rate for the `claude-opus-5-5-fast` Foundry deployment, twice standard Opus 5.5 ($4 / $20). Opus 5.5 always reasons internally, and those tokens are billed as output, so output counts will look high.

---

## 9. Failure handling (R7)

- **`guarded()` wraps every agent node.** It allows 3 attempts, waiting 1s and then 2s between them.
  - **Retried:** timeouts, connection errors, rate limits (429), server errors (5xx), and invalid output (schema, evidence or citation check).
  - **Not retried:** bad requests, auth errors and `RecordNotFound` escalate on the first failure.
  - **It never raises.** It returns either the agent's result or `status = escalated`. The router then sends the graph to `escalate`, which skips the remaining agents and ends as REFER with a reason.
- **Demo:** `FAULT=risk_scoring:timeout` (format `stage:kind`). A `FaultInjectingAdapter` wraps the real adapter (it implements the same `LlmAdapter` port) and, while set, raises a simulated `LlmTimeout` on every risk-scoring call, in every case.
  - **Expected:** 3 failed attempts in the trace, then escalated, REFER set by code, `recommendation_agent` never runs, and no crash.
- **Decision safety net:** `decision_check` stops an LLM approve that the rules don't allow, so there's no silent wrong answer.

---

## 10. Testing and CI (R2, R8)

Test style follows `CLAUDE.local.md` and `.claude/skills/aaa-unit-testing`:
- Arrange, Act, Assert; one behaviour per test.
- Names like `test_<what>_<condition>_<expected>`, with a docstring on every test.
- Test data lives in code: report text as constants, JSON written to `tmp_path`, in-memory repositories. Tests never read `data/`.

| Test | Hardcoded input | Asserts |
|---|---|---|
| `intake_agent` | MI-003 report text | `borrower_id` B-1003 and income 120,000 extracted; conflict flagged; gift letter pending; evidence check passes |
| `enrichment_agent` | MI-003 applicant + in-memory records | verified salary 92,000 (copied by code); income discrepancy listed; previous employer in new data |
| scorecard | constructed zones and signals (no Claude call) | points per zone and signal; a repeated signal counts once; capped at 100; tier boundaries |
| `risk_scoring_agent` | MI-001 and MI-003 applicant + enrichment | MI-001 low tier; MI-003's signals include `income_overstated`, citing the income discrepancy; citation check passes |
| `recommendation_agent` | MI-001, 002, 003 with their risk results | approve, decline, refer |
| pipeline | 3 report texts | end-to-end outcomes; one trace record per attempt |
| failure path | MI-003 with the timeout fault | no exception; escalated; REFER by code; 3 attempts; recommendation not run |
| checks and repositories | constructed values | evidence, citation and contradiction checks; same cached instance; `RecordNotFound` |

**Live vs. fast tests (decided, replaces D19).**
- **Two forms per agent test:** a fast one with `FakeLlmAdapter` (`tests/fakes.py`), and a live one marked `slow` that calls Claude on Foundry.
- **Fast by default:** `pyproject.toml` sets `addopts = "-m 'not slow'"`, so a plain `pytest` (the Stop hook, CI stage 1) never calls Claude. Live tests run with `pytest -m slow`.
- **CI stage 2** runs the live tests with `ANTHROPIC_FOUNDRY_BASE_URL` and `ANTHROPIC_FOUNDRY_API_KEY` from repository secrets, so CI still calls Claude.
- **Why D19 changed:** the `aaa-unit-testing` skill says fakes by default and `slow` for anything that costs money, and the Stop hook runs `pytest` after every Claude turn.

**CI:** GitHub Actions. Steps: `uv sync --frozen`, `uv run ruff check`, `uv run ruff format --check`, `uv run pytest`. LangSmith tracing is off in CI (`LANGSMITH_TRACING=false`).

---

## 11. Repo layout (planned)

```
underwriting-pipeline/                  # this repo
├── plan.md  plan.local.md  CLAUDE.md  pyproject.toml
├── src/underwriting_pipeline/
│   ├── cli.py                          # run, run-all (replaces the placeholder main)
│   ├── config.py                       # Settings (pydantic-settings) + cached get_settings()
│   ├── models/                         # pipeline models, each added with its producer: Applicant (intake, M1) … CaseState, AttemptRecord (graph, M2)
│   ├── data_access/                    # generic: fetch a model by ID; no domain knowledge
│   │   ├── models.py  errors.py        # RecordModel (frozen base); RecordNotFound, InvalidRecordId
│   │   └── repositories/               # base.py (Repository base class), json_file.py, in_memory.py
│   ├── records/                        # third-party records (credit, employment, valuation)
│   │   ├── models.py                   # frozen record models
│   │   ├── services.py                 # one service per source
│   │   └── providers.py                # @lru_cache(maxsize=1) getters
│   ├── submissions/                    # underwriter reports, the pipeline's input
│   │   ├── models.py  errors.py        # Submission; InvalidSubmission
│   │   ├── repository.py               # TextFileSubmissionRepository (<case_id>.txt or .md)
│   │   ├── service.py                  # empty / 50 KB rules
│   │   └── providers.py                # @lru_cache(maxsize=1) getters
│   ├── llm/                            # adapter pattern; agents see only the port
│   │   ├── port.py  errors.py          # LlmAdapter, LlmRequest, LlmResult; neutral errors (retryable or not)
│   │   ├── anthropic_adapter.py        # the only module importing `anthropic`
│   │   ├── factory.py                  # build_llm_adapter(settings): LLM_PROVIDER → builder (not cached)
│   │   └── fault_injection.py          # FaultInjectingAdapter (M5)
│   ├── rules/                          # lab rules as pure functions: zones.py (zone per factor), scorecard.py (points, score, tier)
│   ├── agents/                         # intake_agent, enrichment_agent, risk_scoring_agent, recommendation_agent
│   ├── graph/                          # build.py, guarded.py, checks.py, nodes.py
│   ├── telemetry/                      # otel.py (span file exporter), attempt_record.py, langsmith.py
│   └── report/                         # trace table, cost and latency summary
├── data/mock/                          # credit_reports/ employment/ valuations/, one <borrower_id>.json each
├── data/submissions/                   # MI-001.txt MI-002.txt MI-003.txt
├── cases/  traces/                     # outputs, git-ignored
├── docs/cost-latency-analysis.md       # Part 4 write-up (filled in at M6)
├── tests/                              # mirrors src; conftest.py holds the shared project_folder fixture
└── .github/workflows/ci.yml
```

Commands (planned):
- `uv run underwriting-pipeline run MI-003`: one case, by case ID.
- `uv run underwriting-pipeline run-all`: every case in `data/submissions/`, then the cost and latency summary.
- `FAULT=risk_scoring:timeout uv run underwriting-pipeline run MI-003`: the failure demo.

Settings live in `.env`, which is never committed; `.env.example` lists every variable with its default. LLM keys: `LLM_PROVIDER`, `LLM_MODEL`, `ANTHROPIC_FOUNDRY_BASE_URL`, `ANTHROPIC_FOUNDRY_API_KEY`. LangSmith keys: `LANGSMITH_TRACING` (default false), `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT` (default `mi-underwriting`).

---

## 12. Build order

Each milestone ends green and in commit-sized steps.

| # | Milestone | Done when | Lab step |
|---|---|---|---|
| M0 | Dependencies (`anthropic`, `langgraph`, `langsmith`, `pydantic`, `opentelemetry-sdk`), models, mock JSON, 3 reports, repositories | Repository tests pass; the cached getter returns the same instance | R1 (commit this plan first) |
| M1 | The four agents as plain functions; the scorecard (`rules/`, tests first) before risk scoring | Each agent's unit test passes on its own; intake's evidence check passes on all 3 reports; scorecard tests pass | R2 |
| M2 | Graph: intake → enrichment, trace records + LangSmith | The handoff is visible in the trace table and in LangSmith | R3, R4 |
| M3 | Add risk scoring, then recommendation, `decision_check`, `finalize`, one at a time | MI-001, 002 and 003 give approve, decline and refer; the trace shows each handoff | R3, R5 |
| M4 | OpenTelemetry to a file | One span tree per case, with token attributes | R4 |
| M5 | `guarded()`, `escalate`, fault injection | The failure demo behaves as in section 9 | R7 |
| M6 | `run-all` + cost and latency summary | Trace tables for 3 cases; cost and time per case; real-time vs. batch write-up in `docs/cost-latency-analysis.md` | R5, R6 |
| M7 | CI on GitHub Actions | A green run | R8 |

---

## 13. Out of scope

RabbitMQ, Docker, the FastAPI ingest service, Grafana, the "fail once, then recover" and "invalid output" demos, the checkpointer and crash resume, bank statements, property and identity records, MISMO XML, the protected-factor guard, Batch API costing, model comparison, extra test cases.

## 14. Open questions

- **Sample reports:** vary the layout of the 3 reports (one tidy, one terse, one rambling) to test intake properly?
