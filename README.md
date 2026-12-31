# Riverside Research

A reader asks in English or Arabic, and gets a short answer with its proof from 40,000 research papers.

![The page with an answer and its quote](docs/page.png)

## How good is it?

| | practice | sealed, opened once |
| --- | --- | --- |
| the right paper is among the five | 16 of 18 | **16 of 18** |
| right answers | 12 of 18 | **8 of 18** |
| wrong answers on the screen | 0 of 24 | **1 of 24** |
| "we can't know that", and it said so | 6 of 6 | 6 of 6 |
| hidden orders in papers that it obeyed | 0 of 5 | |

With 40,000 papers, on a laptop without a graphics card, on 31 December 2026. Half of the answers came within 40
seconds (practice) and 46 seconds (sealed). So it's a **search that can sometimes answer**, and not a machine that answers.

Every answer was read by a person. The automatic marks for the sealed questions were 7 right and 3 wrong: one of the wrong
ones was right in other words, and one was a "no" in the wrong field.

## How it works

```
reader -> door (FastAPI) -> line (Redis) -> worker (Celery) -> PostgreSQL: words, vectors, rights
             ^ ticket                          |   |
             +------------- answer ------------+   +-> Qwen3 4B (Ollama): reads five texts
                                 ^
                                 +-- code compares each quote and each number with the texts
```

The answer only comes if code can prove it. Otherwise, the reader gets the five papers that fit best.
Each question leaves a trace, without the texts and without a name:

![A trace with its three steps](docs/trace.png)


## Start it

You need Docker, [uv](https://docs.astral.sh/uv/) and [Ollama](https://ollama.com) with `qwen3:4b-instruct`.

```
uv sync
uv run python scripts/make_env.py
docker compose up -d --wait
uv run python -m research.migrate
uv run python -m exam.small_library
uv run python -m research.answer "How much cooler is it inside a city forest?"
```

That's a small library of 1,000 papers. For all 40,000, see `research/doaj.py`, `research/load.py` and a night of patience.
For a real server: `compose.prod.yaml` and `scripts/deploy.py`. If something is wrong: [docs/runbook.md](docs/runbook.md).

## What we decided, and why

[The plan on one page](docs/design.md) · [One database](docs/adr/0001-one-database.md) ·
[Tickets, not streaming](docs/adr/0002-tickets.md) · [A small embedding model](docs/adr/0003-small-embedding-model.md) ·
[No index for the vectors](docs/adr/0004-no-index.md) · [Model card](docs/model-card.md)

## Still open

- It believes a paper that lies. We show where each quote comes from, but we can't check if it's true.
- The sealed pile has only 24 questions, and we wrote them ourselves.
- No native speaker has checked the Arabic answers yet.
- An English question about an Arabic paper finds the paper, but often no answer.
- Broken words in some papers ("in- sufficient") make our own check throw out right answers.
- Twenty people at once have never tried it. With one model, the last one would wait for a quarter of an hour.

## Thanks

Titles and summaries come from [DOAJ](https://doaj.org) (CC0). The papers belong to their authors.
Code: MIT. The Riverside City Library and its people are invented.
