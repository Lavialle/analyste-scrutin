# 03 — AI Lean Canvas · IMEH "Votes to watch"

> One screen. Short phrases, taken from 01, 02 and `03_product_brief.md`. IMEH figures are guesses; model figures are measured.

## The nine classic blocks
| Block | Our answer | Comes from |
|---|---|---|
| 1. Problem: top 3 pains | 30 min per note to find and check the unexpected votes (€144k a year) · notes on evening sittings 14 h late · the vote that mattered is sometimes missed | 01 |
| 2. Users / customer segments | **User:** IMEH's 8 monitoring analysts. **Customers:** IMEH's 150 client organisations: trade associations, companies, NGOs, public-affairs firms | 01 (persona) |
| 3. Unique value proposition | The same evening, the votes that broke the pattern on your bill, with the facts that explain them, checked by an analyst | 01 (press release) |
| 4. Solution: the MUST features | Ranked unexpected votes with facts · fact check, refusal and three-position switch · drafted section approved by an analyst · shadow-pilot sample with pre-order | 03 brief §3 |
| 5. Channels | A "Votes to watch" panel in the analysts' note editor; clients receive it inside their usual session note and as a €3k premium module | 03 brief §6 |
| 6. Value per year | Base: **€57.7k in year 1, €148k from year 2**; expected value €87k (year 1), €205k (year 2); doing nothing: **−€72k** a year | 02 |
| 7. Cost structure | **€38.8k a year**: supervision €10.5k · integration €8.3k (€25k over 3 years) · evaluation €8k · monitoring and on-call €6k · re-evaluation €6k. Variable, on top: tokens ~€30 · errors reaching clients ~€2.1k | 02 |
| 8. Key metric | 60 % of drafts sendable without a major edit, no invented fact; in production, the median delay to the note sent: under 2 h after the results' publication (today ~14 h after the vote) | 03 brief §7 |
| 9. Unfair advantage | An expected vote per MP and per vote, from 2 M labelled votes and a calibrated model (PR-AUC 0.260 vs 0.105 for the loyalty rule). Competitors sell alerts and summaries; none of their public pages offers this | 02 (build / buy), memo §4 |

## The five AI blocks
| Block | Our answer | Comes from |
|---|---|---|
| 10. Data | Assemblée nationale open data, Licence Ouverte; 14,020 public votes, 2.03 M nominative votes; legitimate interest. Gaps: Senate, show-of-hands votes, new MPs, non-attached MPs | docs/product/governance.md · S3 |
| 11. Model | Rules (spot votes) · classical ML (calibrated XGBoost surprise) · hybrid agent (Gemini Flash + six DuckDB tools) · pretrained drafter (Gemini Flash; our LoRA built, not shipped) · rules + LLM judge (fact check) | 03 brief §5 |
| 12. Evaluation | Eval-set v0: 50 **synthetic** cases (fictional MPs, labels written by a rule-based generator before any run), golden set of 30, grader and judge agreement measured on it with LLM graders; v1: 100 cases with real 2026 public votes, labelled by two of us. Measured on 30 real votes: our LoRA drafter keeps 50 % of its notes faithful and well formed (base model 3 %) | docs/product/evals/ |
| 13. Human in the loop | Scoring L4 · choosing facts L3 · drafting L2 (the analyst approves every draft) · sending: person only. Way back: no draft → the analyst writes by hand | 03 brief §2 |
| 14. Risks & governance | Never forecast a named MP's vote, attribute a motive, or state a fact absent from the tools. Rollback: one false claim reaching a client → off; drift or group bias → facts only. Owner: the head of editorial | docs/product/governance.md |
