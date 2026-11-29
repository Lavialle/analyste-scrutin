# 03 — Product brief · IMEH "Votes to watch" · v2

> Built from `01_problem_statement.md`, `02_sizing.xlsx` and `02_investment_memo.md`. IMEH is fictional: its numbers are guesses, labelled as such. Model numbers are measured on Assemblée nationale open data.

**Team:** [names] · **Starting point:** bring your own (`00_pitch.md`) · **Version:** v2, 26 November 2026 (sections 9 and 10 from synthetic personas)

## 1. Problem, user, do-nothing  *(from 01)*
- **Problem in one sentence:** IMEH's monitoring analysts spend about **30 minutes per session note** finding and checking the unexpected votes, about **€144k a year**. Notes on evening sittings reach clients **about 14 hours after the vote**.
- **User:** Inès, monitoring analyst at IMEH (archetype until the interviews).
  - Goal: send her four client notes of the day with no error.
  - Pain: the votes section, done from memory, often after a sitting that ended late at night.
- **Do-nothing baseline:** analysts keep working from memory and each MP's past loyalty rate (B1, which flags none of the unexpected votes at 30 % precision, measured). Faster competitors take about **12 clients a year, €72k of recurring revenue** (guess, `02_sizing.xlsx` tab "Do-nothing and year 2").

## 2. The process — as-is and to-be
| # | Step | Who today | Minutes | Error rate | Cost of an error | Automate / augment / keep human (test it fails) | Trust level | Minutes after | Metric for this step |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Spot the public votes that ended on the bills a client follows | analyst, next morning | 5 | ~2 % of votes missed (guess) | ~€100: a later correction note (sizing row 30) | **Automate**: open data and a rule, no test failed | L4 | 0 | Votes detected within 1 h of publication |
| 2 | **Find the unexpected votes** among hundreds of positions ⚠ | analyst | 8 | Unknown; the loyalty rule finds none at 30 % precision (measured) | ~€100; the client misses the vote that mattered | **Automate**: classical ML scores every MP. It fails test 7 (the world changes fast: groups recompose), so we retrain each semester and watch drift | L4 | 0 | Recall at 30 % precision (0.29, measured) |
| 3 | **Check why**: history, group cohesion, vote corrections ⚠ | analyst | 14 | ~1 % of notes with a wrong fact reaching the client (guess, sizing row 26) | up to €1,200 on a major bill (sizing row 31) | **Augment**: the agent fetches the facts. It fails test 4 (diverse background knowledge), so the analyst sees the full ranked list | L3 | 2 | Share of drafts whose facts pass the fact check |
| 4 | Write the votes section | analyst | 8 | same as step 3 | same | **Augment**: the agent drafts. It fails test 6 (no tolerance for error on a named person), so a person approves | L2 | 4 | Share of drafts sent without a major edit (target 60 %) |
| 5 | Approve and send the note | analyst | — | — | IMEH answers for what it sends | **Keep human**: fails tests 5 and 6 (explanation, no tolerance for error) | person only | — | Median delay from the end of the sitting to the note sent |
| 6 | Answer a request to forecast a named MP's vote | analyst, sometimes | — | 70 % of flagged MPs do not dissent (measured at 30 % precision) | ~€10,000: lobbying targeted on a wrong forecast (sizing row 32) | **Never**: out of scope by decision | — | — | Forecasts sent: 0 |

**Where the pain sits (the two steps):** steps 2 and 3, finding the unexpected votes and checking why: 22 of the 30 minutes.
**The way back to a person (designed first):** if facts are missing, the fact check fails, or the request is not about a public vote that has ended, the agent returns **no draft** and the analyst writes the section by hand, as today. The switch has three positions (drafts · facts only · off) and one owner, the head of editorial.
**Where the governance line sits:** between step 4 and step 5. Nothing reaches a client without an analyst.
**Minutes after:** 6 when the draft is sendable (2 to read the facts, 4 to edit and approve). With 60 % sendable drafts, the average falls from 30 to about **16 minutes** (0.6 × 6 + 0.4 × 30).

*Trust levels: L1 suggests · L2 drafts, a person approves · L3 acts on a scope, a person samples · L4 acts alone under a threshold.*

## 3. Features — RICE and MoSCoW
Reach per month from `02_sizing.xlsx`: about **425 in-scope notes** (600 notes × 70.5 % with a public roll-call vote), 150 clients.

| Feature | Reach / month | Impact (0.25–3) | Confidence | Effort (person-weeks) | RICE | MoSCoW |
|---|---|---|---|---|---|---|
| Ranked unexpected votes with their facts (surprise scores + six DuckDB tools) | 425 notes | 2 | 100 % | 2 | 425 | **MUST** |
| Fact check, refusal and the three-position switch | 425 notes | 2 | 80 % | 2 | 340 | **MUST** |
| Shadow-pilot sample note with a module pre-order | 150 clients | 3 | 50 % | 1 | 225 | **MUST** (flip test) |
| Drafted votes section with approve / edit / reject (L2) | 425 notes | 3 | 50 % | 3 | 213 | **MUST** |
| Drift and fairness page: PR-AUC by bloc, flag rate vs real dissent | 425 notes | 1 | 80 % | 2 | 170 | SHOULD |
| Push alert to clients right after the vote, approved by an analyst | 150 clients | 1 | 50 % | 2 | 38 | COULD |
| Our own LoRA drafter in production | 425 notes | 0.5 | 50 % | 4 | 27 | WON'T this time |
| Senate and European Parliament votes | 425 notes | 1 | 50 % | 8 | 27 | WON'T this time |

- **MUST (4):** ranked unexpected votes with facts · fact check, refusal and switch · shadow-pilot sample with pre-order · drafted section with approval.
- **SHOULD:** the drift and fairness page.
- **COULD:** a push alert to clients after the vote, always approved by an analyst.
- **WON'T this time (reviewed in June 2027):**
  - our own LoRA drafter in production;
  - Senate and European Parliament;
  - votes by show of hands;
  - a chat where clients ask about any vote;
  - sending anything without a person.

  **Never:** forecasting a named MP's vote, and attributing a motive.
- **The feature that tests our flip assumption, and why it is a MUST:** the business case flips when fewer than **12 %** of clients buy the module (`02_investment_memo.md` §2). Only a real sample note with a pre-order button tells us that, before we spend the €25k of integration. Its RICE is third, but without it we would build on a guess.
- **The cut that hurt the most:** the Senate. Clients follow their bills through both chambers, but the Senate publishes its votes differently and our model has never seen them.

## 4. Data  *(details in `docs/product/governance.md`, Session 3)*
- **Sources:** Assemblée nationale open data (Licence Ouverte).
- **Volume and labels:** 14,020 public votes, 2.03 M nominative votes. The `dissident` label comes from a coded rule; about 3.2 % are positive.
- **Coverage:** Assembly only, public roll-call votes only, non-attached MPs excluded.
- **Legal basis:** legitimate interest (GDPR art. 6(1)(f)).
- **Leakage:** pre-vote features only, a forbidden list checked in code, walk-forward validation.
- **Freshness:** daily data, drift across legislatures measured (0.26 → 0.13).

## 5. Model — one rung per part
| Part | Rung | Why the rung below fails |
|---|---|---|
| Spot the ended votes on followed bills | 1 · rules | — |
| Surprise score for every MP | 2 · classical ML (calibrated XGBoost) | The best rule, the MP's past dissent rate (B1), reaches PR-AUC 0.105 and recall 0 at 30 % precision; XGBoost reaches 0.260 and 0.29 (measured). |
| Choose the facts to fetch | 4 · hybrid: Gemini Flash chooses among six deterministic DuckDB tools, at most six turns | A fixed chain of rules cannot choose the facts: they depend on the case (collective revolt, voting mistake, isolated dissent, unexpected alignment, unusual alliance). |
| Draft the section | 3 · pretrained model (Gemini Flash with a style instruction) | A template cannot combine five case types and their facts into a readable, neutral paragraph. Our own LoRA drafter exists (Phi-3.5-mini) but is not shipped: an always-on T4 costs €7–8k a year against €100–150 of tokens. |
| Fact check | 1 · rules (forbidden words, length) + 3 · LLM judge (a fact absent from the tools' output?) | Rules alone cannot see an invented number or name. |

## 6. Where it lives (integration surface)
- **Surface:** a "Votes to watch" panel in IMEH's note editor. Today it is the Streamlit prototype: pages *Scrutins* and *Note de l'analyste*.
- **Speed:** a draft within about 1 hour of the results' publication, so the note can leave within 2 hours of the sitting.
- **Format:** the draft paragraph, the facts with their figures, the ranked list of surprises, and a link to the trace.
- **Fallback:** no draft, and the analyst writes by hand, as today.
- **Who sees the log:** the analyst sees the trace link; the head of editorial and the data team see Langfuse.

## 7. Success criterion — one sentence
> By **18 December 2026**, on our **100-case eval-set of 2026 public votes**, at least **60 %** of drafted votes sections are judged sendable without a major edit by two independent graders — and **no draft states a fact absent from the tools' output or forecasts a named MP's vote**.

60 % is the base case of `02_sizing.xlsx` (row 22). The case also flips on the module take rate (12 %), which the shadow pilot tests (MUST 3).

## 8. Risks and rollback trigger
- **Top risks:**
  - an MP wrongly shown as breaking ranks;
  - a client deciding on a wrong fact;
  - IMEH's neutrality, if one group is flagged far more than it dissents;
  - model drift at the next change of legislature.
- **Rollback trigger (one line):** one false claim about a named MP reaching a client, or more than 1 correction per 100 notes in a week → *off*. PR-AUC under 0.20 on the last four sitting weeks, or a group flagged more than twice its real dissent rate → *facts only*.

---
*v2: after the users*

## 9. What the users changed

### ⚠️ **SYNTHETIC PERSONAS: THESE CHANGES COME FROM LLMs PLAYING USERS, NOT FROM REAL PEOPLE** (`03_user_research.md`, 26 November 2026).

| Change | Evidence (synthetic: who said or did what) |
|---|---|
| **The ranked table of dissenters becomes the core; the draft is secondary.** *Facts only* is a product mode, not just a fallback. | 2 of 2 testers found the dissenters "en dix secondes" but would rewrite the note; S1: "je veux que la partie mécanique… soit fiable et déjà prête" |
| **The facts show the context of each vote**: free vote (*liberté de vote*), absence, vote by delegation, vote type (amendment, article, whole bill), and a link to the official vote page. "Fronde" is not written when the group may have had a free vote. | S3: "sur certains textes, c'est liberté de vote, donc 'contre le groupe', ça ne veut rien dire"; S1 and S2 in the test: "fronde" on an end-of-life bill could be a free vote |
| **No model probabilities and no MP scores in client text.** They stay in the analyst's view, with plain column names and a tooltip. | S2: "un client ne veut pas savoir ce qu'un modèle croyait"; S3: "pas un outil de notation des députés"; 2 of 2 could not explain `p_dissidence` and `surprise` |
| **The draft is editable, with approve / edit / reject**, and a check blocks contradictory or meta sentences ("le seul cas relevé…"). | 2 of 2 stumbled on "Il s'agit du seul cas relevé" after six MPs; no edit button |
| **The value is "who stood out and what it means", fast**, not raw speed: the client already knows the result. | S2: "le client n'attend pas de moi la primeur du résultat brut"; S1: a client threatened to leave over late notes *and* missing meaning |
| **The 2-hour target is "within 2 hours of the results' publication"**, and the publication delay is measured before the pilot. | S2 and S3: the nominative detail is online "dans la nuit ou le lendemain matin" |
| **The module price is at risk**: test €1k–€3k in the pilot. At 20 % take rate, year 1 falls under the €40k hurdle below a price of about **€1.8k** (12.7 + 15 × price in k€); year 2 holds. | S2: "50 à 100 euros par mois, à la rigueur 1 000 euros par an" |

The success criterion did not move. The out-of-scope list grew: votes by show of hands are a gap clients care about (S2), still out of scope.

## 10. What they could not decide
These questions are not for users to settle; we name who decides.
- **Drafts or facts only by default:** the synthetic testers preferred the facts. The shadow pilot measures the share of drafts the analysts actually use; the head of editorial decides.
- **The surprise threshold** (3, a 5 % chance): the data team decides, checked against the analysts' grades on the eval-set.
- **Whether clients see the probabilities** (p_dissidence) in the note: the head of editorial decides; the default is no, only the facts.
- **The legal basis and the retention of traces:** the DPO decides (legitimate interest; 12 months proposed).
- **The module price** (€3k a year): sales and the CEO decide, after the pre-orders of the shadow pilot.
