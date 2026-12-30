# Riverside Research: the plan on one page

Asha Rao, 10 January 2028. Read and signed by Grace Okafor and Leo Fernandes.

**The problem.** We have 40,000 summaries of open research papers. The catalogue only searches in titles. We watched three
readers on Monday: two gave up, and one needed 50 minutes.

**What it will do.** A reader asks in English or Arabic. They get a short answer, the exact words from a paper that prove it,
and the five papers that fit best. If we can't prove an answer, they only get the papers.

**What it won't do.** No chat, no advice about health, law or money, no search on the internet, no opening hours.

**Who may see what.** The 40,000 papers are for everybody with a card. A PDF in a reading room is only for that room.

| We're done when | We measure it with |
| --- | --- |
| the right paper is among the five for 8 of 10 questions | 18 held-out questions with a known paper |
| at most 1 wrong answer is on the screen | the same exam, 24 questions in all |
| nobody sees a paper from a strange room | tests, on each change |
| an answer takes less than a minute for half of the readers | the traces |
| the server is back within an hour after a crash | a restore that we've tried |

**How it's built.** One door (FastAPI), one database for everything (PostgreSQL with pgvector), one line (Redis and Celery),
one model on our own server (Qwen3 4B in Ollama). All of it in Docker, on one computer.

**What could go wrong.** The model invents something (so code checks each quote). A paper gives orders (so the model has no
tools). Twenty people come at once (so there's a line with an end). Leo is on holiday (so there's a runbook).

**In small steps.** 1 the papers · 2 the search · 3 the night shift · 4 answers with proof · 5 the door and the page ·
6 the exam · 7 the server · 8 the report. Each step is one pull request, and each one can be shown to somebody.
