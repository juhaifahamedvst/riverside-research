# Riverside Research

A reader asks in English or Arabic, and gets a short answer with its proof from 40,000 research papers.

## How good is it?

The numbers follow after the exam.

## How it works

```
reader -> door (FastAPI) -> line (Redis) -> worker (Celery) -> PostgreSQL: words, vectors, rights
             ^ ticket                          |   |
             +------------- answer ------------+   +-> Qwen3 4B (Ollama): reads five texts
                                 ^
                                 +-- code compares each quote and each number with the texts
```

The answer only comes if code can prove it. Otherwise, the reader gets the five papers that fit best.
Each question leaves a trace.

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

- everything that the exam will show

## Thanks

Titles and summaries come from [DOAJ](https://doaj.org) (CC0). The papers belong to their authors.
Code: MIT. The Riverside City Library and its people are invented.
