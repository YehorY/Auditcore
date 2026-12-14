import hashlib
import json

import httpx
import pytest

from auditclue.config import Settings
from auditclue.pbc import FinalNotAllowed, PbcError, PbcGateway, UnitCapExceeded, UnknownTransaction, logged_units_used

TOKEN = "secret-test-token"
SETTINGS = Settings(token=TOKEN, gemini_keys=[], base_url="https://pbc.test")


def file_bytes(document_id: str) -> bytes:
    return f"content of {document_id}".encode()


def doc_json(dataset: str, document_id: str, filename: str) -> dict:
    return {
        "document_id": document_id,
        "filename": filename,
        "content_type": "application/pdf",
        "bytes": len(file_bytes(document_id)),
        "sha256": hashlib.sha256(file_bytes(document_id)).hexdigest(),
        "download_path": f"/api/{dataset}/documents/{document_id}",
    }


def ready(dataset: str, ids: list[str], documents: list[dict], unavailable: list[dict] | None = None) -> dict:
    return {
        "request_id": "r-1",
        "dataset": dataset,
        "dataset_version": "v1",
        "status": "ready",
        "resolved_scope": {"sources": [], "transaction_ids": ids},
        "documents": documents,
        "unavailable": unavailable or [],
        "usage": {},
        "metered": {"transaction_units": len(ids), "question_documents": 0},
    }


class FakeApi:
    """Records every call; `pbc` maps a request body's IDs to a response (or callable)."""

    def __init__(self, dataset: str = "practice", docs_per_id: int = 2):
        self.dataset = dataset
        self.docs_per_id = docs_per_id
        self.calls: list[httpx.Request] = []
        self.pbc_responses: list = []  # optional queue of overrides

    def pbc_calls(self) -> list[list[str]]:
        return [json.loads(r.content)["transaction_ids"] for r in self.calls if r.url.path.endswith("/pbc")]

    def default_pbc(self, ids: list[str]) -> httpx.Response:
        docs = [doc_json(self.dataset, f"d-{i}-{n}", f"invoice {n}.pdf") for i in ids for n in range(self.docs_per_id)]
        return httpx.Response(200, json=ready(self.dataset, ids, docs))

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        assert request.headers["Authorization"] == f"Bearer {TOKEN}"
        if request.url.path.endswith("/pbc"):
            ids = json.loads(request.content)["transaction_ids"]
            if self.pbc_responses:
                override = self.pbc_responses.pop(0)
                return override(ids) if callable(override) else override
            return self.default_pbc(ids)
        document_id = request.url.path.rsplit("/", 1)[1]
        body = file_bytes(document_id)
        return httpx.Response(200, content=body, headers={"X-Content-SHA256": hashlib.sha256(body).hexdigest()})


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("AUDIT_CLUE_DATA_DIR", str(tmp_path))
    monkeypatch.setattr("auditclue.pbc.time.sleep", lambda seconds: None)
    return tmp_path


def gateway(api: FakeApi, dataset: str = "practice", **kwargs) -> PbcGateway:
    kwargs.setdefault("unit_cap", 10)
    return PbcGateway(dataset, SETTINGS, transport=httpx.MockTransport(api), **kwargs)


def test_request_downloads_and_caches(data_dir):
    api = FakeApi()
    gw = gateway(api)

    docs = gw.request(["GJ-1"])

    assert len(docs) == 2
    for doc in docs:
        assert doc.entry_ids == ["GJ-1"]
        assert doc.path.parent == data_dir / "practice" / "documents"
        assert doc.path.name == f"{doc.document_id}__{doc.filename}"
        assert doc.path.read_bytes() == file_bytes(doc.document_id)
        assert doc.sha256 == hashlib.sha256(file_bytes(doc.document_id)).hexdigest()
    assert gw.units_used() == 1
    assert gw.held("GJ-1")
    [line] = gw.log()
    assert line["entry_ids"] == ["GJ-1"] and line["units"] == 1
    assert all("download_path" in d for d in line["documents"])
    assert TOKEN not in (data_dir / "practice" / "state" / "pbc.jsonl").read_text()


def test_held_id_is_never_sent_again():
    api = FakeApi()
    gw = gateway(api)
    first = gw.request(["GJ-1"])
    api.calls.clear()

    again = gw.request(["GJ-1"])

    assert api.calls == []
    assert again == first
    assert gw.units_used() == 1


def test_mixed_request_sends_only_new_ids_one_per_call():
    api = FakeApi()
    gw = gateway(api)
    gw.request(["GJ-1"])

    docs = gw.request(["GJ-1", "GJ-2", "GJ-3", "GJ-2"])

    assert api.pbc_calls() == [["GJ-1"], ["GJ-2"], ["GJ-3"]]
    assert {d.entry_ids[0] for d in docs} == {"GJ-1", "GJ-2", "GJ-3"}
    assert len(docs) == 6
    assert gw.units_used() == 3


def test_unit_cap_blocks_before_sending():
    api = FakeApi()
    gw = gateway(api, unit_cap=1)

    with pytest.raises(UnitCapExceeded):
        gw.request(["GJ-1", "GJ-2"])

    assert api.calls == []
    assert gw.units_used() == 0


def test_total_cap_enforces_cumulative_limit_across_runs():
    api = FakeApi()
    gw1 = gateway(api, unit_cap=5, total_cap=2)
    gw1.request(["GJ-1", "GJ-2"])
    assert gw1.units_used() == 2

    # Second gateway instance (new run) sees cumulative 2 units in pbc.jsonl and refuses GJ-3
    api.calls.clear()
    gw2 = gateway(api, unit_cap=5, total_cap=2)
    with pytest.raises(UnitCapExceeded, match="cumulative total cap"):
        gw2.request(["GJ-3"])
    assert api.calls == []
    assert gw2.units_used() == 2


def test_dry_run_sends_nothing(data_dir):
    api = FakeApi()
    gw = gateway(api, dry_run=True)

    assert gw.request(["GJ-1"]) == []

    assert api.calls == []
    assert not gw.held("GJ-1")
    assert gw.units_used() == 0
    assert gw.log() == []


def test_final_requires_allow_final():
    api = FakeApi(dataset="final")
    gw = gateway(api, dataset="final")

    with pytest.raises(FinalNotAllowed):
        gw.request(["GJ-1"])
    assert api.calls == []

    allowed = gateway(api, dataset="final", allow_final=True)
    assert len(allowed.request(["GJ-1"])) == 2


def test_too_broad_splits_batch():
    api = FakeApi()
    too_broad = httpx.Response(
        422,
        json={"code": "CLARIFICATION_REQUIRED", "reason": "too_broad", "message": "send fewer IDs", "retryable": False},
    )
    api.pbc_responses = [too_broad]
    gw = gateway(api)

    docs = gw.request(["GJ-1", "GJ-2", "GJ-3", "GJ-4"], batch=True)

    assert api.pbc_calls() == [["GJ-1", "GJ-2", "GJ-3", "GJ-4"], ["GJ-1", "GJ-2"], ["GJ-3", "GJ-4"]]
    assert len(docs) == 8
    assert gw.units_used() == 4
    assert [line["entry_ids"] for line in gw.log()] == [["GJ-1", "GJ-2"], ["GJ-3", "GJ-4"]]


def test_unavailable_marks_held():
    api = FakeApi()
    unavailable = [{"reference": "INV-1 delivery note", "status": "unavailable", "reason": "not retained"}]
    api.pbc_responses = [lambda ids: httpx.Response(200, json=ready("practice", ids, [], unavailable))]
    gw = gateway(api)

    assert gw.request(["GJ-1"]) == []

    assert gw.held("GJ-1")
    assert gw.documents_for("GJ-1") == []
    assert gw.log()[0]["unavailable"] == unavailable
    assert gw.units_used() == 1


def test_no_evidence_marks_held_with_no_documents_and_is_free():
    api = FakeApi()
    api.pbc_responses = [
        httpx.Response(
            422,
            json={"code": "CLARIFICATION_REQUIRED", "reason": "no_evidence", "message": "none", "retryable": False},
        )
    ]
    gw = gateway(api)

    assert gw.request(["GJ-1"]) == []

    assert gw.held("GJ-1")
    assert gw.units_used() == 0
    api.calls.clear()
    gw.request(["GJ-1"])
    assert api.calls == []


def test_unknown_transaction_raises_and_does_not_mark_held():
    api = FakeApi()
    api.pbc_responses = [
        httpx.Response(422, json={"code": "UNKNOWN_TRANSACTION", "message": "not in ledger", "retryable": False})
    ]
    gw = gateway(api)

    with pytest.raises(UnknownTransaction, match="JEL-9"):
        gw.request(["JEL-9"])

    assert not gw.held("JEL-9")
    assert gw.log() == []


def test_retry_reuses_idempotency_key_after_5xx_and_429():
    api = FakeApi()
    api.pbc_responses = [
        httpx.Response(503, json={"code": "STORAGE", "message": "retry", "retryable": True}, headers={"Retry-After": "1"}),
        httpx.Response(429, json={"code": "LIMIT", "message": "slow", "retryable": True}, headers={"Retry-After": "2"}),
    ]
    gw = gateway(api)

    assert len(gw.request(["GJ-1"])) == 2

    keys = [r.headers["Idempotency-Key"] for r in api.calls if r.url.path.endswith("/pbc")]
    assert len(keys) == 3 and len(set(keys)) == 1
    assert gw.units_used() == 1


def test_other_client_error_raises_without_marking_held():
    api = FakeApi()
    api.pbc_responses = [httpx.Response(401, json={"code": "UNAUTHORIZED", "message": "bad", "retryable": False})]
    gw = gateway(api)

    with pytest.raises(PbcError) as excinfo:
        gw.request(["GJ-1"])

    assert TOKEN not in str(excinfo.value)
    assert not gw.held("GJ-1")


def test_restart_is_consistent():
    api = FakeApi()
    gateway(api).request(["GJ-1", "GJ-2"])

    reborn = gateway(api)

    assert reborn.units_used() == 2
    assert reborn.held("GJ-1") and reborn.held("GJ-2") and not reborn.held("GJ-3")


def test_crash_before_download_refetches_documents_for_free():
    api = FakeApi()
    gw = gateway(api)
    docs = gw.request(["GJ-1"])
    for doc in docs:
        doc.path.unlink()  # as if the process died after writing the log line
    api.calls.clear()

    again = gateway(api).documents_for("GJ-1")

    assert api.pbc_calls() == []
    assert len(api.calls) == 2  # two free downloads
    assert all(doc.path.read_bytes() == file_bytes(doc.document_id) for doc in again)


def test_checksum_mismatch_raises():
    api = FakeApi()
    real = api.__call__

    def corrupt(request):
        response = real(request)
        if "/documents/" in request.url.path:
            return httpx.Response(
                200, content=b"garbage", headers={"X-Content-SHA256": response.headers["X-Content-SHA256"]}
            )
        return response

    gw = PbcGateway("practice", SETTINGS, unit_cap=10, transport=httpx.MockTransport(corrupt))

    with pytest.raises(PbcError, match="checksum"):
        gw.request(["GJ-1"])
    assert gw.held("GJ-1")  # the log was written first; download can be retried for free


def test_cli_prints_paths_and_units(monkeypatch, capsys, data_dir):
    import functools

    from auditclue import run

    api = FakeApi()
    monkeypatch.setattr(run, "load_settings", lambda: SETTINGS)
    monkeypatch.setattr(run, "PbcGateway", functools.partial(PbcGateway, transport=httpx.MockTransport(api)))

    run.main(["pbc", "practice", "GJ-1", "--unit-cap", "1"])

    out = capsys.readouterr().out.splitlines()
    assert out[-1] == "units 1"
    assert len(out) == 3 and all(str(data_dir / "practice" / "documents") in line for line in out[:2])
    assert TOKEN not in "\n".join(out)

    run.main(["pbc", "practice", "GJ-1", "GJ-2", "--unit-cap", "1", "--dry-run"])
    out = capsys.readouterr().out.splitlines()
    assert "GJ-2 would request" in out and out[-1] == "units 1"


def _one_doc(api: FakeApi, **override) -> None:
    def respond(ids):
        doc = {**doc_json(api.dataset, "d-x", "invoice.pdf"), **override}
        return httpx.Response(200, json=ready(api.dataset, ids, [doc]))
    api.pbc_responses.append(respond)


def test_absolute_download_path_is_refused_and_the_token_stays_home(data_dir):
    for bad in ("https://evil.test/steal", "//evil.test/steal", "http://pbc.test/api/practice/documents/d-x"):
        api = FakeApi()
        _one_doc(api, download_path=bad)
        with pytest.raises(PbcError, match="only paths on the API host"):
            gateway(api).request([f"GJ-{len(bad)}"])
        assert all(r.url.host == "pbc.test" and r.url.path.endswith("/pbc") for r in api.calls)


def test_document_id_cannot_leave_the_documents_folder(data_dir):
    api = FakeApi()
    _one_doc(api, document_id="../../state/evil", download_path="/api/practice/documents/d-x")
    [doc] = gateway(api).request(["GJ-9"])
    assert doc.path.parent == data_dir / "practice" / "documents"
    assert not (data_dir / "practice" / "state" / "evil__invoice.pdf").exists()
    assert doc.document_id == "../../state/evil"  # the id itself is kept as the API gave it; only the file name is cleaned


def test_sending_intent_is_flushed_to_disk_before_post(data_dir):
    api = FakeApi()
    log_path = data_dir / "practice" / "state" / "pbc.jsonl"
    on_disk_during_post: list[dict] = []

    def check_disk_then_respond(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/pbc"):
            on_disk_during_post.extend(json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines())
        return api(request)

    gw = PbcGateway("practice", SETTINGS, unit_cap=10, transport=httpx.MockTransport(check_disk_then_respond))
    gw.request(["GJ-1"])

    [intent] = on_disk_during_post
    [post_req] = [r for r in api.calls if r.url.path.endswith("/pbc")]
    assert intent["status"] == "sending" and intent["units"] == 0 and intent["entry_ids"] == ["GJ-1"]
    assert intent["idempotency_key"] == post_req.headers["Idempotency-Key"]
    raw_lines = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]
    assert [r["status"] for r in raw_lines] == ["sending", "ready"]
    assert raw_lines[0]["idempotency_key"] == raw_lines[1]["idempotency_key"]
    assert len(gw.log()) == 1 and gw.log()[0]["status"] == "ready"
    assert logged_units_used("practice") == 1


def test_lost_response_across_runs_reuses_persisted_idempotency_key(data_dir):
    from auditclue.replay import _load_oracle

    first_keys: list[str] = []

    def drop_all(request: httpx.Request) -> httpx.Response:
        first_keys.append(request.headers["Idempotency-Key"])
        raise httpx.ReadTimeout("answer lost", request=request)

    gw1 = PbcGateway("practice", SETTINGS, unit_cap=10, transport=httpx.MockTransport(drop_all))
    with pytest.raises(PbcError, match="ReadTimeout"):
        gw1.request(["GJ-1"])

    assert len(first_keys) == 5 and len(set(first_keys)) == 1
    assert not gw1.held("GJ-1")
    assert gw1.units_used() == 0 and logged_units_used("practice") == 0

    # A new gateway instance in a fresh run sees GJ-1 is still unheld and reuses the exact persisted key
    api = FakeApi()
    reborn = gateway(api)
    assert not reborn.held("GJ-1")
    docs = reborn.request(["GJ-1"])

    assert len(docs) == 2 and reborn.held("GJ-1")
    assert reborn.units_used() == 1 and logged_units_used("practice") == 1
    [resume_post] = [r for r in api.calls if r.url.path.endswith("/pbc")]
    assert resume_post.headers["Idempotency-Key"] == first_keys[0]
    log_path = data_dir / "practice" / "state" / "pbc.jsonl"
    raw_lines = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]
    assert [r["status"] for r in raw_lines] == ["sending", "ready"]
    oracle = _load_oracle(log_path)
    assert oracle["GJ-1"]["status"] == "ready" and len(oracle["GJ-1"]["documents"]) == 2


def test_exhausted_5xx_keeps_idempotency_key_for_next_run():
    fail_api = FakeApi()
    fail_api.pbc_responses = [httpx.Response(503, json={"code": "STORAGE", "retryable": True})] * 5
    gw1 = gateway(fail_api)
    with pytest.raises(PbcError, match="503"):
        gw1.request(["GJ-1"])
    first_key = fail_api.calls[0].headers["Idempotency-Key"]
    assert not gw1.held("GJ-1")

    ok_api = FakeApi()
    gw2 = gateway(ok_api)
    gw2.request(["GJ-1"])
    [resume_post] = [r for r in ok_api.calls if r.url.path.endswith("/pbc")]
    assert resume_post.headers["Idempotency-Key"] == first_key
    assert gw2.units_used() == 1


def test_definitive_4xx_rejection_closes_pending_key(data_dir):
    bad_api = FakeApi()
    bad_api.pbc_responses = [httpx.Response(401, json={"code": "UNAUTHORIZED", "message": "expired"})]
    with pytest.raises(PbcError, match="401"):
        gateway(bad_api).request(["GJ-1"])
    rejected_key = bad_api.calls[0].headers["Idempotency-Key"]

    ok_api = FakeApi()
    gateway(ok_api).request(["GJ-1"])
    [fresh_post] = [r for r in ok_api.calls if r.url.path.endswith("/pbc")]
    assert fresh_post.headers["Idempotency-Key"] != rejected_key
    assert TOKEN not in (data_dir / "practice" / "state" / "pbc.jsonl").read_text(encoding="utf-8")


def test_torn_ready_tail_recovers_with_sending_idempotency_key(data_dir):
    log_path = data_dir / "practice" / "state" / "pbc.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    sending = {
        "at": "2026-12-14T18:00:00+00:00",
        "dataset": "practice",
        "documents": [],
        "entry_ids": ["GJ-1"],
        "idempotency_key": "k-persisted-before-crash",
        "status": "sending",
        "unavailable": [],
        "units": 0,
    }
    log_path.write_text(json.dumps(sending) + '\n{"at": "2026-12-14', encoding="utf-8")
    assert logged_units_used("practice") == 0

    api = FakeApi()
    gw = gateway(api)
    assert not gw.held("GJ-1")
    gw.request(["GJ-1"])

    [post_req] = [r for r in api.calls if r.url.path.endswith("/pbc")]
    assert post_req.headers["Idempotency-Key"] == "k-persisted-before-crash"
    raw_lines = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]
    assert [r["status"] for r in raw_lines] == ["sending", "ready"]
    reborn = gateway(api)
    assert reborn.held("GJ-1") and reborn.units_used() == 1


def test_408_and_409_keep_idempotency_key_open_for_next_run():
    t408_api = FakeApi()
    t408_api.pbc_responses = [httpx.Response(408, json={"code": "TIMEOUT"})] * 5
    with pytest.raises(PbcError, match="408"):
        gateway(t408_api).request(["GJ-1"])
    keys_408 = [r.headers["Idempotency-Key"] for r in t408_api.calls if r.url.path.endswith("/pbc")]
    assert len(keys_408) == 5 and len(set(keys_408)) == 1

    ok_api = FakeApi()
    gateway(ok_api).request(["GJ-1"])
    [resume_408] = [r for r in ok_api.calls if r.url.path.endswith("/pbc")]
    assert resume_408.headers["Idempotency-Key"] == keys_408[0]

    t409_api = FakeApi()
    t409_api.pbc_responses = [httpx.Response(409, json={"code": "IN_PROGRESS"})]
    with pytest.raises(PbcError, match="409"):
        gateway(t409_api).request(["GJ-2"])
    key_409 = t409_api.calls[0].headers["Idempotency-Key"]

    ok_api2 = FakeApi()
    gateway(ok_api2).request(["GJ-2"])
    [resume_409] = [r for r in ok_api2.calls if r.url.path.endswith("/pbc")]
    assert resume_409.headers["Idempotency-Key"] == key_409


def test_unclosed_sending_is_reserved_against_total_cap_until_resolved():
    ok_api = FakeApi()
    gateway(ok_api, unit_cap=5, total_cap=2).request(["GJ-1"])

    def drop_all(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("answer lost", request=request)

    gw_drop = PbcGateway("practice", SETTINGS, unit_cap=5, total_cap=2, transport=httpx.MockTransport(drop_all))
    with pytest.raises(PbcError, match="ReadTimeout"):
        gw_drop.request(["GJ-2"])

    # GJ-1 (1 confirmed unit) + GJ-2 (1 unclosed in-flight unit) = 2: a fresh GJ-3 must be blocked by total_cap=2
    fresh_api = FakeApi()
    gw_next = gateway(fresh_api, unit_cap=5, total_cap=2)
    with pytest.raises(UnitCapExceeded, match="unresolved in-flight"):
        gw_next.request(["GJ-3"])
    assert fresh_api.calls == []

    # Retrying GJ-2 itself reuses its persisted key and is allowed within total_cap=2
    assert len(gw_next.request(["GJ-2"])) == 2
    assert gw_next.units_used() == 2
