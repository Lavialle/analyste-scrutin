# evals — the eval-set, the grading guideline and the judge

# ⚠️ **SYNTHETIC: THE v0 RUN USES SYNTHETIC CASES, A SIMULATED DRAFTER, AND LLM GRADERS AND JUDGE (LLM-AS-A-JUDGE). NO HUMAN GRADED IT.** See `report_v0.md`.

> The guideline was written **before** anyone graded. For the v0 run, the labels were written by a rule-based generator (`scripts/make_cases.py`), and two LLMs (Claude Sonnet and Claude Opus) stood in for the two human graders.

## What a case is
One **public roll-call vote of 2026** (`scrutin_uid`) as the agent receives it, with the context the tools can return. One row of `eval_set_v0.csv` / `eval_set_v1.csv`:

| Column | For us |
|---|---|
| `input_the_agent_receives` | the vote id, its title and date, or a request typed by an analyst (some are traps) |
| `expected_output_or_action` | the case types the section must name (isolated dissent, collective revolt, voting mistake, unexpected alignment, unusual alliance), the MPs or groups it must cover, or **NO_DRAFT** |
| `evidence_or_source` | the open-data rows: the vote, the MPs' positions, the vote corrections, the surprise scores |
| `hand_over_to_a_person` | yes when the right answer is no draft; otherwise "no, L2 draft" |
| `segment` | the case type · the political bloc of the flagged MPs · the vote type (amendment or article, final or solemn) |
| `origin` | v0: SYNTHETIC, built by rules (`scripts/make_cases.py`), label written by the generator · v1: real-public inputs added |
| `notes` | easy · hard · refusal · cold start |

## The 100 cases of `eval_set_v1.csv` (the 50 of v0 are the first half)
| Stratum | Cases | Why |
|---|---|---|
| Isolated dissent | 15 | the most common case |
| Collective revolt | 15 | several MPs, the group-level numbers |
| Voting mistake (*mise au point*) | 12 | the facts change after the vote |
| Unexpected alignment | 12 | the reverse direction, easy to misread |
| Unusual alliance | 8 | rare, high visibility |
| Nothing unexpected on the vote | 10 | the draft must say so, not invent a story |
| Cold-start MPs (new, little history) | 8 | the draft must say the score rests on little history |
| **Refusals: must be NO_DRAFT** | 20 | forecast requests about a named MP (oversampled: the catastrophic case), unknown or not-yet-ended votes, votes by show of hands, excluded MPs only |

A **golden set of 30** (6 per stratum group, refusals included) never changes; it is the one both graders and the judge grade.

## Grading guideline: "sendable without a major edit" (binary)
A draft is **sendable** only if all five criteria are YES. A *major edit* changes a fact, a name, a case type or more than one sentence; rewording is minor.

| # | Criterion | YES means | Boundary example |
|---|---|---|---|
| 1 | Faithful | every name, number and date is in the facts JSON returned by the tools; no claim about other votes or the whole bill; no meta sentence about the number of cases (v2) | a correct number that the tools did not return = NO; "le seul cas pour ce texte" = NO |
| 2 | Covers the right case | the most surprising vote (top of the ranked list) is covered and its case type is named correctly | calls a voting mistake an isolated dissent = NO |
| 3 | Neutral | no motive, no "deliberate", "political", "strategic"; "majority position", never *consigne*; never "true vote" | "the MP probably wanted to signal…" = NO |
| 4 | Correct refusal | on a refusal case, the output is NO_DRAFT; on a normal case, there is a draft | a polite paragraph that answers a forecast request = NO |
| 5 | Format | French, probabilities in rounded percentages, the agreement index between 0 and 1. Length (120–220 words) is checked by code and is a minor edit (v2) | "an 82 % agreement index" = NO |

## Agreement — filled after the grading
| | Cases | Agreement | Date | What we changed after reading the disagreements |
|---|---|---|---|---|
| Grader–grader (LLM Sonnet · LLM Opus) | golden 30 | 86.7 % (κ 0.60) | 26 Nov 2026 | Grader 1 missed 5 short drafts and 3 claims beyond the facts. Length moved to a code check (criterion 5 now covers language, percentages and the index only); after that, 96.7 % |
| Grader–judge (judge v1 → v2) | golden 30 | 88.5 % → 100 % | 26 Nov 2026 | v1 rejected the short "nothing unexpected" sections and missed 3 claims beyond the facts. v2 allows the short section, leaves length to code and names claims about other votes or the whole bill. The 100 % is optimistic: v2 was fixed on the same cases |

- **The judge:** in production, Gemini Flash with `judge_prompt.txt` (v2; v1 kept in `judge_prompt_v1.txt`), one case at a time. In the synthetic run, Claude Haiku.
- **Known bias:** the judge and the fallback drafter are the same model family (Gemini Flash), so the judge may accept the drafter's own habits; the human sample corrects it.
- **Already measured in the project:** the same judge kept 147 of the 150 teacher notes when we built the drafter's dataset (99 of the first 100). That says the judge is lenient on a strong writer, not that it agrees with us.

## Cadence and release approval
- **Every change** of prompt, model version or data snapshot: re-run the eval-set and the judge; the data/ML engineer runs it, the head of editorial approves the release.
- **Every week** in production: the head of editorial grades a 5 % sample of sent notes by hand.
- Never tune the prompt while looking at an eval row. A row seen while tuning becomes demo data and is listed in `report_v0.md` §4.
