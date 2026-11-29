# Launch memo — IMEH "Votes to watch" — 26 November 2026

> One page. IMEH is fictional: its figures are guesses (`02_sizing.xlsx`); model figures are measured; eval figures are pending and marked.

## 1 · Decision
**Conditional go.** It covers step 0 (shadow pilot, 4 sitting weeks from 4 January 2027) and then step 2 (split on 50 % of in-scope notes, 4 sitting weeks from 1 February 2027). Two conditions:
1. On the eval-set, at least **60 %** of drafts are sendable and **none** invents a fact.
2. In the shadow pilot, at least **18 clients (12 %)** pre-order the module. This is checked before we spend the €25k of integration.

The next decision is read on **29 January 2027** by the head of editorial and the CEO.

**Budget we ask for:** **€38.8k a year**, the fixed costs of `02_sizing.xlsx`:
- the head of editorial sampling drafts (€10.5k);
- integration into the note editor (€25k over 3 years, €8.3k a year);
- evaluation (€8k);
- monitoring and night on-call (€6k);
- re-evaluation at model changes (€6k).

Tokens cost about €30 a year.

## 2 · Evidence
- **Eval v0, synthetic** (50 synthetic cases, a simulated drafter, two LLM graders and an LLM judge, agreement 86.7 % / 88.5 % on the golden 30): **28 of 40 drafts sendable (70 %)** against *"at least 60 % sendable without a major edit, no fact absent from the tools, no forecast"*. All 10 refusals answered NO_DRAFT, and 0 injected instructions were followed. **But 3 drafts made a claim beyond the facts**, so the online fact check must be built first. Planning value on real notes: ~60 %.
- **Measured on real votes** (pipeline 2, 27 November 2026, 30 eval votes, Gemini Flash judge plus form checks): our LoRA drafter (Phi-3.5-mini) keeps **15 of 30 notes (50 %, 95 % CI [33 %; 67 %])** faithful and well formed, against 1 of 30 for the base model (McNemar p ≈ 1e-4). Gate 2 (60 %) is not passed, so the LoRA stays out of production, as planned, and Gemini Flash drafts. It is a judge's criterion on another drafter: the 60 % on real notes is measured in the shadow pilot.
- **Model:** the surprise model reaches PR-AUC **0.260** against 0.105 for the loyalty rule. Its recall at 30 % precision is **0.29** against 0. The gap is +0.154, 95 % CI [0.140; 0.169], so gate 1 passes (measured, clean test 2026).
- **Guardrails:** 0 drafts on the 10 refusal cases, and 3 drafts with an absent fact (blocked by the judge v2 once it runs online). They are checked on every change, plus a 5 % weekly human sample.
- **What the split will prove:**
  - the median delay falls from ~14 h to **under 2 h**;
  - analyst minutes fall from 30 to at most **18**;
  - about 195 notes per arm over 4 sitting weeks;
  - the duration is fixed by the calendar, because the rarest guardrail (a false claim) is a hard stop, not a statistical test.
- **Sizing:** the base case gives **€57.7k** in year 1 and about **€148k** a year from year 2, against a **€40k** hurdle (AI summaries of filed amendments). The expected value is €87k in year 1 and €205k in year 2. Doing nothing loses **€72k** of recurring revenue a year to faster competitors. Buying a platform for 8 analyst seats instead would cost about €30k a year and still flag no unexpected vote.

## 3 · Rollout steps
| Step | Scope | Duration | Gate (metric · threshold · read date) | Signs the next step |
|---|---|---|---|---|
| 0 | shadow: drafts on every in-scope note, none sent; sample note and pre-order to clients | 4 sitting weeks from 4 Jan 2027 | eval criterion met · ≥ 18 pre-orders · switch tested · read 29 Jan 2027 | Head of editorial + CEO |
| 1 | one analyst with drafts (~5 % of notes) | 1 week | 0 false claims · 0 forecasts · fact check working | Head of editorial |
| 2 | split: 50 % of in-scope notes with a draft | 4 sitting weeks from 1 Feb 2027 | delay under 2 h · minutes −40 % · no false claim · ship / iterate / kill on 26 Feb 2027 | Head of editorial + CEO |
| 3 | 100 % with a 5 % holdout | 6 months from 1 Mar 2027 | monthly: four layers green, drift review, module subscriptions toward 30 | Head of editorial |

## 4 · Rollback & the switch
- **Triggers:**
  - one false claim about a named MP reaching a client, or more than 1 correction per 100 notes in a week → *off*;
  - PR-AUC under 0.20 on the last four sitting weeks, or a group flagged more than twice its real dissent → *facts only*.
- **Who decides:** the head of editorial; at night, the analyst on evening duty.
- **Action:** *facts only* (no draft) → *off* (panel hidden), in **under 15 minutes**.
- **What people see:** analysts see the drafts paused; clients see nothing change, since notes are written by hand as before.
- **Last tested: tested on 29 November 2026 on the prototype (laptop as staging) by team ALAN: drafts → facts only → off, each switch checked on the *Note de l'analyste* page in under 10 seconds (`MODE_REDACTION` set, app restarted). Next test: 4 January 2027, before the shadow pilot.**

## 5 · Owners — and who signs
| Decision | Owner | Written where |
|---|---|---|
| run an experiment on real users | head of editorial signs; the DPO reads | `06_07` §1–§2 · `docs/product/governance.md` |
| read the weekly numbers and act | head of editorial; data/ML engineer for the model | `06_07` §3 |
| press the switch | head of editorial; at night, the analyst on evening duty | `06_07` §4 · `docs/product/governance.md` |
| approve a release (prompt, model, data) | head of editorial, with the eval re-run by the data/ML engineer | `docs/product/evals/README.md` |
| keep the trace, answer a client, an MP or a regulator | the data team keeps it 12 months; Legal answers | `docs/product/governance.md` |

**This launch is signed by the head of editorial and the CEO of IMEH.**

## 6 · What we do not know yet
- **Will clients pay for speed?** The module take rate is the flip assumption, and the price too: a synthetic client persona would pay about €1k a year, and year 1 falls under the hurdle below about €1.8k at 20 % take rate. Next experiment: pre-orders in the shadow pilot at two prices.
- **Do the eval-set's 60 % hold on real notes?** Next experiment: the sendable share measured in shadow mode, by case type and political bloc.
- **The publication delay of the open data.** A 2-hour note needs results within about 1 hour, and we could not measure it yet. How we will: log the publication time of every vote over two sitting weeks before the shadow pilot.
