# 01 — Problem statement

**Team:** [names] · **Agent:** own idea (IMEH, "votes to watch") · **Last updated:** 25 November 2026

> Every number says where it comes from: **measured** (our pipeline on the Assemblée nationale open data), **analogy** (a comparable, with its source) or **guess** (and how we will test it). IMEH is a fictional company: all its numbers are guesses.

## 1. The problem in one sentence
**Monitoring analysts at IMEH** spend **about 30 minutes per session note** finding and checking the unexpected votes among hundreds of nominative votes. That costs **about 300 hours (~€144k) a year**, and notes on evening sittings reach clients **about 14 hours after the vote**. Today the analysts work from memory and from each MP's past loyalty rate. **Success looks like:** the median time from the end of the sitting to the note sent falls **under 2 hours**, with **no factual error about an MP reaching a client**, within 8 weeks of launch.

| Number in the sentence | Value | Measured / analogy / guess | Source or test |
|---|---|---|---|
| Time on the votes section of one note | 30 min | guess | Three user interviews ("how long did your last note take?"), then timed in shadow mode |
| Notes per month | 600 | guess | 150 clients × 4 notes; interviews ("how many notes did you receive last month?") |
| Analyst cost per hour | ~€40 | analogy | Paris job posts, institutional and regulatory affairs officer: €40–55k gross (makesense, 2026) × ~1.4 employer charges ÷ 1,607 h |
| Annual cost of the votes sections | ~€144k | guess | 600 × 0.5 h × 12 × €40 |
| Vote → note delay today | ~14 h | guess | Interviews; send-time log of past notes |
| Target delay | < 2 h | decision | Read in the A/B test (S6) |

## 2. Problem tree — from symptom to cause
- **Symptom** (what clients complain about): the note arrives the next morning. Sometimes it misses the vote that mattered, for example a majority MP voting against their own group on the client's amendment.
- **Problem** (what is actually going wrong): spotting which votes were unexpected is manual and depends on the analyst's memory.
- **Root cause** (5 Whys):
  1. Why are notes late? The votes section takes ~30 min per note, and evening sittings often end late at night.
  2. Why does it take so long? The analyst goes through every public vote on the client's amendments and compares each MP with their group.
  3. Why compare by hand? Nothing says what was *expected*: a deviation only stands out if you remember the MP's history.
  4. Why is there no reference for what was expected? Public tools publish loyalty rates after the fact, not an expectation per vote. And groups keep changing: the 2024 dissolution and the 17th legislature's recompositions made old patterns stale (our model loses half its PR-AUC from the 16th to the 17th legislature, measured).
  5. Why does that matter? Because clients pay for the unexpected vote: the one that changes the count on their amendment.
- **What would fix the cause:** an expectation per MP and per vote, computed only from what is known before the vote, plus the facts gathered automatically. Writing stays under review. **Classical ML** for the expectation and an **LLM agent** for the facts and the draft. A documentation or process change cannot produce an expectation.

## 3. Is AI the right tool?
| Question | Our answer |
|---|---|
| Is there a rule that solves 80 % of it? | **No.** The best simple rule is the MP's past dissent rate (B1): PR-AUC **0.105** and recall **0** at 30 % precision. Our XGBoost reaches **0.260** and **0.29**. The gap is **+0.154, 95 % CI [0.140; 0.169]**, bootstrapped by whole vote (measured, clean test 2026). A logistic regression reaches 0.256: the features carry most of the gain. |
| Is it a prediction / generation problem, or an organisational decision? | Prediction (the expected vote) plus generation (the draft). The decision to send stays with the analyst. |
| Do we have the data — which, how much, who owns it? | Assemblée nationale open data, Licence Ouverte: **14,020 public votes and 2.03 M nominative votes** over the 16th and 17th legislatures (measured). Dissent prevalence is ~3.2 %, a rare class. The Assembly publishes the data and anyone may reuse it. |
| What does one error cost — and who pays it? | A false claim about a named MP reaching a client: loss of client trust, a hit to IMEH's neutrality, a possible defamation claim. **IMEH pays**: it answers for what it sends (Moffatt v. Air Canada, 2024). |

**Level chosen:**
- Classical ML (XGBoost) for the expectation.
- An LLM agent (Gemini Flash plus 7 tools, at most 6 turns) to gather facts and draft.
- A person approves.

**Why not the level below:**
- A rule misses every unexpected vote at a usable precision (see above).
- A fixed template cannot choose which facts to fetch. That choice depends on the case: isolated dissent, collective revolt, vote corrected afterwards (*mise au point*), unusual alliance.

## 4. Why this agent — the four selection questions
| Criterion | Our answer, one line |
|---|---|
| High frequency — is the work done every day or every hour? | Yes: ~14,000 public votes over the two legislatures (measured), notes every sitting day. |
| Bounded decision space — can we list its tools and outcomes on one slide? | Yes: 7 tools (surprises, vote, MP history, vote corrections, similar votes, group cohesion, draft) and 2 outcomes (draft, or no draft → analyst). |
| Measurable success — can we say in one sentence whether it succeeded on one note? | Yes: the analyst sent the votes section without a major edit, and it states no fact absent from the tools' output. |
| Recoverable failure — if it is wrong, is the damage limited and reversible? | Yes at L2: every draft is reviewed before sending, and a note can be corrected. Not if it forecast an MP's vote, which is why that is forbidden. |

## 5. Press release (Working Backwards)
*Fictional, written as if on launch day. The quote is invented, as the format requires: it is not user research.*

**Paris, 1 March 2027.** IMEH, the parliamentary monitoring service used by 150 public-affairs teams, launches *Votes to watch*. When a public vote ends on a bill a client follows, IMEH's analysts now send, the same evening, the votes that broke the pattern: a majority MP who voted against their group on the client's amendment, a vote corrected the next morning, an unusual alliance. Each comes with the facts that explain it. During the pilot, notes on evening sittings reached clients **in under 2 hours instead of the next morning**. *"Last time, I learned from one of our members that our amendment had fallen by three votes. Now I know before they call me,"* says the head of public affairs of a trade association. Every note is checked by an analyst before it is sent, and IMEH never forecasts how an MP will vote.

## 6. What would have to be true?
| # | Hypothesis | Measured / analogy / guess | How we will test it | Session |
|---|---|---|---|---|
| 1 | The votes section takes at least 20 minutes per note today | guess | Three interviews (past behaviour, Mom Test), then timing in shadow mode | S3 interviews · S6 shadow mode |
| 2 | At least 60 % of drafts are sent without a major edit, with no fact absent from the tools' output | guess (the same threshold as our quality gate 2) | S4 prototype on the eval-set, two human graders, judge checked against them | S4 prototype · S5 metrics |
| 3 | Vote results are available in machine-readable form within ~1 hour of the vote, so a 2-hour note is possible | guess | Log the publication delay of the open data over two sitting weeks | S4 |
| 4 | Clients value same-evening notes enough to stay or to pay for them | guess, and **the one our sizing depends on** | Interviews ("what made you change provider last time?"), then retention and add-on sales in the pilot | S3 · S6 |

## 7. Do-nothing baseline
In 12 months, without the agent:
- **IMEH loses clients to faster competitors.** Competitors already send daily e-mail briefings (Pappers Politique's premium offer). With notes still arriving the next day, we estimate churn rises from 10 % to 18 %: about 12 of 150 clients, **€72k of recurring revenue a year**, compounding (guess, tested in interviews: "why did you last change provider?"). Details: `02_sizing.xlsx`, tab "Do-nothing and year 2".
- Analysts get slightly faster with templates (~2 % a year, guess), but notes on evening sittings still leave the next morning.
- Unexpected votes are still spotted from memory, and memory gets worse as the 17th legislature's groups keep recomposing (measured: the 16th-legislature patterns lose half their predictive value).
- Demand keeps growing: registered interest representatives rose by 9 % in a year (3,215 in July 2024 → ~3,500 in July 2025, HATVP).
- Competitors can publish the same free loyalty rates. They cannot publish an expectation per vote.

## 8. Persona and journey map — customer and analyst
*Provisional: both personas are archetypes until the three interviews replace them.*

**Analyst — Inès, 28, monitoring analyst at IMEH**
- **Goal:** send her four client notes of the day before 10:00, with no error.
- **Pain:** the votes section, about 30 minutes per note. Sittings often end late at night.
- **Tools:** the Assembly's website, a spreadsheet, past notes.
- **Fear:** missing the vote that mattered, or being blamed for a wrong claim about an MP.

**Client — head of public affairs at a trade association**
- **Goal:** know by the evening how the vote on their amendment went and who broke ranks, to brief their members and prepare the next reading.
- **Pain:** the note arrives the next morning, sometimes after a member has already called.
- **Fear:** being surprised in front of their members.

**Today: the analyst's journey after an evening sitting**

| # | Step | Who | Minutes | Pain |
|---|---|---|---|---|
| 1 | The sitting ends (often late at night) | — | — | |
| 2 | Next morning: open the list of public votes on the client's bills | analyst | 5 | |
| 3 | **Find the unexpected votes on the client's amendments** | analyst | 8 | ⚠ pain step |
| 4 | **Compare each MP with their group; check history and vote corrections** | analyst | 14 | ⚠ pain step |
| 5 | Write the votes section | analyst | 8 | |
| 6 | Send (~12:00, about 14 h after the vote); the client reads it | analyst → client | — | |

Steps 3 to 5 are the 30 minutes of the votes section.

**With the agent:**
- Steps 3 and 4 run in batch as soon as the results are published: surprise scores, facts, a draft (L4 → L2).
- The analyst reviews the draft in about 6 minutes and sends it the same evening.
- If there is no draft or the facts are missing, the analyst writes the section by hand, as today.

## 9. Stakeholder map
| | Low interest | High interest |
|---|---|---|
| **High power** | **Keep satisfied:** Legal / DPO (defamation, GDPR on named MPs), quiet until the first incident. Key accounts at renewal time. | **Manage closely:** Head of editorial (owns the switch, signs the launch). CEO / CFO (budget). |
| **Low power** | **Monitor:** MPs and their staff, who are the subject of the notes but not users. The Assemblée nationale, our data provider (open data terms). | **Keep informed:** Monitoring analysts, who review every draft and carry adoption. Sales, who sell the speed. |
