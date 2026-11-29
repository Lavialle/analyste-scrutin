# 03 — Prototype link · IMEH "Votes to watch"

> Our prototype is not a mock-up: it is the working Streamlit app of the `analyste-scrutin` project (Agentic Workflows). Its data is public (Assemblée nationale open data); no client data is used.

- **Code:** https://github.com/Lavialle/analyste-scrutin
- **Run it:** `uv sync`, then `make app` → http://localhost:8501. The demo is local; there is no public URL.
- **Tool:** other: Streamlit (Python), four pages:
  - *Scrutins*: the public votes and their most unexpected positions;
  - *Note de l'analyste*: runs the agent, shows the note, the facts, the tool calls, a thumbs up or down sent to Langfuse;
  - *Performances du modèle*;
  - *Dérive*.
- **Versions** (from the commit history):
  - v0.1: data, dissent labels, pre-vote features, calibrated XGBoost and surprise scores;
  - v0.2: the six DuckDB tools and the Gemini agent loop traced in Langfuse, with the fallback drafter;
  - v0.3: the drafter's dataset, the Streamlit interface and the drafter endpoint;
  - v0.4 (24–27 November 2026): pipeline 2 run end to end on a T4 GPU, CI on GitHub Actions, retry on Gemini quota errors, the MPs' civility in the facts, the dataset grown to 150 notes.
- **What the prototype does not have yet:**
  - an approve / edit / reject step before sending;
  - the online fact check;
  - the refusal of a request that is not about an ended public vote.

  The three-position switch is built since 29 November 2026 (`MODE_REDACTION`).

  They are lines of `docs/product/spec.md` and the MUSTs of the brief.
- **The prompt we would give a design tool for the IMEH surface (the brief in three paragraphs):**

```
Paragraph 1: who uses it and for what job.
A monitoring analyst at IMEH, a parliamentary-monitoring service, prepares the session notes
sent to 150 client organisations. When a public roll-call vote ends on a bill a client follows,
she must find the MPs who broke with their group, check why, and send the "votes to watch"
section the same evening.

Paragraph 2: what is on the screen.
A list of today's ended public votes on followed bills. For a selected vote: the ranked list of
unexpected positions (MP, group, vote, chance the model gave it), the draft of the votes section,
the facts behind each sentence, and three buttons: approve, edit, reject. A banner shows the
switch position (drafts, facts only, off). It never shows a forecast of how an MP will vote.

Paragraph 3: the rules.
Nothing is sent without the analyst. If facts are missing or the fact check fails, there is no
draft and the analyst writes by hand. The full ranked list stays visible (the agent chooses what
to flag, the analyst can open any vote). Drafting is level L2: a person approves every draft.
```

- **Screenshot:** the *Note de l'analyste* page on vote VTANR5L17V3394 (note from the cache, facts opened).

  ![Note de l'analyste](../docs/product/img/prototype_note.png)
