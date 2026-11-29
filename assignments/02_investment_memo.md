# 02 — Investment memo (one page)

**Recommendation:** CONDITIONAL GO, on two conditions:
1. **On the eval-set:** at least 60 % of drafted votes sections are sendable without a major edit, and no draft states a fact absent from the tools' output (S4 prototype, two graders).
2. **During a 4-week shadow pilot, run before we spend on integration:** at least **18 clients (12 %) pre-order the "Votes to watch" module**.

> Line one is the decision. Everything below is evidence for that line. Same base case as `02_sizing.xlsx` (tabs Inputs, Decision and "Do-nothing and year 2"). IMEH is fictional: its numbers are assumptions, labelled as such in the sheet.

| €/year | Pessimistic | Base | Optimistic | Expected value |
|---|---|---|---|---|
| Net annual value, year 1 | −44,798 | 57,733 | 360,107 | **87,448** |
| Net annual value, year 2 (full year) | −28,382 | 148,072 | 698,772 | **205,276** |
| Probability | 0.3 | 0.5 | 0.2 | — |
| Do-nothing: recurring revenue lost each year to faster competitors | −16,000 | **−72,000** | −240,000 | |
| Do-nothing, year 1 (half a year of that loss, plus process efficiency) | −6,920 | −33,696 | −116,250 | |
| Next-best project: AI summaries of the amendments filed on each client's bills (the hurdle) | 50,000 | 40,000 | 30,000 | |

## 1. How much?
**The market** is built bottom-up from the HATVP register (bilan 2024, July 2025):
- **TAM €16.4M**: the monitoring budgets of the about 3,500 registered interest representatives. We assume monitoring takes 10 % of each category's median declared lobbying spend.
- **SAM €9.9M**: the part about Parliament, which is cited in 60.7 % of their activity sheets.
- **SOM €0.9M**: IMEH's own base, 150 clients at €6k a year. The agent defends it and grows it.

**The base case for year 1**, built from 600 notes a month:
- **Analyst time saved: €17.7k.** Most of it is eaten by errors and tokens: the net variable contribution is €15.6k.
- **Clients kept and won by same-evening notes: €36k.**
  - If nothing changes, faster competitors take 12 clients a year: churn goes from 10 % to 18 %.
  - The agent keeps two thirds of them and wins 4 new clients.
  - Each client is worth €6k a year; the effect counts for half of year 1.
- **Premium module: €45k.** 20 % of 150 clients × €3k, half of year 1.
- **Fixed costs: −€38.8k.**
- **Net: €57.7k in year 1, €148k a year from year 2**, once adoption reaches its fourth-quarter level and the revenue effects count for a full year.

What our numbers are made of:
- **Measured:** vote volumes, and the model's edge over the simple rule (PR-AUC 0.260 against 0.105).
- **Analogies:** analyst cost (Paris job posts), token prices (Vertex AI, November 2026), lobbying spend (HATVP).
- **The guesses that matter:** the module take rate, and the churn that faster competitors would cause.

## 2. How sure?
- **The expected value is €87k in year 1 and €205k in year 2.** The optimistic case pulls it up a lot, so **we decide on the base case**.
- **The flip point:** the base case falls under the €40k hurdle when the module take rate drops below **12 %**. That is why the pilot condition is 18 clients out of 150.
- **Without the module, the time saved does not pay for the agent.** With no module sales, the base year 1 drops to €12.7k. With no clients kept either, it drops to €33.7k.
- **Draft quality** (≥ 60 % sendable) is necessary, and the S4 prototype tests it. The pilot tests the take rate.

## 3. What if we're wrong?
- **The pessimistic case loses €45k in year 1 and still €28k in year 2.** The loss comes from fixed costs on a small, slow adoption.
- **How we cap the downside:** the shadow pilot runs on the existing pipeline and app. The €25k integration is spent only if the pre-order condition holds.
- **The dominant cost lines (base, per year):**
  - supervision by the editor-in-chief: €10.5k
  - integration, amortised: €8.3k
  - evaluation: €8k
  - monitoring and night on-call: €6k
  - re-evaluation at model changes: €6k
  - tokens: about €30
- **The tail, priced:** a false claim about a named MP on a major bill costs about €1,200 per error.
- **Governance line:** that false claim is a reputational and legal (defamation) risk, owned by the head of editorial with Legal. Forecasting a named MP's vote is out of scope by decision.

## 4. Compared to what?
- **Doing nothing is a loss, not zero.** Competitors already send daily e-mail briefings (Pappers Politique's premium offer). We estimate that, with notes still arriving the next day, IMEH loses about 12 clients a year: **€72k of recurring revenue every year, compounding**. The current team getting a little faster (about 2 % a year) is worth only €2.3k.
- **The next-best project** (AI summaries of filed amendments, €40k, assumption) is beaten by the expected value (+€47k) and by the base case (+€18k), but not by the pessimistic case. **Hence a conditional go.**
- **What competitors charge** (public price pages, read 24 November 2026). Free sites such as Datan publish loyalty rates after the vote, our baseline B1. The paid offers sell alerts, daily briefings and AI summaries:
  - Follaw.sv: €999 or €2,999 a year (via Polyfact's comparison, July 2026).
  - Legiwatch: €450 a month for one seat, two months free with yearly billing (€4.5k–5.4k a year); €380 a seat a month for a team.
  - Dixit: annual licence from €5,400.
  - Pappers Politique Premium and Contexte: on quote.

  None of their public pages offers an expected vote per MP. Our module at €3k on top of the €6k subscription sits within what the market already pays for one seat.
- **Buying a platform instead.** The vote data is free (Assemblée nationale open data). What IMEH could buy is a monitoring platform for its 8 analysts: at Legiwatch's list price (€380 a seat a month, yearly billing), **about €30k a year**. That is cheaper than our €38.8k of fixed costs, but it flags no unexpected vote, saves little time on the votes section and gives IMEH nothing to sell, since every competitor can buy the same.

## 5. Build, buy or orchestrate?
**We orchestrate.** We keep our own XGBoost surprise model and tools, and use the Gemini Flash API as the drafter. Weighted scores: **Orchestrate 3.9 · Build 3.2 · Buy 2.2**.
- **Why not build:** a LoRA drafter on an always-on T4 endpoint costs about €7–8k a year, against about €100–150 of Gemini Flash tokens at our volume.
- **What would change our mind:** the LoRA beats Gemini Flash on fidelity with the same judge, we must leave the provider, or the volume grows by three orders of magnitude.

*Sources:*
- HATVP, Bilan 2024 des déclarations d'activités des représentants d'intérêts (July 2025), pages 6, 13 and 16.
- Pappers Politique, press release on its premium offer (daily e-mail briefing, live alerts on debates, amendment tracking).
- Competitor price pages, read 24 November 2026: legiwatch.fr/tarifs; dixitplatform.com, "Coût d'une solution de veille parlementaire" (December 2025); about.contexte.com/eu/offers. Follaw.sv prices via polyfact.com, "Best public affairs monitoring tools" (July 2026), not checked at the source.
- Assemblée nationale open data (Licence Ouverte), measured in our pipeline.
- Model results, clean test 2026.
- makesense job posts (2026).
- Google Cloud, Vertex AI pricing (checked November 2026).
- All IMEH figures are assumptions: see `02_sizing.xlsx`, column G and tab "Do-nothing and year 2".
