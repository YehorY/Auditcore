import json

import httpx
import pytest

from auditclue.accuse import Accuser, AccusationError, validate
from auditclue.config import Settings

SETTINGS = Settings(token="secret-test-token", gemini_keys=[], base_url="https://audit.test")
PAYLOAD = {
    "name": "Dana Payee", "employee_id": "p-005", "transaction_ids": ["E14"], "document_ids": ["doc-a2"],
    "reasoning": "Dana Payee (p-005) is linked to Shadow Agency: its payee account is her payroll account [doc-a2].",
}
STAFF = {"p-005": "Dana Payee"}


@pytest.fixture
def case(tmp_path, monkeypatch):
    monkeypatch.setenv("AUDIT_CLUE_DATA_DIR", str(tmp_path))
    state = tmp_path / "practice" / "state"
    state.mkdir(parents=True)
    line = {"entry_ids": ["E22"], "units": 1, "status": "ready", "unavailable": [],
            "documents": [{"document_id": "doc-a2", "filename": "payee_setup-ACCT-111.html", "content_type": "text/html",
                           "download_path": "/api/practice/documents/doc-a2", "sha256": None}]}
    (state / "pbc.jsonl").write_text(json.dumps(line) + "\n")
    return tmp_path


def api(status=200, answer=None):
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(status, json=answer if answer is not None else {
            "recorded": True, "correct": True, "found": 1, "culprits": 6, "wrong": 0,
            "entries_matched": 1, "entries_cited": 1, "accusation_id": "acc-1"})

    return httpx.MockTransport(handler), seen


def test_validate_catches_every_schema_problem():
    bad = {"name": "D", "employee_id": "p-005", "transaction_ids": [], "document_ids": ["doc-zz"] * 21, "reasoning": "short"}
    problems = validate(bad, {"doc-a2"}, STAFF)
    assert len(problems) == 6
    assert validate(PAYLOAD, {"doc-a2"}, STAFF) == []


def test_send_posts_the_payload_and_logs_the_answer(case):
    transport, seen = api()
    entry = Accuser("practice", SETTINGS, transport=transport).send(PAYLOAD, run_id="r1", staff=STAFF)

    assert entry["answer"]["correct"] is True
    [request] = seen
    assert request.url.path == "/api/practice/accuse"
    assert request.headers["Authorization"] == "Bearer secret-test-token"
    assert json.loads(request.content) == PAYLOAD
    logged = Accuser("practice", SETTINGS).log()
    assert [e["state"] for e in logged] == ["sending", "answered"]  # the intent is on disk before the POST
    assert [(e["payload"]["employee_id"], e["http_status"], e["run_id"]) for e in logged[1:]] == [("p-005", 200, "r1")]
    assert request.headers["Idempotency-Key"] == logged[0]["attempt_id"] == logged[1]["attempt_id"]
    assert "secret-test-token" not in (case / "practice" / "state" / "accusations.jsonl").read_text()


def test_same_person_is_never_sent_twice(case):
    transport, seen = api()
    accuser = Accuser("practice", SETTINGS, transport=transport)
    accuser.send(PAYLOAD, staff=STAFF)
    with pytest.raises(AccusationError, match="already accused"):
        accuser.send(PAYLOAD, staff=STAFF)
    assert len(seen) == 1


def test_refusals_happen_before_any_request(case):
    transport, seen = api()
    with pytest.raises(AccusationError, match="final"):
        Accuser("final", SETTINGS, transport=transport).send(PAYLOAD, staff=STAFF)
    with pytest.raises(AccusationError, match="AUDIT_CLUE_TOKEN"):
        Accuser("practice", Settings(token="", gemini_keys=[]), transport=transport).send(PAYLOAD, staff=STAFF)
    with pytest.raises(AccusationError, match="not in our PBC log"):
        Accuser("practice", SETTINGS, transport=transport).send({**PAYLOAD, "document_ids": ["doc-x"]}, staff=STAFF)
    assert seen == []


def test_api_rejection_is_logged_and_raised(case):
    transport, _ = api(422, {"code": "DOCUMENTS_NOT_HELD", "message": "not yours"})
    with pytest.raises(AccusationError, match="422"):
        Accuser("practice", SETTINGS, transport=transport).send(PAYLOAD, staff=STAFF)
    [_, entry] = Accuser("practice", SETTINGS).log()
    assert entry["http_status"] == 422 and entry["answer"]["code"] == "DOCUMENTS_NOT_HELD"
    # a rejected accusation does not block a corrected retry
    ok, _ = api()
    Accuser("practice", SETTINGS, transport=ok).send(PAYLOAD, staff=STAFF)


def test_feedback_maps_people_by_id_employee_number_or_name(case):
    from auditclue.feedback import by_person, fetch, load

    persons = {"p-005": {"name": "Dana Payee", "employee_no": "1005"}, "p-006": {"name": "Sam Same", "employee_no": "1006"},
               "p-007": {"name": "Sam Same", "employee_no": "1007"}}
    accusations = [{"name": "Dana Payee", "employee_id": "1005", "correct": False},
                   {"name": "Dana Payee", "employee_id": "p-005", "correct": True},
                   {"name": "Sam Same", "employee_id": "x"}]  # ambiguous name, unknown id: not matched
    assert {k: len(v) for k, v in by_person(accusations, persons).items()} == {"p-005": 2}

    transport = httpx.MockTransport(lambda r: httpx.Response(200, json=accusations))
    assert fetch("practice", SETTINGS, transport=transport) == accusations
    assert load("practice") == accusations


def test_lost_answer_is_never_resent_blindly(case):
    """A read timeout after the request left: logged `unknown`, not retried; the next send asks the server first."""
    posts, gets = [], []

    def timeout_then_listed(request):
        if request.method == "POST":
            posts.append(request)
            raise httpx.ReadTimeout("no answer", request=request)
        gets.append(request)
        return httpx.Response(200, json=[{"name": "Dana Payee", "employee_id": "p-005", "correct": True}])

    accuser = Accuser("practice", SETTINGS, transport=httpx.MockTransport(timeout_then_listed))
    with pytest.raises(AccusationError, match="ReadTimeout"):
        accuser.send(PAYLOAD, staff=STAFF)
    assert len(posts) == 1 and accuser.log()[-1]["state"] == "unknown"
    with pytest.raises(AccusationError, match="already accused"):
        accuser.send(PAYLOAD, staff=STAFF)
    assert len(posts) == 1 and len(gets) == 1  # the server listed it: recorded as sent, no second POST
    assert accuser.already_sent("p-005")["answer"]["resolved_from"].startswith("GET")


def test_lost_answer_not_on_the_server_is_sent_once_more(case):
    calls = []

    def handler(request):
        calls.append(request.method)
        if request.method == "GET":
            return httpx.Response(200, json=[])
        if calls.count("POST") == 1:
            return httpx.Response(502, json={})
        return httpx.Response(200, json={"recorded": True, "correct": True})

    accuser = Accuser("practice", SETTINGS, transport=httpx.MockTransport(handler))
    with pytest.raises(AccusationError, match="502"):
        accuser.send(PAYLOAD, staff=STAFF)
    assert calls == ["POST"]  # a 5xx is not retried: the server may have recorded it
    accuser.send(PAYLOAD, staff=STAFF)
    assert calls == ["POST", "GET", "POST"]
    assert [e["state"] for e in accuser.log()] == ["sending", "unknown", "not_received", "sending", "answered"]


def test_lost_answer_and_unreadable_list_blocks_the_send(case):
    posts = []

    def handler(request):
        if request.method == "POST":
            posts.append(request)
            raise httpx.RemoteProtocolError("dropped", request=request)
        return httpx.Response(500)

    accuser = Accuser("practice", SETTINGS, transport=httpx.MockTransport(handler))
    with pytest.raises(AccusationError):
        accuser.send(PAYLOAD, staff=STAFF)
    with pytest.raises(AccusationError, match="could not be read"):
        accuser.send(PAYLOAD, staff=STAFF)
    assert len(posts) == 1


def test_connection_refused_is_retried_because_nothing_was_sent(case, monkeypatch):
    monkeypatch.setattr("auditclue.accuse.time.sleep", lambda s: None)
    attempts = []

    def handler(request):
        attempts.append(request)
        if len(attempts) < 3:
            raise httpx.ConnectError("refused", request=request)
        return httpx.Response(200, json={"recorded": True})

    Accuser("practice", SETTINGS, transport=httpx.MockTransport(handler)).send(PAYLOAD, staff=STAFF)
    assert len(attempts) == 3 and len({a.headers["Idempotency-Key"] for a in attempts}) == 1
