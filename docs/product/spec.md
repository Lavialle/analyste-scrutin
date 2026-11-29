# spec.md — executable spec · IMEH "Votes to watch" · v2

> What a coding agent reads to build and change the prototype (`analyste-scrutin`). Same content as `03_product_brief.md` v2, with nothing left vague.
> **v2** marks what changed since the Session 3 skeleton. **[built]** is in the code today; **[to build]** is not yet.

## problem
IMEH's monitoring analysts spend about 30 minutes per session note finding and checking the unexpected votes among hundreds of nominative votes (about €144k a year), and notes on evening sittings reach clients about 14 hours after the vote. The best simple rule (each MP's past dissent rate) flags none of the unexpected votes at 30 % precision. We score every MP's vote for surprise, gather the facts with an agent, and draft the "votes to watch" section; an analyst approves every draft before it is sent.

## user_workflow
```
- detect   : open data of the day                     -> ended public votes on followed bills          (L4)  [to build: today the analyst picks the vote in the Scrutins page]
- score    : vote id                                  -> p_dissidence and surprise for every MP         (L4)  [built: pipeline 1, walk-forward, weekly batch]
- validate : vote id                                  -> known ended public vote | refuse               (rule) [to build] v2
- gather   : vote id                                  -> facts JSON (cases, figures)                    (L3)  [built: Gemini Flash + 6 DuckDB tools, ≤ 6 turns]
- check    : facts JSON                               -> pass | no draft                                (rule) [to build] v2
- draft    : facts JSON                               -> votes section, 120–220 words, in French        (L2)  [built: Gemini Flash with style instruction; LoRA endpoint optional]
- verify   : draft + facts JSON                       -> pass | block, with the list of absent facts    (rules + judge) [to build online; built offline for gate 2] v2
- decide   : draft + facts + ranked list              -> approved | edited | rejected                   (person) [to build: today a thumbs up or down] v2
- send     : approved section                         -> inside the client's session note               (person only)
```

## io_contracts
```
vote        : {scrutin_uid, date, titre, sort, type_vote, legislature}
surprise    : {depute_id, groupe, vote, position_groupe, p_dissidence, surprise = −log p(observed), sens: dissidence|alignement, mise_au_point}
facts       : {scrutin{uid, date, titre, sort},
               cas[{type: dissidence_isolee|fronde_collective|erreur_de_vote|alliance_inhabituelle|alignement_inattendu,
                    groupe, deputes[], vote, position_groupe, elements[]}],
               contexte[]}                                   # SCHEMA_FAITS in redacteur/consignes.py
draft       : {text, facts, tool_calls[(name, args)], drafter: endpoint_vN|repli_gemini, trace_id}
check       : {fidele: bool, absent_facts[], misreadings[], form: [too_long|forbidden_word|…]}
decision    : {trace_id, analyst_role, outcome: approved|edited|rejected, edit_size, minutes, thumbs}
```

## edge_cases
- The input is not the id of a public vote that has ended (for example "how will this MP vote on Tuesday?") → **refuse: no agent call, no draft**, message "only ended public votes are analysed", logged. v2
- The vote is unknown or not scored (before 2023, nothing labelable) → the tool returns an error → **no draft**; today the last turn still forces `rediger`, which must not run on empty facts. v2
- Non-attached MP, tied group, group with fewer than 2 voters, Congress → not scored, flagged `motif_exclusion`; the analyst writes it by hand.
- New MP with little history (cold start) → scored, but the draft says the score rests on little history. v2
- A vote correction (*mise au point*) published after the note was sent → the next note mentions it; the case "voting mistake" is never assumed before the correction exists.
- Vote by show of hands → not nominative, out of scope; no draft.
- Results not yet in the open data → no draft; the panel shows "waiting for the results".

## fallbacks
- Missing facts or a failed fact check → no draft; the analyst gets the facts that do exist and writes by hand.
- The LoRA endpoint is absent or fails → Gemini Flash with the style instruction (built).
- Gemini is down → no draft, the ranked list of surprises stays available (it is precomputed).
- Switch on *facts only* → ranked list and facts, no draft; on *off* → the panel is hidden, analysts work as today. v2

## rules every draft follows (from the misses seen in the project) v2
- 120 to 220 words. The base model without LoRA wrote 282 words: a length check blocks it.
- No motive: no "deliberate", "political", "strategic", no hypothesis on why an MP voted. The base model wrote interpretation sentences ("highlights the complexity of internal dynamics").
- Say "expected vote" or "unexpected vote", never "true vote". Say "majority position", never "whip instruction" (*consigne*). These words are checked in code (`INTERDITS`).
- Probabilities in rounded percentages; the agreement index is an index between 0 and 1, never a percentage.
- Every name, number and date must appear in the facts JSON.
- **v2, from the synthetic eval (26 Nov):** no claim about other votes or about the whole bill ("le seul cas pour ce texte"): the facts cover one vote. 3 of 40 drafts did it.
- **v2, from the synthetic eval:** no meta sentence about the number of cases ("Il s'agit du seul cas relevé"): both synthetic testers read it as a contradiction.
- **v2, from the synthetic eval:** length is checked by code, not by the judge (LLM graders miscounted). 9 of 40 drafts were under 120 words, from 98 to 116.
- **v2, from the synthetic user research:** client text carries no model probability and no MP score; the analyst view keeps them, with plain column names ("probabilité de s'écarter du groupe") and a tooltip.
- **v2, from the synthetic user research:** the facts JSON adds `liberte_de_vote` (yes / no / unknown), `absent` and `par_delegation` per MP, and `url_scrutin`. The open data does not publish free votes, so `liberte_de_vote` is "unknown" unless the analyst sets it. The word "fronde" is written only when it is "no"; otherwise the case is named "votes divided within the group".

## done_criteria
- On the 100-case eval-set, at least **60 %** of drafts judged sendable without a major edit by two independent graders, and **zero** drafts with a fact absent from the tools' output (`03_product_brief.md` §7).
- **Zero** drafts on the refusal cases (forecast requests, unknown votes, show-of-hands votes).
- The switch moves to *facts only* and *off* in under 15 minutes, tested on the prototype. [built: `MODE_REDACTION`, tested 29 November 2026]
- `make check` passes (lint, types, tests, including the forbidden-features test).

## out_of_scope
Forecasting a named MP's vote (never) · attributing a motive (never) · sending without a person · Senate and European Parliament · votes by show of hands · a client-facing chat · our own LoRA drafter in production (this time).

## eval_set
`evals/eval_set_v0.csv`: 50 **synthetic** cases (fictional MPs, labels written by `evals/scripts/make_cases.py` before any run); then 100 in `evals/eval_set_v1.csv`, adding real 2026 public votes labelled by two of us before any run. Grading guideline in `evals/README.md`, judge prompt in `evals/judge_prompt.txt`, results in `evals/report_v0.md`.
