"""Bring one exact image to the server, and go back by yourself if it isn't well.

uv run python scripts/deploy.py ghcr.io/you/riverside-research@sha256:…
uv run python scripts/deploy.py --back
"""

import json
import re
import subprocess
import sys
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

LOG = Path("releases.jsonl")  # which box ran from when on. The last line is the one that's running
DOOR = "http://127.0.0.1:8087/health"
NOW = Path("release.env")  # the image that's running, for everybody who works on the server
COMPOSE = ["docker", "compose", "-f", "compose.prod.yaml"]
COMPOSE += ["--env-file", ".env", "--env-file", str(NOW)]


def start(image: str) -> bool:
    """True if all programs are healthy, and the door says so, too."""
    NOW.write_text(f"IMAGE={image}\n", encoding="utf-8")
    if subprocess.run([*COMPOSE, "up", "-d", "--wait", "--quiet-pull"]).returncode:
        return False
    with urllib.request.urlopen(DOOR, timeout=5) as answer:
        print("the door says", answer.read().decode())
    return True


def releases() -> list[str]:
    lines = LOG.read_text(encoding="utf-8").splitlines() if LOG.exists() else []
    return [json.loads(line)["image"] for line in lines]


def note(image: str) -> None:
    line = {"at": datetime.now(UTC).isoformat(timespec="seconds"), "image": image}
    with LOG.open("a", encoding="utf-8") as file:
        print(json.dumps(line), file=file)


def main(wish: str) -> int:
    before = releases()
    if wish == "--back":
        others = [image for image in before if image != before[-1]]
        if not others:
            print("there's nothing to go back to")
            return 1
        wish = others[-1]
    if not re.search(r"@sha256:[0-9a-f]{64}$", wish):
        print("only an image with its fingerprint (@sha256:…), never a name like :latest")
        return 1
    if before:  # the data first. An image can be changed back in seconds, a table can't
        subprocess.run([sys.executable, "scripts/backup.py", "make"], check=True)
    started = time.perf_counter()
    if start(wish):
        note(wish)
        print(f"running after {time.perf_counter() - started:.0f} s")
        return 0
    print("not healthy")
    if before:
        print("going back to the one before")
        start(before[-1])
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
