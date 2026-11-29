# 03 — User research · IMEH "Votes to watch"

# ⚠️ **SYNTHETIC PERSONAS: THE INTERVIEWS AND THE USABILITY TEST BELOW WERE RUN WITH LLMs PLAYING PERSONAS, NOT WITH REAL PEOPLE.**

> **How it was done (26 November 2026):** three LLM agents (Claude Sonnet), one per persona. Each agent received only its persona and the interview questions. They knew nothing about our product, and were told to talk about past episodes, to disagree, and not to please the interviewer. The full transcripts are in `docs/product/user_research_synthetic/`. Every name, date, bill and amount in them is invented by the LLM.
> **What it is worth:** synthetic personas test whether our questions and assumptions hold together. They are not evidence of what real analysts or clients do. They are known to be more articulate and more agreeable than real people.
> Mom Test rules applied to the questions: past behaviour only, no pitch, never "would you use…?".

## Who we talked to
| # | Who (role, organisation type) | Real user or synthetic? | Date | Interviewer · note-taker |
|---|---|---|---|---|
| S1 | "Inès", monitoring analyst in a parliamentary-monitoring firm (the IMEH user) | **SYNTHETIC: LLM persona** | 26 Nov 2026 | team · transcript kept |
| S2 | "Thomas", senior consultant in a public-affairs consultancy (an IMEH-type client) | **SYNTHETIC: LLM persona** | 26 Nov 2026 | team · transcript kept |
| S3 | "Camille", parliamentary assistant to a centrist MP (knows how votes happen) | **SYNTHETIC: LLM persona** | 26 Nov 2026 | team · transcript kept |

## Interview guide (about the past only)
1. Tell me about the last public vote you had to report on. What happened, step by step, from the end of the sitting?
2. When did your note leave? Who read it, and when?
3. How did you find the MPs who voted against their group? How long did that take?
4. The last time you missed a vote that mattered, what happened next?
5. What do you use today, and what did it cost your organisation last year?
6. The last time a client left (or you changed provider), why?
7. Has anyone asked you how a named MP would vote before a vote? What did you answer?
8. If you could change one thing in the evening after a vote, what would it be?

The parliamentary assistant got the same intent from her side: dissent, vote corrections, outside analyses, requests for forecasts.

## What we heard (synthetic, in their words)
| # | Quote or observed behaviour | Which part of our brief it confirms or contradicts |
|---|---|---|
| 1 | S1: "À la main… ça m'a pris à peu près quarante minutes" to find the MPs who broke with their group on a 570-voter vote; S2: "une quarantaine de minutes… plus dix minutes pour vérifier trois noms" | **Confirms** the pain step, and suggests our 22 minutes for steps 2–3 is low (hypothesis 1) |
| 2 | S1: the sitting ended at 00:45, the note left at 02:50; "personne ne relit, je suis seule" | **Contradicts** a single "14 h" delay: some analysts send at night, unreviewed. The cost is night work and no second reader, not only delay |
| 3 | S2: "le client n'attend pas de moi la primeur du résultat brut… ce qu'il attend, c'est que je lui dise ce que ça veut dire… qui s'est démarqué" | **Contradicts** "speed alone sells": the value is who stood out and what it means, fast |
| 4 | S2: "je ne paierais pas cher pour ça… le client me paie pour l'analyse et mon réseau" | **Contradicts** the flip assumption (clients pay €3k for the module). The pre-order test stays a MUST |
| 5 | S1: a health association threatened to leave because notes were read at 10:00 "alors que leurs concurrents avaient l'info à sept heures" and lacked "ce que ça voulait dire" | **Confirms** churn to faster competitors (hypothesis 4), but tied to analysis as much as speed |
| 6 | S2: the detail of the vote "n'est pas toujours en ligne tout de suite… voire le lendemain matin"; S3: "dans la nuit ou le lendemain matin" | **Contradicts** hypothesis 3 (results within ~1 h): the 2-hour target is at risk |
| 7 | S2: a missed amendment "adopté à main levée, sans scrutin public… le vrai trou, c'était la détection des amendements tardifs" | **Out of scope grows**: votes by show of hands matter to clients, and we do not cover them |
| 8 | S1, S2, S3: forecast requests are frequent ("tout le temps, c'est même le quotidien", S3); S2 and S3 refuse; S1 gives "une tendance, jamais une certitude" | **Confirms** the "never forecast" rule, and that the refusal must be built in, since analysts already bend it |
| 9 | S3: "le vote lui-même ne change pas, la mise au point est juste une mention à côté"; a correction came from a vote by delegation | **Confirms** our "voting mistake" case; **adds** that delegation must be visible in the facts |
| 10 | S3: "sur certains textes, c'est liberté de vote, donc 'contre le groupe', ça ne veut rien dire"; "il s'était juste absenté" | **Adds** two traps: free votes and absences must never read as dissent |
| 11 | S3: "je ne voudrais pas que ça devienne un outil de notation des députés" | **Confirms** no motive, and **adds**: never show clients a score or ranking of MPs |
| 12 | S1: an AI summary tool "se trompait sur les noms et les amendements, on l'a abandonné"; "je veux que la partie mécanique… soit fiable et déjà prête, et que moi je me concentre sur ce que ça veut dire" | **Confirms** fidelity as the first criterion; **suggests** the facts matter more than the draft |

## Usability test — one task, think aloud, don't help
**Prototype:** the *Note de l'analyste* page of the Streamlit app, shown as text (`03_prototype_link.md`).
**Task given:** "A public vote on an amendment your client follows ended at 22:00. Find the MPs who broke with their group, check why, and tell us whether you would send the votes section."

**Shown to the personas:** the ranked table and group table of synthetic case E003, and the real output of our simulated drafter on that case (a collective revolt of 6 MPs). Full think-aloud transcripts: `docs/product/user_research_synthetic/usability_test_S1_*.md` and `usability_test_S2_*.md`.

| Tester | Finished without help? | Where they hesitated | What they expected instead |
|---|---|---|---|
| S1 "Inès" **(SYNTHETIC)** | **Half.** Found the 6 dissenters fast ("plus rapide que mes quarante minutes de tableur"), but could not "check why" without leaving the tool | the `p_dissidence` and `surprise` columns (no unit, no tooltip); how the group position is computed; the "paid" button with no price; the draft's last sentence "Il s'agit du seul cas relevé" right after six MPs; the word "fronde" on a possible free vote | a link to the official vote page on each row; "free vote: yes / no / unknown"; plain column names with a tooltip; an editable draft; an automatic check for contradictory sentences |
| S2 "Thomas" **(SYNTHETIC)** | **Half.** Same: dissenters in 10 seconds, no "why" | the same columns; the 40-second wait; "fronde" without knowing whether there was a free vote; a model's probability in a client text ("un client ne veut pas savoir ce qu'un modèle croyait") | the official result, names and group position with a link to verify; a "free vote / group line" field; an editable text without statistical jargon |

**Willingness to pay (S2, synthetic):** "50 à 100 euros par mois, à la rigueur 1 000 euros par an… pas davantage tant que ça ne répond pas au 'pourquoi'". This is far below the €3k module of our sizing.

## Desirability gate — do they want it?
*Run on synthetic personas.*
- [ ] 2 of 2 finished the task without help: **no**, 0 of 2 completed "check why" (both found the dissenters)
- [x] They told us what they did last time, not what they would do (synthetic)
- [ ] At least one said "I want this before…": **no**; both would use the table, rewrite the note, and keep their current subscription
- [x] Our out-of-scope list grew (show-of-hands votes named as a gap; no MP scores or model probabilities shown to clients); our success criterion did not move

**Decision (synthetic evidence): back to the brief before the shadow pilot, on five points** (`03_product_brief.md` §9):
1. The ranked table with links to the official vote is the core.
2. Show free vote, absence and delegation in the facts.
3. No model probabilities or the word "fronde" in client text.
4. The draft must be editable, with approve / edit / reject.
5. Test a lower module price in the pilot.
