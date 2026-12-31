import json
from types import SimpleNamespace

import httpx
import psycopg
import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient

from exam.pdf import make_pdf
from research import answer, api, tasks
from research.guard import pseudonym
from tests.conftest import put

pytestmark = pytest.mark.stores
PIN = "24681357"


@pytest.fixture
def web(stores: psycopg.Connection, monkeypatch: pytest.MonkeyPatch, tmp_path) -> TestClient:
    """Two readers. Mr. Tan is in the reading room "rivers". The jobs run at once, in here."""
    hashed = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1).hash(PIN)
    stores.execute("INSERT INTO readers VALUES ('1138', %s, '{rivers}')", (hashed,))
    stores.execute("INSERT INTO readers VALUES ('3011', %s)", (hashed,))
    monkeypatch.setitem(tasks.app.conf, "task_always_eager", True)
    monkeypatch.setattr(api.uploads, "FOLDER", tmp_path)
    return TestClient(api.app)


def enter(web: TestClient, card: str = "1138", pin: str = PIN):
    return web.post("/login", data={"card": card, "pin": pin})


def model_says(monkeypatch: pytest.MonkeyPatch, text: str = "", *quotes) -> None:
    said = json.dumps({"proof": list(quotes), "reply": text})
    reply = SimpleNamespace(
        message=SimpleNamespace(content=said), done_reason="stop", prompt_eval_count=1,
        eval_count=1, prompt_eval_duration=1, eval_duration=1,
    )  # fmt: skip
    pretend = SimpleNamespace(chat=lambda *_, **__: reply)
    monkeypatch.setattr(answer, "Client", lambda *_, **__: pretend)


def ask(web: TestClient, text: str) -> dict:
    ticket = web.post("/questions", json={"text": text}).json()["ticket"]
    return web.get(f"/questions/{ticket}").json() | {"ticket": ticket}


def test_without_a_card_nobody_gets_in(web: TestClient):
    assert web.get("/me").status_code == 401
    assert web.post("/questions", json={"text": "How deep is it?"}).status_code == 401
    assert enter(web, pin="11111111").status_code == 401
    assert enter(web, card="9999").status_code == 401
    assert enter(web).json()["rooms"] == ["rivers"]


def test_after_five_wrong_pins_the_door_stays_closed(web: TestClient):
    for _ in range(5):
        assert enter(web, pin="11111111").status_code == 401
    assert enter(web).status_code == 429


def test_an_answer_with_its_proof(web: TestClient, stores, monkeypatch):
    put(stores, "Floods", "In 1911, the river rose by four metres in a single night.")
    quote = {"source": 1, "words": "the river rose by four metres in a single night"}
    model_says(monkeypatch, "It rose by four metres.", quote)
    enter(web)
    result = ask(web, "How much did the river rise?")
    assert (result["state"], result["answer"]) == ("done", "It rose by four metres.")
    assert result["papers"][0]["title"] == "Floods"
    row = stores.execute("SELECT reader FROM questions").fetchone()
    assert row == (pseudonym("1138"),)


def test_an_invented_quote_never_reaches_the_reader(web: TestClient, stores, monkeypatch):
    put(stores, "Floods", "In 1911, the river rose by four metres in a single night.")
    invented = {"source": 1, "words": "the river rose by nine metres in a single night"}
    model_says(monkeypatch, "It rose by nine metres.", invented)
    enter(web)
    result = ask(web, "How much did the river rise?")
    assert result["answer"] == "" and not {"reason", "raw"} & result.keys()
    assert result["papers"][0]["title"] == "Floods"  # the papers are still there


def test_a_model_that_sleeps_is_no_dead_end(web: TestClient, stores, monkeypatch):
    def sleep(*_, **__):
        raise httpx.ReadTimeout("still thinking")

    put(stores, "Floods", "In 1911, the river rose by four metres in a single night.")
    monkeypatch.setattr(answer, "Client", lambda *_, **__: SimpleNamespace(chat=sleep))
    enter(web)
    result = ask(web, "How much did the river rise?")
    assert (result["state"], result["answer"]) == ("done", "")
    assert result["papers"][0]["title"] == "Floods"


def test_a_power_cut_in_the_middle_of_a_question(web: TestClient, stores, monkeypatch):
    put(stores, "Floods", "In 1911, the river rose by four metres in a single night.")
    quote = {"source": 1, "words": "the river rose by four metres"}
    model_says(monkeypatch, "It rose by four metres.", quote)
    enter(web)
    with monkeypatch.context() as dark:  # the job is taken, and then the light goes out
        dark.setattr(answer, "work_on", lambda _: None)
        ticket = web.post("/questions", json={"text": "How much did it rise?"}).json()["ticket"]
    assert web.get(f"/questions/{ticket}").json()["state"] == "waiting"
    assert tasks.again() == 1
    assert web.get(f"/questions/{ticket}").json()["answer"] == "It rose by four metres."
    assert tasks.again() == 0


def test_somebody_elses_ticket_does_not_exist(web: TestClient, monkeypatch):
    model_says(monkeypatch)
    enter(web)
    ticket = ask(web, "How deep is the river?")["ticket"]
    enter(web, card="3011")
    assert web.get(f"/questions/{ticket}").status_code == 404


def test_uploads_only_into_your_own_room_and_only_pdfs(web: TestClient):
    enter(web)
    pdf = ("plan.pdf", b"%PDF-1.7 nothing", "application/pdf")
    assert web.post("/papers", data={"room": "poems"}, files={"file": pdf}).status_code == 403
    fake = ("plan.pdf", b"MZ, I'm a program", "application/pdf")
    assert web.post("/papers", data={"room": "rivers"}, files={"file": fake}).status_code == 422
    paper = web.post("/papers", data={"room": "rivers"}, files={"file": pdf}).json()["paper"]
    assert web.get(f"/papers/{paper}").json()["state"].startswith("can't be read")


def test_a_real_pdf_can_be_found_with_its_page(web: TestClient, monkeypatch):
    model_says(monkeypatch)
    enter(web)
    pages = [
        "The mill was built in 1702 by two brothers. " * 5,
        "The mill burned down in 1911. " * 8,
    ]
    pdf = ("../../The old_mill.pdf", make_pdf(pages), "application/pdf")
    answer = web.post("/papers", data={"room": "rivers"}, files={"file": pdf}).json()
    assert answer["title"] == "The old mill"
    assert web.get(f"/papers/{answer['paper']}").json()["state"] == "ready"
    assert ask(web, "When did it burned down?")["papers"][0]["page"] == 2
    enter(web, card="3011")
    assert ask(web, "When did it burned down?")["papers"] == []


def test_twenty_questions_an_hour(web: TestClient, monkeypatch):
    model_says(monkeypatch)
    enter(web)
    codes = [web.post("/questions", json={"text": f"Question {n}"}).status_code for n in range(21)]
    assert codes == [202] * 20 + [429]


def test_every_page_has_the_safe_headers(web: TestClient):
    headers = web.get("/health").headers
    assert headers["Content-Security-Policy"].startswith("default-src 'self'")
    assert headers["X-Content-Type-Options"] == "nosniff"
