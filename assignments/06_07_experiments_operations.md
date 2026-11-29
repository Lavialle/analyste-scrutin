# 06_07 — Experiments & operation · IMEH · "Votes to watch"

> Every number comes from `02_sizing.xlsx`, `05_metrics.md` or `docs/product/evals/report_v0.md`. Every owner is a role that exists at IMEH. Every threshold has a clock.

## §1 Prove the effect — hypothesis, unit, design

**Hypotheses** (one per business metric of `05_metrics.md` §4):

1. If analysts get an agent draft for the in-scope notes, the **median delay from the results' publication to the note sent** moves from about 14 h after the vote to **under 2 h** by 26 February 2027. This must hold without false claims about a named MP reaching a client (stop at one), and without client corrections exceeding 1 per 100 notes in a week.
2. If analysts get an agent draft, **analyst minutes per votes section** fall from 30 to at most **18 (−40 %)** by 26 February 2027. Rubber-stamping (drafts approved unchanged in under one minute) must not rise above the shadow weeks' level.
3. If clients receive a same-evening sample note during the shadow pilot, **at least 18 of 150 (12 %) pre-order the module** by 29 January 2027, without any complaint that the sample contained a false claim.

**Unit of randomisation:** **the note**, meaning one bill in one sitting, for one client.
- *Why not the analyst:* with 8 analysts, there are too few units.
- *Why not the client:* pre-orders and churn are client-level and slow. Hypothesis 3 is read in the shadow pilot instead, not in the split.
- *Where the treatment leaks:* analysts write both kinds of notes and learn from the drafts, so the hand-written notes also get faster. The measured gain is a floor.

**Design:**
- **4 sitting weeks in shadow mode** (from 4 January 2027): the agent drafts every in-scope note, nothing it drafts is sent. We measure the share of sendable drafts and collect the module pre-orders from a sample note.
- **Then a split of 4 sitting weeks** (from 1 February 2027): half of the in-scope notes get a draft, half are written by hand, assigned at random.
- **Then 100 % with a 5 % holdout** without drafts.

*What it cannot see:*
- the analysts' learning (above);
- a client's reaction to faster notes, since each client receives notes from both arms;
- the long-term churn, read only at 12 months.

## §2 Decide before — duration and decision rule

**Smallest improvement that still justifies the agent:** **−40 % of analyst minutes** and **same-evening notes (under 2 h)**.
- −40 % is about what 60 % sendable drafts give (30 → 16 min, §4 of `05_metrics.md`).
- Below it, the time saved (€17.7k in year 1) shrinks and the case rests only on the module.
- The 2-hour delay is what the module sells.

**Slowest guardrail → how long we run:** false claims reaching a client are rare (about 0.5 per 100 notes, guess), and a 4-week split cannot measure a change in so rare an event.
- So the guardrail is not tested statistically: it is a **hard stop at one**, backed by the fact check on 100 % of drafts and the weekly sample.
- The duration is set by the Assembly's calendar: **4 sitting weeks**, so that both evening and daytime sittings of each week day are covered.
- The split must end in February 2027: the Assembly usually suspends its sittings during a presidential campaign.

| Input | Value | Source |
|---|---|---|
| Baseline: an outcome that exists with and without the agent | median delay ~14 h; 30 analyst minutes per votes section | `02_sizing.xlsx` row 9; 01 §1 |
| Smallest rise worth acting on | −40 % of minutes; delay under 2 h | the case's time line (€16 per sendable draft) |
| Two risks accepted (false win · missed win) | 1 in 20 · 1 in 5 | preset in the calculator |
| **Units per group** | about 195 notes per arm over 4 weeks (available); calculator not run | 600 notes a month × 70.5 % in scope ÷ 2 arms |
| Volume per week | ~138 notes, ~97 in scope | `02_sizing.xlsx` rows 6, 18–19 |
| **Duration actually run** | 4 sitting weeks (1–26 February 2027) | the calendar; the guardrail is a hard stop |

**Pre-registered segments:**
- the political bloc of the flagged MP;
- the vote type;
- the case type;
- evening or daytime sitting;
- the client type;
- new MPs.

**Decision rule, written on 24 November 2026, before the first note:**
- **Ship** if the median delay is under 2 hours and analyst minutes fall by at least 40 %, with no false claim about an MP sent.
- **Iterate** (stay on *facts only* and fix the misses) if the delay improves but minutes fall by less than 40 %, or the sendable share on real notes is under 60 %.
- **Kill** if the delay does not improve, or if client corrections exceed 1 per 100 notes in two of the four weeks.
- **Stop early only if** a false claim about a named MP reaches a client (the harm threshold of `docs/product/governance.md`). Never on a good number.

## §3 Watch the four layers — monitoring and drift

| Layer | Metric | Threshold that pages someone | Clock | Owner | Tool, startup | Tool, large company |
|---|---|---|---|---|---|---|
| Infrastructure | agent run errors; open data not refreshed | a run fails twice in a row; no new vote data on a sitting day by 23:00 | real time | Data/ML engineer | Cloud Monitoring (GCP) · Sentry | Cloud Monitoring · Datadog |
| Model quality | PR-AUC on the last four sitting weeks; feature drift; judge fidelity | PR-AUC < 0.20; Evidently drift on group cohesion or dissent rates | weekly | Data/ML engineer | Langfuse · Evidently | Langfuse self-hosted · Datadog LLM |
| Product & guardrails | drafts blocked by the fact check; rubber-stamping; flag rate vs real dissent by group | a group flagged > 2× its real dissent; any forecast sent | daily | Head of editorial | Streamlit page + DuckDB · Looker Studio | warehouse + Looker / Power BI |
| Business | median delay; module pre-orders and subscriptions; churn | delay above 2 h two weeks running; corrections > 1 per 100 notes in a week | weekly / monthly | CEO (head of editorial for the delay) | weekly query + sheet | BI dashboard |
| Paging | — | — | — | analyst on evening duty | Slack webhook | PagerDuty |

**Where it runs:**
- **The demo:** the Streamlit app on our laptop (`make app`).
- **The pilot:** the app on Cloud Run in the same GCP project as the pipelines and the Vertex endpoint, since the data and the models are already there.
- Secrets live in `.env`, never in Git, and every paid action asks for `CONFIRM=1`.
- The course's starter uses FastAPI; ours is Streamlit, with the same four layers.

**Release path and gates:**
- **dev**, every commit: `make check` (lint, types, tests, including the forbidden-features test and the dependency test).
- **staging**, every change of prompt, model version or data snapshot: the frozen eval-set and the judge, shadow mode, rollback tested.
- **production by steps:** internal analysts → one analyst (about 5 % of notes) → 50 % split → 100 % with a 5 % holdout. Each step is guarded by the thresholds above.

**First drift expected:** **concept drift** when groups recompose. The last change of legislature halved the PR-AUC (0.26 → 0.13), and a dissolution after the 2027 presidential election would start a new one.
- *Signal:* PR-AUC on the last four sitting weeks, and Evidently drift on cohesion and dissent rates.
- *What we re-run:* the walk-forward retrain with gate 1. The frozen eval-set is re-run on every new model or Gemini version.

## §4 Contain the incident — trace, classes, rollback

**Trace: one Langfuse (OpenTelemetry) trace per draft, one span per step:**
1. `request`: vote id, client bill, timestamp, prompt / model / data-snapshot versions, latency, cost.
2. `surprises`: the ranked votes and their scores.
3. One span per tool call: the arguments, the rows returned, empty or error.
4. `rediger`: the drafter used (endpoint version or Gemini fallback), tokens.
5. `check`: fidelity, absent facts, forbidden words.
6. `human_decision`: approved, edited or rejected, minutes, thumbs, judge score, human grade if sampled.

Spans 1 to 4 and the thumbs are built today; `check` and `human_decision` are [to build].

**The one-page dashboard: five panels and the question each answers:**
1. **Stat tiles** (median delay, corrections per 100 notes, drafts blocked): am I paged?
2. **Line over time** (sendable share per week): is it getting worse?
3. **Histogram of surprise scores**, this week vs last: is the model drifting?
4. **Bars by political group**, flag rate vs real dissent: is one group singled out?
5. **Worst-cases table** (rejected drafts and their reason): what do we fix on Monday?

Built with a fifth Streamlit page reading DuckDB, plus Langfuse's own views.

| Class | Example on our agent | Action |
|---|---|---|
| Caught | The fact check blocks a draft that gives a percentage absent from the facts; an analyst rejects a draft that calls a voting mistake an isolated dissent | count · weekly review · a spec line if it repeats |
| Sent wrong | A note goes out without a vote correction published the next morning | correction in the next note · a line in the corrections log · weekly review |
| Harmful (above the harm threshold) | A note sent to a client says a named MP broke with their group when they did not; or a note forecasts a named MP's vote | **off now** · correction to the client the same day · incident report · Legal and the DPO informed |
| Outage | Gemini or Vertex down; open data not published | automatic: no draft, the ranked list stays; analysts write by hand |

**Rollback plan**

| Field | Ours |
|---|---|
| 1 · Trigger | one false claim about a named MP reaching a client, or > 1 correction per 100 notes in a week → *off*. PR-AUC < 0.20 or a group flagged > 2× its real dissent → *facts only* |
| 2 · Who decides (day / night) | head of editorial / analyst on evening duty |
| 3 · The action | *facts only* (suggest-only: ranked list and facts, no draft) → *off* (panel hidden); redeploy the previous prompt or model version if a release caused it |
| 4 · Time to execute | under 15 minutes |
| 5 · What people see | analysts: a banner "drafts paused", then the panel disappears; clients: nothing changes, notes are written by hand as before |
| 6 · Last tested | tested on 29 November 2026 on the prototype (laptop as staging) by team ALAN: drafts → facts only → off, each switch checked on the *Note de l'analyste* page in under 10 seconds (`MODE_REDACTION` set, app restarted). Next test: 4 January 2027 |

## §5 Own the system — the five owners

| Decision | Owner (role) | Written where |
|---|---|---|
| Run an experiment on real users | Head of editorial signs; the DPO reads | §1–§2 · `docs/product/governance.md` |
| Read the weekly numbers and act | Head of editorial (product and guardrails); data/ML engineer (model) | §3 |
| Press the switch (day / night) | Head of editorial / analyst on evening duty | §4 · `docs/product/governance.md` |
| Approve a release (prompt, model, data) | Head of editorial, after the data/ML engineer re-runs the eval-set and the judge | `docs/product/evals/README.md` |
| Keep the trace; answer a customer, an MP or a regulator | The data team keeps it 12 months; Legal answers | `docs/product/governance.md` |

*Copied into `docs/product/governance.md` (Sessions 6 and 7):* who signs an experiment, who presses the switch, where the trace lives and for how long.
