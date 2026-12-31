"""One real question through the front door, like a reader would ask it.

uv run python -m scripts.smoke http://127.0.0.1:8087 1138
It asks for the PIN, so that it doesn't stand in the history of the terminal.
"""

import getpass
import sys
import time

import httpx

QUESTION = "How many people died when the glacier lake at Giétro broke in 1818?"


def main(address: str, card: str) -> int:
    with httpx.Client(base_url=address, timeout=30, follow_redirects=True) as web:
        login = web.post("/login", data={"card": card, "pin": getpass.getpass("PIN: ")})
        # Our cookie is only for https. On the server itself, we knock without it, so we help a bit
        web.headers["Cookie"] = login.raise_for_status().headers["set-cookie"].split(";")[0]
        started = time.perf_counter()
        ticket = web.post("/questions", json={"text": QUESTION}).raise_for_status().json()["ticket"]
        while (now := web.get(f"/questions/{ticket}").json())["state"] == "waiting":
            time.sleep(1)
    print(f"{now['state']} after {time.perf_counter() - started:.0f} s: {now.get('answer')}")
    return 0 if now.get("answer") else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
