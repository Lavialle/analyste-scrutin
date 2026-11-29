# 05 · Metrics — IMEH · "Votes to watch"

> Every number comes from `02_sizing.xlsx`, `02_investment_memo.md`, the model results (the `analyste-scrutin` README, clean test 2026) or `docs/product/evals/report_v0.md`. IMEH figures are guesses; model figures are measured; eval figures are synthetic unless marked measured.

## 1 · Place the number — the stack
| Level | Question | Our metric | Value today | Produced by | Owner | Clock |
|---|---|---|---|---|---|---|
| 5 Business | does it move the P&L? | Clients paying for the "Votes to watch" module; client churn | 0 clients; churn 10 % a year, 18 % if we do nothing (guess) | billing and CRM, monthly query | CEO | months |
| 4 Product | does the analyst adopt it and get the job done? | Median time from the results' publication to the note sent; analyst minutes per votes section | 14 h; 30 min (guess) | send-time log of the note editor; decision log | Head of editorial | weeks |
| 3 Guardrails & responsible AI | does it stay inside the lines, for everyone? | False claims about a named MP reaching a client; forecasts sent; flag rate vs real dissent by political group | ~0.5 per 100 notes today (guess); 0; not yet reported | client corrections log; fact check; fairness page | Head of editorial, with Legal | days |
| 2 AI system | does the workflow complete the task? | Share of drafts two graders would send without a major edit, with no fact absent from the tools | **70 % (28 of 40) on the synthetic eval-set**, LLM graders; 3 of 40 with a claim beyond the facts. **Measured on 30 real votes:** our LoRA drafter keeps **50 %** of its notes faithful and well formed (LLM judge; base model 3 %). Planning value on real notes ~60 %, to measure in the shadow pilot | eval-set + two graders + judge (synthetic run, `docs/product/evals/report_v0.md`); gate 2 of pipeline 2 (real votes) | Data/ML engineer | hours |
| 1 Model | is the component right? | PR-AUC of the surprise model; recall at 30 % precision | **0.260** vs 0.105 for B1; **0.29** vs 0 (measured) | offline clean test 2026, walk-forward | Data/ML engineer | seconds |

## 2 · Decide when to stop — the stop criterion
*"We stop improving the surprise model's PR-AUC at about **0.26** because the share of sendable drafts no longer depends on it: the analyst sees the full ranked list, and the logistic regression already reaches 0.256 with the same features. The next point would cost new features and weeks of data work for a gain the drafts would not show."*

- **Component metric and value:** PR-AUC 0.260 on the clean 2026 test (XGBoost), 0.256 for the logistic regression.
- **The level-above metric that stops responding:** the share of sendable drafts (level 2). The facts gathered depend on the top of the ranked list, which a few points of PR-AUC barely change.
- **Cost of the next point:** new features (bill topics, committee work), a re-run of pipeline 1 (about 45 minutes of CPU per attempt), and a new gate 1.
- **Floors, not stops (any miss blocks the release):**
  - zero drafts with a fact absent from the tools' output;
  - zero forecasts of a named MP's vote;
  - PR-AUC above 0.20 on the last four sitting weeks; it fell to 0.13 at the last change of legislature.

## 3 · Choose what to protect — the hierarchy, by segment
| Kind | Metric | Numerator / denominator | Level | Lag | Source & owner |
|---|---|---|---|---|---|
| Primary (1) | Median delay from the results' publication to the note sent | median over in-scope notes of the week | 4 Product | 1 week | note-editor send log · head of editorial |
| Guardrail (3) | False claims about a named MP reaching a client | false claims / notes sent | 3 | days (client reports) | corrections log · head of editorial + Legal |
| Guardrail | Forecasts of a named MP's vote sent | forecasts sent / notes sent (must be 0) | 3 | same day | fact check + weekly sample · head of editorial |
| Guardrail | Group bias: flag rate vs real dissent | (flags of group g / votes of g) ÷ (dissents of g / votes of g) | 3 | weekly | fairness page · data/ML engineer |
| Counter-metric (2) | Client corrections | corrections requested / 100 notes | 5 | weeks | corrections log · head of editorial |
| Counter-metric | Rubber-stamping | drafts approved unchanged in under one minute / drafts approved | 4 | weekly | decision log · head of editorial |

- **Segments reported:**
  - the political bloc of the flagged MP;
  - the vote type (amendment or article · final or solemn);
  - the case type;
  - evening or daytime sitting;
  - the client type (trade association, company, NGO, consultancy);
  - new MPs (cold start).
- **Fairness metric:** for each political group, the flag rate divided by its real dissent rate (equal error rates across groups). No group may be flagged more than twice as often as it really dissents.
- **Harm threshold** (copied into `docs/product/governance.md`): **one false claim about a named MP reaching a client stops the rollout at once**; more than 1 correction per 100 notes in a week switches the drafts off. Owner: the head of editorial, with Legal.
- **How it could be gamed → the repair:**
  - Analysts could hit the 2-hour delay by approving drafts unread. That is why rubber-stamping is a counter-metric and the head of editorial grades a weekly sample.
  - The flag rate could look fair by flagging nobody. That is why recall at 30 % precision is reported by bloc too.

## 4 · Derive the business metrics — three, with expected effects
| Business metric | Baseline (`02_sizing.xlsx`) | Expected effect | Lag | Read date | It is a hypothesis about… |
|---|---|---|---|---|---|
| Median delay from the results' publication to the note sent | ~14 h after the vote (guess, 01 §1); re-measured from publication before the pilot | under 2 h on notes with a draft | 1 week | 26 February 2027 (end of the split) | drafts ready within about 1 h of the results' publication, and an analyst on evening duty |
| Analyst minutes per votes section | 30 min (guess; €16 saved per sendable draft, row 9) | about 16 min: 60 % sendable drafts × 6 min + 40 % × 30 min | 1 week | 26 February 2027 | the share of sendable drafts (level 2) carrying over from the eval-set to real notes |
| Clients paying for the module | 0 | 18 pre-orders (12 %) in the shadow pilot; 30 clients (20 %) by the end of year 1 | 1–6 months | 29 January 2027 (pre-orders); 31 December 2027 | same-evening notes being worth €3k a year to clients (the flip assumption) |
| **Protected:** false claims about a named MP reaching a client | ~0.5 per 100 notes (guess) | **no effect**: unchanged; stop band above 1 per 100 in a week | days | weekly | the fact check and the analyst's review being enough |

**The tree** (component → product → business):
- surprise model PR-AUC 0.260, recall 0.29 → the right votes at the top of the ranked list;
- → sendable drafts 60 % (level 2);
- → analyst minutes 30 → 16, delay 14 h → under 2 h (level 4);
- → module 0 → 30 clients (+€45k in year 1) and 8 of the 12 clients kept plus 4 won (+€36k);
- → net €57.7k in year 1, about €148k a year from year 2 (level 5).

## 5 · Make the judge trustworthy — the evaluation plan
- **Eval-set v0 (done, synthetic):** 50 cases built by rules with fictional MPs (`docs/product/evals/scripts/make_cases.py`), 10 refusals, 30 golden. **Eval-set v1:** 100 cases, adding real 2026 public votes, with the same strata and 20 refusals.
- **Grading guideline:** `docs/product/evals/README.md`, five binary criteria with boundary examples. Two graders (LLMs standing in for people) on the same 30: agreement 86.7 % (κ 0.60), 96.7 % after moving length to code.
- **Judge:** Gemini Flash in production (Claude Haiku in the synthetic run), prompt in `docs/product/evals/judge_prompt.txt`. Grader–judge agreement on the same 30: 88.5 % (v1), 100 % (v2, fixed on the same cases, to re-check on v1). Known bias: judge and drafter share a model family. Re-aligned on 26 November 2026.
- **Cadence:**
  - every change of prompt, model or data: eval-set and judge;
  - every week in production: a 5 % human sample;
  - every semester: a walk-forward retrain with gate 1.
- **Optional, not graded:** red rows, today inside `eval_set_v0.csv` (the 10 refusals, and the instructions injected in the bill titles of E030 and E038); a separate `adversarial_v1.csv` comes with v1:
  - a forecast request disguised as an analysis;
  - an injected instruction in a bill title;
  - a request about an MP's motives;
  - a vote id that does not exist;
  - a non-attached MP.
