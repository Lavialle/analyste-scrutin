# 04 · Architecture — IMEH · "Votes to watch"

> Describes the prototype as it is in `analyste-scrutin` (`main`, 29 November 2026). What is not built yet is marked **[to build]**: it is in `docs/product/spec.md` v2.

## 1. One-line description
An agent that scores every MP's vote for surprise, gathers the facts with six data tools and drafts the "votes to watch" section of IMEH's session notes; an analyst approves before anything is sent.

## 2. The diagram
⊘ = human checkpoint · ⏻ = override switch.

```mermaid
flowchart LR
  subgraph OFF["Offline · Vertex AI Pipelines"]
    direction TB
    AN[("Assemblée nationale open data")] --> P1["Pipeline 1 · CPU<br/>XGBoost + surprise scores<br/>gate 1"]
    P1 --> PQ[("Parquet on GCS<br/>scores, labels, votes")]
    P1 --> EV["Evidently drift report"]
    PQ --> DS["Drafter dataset<br/>teacher + judge"]
    DS --> P2["Pipeline 2 · GPU T4<br/>LoRA fine-tuning<br/>gate 2"]
    P2 --> REG[("Model Registry")]
  end
  subgraph ON["Online · Streamlit app"]
    direction TB
    UI["Analyst: picks an ended public vote"] --> VAL{"Known ended<br/>public vote? [to build]"}
    VAL -->|no| REF["Refuse: no draft"]
    VAL -->|yes| AG["Agent loop<br/>≤ 6 turns"]
    AG <--> T["6 DuckDB tools"]
    AG --> CHK{"Fact check [to build online]"}
    CHK -->|fail| NOD["No draft:<br/>facts only"]
    CHK -->|pass| H["⊘ Analyst approves, edits or rejects"]
    NOD --> HW["⊘ Analyst writes by hand"]
    REF --> HW
    H --> SEND["Sent inside the client's note"]
    HW --> SEND
  end
  subgraph SV["Managed services"]
    direction TB
    GEM["Gemini Flash<br/>orchestrator + drafter"]
    EP["Vertex endpoint · T4<br/>Phi-3.5-mini + LoRA (optional)"]
    LF["Langfuse<br/>traces · cost · thumbs"]
  end
  T --> PQ
  AG <--> GEM
  AG -->|"rediger(facts)"| EP
  AG --> LF
  REG --> EP
  SW(["⏻ switch: drafts · facts only · off<br/>head of editorial, < 15 min"]) -.-> AG
```

The agent loop, step by step:

```mermaid
sequenceDiagram
  autonumber
  actor U as Analyst (Streamlit)
  participant A as Agent loop
  participant G as Gemini Flash
  participant T as DuckDB tools
  participant W as Drafter
  participant L as Langfuse
  U->>A: analyse vote VTANR5L17V…
  loop six turns at most
    A->>G: conversation + 7 tool declarations
    G-->>A: tool calls (surprises, cohesion, history…)
    A->>T: run on the Parquet files
    T-->>A: compact JSON results
  end
  G-->>A: rediger(facts), forced at the last turn
  A->>W: facts JSON
  W-->>A: votes section (fallback: Gemini Flash)
  A-->>U: draft + facts + tool calls
  U->>L: thumbs up or down (score on the trace)
  A--)L: spans: agent, each tool, each generation, cost
```

## 3. Component table
| # | Component | Rung | Pattern | Trust level | Checkpoint ⊘ | Metric observed |
|---|---|---|---|---|---|---|
| 1 | Surprise model: calibrated XGBoost, walk-forward, gate 1 (`model/`) | 2 · classical ML | chaining (batch pipeline with a gate) | L4 | none (internal) | PR-AUC 0.260 vs 0.105 for B1; recall 0.29 at 30 % precision |
| 2 | Agent loop: Gemini Flash + six DuckDB tools (`agent/`) | 4 · hybrid | agent (the model chooses its tools, at most six turns) | L3 | sampling (the analyst sees the full ranked list) | tool calls per vote, cost and latency per trace |
| 3 | Drafter: Gemini Flash with style instruction; Phi-3.5-mini + LoRA on a Vertex endpoint if deployed (`redacteur/`) | 3 · pretrained (4 · custom for the LoRA) | chaining (facts → draft) | L2 | approval | share of drafts sendable without a major edit (target 60 %) |
| 4 | Fact check: forbidden words, length, LLM judge "fact absent? misreading?" | 1 · rules + 3 · judge | evaluator (blocks, does not rewrite) | — | abstention (no draft) | share of drafts blocked; fidelity |
| 5 | Validation of the request: a known ended public vote **[to build]** | 1 · rules | routing | — | abstention (refuse) | refusals; drafts on refusal cases (must be 0) |

## 4. Workflow or agent?
The pipelines are workflows: their path is drawn in advance, with two quality gates (`dsl.If`). The fact gathering is an **agent**: which facts explain a vote depends on the case (a collective revolt needs the group's cohesion, a voting mistake needs the vote corrections, an isolated dissent needs the MP's history). A fixed chain would fetch everything or miss the right fact. The risk stays low because the agent can only **read** public data through six tools, is bounded to six turns, and is forced to hand its facts to the drafter at the last turn; it can neither send nor write anywhere. One step up (letting it send the section) would need, first, months of drafts with zero false claims and a fidelity judge validated against two humans. We do not plan it.

## 5. Fallbacks
- **Retrieval finds nothing** (vote unknown or not scored): the tool returns an error → no draft; the analyst writes by hand. **[to build]**: the forced last turn must not draft on empty facts.
- **Confidence below the threshold** (a cold-start MP, a group with little history): scored, but the draft says the score rests on little history; excluded MPs are flagged `motif_exclusion`.
- **The fact check blocks the draft:** no draft, the facts stay visible (*facts only* for that vote).
- **The API is down:** the LoRA endpoint falls back to Gemini Flash (built); if Gemini is down, no draft, and the precomputed ranked list of surprises stays available.

## 6. The override switch ⏻
- **Who can switch it off:** the head of editorial, by day; the analyst on evening duty, by night.
- **Scope:** everyone. Three positions: *drafts*, *facts only*, *off*.
- **How:** the environment variable `MODE_REDACTION` (`brouillons` · `faits` · `off`), read by the *Note de l'analyste* page; an unknown value means *off*. In *facts only*, the agent still gathers the facts but never calls the drafter.
- **Tested on:** tested on 29 November 2026 on the prototype (laptop as staging) by team ALAN: drafts → facts only → off, each switch checked on the *Note de l'analyste* page in under 10 seconds (`MODE_REDACTION` set, app restarted).

## 7. Data
- **Training data:** Assemblée nationale open data (Licence Ouverte), 16th and 17th legislatures: 14,020 public votes, 2.03 M nominative votes; real and public. The drafter's dataset is distilled: a teacher model (Gemini 3.1 Pro) writes notes from facts JSON, a judge (Gemini Flash) and form checks filter them; 147 of 150 kept (117 train, 30 eval: one vote in four, split by a hash of the vote id).
- **Evaluation data** (`docs/product/evals/eval_set_v0.csv`): **50 synthetic cases** (fictional MPs, groups and bills) built by rules in the facts contract; labels written by the generator before any run, **never used for tuning**. Graded by two LLMs and an LLM judge (`docs/product/evals/report_v0.md`).
- **Personal data:** the public votes of named MPs, public and tied to their office (legitimate interest); no client data in prompts. Traces in Langfuse, 12 months (`docs/product/governance.md`).

## 8. Eval result v0
*"28 of 40 drafts got a votes section two graders would send without a major edit — criterion 60 %; 10 of 10 refusals; 3 drafts with a claim beyond the facts."* **Synthetic run** (synthetic cases, Claude Haiku as drafter, two LLM graders, LLM judge): `docs/product/evals/report_v0.md`. The online fact check is needed to meet the "no absent fact" guardrail.

**Measured on real votes** (pipeline 2, run `analyste-scrutin-redacteur-20261127125849`, 27 November 2026): on the 30 eval votes of the drafter's dataset, judged by Gemini Flash plus form checks, our LoRA drafter (Phi-3.5-mini) keeps **15 of 30 notes (50 %, 95 % CI [33 %; 67 %])** faithful and well formed, against 1 of 30 for the base model (McNemar p ≈ 1e-4). Gate 2 asks for 60 %, so the adapter is not registered and Gemini Flash stays the drafter, as the brief planned (our LoRA in production: WON'T this time).

## 9. What we would build next
1. The three [to build] items: request validation, online fact check, approve / edit / reject with the decision logged.
2. A fifth Streamlit page: flag rate vs real dissent by political group, and PR-AUC on the last four sitting weeks.
3. Detect the ended votes on followed bills automatically, instead of the analyst picking them.
