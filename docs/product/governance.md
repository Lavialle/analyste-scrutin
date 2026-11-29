# Governance — our living file

> Created for Assignment 1, one line added every session. One question at the oral is drawn from this file.
> Answers are provisional: write what you know today, and mark what you still have to check.

## Session 1 — the six questions
| # | Question | Our answer (provisional) | To check with |
|---|---|---|---|
| 1 | **EU AI Act:** which risk tier is our agent in, and why? | **Probably minimal or limited risk.** It assists analysts in a B2B setting, and every draft is reviewed by a person. Annex III 8(b) (high risk) covers systems meant to influence voting behaviour in elections or referenda. We explain parliamentary votes after the fact, and our first guardrail forbids pre-vote forecasts, which keeps us away from that line. Transparency: each note says the votes section was drafted with AI and reviewed by an analyst. *To check: whether art. 50 applies to B2B notes that clients may republish.* | Legal |
| 2 | **Data:** whose data does it use, and on what legal basis? | Assemblée nationale open data (Licence Ouverte): the public votes of named MPs. These are personal data (GDPR), but public and tied to a public office. **Legal basis: legitimate interest (art. 6(1)(f)).** No client personal data goes into the prompts. Clients' watch-lists stay in IMEH's systems. *To check: retention period of the traces.* | DPO |
| 3 | **Accountability:** who is accountable when it is wrong — and where is the human? | **IMEH answers for every note it sends** (Moffatt v. Air Canada, 2024 BCCRT 149). The analyst approves every draft (L2). The head of editorial owns the switch and signs the launch. | Head of editorial |
| 4 | **Never:** what must it never do? | **Never forecast how a named MP will vote before a vote.** Never attribute a motive. Never state a fact absent from the tools' output: a fact contract plus a fidelity judge. | — |
| 5 | **Explainability:** explainable to whom? | **To the analyst:** the facts with their figures, the surprise score, and a link to the Langfuse trace. **To the client:** every claim traceable to a public vote. **To an auditor:** the trace of every draft, kept 12 months (decision, to confirm with the DPO). | Head of editorial |
| 6 | **The people it cannot serve:** what happens to them? | The model cannot score some cases. Each is flagged (`motif_exclusion`), and the analyst writes it by hand as today: votes by show of hands (not nominative), non-attached MPs, groups with no clear majority position, delegated votes, and new MPs with no history (cold start: less reliable scores, flagged). | — |

## Session 2 — the cost of error
- **Which cost-of-error line is a legal or reputational risk, not just money?**
  - A false claim about a named MP, sent to a client on a major bill (sizing row 31, base €1,200 per error). It is reputational for IMEH's neutrality and potentially legal (defamation).
  - A forecast of a named MP's vote (row 32, base €10,000 per error, out of scope). It could be used to target lobbying before a vote.
- **Who in the company owns that risk?** The **head of editorial**, with **Legal** for defamation.

## Session 3 — data and trust level

### The six-question data audit
| # | Question | Our answer | Source type | To check with |
|---|---|---|---|---|
| 1 | **Provenance**: where does each row come from, who collected it, when? | Assemblée nationale open data (data.assemblee-nationale.fr): public roll-call votes with each MP's position, MPs, groups, vote corrections (*mises au point*). Downloaded by `make fetch-an`, 16th and 17th legislatures. Three small reference tables (political blocs, governments, support for the government) are built by us in `data/referentiel/`. | measured | — |
| 2 | **Volume & labels**: how many rows, labelled by whom, with which guideline? | **14,020 public votes, 2.03 M nominative votes.** The label `dissident` is computed by a rule written in `data/labels.py`: the MP voted differently from the majority of their group. No person labels it. About **3.2 %** are positive. The drafts' eval-set is labelled by two team members with the guideline in `evals/README.md`. | measured · eval-set planned | — |
| 3 | **Coverage**: which segments vs the users we ship to? | Assemblée nationale only (no Senate, no European Parliament). Public roll-call votes only: votes by show of hands are not nominative and are absent from the data. Excluded from scoring: non-attached MPs, tied groups, groups with fewer than 2 voters, Congress. Delegated votes are excluded from training but kept in the MPs' history. French only. | measured | — |
| 4 | **Rights**: legal basis, what the contract allows, retention | Reuse under the Licence Ouverte (Etalab). The votes of named MPs are personal data, but public and tied to a public office: **legitimate interest, GDPR art. 6(1)(f)**. Clients' watch-lists are client data under contract: they choose which notes get a votes section, and they are never sent to the LLM. Traces kept **12 months** (to confirm). | analogy | DPO |
| 5 | **Leakage**: can a row reappear in the test set, or in another customer's answer? | Features are computed strictly before the vote. A forbidden list (group position, majority share, vote corrections) is checked in code. Walk-forward validation; Optuna sees only pre-2026 data. The drafter's train/eval split is a stable hash of the vote id, so one vote cannot sit on both sides. No client data enters a prompt, so no client can leak into another client's note. | measured (tests in `tests/`) | — |
| 6 | **Freshness**: how old is it, does that world still exist? | Open data published daily. Groups recompose: a model trained on the 16th legislature loses half its PR-AUC on the 17th (0.26 → 0.13). Scores are recomputed each semester on a model trained on the previous semesters only, and Evidently reports the drift. | measured | — |

- **Purpose limitation (GDPR art. 5):** we use public votes to explain, after the fact, the unexpected votes in the session notes clients pay for. We do not use them to profile MPs for lobbying targets, and we never forecast a named MP's vote. Facts and notes are cached on disk; traces are kept 12 months, then deleted.
- **Isolation between customers:** the agent reads public data only, through six DuckDB tools on Parquet files. There is no index of client documents. The analyst assembles each note for one client, so one client's watch-list cannot appear in another client's note.
- **Known gaps by segment:**
  - new MPs (by-elections, replacements): little history, so less reliable scores;
  - small groups: noisier cohesion;
  - groups created during the 17th legislature: short history;
  - non-attached MPs: excluded.

  PR-AUC by political bloc is **not yet reported**. It will be, on the same clean 2026 test set (see `05_metrics.md` §3).

### Trust level per step (same scale as Session 1)
| Step | Level | Why (cost of an error) |
|---|---|---|
| Detect that a public vote on a followed bill has ended | **L4** | A missed vote is caught by the analyst's daily check; about €100 per error. |
| Score every MP's vote for surprise | **L4** | Internal batch, nothing leaves IMEH; a bad score only reorders the list. |
| Choose the votes to flag and gather the facts | **L3** | The analyst always sees the full ranked list and can open any vote. |
| Draft the votes section | **L2** | A false claim about a named MP on a major bill costs about €1,200 and IMEH's neutrality. |
| Send the note to the client | **Person only** | IMEH answers for what it sends (Moffatt v. Air Canada, 2024). |
| Answer a request to forecast a named MP's vote | **Never** | Out of scope by decision (sizing row 36). |

## Session 4 — human checkpoints and the override switch
- **Human checkpoints ⊘:**
  - **approval**: the analyst approves, edits or rejects every draft before it is sent (L2);
  - **abstention**: the agent returns *no draft* when facts are missing, the fact check fails, or the request is not about a public vote that has ended. The analyst then writes the section by hand, as today;
  - **sampling**: the head of editorial reads a sample of sent notes every week (the supervision line of `02_sizing.xlsx`).
- **The switch ⏻:** three positions, *drafts · facts only · off*, for all notes at once. The **head of editorial** owns it, day and night, and must be able to turn it in under 15 minutes. Built as the environment variable `MODE_REDACTION`; tested on 29 November 2026 on the prototype (laptop as staging) by team ALAN: drafts → facts only → off, each switch checked on the *Note de l'analyste* page in under 10 seconds (`MODE_REDACTION` set, app restarted).
- **Where eval data is stored:** `evals/` in this repository. It holds public votes and the team's labels only, with no client data. Langfuse traces sit in IMEH's Langfuse project; the data team and the head of editorial can read them.

## Session 5 — counter-metrics, segments, harm threshold
- **Counter-metrics:** client corrections per 100 notes (lagging, weekly) and the share of drafts approved unchanged in under one minute (rubber-stamping).
- **Segments reported:** the political bloc of the flagged MP, the vote type (amendment or article · final or solemn), the case type (the five cases), evening or daytime sitting, the client type (trade association, company, NGO, consultancy).
- **Fairness metric:** for each political group, the flag rate divided by the group's real dissent rate. No group may be flagged more than twice as often as it really dissents.
- **Harm threshold:** **one false claim about a named MP reaching a client stops the rollout at once**, and more than 1 correction per 100 notes in a week switches the drafts off. Owner: the **head of editorial**, with Legal for defamation.

## Sessions 6 and 7 — experiments, switch, trace
- **Experiments on real users.** Any experiment that changes what clients receive is signed by the **head of editorial** and read by the **DPO** before it starts. The decision rule and the harm threshold are written before the first note (`06_07_experiments_operations.md` §2; rule written on 24 November 2026).
- **The switch.** The **head of editorial** can move the system to *facts only* or *off* by day; the **analyst on evening duty** can do it by night. Last tested: 29 November 2026. Next test: at the start of the shadow pilot (4 January 2027).
- **The trace.** One trace per draft (every tool call, the facts, the draft, the analyst's decision), kept **12 months** in IMEH's Langfuse project. The **data team** keeps it, and **Legal** answers a client, an MP or a regulator from it. IMEH answers for every note it sends.

## Session 8 — who signs the launch
- This launch (shadow pilot from 4 January 2027, then a split on half of the notes from 1 February 2027) is signed by the **head of editorial** and the **CEO**. The **DPO** has read the protocol.
- Do people talk directly to the AI? **Not applicable: a person, the analyst, approves and sends every note.** Each note still says that its votes section was drafted with AI and reviewed by an analyst (Session 1 decision).
- The rollback plan (`06_07_experiments_operations.md` §4) was last tested on 29 November 2026 by team ALAN. Next test: 4 January 2027, before the shadow pilot.
