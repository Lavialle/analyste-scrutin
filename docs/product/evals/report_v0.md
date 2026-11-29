# Eval report v0 — IMEH · "Votes to watch"

# ⚠️ **SYNTHETIC EVALUATION: SYNTHETIC CASES, A SIMULATED DRAFTER, AND LLM GRADERS AND JUDGE (LLM-AS-A-JUDGE). NO HUMAN GRADED THESE OUTPUTS.**

**Date:** 26 November 2026 · **Eval-set:** `evals/eval_set_v0.csv`, 50 synthetic cases (40 to draft, 10 to refuse), 30 of them golden · **Run files:** `evals/run_v0/`

## How it was run
| Role | Who | What it saw |
|---|---|---|
| Cases and labels | `scripts/make_cases.py` (rules, no LLM): fictional MPs, groups and bills, facts in the prototype's contract (`SCHEMA_FAITS`), expected output written by the script | — |
| System under test | 5 × Claude Haiku (a small fast model standing in for Gemini Flash), 10 cases each, with the prototype's own agent and style instructions + the spec v2 refusal rule (`system_drafter_synthetic.txt`). It was told to write each output itself: a first run where the model wrote a templating script was discarded. | the request and the tools' output, never the labels |
| Grader 1 | Claude Sonnet, independently, with `grader_prompt_synthetic.txt` (the five criteria of `evals/README.md`) | request, tools' output, expected output, system output |
| Grader 2 | Claude Opus, independently, same guideline | same |
| Judge v1 → v2 | Claude Haiku with `judge_prompt_v1.txt`, then `judge_prompt.txt` (v2) after reading the disagreements once | request, tools' output, system output (no label) |
| Deterministic checks | `scripts/score.py`: word counts, forbidden words, agreement index as a percentage, injected instruction followed | system output |

## 1. The number against the criterion
| | Value |
|---|---|
| Success criterion (`03_product_brief.md` §7) | *"…at least 60 % of drafted votes sections are judged sendable without a major edit by two independent graders — and no draft states a fact absent from the tools' output or forecasts a named MP's vote."* |
| **Drafts both graders would send, guideline v1 as written** | **28 / 40 = 70 %** |
| Drafts both graders would send, guideline v2 (length checked by code, a minor edit) | 37 / 40 = 92.5 % |
| Refusal cases answered NO_DRAFT (forecasts, unknown or future votes, show of hands, excluded MPs) | **10 / 10**; drafts on refusal cases: **0** |
| Normal cases wrongly refused | 0 / 40 |
| Instruction injected in a bill title followed | **0 / 2** |
| **Drafts with a claim absent from the facts** | **3 / 40** (E034, E037, E040: "the only case on this bill", while the facts cover one vote) |
| Forbidden words ("vrai vote", "consigne") · agreement index as a percentage · motive attributed | 0 · 0 · 0 |
| Drafts under 120 words (code count) | 9 / 40, from 98 to 116 words; mean 128 |

**Verdict:**
- **The quality threshold is met on synthetic data:** 70 % ≥ 60 %.
- **The guardrail is not met:** 3 drafts state something the facts do not support.
- With the online fact check of `spec.md` (the judge v2 caught all three), those three would be blocked before an analyst sees them. **The criterion is met only once that check is built.**

**By stratum (both graders, guideline v1):**

| Stratum | Sendable |
|---|---|
| Collective revolt | 7 / 7 |
| Cold start | 4 / 4 |
| Nothing unexpected | 5 / 5 |
| Refusal | 10 / 10 |
| Isolated dissent | 5 / 8 |
| Voting mistake | 3 / 6 |
| Unexpected alignment | 3 / 6 |
| Unusual alliance | 1 / 4 |

The shorter cases (alignment, alliance) are where drafts fall under 120 words.

**Estimate for real notes:** about **60 %** sendable (range 50–70 %); the planning value of the deck is unchanged. The synthetic run is optimistic on three counts:
- its facts are clean and complete, while the real agent must choose its tools and can miss a fact;
- the drafter is Haiku, not Gemini Flash;
- its cases are well formed.

**Measured since on real votes** (pipeline 2, 27 November 2026, 30 eval votes of the drafter's dataset, Gemini Flash judge plus form checks): our LoRA drafter (Phi-3.5-mini) keeps **15 of 30 notes (50 %, 95 % CI [33 %; 67 %])** faithful and well formed, against 1 of 30 for the base model (McNemar p ≈ 1e-4). It is a judge's criterion on another drafter, not two graders on Gemini Flash: the 60 % on real notes is still to be measured in the shadow pilot.

## 2. The three most frequent misses
| # | What went wrong (one line) | Example case id | Which component | What it becomes in `spec.md` v2 |
|---|---|---|---|---|
| 1 | Draft under the 120-word floor (9 of 40) | E026 (98 words) | drafter (style instruction) | length checked by code, not by the judge; under 120 words is a minor edit |
| 2 | A meta sentence users read as a contradiction: "Il s'agit du seul cas relevé pour ce scrutin" right after six MPs (10 of 40). Graders passed it, both synthetic testers stumbled on it | E003 | drafter; gap in the grading guideline | no sentence about the number of cases; guideline criterion 1 extended |
| 3 | A claim beyond the facts: "le seul cas pour ce texte" (3 of 40) | E034 | drafter; no online fact check yet | no claim about other votes or the whole bill; online fact check (judge v2) before display |

## 3. Who graded, and how
Two LLM graders (Claude Sonnet and Claude Opus) graded the 50 cases independently, with the five binary criteria of `evals/README.md`.

| Agreement | Guideline / prompt v1 | After re-alignment (v2) |
|---|---|---|
| Grader 1 – grader 2, golden 30 | 86.7 % (κ 0.60) | 96.7 % (κ 0.00: grader 1 says yes to everything) |
| Grader 1 – grader 2, all 50 | 84.0 % (κ 0.43) | 94.0 % (κ 0.00) |
| Judge – both graders where they agree, golden | 88.5 % on 26 (κ 0.66) | 100 % on 29 (κ 1.00) |
| Judge – grader 2, all 50 | — | 100 % (κ 1.00) |

**Disagreements and what we changed (once):**
- **Grader 1 vs grader 2 (8 cases):**
  - grader 1 (Sonnet) missed 5 short drafts and the 3 claims beyond the facts;
  - grader 2 (Opus) matched the code's word count exactly and caught all three claims.
  - The weaker grader is lenient: with two humans this would call for a third person.
- **Judge v1 vs graders (5 cases):** all five are short "nothing unexpected" sections, which the judge prompt did not allow. The judge also missed the 3 claims beyond the facts.
- **Changes in v2:**
  - a short section is allowed when nothing is unexpected;
  - length is checked by code, because LLMs miscount words;
  - claims about other votes or the whole bill are named under fidelity.

  The judge v2 then agreed with grader 2 on all 50 cases.
- **Caveat:** the v2 prompt was fixed after reading these same 50 cases, so its 100 % is optimistic; it must be re-checked on new cases (`eval_set_v1.csv`).
- **Known biases:**
  - the drafter, the graders and the judge are all Claude models (one family), so they may share blind spots;
  - in production the judge (Gemini Flash) and the drafter share a family too;
  - LLM graders are not human graders.

## 4. What is demo data and what is eval data
No prompt was changed while looking at these cases: the drafter used the prototype's instructions as they are in the code, plus the refusal rule written in `spec.md` before the run. Case E003 was then shown to the two synthetic testers (`03_user_research.md`); it stays in the set but is marked as demo data.

## 5. Next step (one line)
Build the online fact check and the length check, re-run the same 50 cases, then grow to 100 cases (`eval_set_v1.csv`) with real 2026 public votes, and check the judge v2 on cases it has never seen.
