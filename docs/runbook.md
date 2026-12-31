# When something is wrong

For whoever is here when Asha isn't. Each step can be done twice without harm. Commands run in this folder, on the server.
`dc` stands for `docker compose -f compose.prod.yaml --env-file .env --env-file release.env`.

| You see | Look at | Then |
| --- | --- | --- |
| the page doesn't open | `dc ps -a` | `dc up -d --wait` |
| "very busy right now" for more than an hour | `dc logs --tail 50 people` | `dc restart people` |
| only papers, never an answer | `dc logs --tail 50 model` | `dc restart model`, then wait two minutes |
| a new paper can't be found | `dc logs --tail 50 night` | wait five minutes, the clock looks for it by itself |
| it's worse since the last release | `tail -2 releases.jsonl` | `uv run python scripts/deploy.py --back` |
| somebody needs a card, or a new PIN | | `dc run --rm migrate python -m research.cards 1138 --rooms rivers` |
| it's much slower than before | `MODEL_THREADS` in `.env` | try 0, 4 and 8, and measure. In a virtual machine, more threads made it slower |
| the disk is full | `df -h`, `dc exec db du -sh /var/lib/postgresql` | move old files from `backups/` to the other building |

**The table is broken, or somebody deleted something.** Stop: `dc stop door people night clock`. Look for the newest backup
that's good. Read it into an empty database first (`uv run python scripts/backup.py test`). Then call Asha. Don't delete
the broken one: we'll want to know what happened.

**Somebody saw a paper that isn't for them.** `dc stop door` at once, and call Mrs. Okafor. Not tomorrow. Write down the time.

Once a month, on a Tuesday: `scripts/backup.py test`, and pull the plug once.
