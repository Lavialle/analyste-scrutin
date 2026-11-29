# IMEH — explaining unexpected parliamentary votes

**Course:** Data & AI Product: From Diagnosis to Delivery (MSA-DAT07-04) · Albert School · shared project with Agentic Workflows
**Cohort:** M2-INTER-1 / M2-INTER-2 (keep one)

## Team
| Name | Git handle | Also in the Agentic Workflows team? |
|---|---|---|
| | | yes |
| | | yes |
| | | yes |
| | | yes |

## Our agent
- **Starting point:** bring your own (see `00_pitch.md`). It is built on the agent of our Agentic Workflows project: `analyste-scrutin` (code: https://github.com/Lavialle/analyste-scrutin).
- **The company:** IMEH (fictional), a B2B SaaS for parliamentary monitoring: 150 client organisations, ~600 personalised session notes a month, 8 monitoring analysts.
- **The job, in one sentence:** When a public roll-call vote ends on a bill a client follows, the agent scores every MP's vote for surprise, gathers the facts with its tools and drafts the "votes to watch" section of the session note, which an analyst approves before it is sent.
- **Trust level per step:** surprise scoring L4 (internal batch) · choosing the votes to flag L3 · drafting L2 (analyst approves) · sending: person only.
- **One thing it must never do:** forecast how a named MP will vote before a vote.

## Repository structure
Assignments are in [`assignments/`](../../assignments/); supporting documents are in this folder, [`docs/product/`](./). The Agentic Workflows spec stays in [`docs/SPEC.md`](../SPEC.md).

| File | Session | Status |
|---|---|---|
| [`assignments/00_pitch.md`](../../assignments/00_pitch.md) | before S3, own idea | done |
| [`assignments/01_problem_statement.md`](../../assignments/01_problem_statement.md) | S1–S2, Assignment 1 | done |
| [`docs/product/governance.md`](governance.md) | one section per session | S1 to S8 written; switch tested 29 Nov 2026 |
| [`assignments/02_sizing.xlsx`](../../assignments/02_sizing.xlsx) | S2, Assignment 2 | done (guesses labelled) + tab "Do-nothing and year 2" |
| [`assignments/02_investment_memo.md`](../../assignments/02_investment_memo.md) | S2, Assignment 2 | CONDITIONAL GO: €58k year 1, €148k from year 2, do-nothing −€72k a year; competitors' prices |
| [`assignments/03_product_brief.md`](../../assignments/03_product_brief.md) | S3 | v2; §9 from synthetic personas |
| [`assignments/03_ai_lean_canvas.md`](../../assignments/03_ai_lean_canvas.md) | S3 | done |
| [`assignments/03_user_research.md`](../../assignments/03_user_research.md) | S3 | done with **synthetic personas (LLMs)**, labelled as such; transcripts in [`docs/product/user_research_synthetic/`](user_research_synthetic/) |
| [`assignments/03_prototype_link.md`](../../assignments/03_prototype_link.md) | S3 | done, with a screenshot |
| [`docs/product/spec.md`](spec.md) | S3–S4, final | v2 |
| [`assignments/04_architecture.md`](../../assignments/04_architecture.md) | S4 | done; [to build] items marked |
| [`docs/product/evals/README.md`](evals/README.md), [`evals/judge_prompt.txt`](evals/judge_prompt.txt) | S5 | guideline and judge v2; agreement measured with **LLM graders (synthetic)** |
| [`docs/product/evals/eval_set_v0.csv`](evals/eval_set_v0.csv) | S3–S4 | 50 **synthetic** cases (rules, fictional MPs); v1 with real votes to come |
| [`docs/product/evals/report_v0.md`](evals/report_v0.md), [`evals/run_v0/`](evals/run_v0/) | S4 | done: **synthetic run, LLM-as-a-judge**; 28 of 40 sendable (70 %), 10 of 10 refusals |
| [`assignments/05_metrics.md`](../../assignments/05_metrics.md) | S5 | done |
| [`assignments/06_07_experiments_operations.md`](../../assignments/06_07_experiments_operations.md) | S6–S7 | done; switch tested 29 Nov 2026 |
| [`assignments/08_launch_memo.md`](../../assignments/08_launch_memo.md) | S8 | done |
| `/prototype` → `analyste-scrutin` | from S4 | this repository (see the link above) |

Pitch slides and the demo video are not in Git (course rule).

## How to run the prototype
See the `analyste-scrutin` README: `uv sync`, `make check`, then `make app` (http://localhost:8501). Paid actions on GCP ask for `CONFIRM=1`.

## Rules
- Tag the final version `v1.0` before the first oral of your cohort. No commits after the first oral starts.
