# 00 — Bring-your-own pitch (half a page)

> Our own idea, built on the agent of our Agentic Workflows project (`analyste-scrutin`). We keep the B2B SaaS context. We drop the support desk: the agent helps the analysts who write the deliverable the clients pay for. This deviation from the syllabus has been discussed with the lecturer.
> Every company number below is invented for the course and labelled **guess**. Market and model numbers are sourced.

**The company:** IMEH (fictional), a B2B SaaS for parliamentary monitoring. It has **150 client organisations**: trade associations, companies, NGOs and public-affairs firms. **8 monitoring analysts** send about **600 personalised session notes a month** (guess). The market: about 3,500 interest representatives are registered with the HATVP (1 July 2025), and Parliament is cited in 60.7 % of their declared activity sheets (2024).

**The pain, as a cost:**
- **Time.** In each note, an analyst has to find the unexpected votes among hundreds of nominative votes and check why they happened. That takes about 30 minutes per note: roughly **300 analyst hours a month, about €144k a year** (guess: 600 notes × 30 min × €40/h).
- **Delay.** Notes on evening sittings reach clients the next morning, **about 14 hours after the vote** (guess), while the bill is still being debated.

**Do-nothing baseline:** analysts keep working from memory and from each MP's past loyalty rate. That rule is our baseline B1, and it is what free sites publish. On our 2026 test set it never reaches 30 % precision (recall at 30 % precision = 0, measured), so unexpected votes are missed or found late. Group behaviour also changed after the 2024 dissolution: our model trained on the 16th legislature loses half its PR-AUC on the 17th (0.26 → 0.13, measured). Memory goes stale the same way. Meanwhile competitors already send daily briefings: with next-day notes, we estimate IMEH loses about 12 clients a year, **€72k of recurring revenue** (guess).

**The agent's job:** When a public roll-call vote ends on a bill a client follows, the agent scores every MP's vote for surprise, gathers the facts with its tools and drafts the "votes to watch" section of the session note. **An analyst approves the draft before it is sent.**

**Trust level per step:**

| Step | Level |
|---|---|
| Surprise scoring | **L4**: batch job, internal, nothing leaves IMEH |
| Choosing the votes to flag | **L3**: the analyst always sees the full ranked list |
| Drafting | **L2**: the analyst approves every draft |
| Sending to the client | **Person only** |

**One thing it must never do:** forecast how a named MP will vote before a vote. It must not attribute a motive either.

**Why it is a product decision:** IMEH's head of editorial must decide whether to put an AI-drafted text about named MPs in front of paying clients.
- **The risk** is reputational (IMEH's political neutrality) and legal (a false claim about an MP).
- **The gain** is speed, which is what clients pay for.
- **The cost:** in our sizing, the analyst hours saved alone do not pay for the system. The value comes from selling the speed as a premium module (see `02_sizing.xlsx` and `02_investment_memo.md`).

## Checklist (all seven must be ticked)
- [x] A named company type, a ticket volume and a team size: IMEH, 600 notes/month, 8 analysts
- [x] A pain expressed as a cost: ~€144k a year of analyst time + a 14-hour delay
- [x] A do-nothing baseline: memory and the loyalty-rate rule (B1)
- [x] One job in one sentence
- [x] A trust level per step, at least one below L4: L2 drafting, person-only sending
- [x] One thing it must never do: no forecast of a named MP's vote
- [x] A real decision: the head of editorial signs, with a reputational and legal risk
