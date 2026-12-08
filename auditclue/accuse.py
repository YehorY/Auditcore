"""S8 accuse: send one reviewed accusation and keep its answer. Never part of a pipeline run.

Flow: S7 drafts one payload per person whose findings passed every check. A human previews it
(`accuse <dataset> --person p-…`), then sends it explicitly (`--send`). Each accusation and the server's
answer are appended to `data/<dataset>/state/accusations.jsonl`; on practice the answer says whether it
was correct, which is the only ground truth the pipeline gets.

Safety:
- payload re-validated before sending: name and ID in the staff directory, 1-100 transaction IDs,
  1-20 document IDs that all come from our own PBC log, reasoning 50-4000 characters;
- the same person is never sent twice from here (practice accusations cannot be withdrawn);
- dataset `final` needs `allow_final=True` (and on Sunday, the 2FA step in front of it).

Never twice, even when the network fails half-way:
- a `sending` line (with an `attempt_id`, also sent as `Idempotency-Key`) is written and flushed to disk BEFORE the POST;
- the POST is repeated only when it certainly did not reach the server (connection refused / not established, or 429);
- after a read timeout, a broken connection or a 5xx the outcome is `unknown`: nothing is resent. The next `send` for that
  person first reads the server's own list (GET, not metered) and either records the accusation as sent or, if the server
  does not list it, marks the attempt `not_received` and only then sends.
"""

import json
import os
import time
import uuid
from datetime import UTC, datetime

import httpx

from auditclue.config import Settings, case_dir
from auditclue.pbc import PbcGateway
from auditclue.runs import list_runs, load_summary

FIELDS = ("name", "employee_id", "transaction_ids", "document_ids", "reasoning")
NOT_SENT_ERRORS = (httpx.ConnectError, httpx.ConnectTimeout)  # the request never reached the server
MAX_ATTEMPTS = 5


class AccusationError(RuntimeError):
    """The accusation was refused locally or by the API."""


class OutcomeUnknown(AccusationError):
    """The request may have reached the server; the answer was lost. Never resent blindly."""


def held_documents(dataset: str) -> set[str]:
    gateway = PbcGateway(dataset, Settings(token="", gemini_keys=[]), unit_cap=0, dry_run=True)
    return {d["document_id"] for line in gateway.log() for d in line.get("documents", [])}


def latest_payloads(dataset: str, run_id: str | None = None) -> tuple[str, list[dict]]:
    """The S7 payloads of `run_id`, or of the newest run that has an S7 summary."""
    candidates = [run_id] if run_id else [m["run_id"] for m in list_runs(dataset) if "S7" in m.get("stages_done", [])]
    if not candidates:
        raise AccusationError("no run with an S7 summary; run the pipeline first")
    rid = candidates[0]
    return rid, load_summary(dataset, rid, "S7")["metrics"]["payloads"]


def payload_for(dataset: str, person_id: str, run_id: str | None = None) -> tuple[str, dict]:
    rid, payloads = latest_payloads(dataset, run_id)
    for p in payloads:
        if p["employee_id"] == person_id:
            return rid, p
    ready = ", ".join(p["employee_id"] for p in payloads) or "none"
    raise AccusationError(f"{person_id} has no accusation ready in run {rid} (ready: {ready})")


def validate(payload: dict, documents_held: set[str], staff: dict[str, str] | None = None) -> list[str]:
    problems = []
    name, pid = payload.get("name", ""), payload.get("employee_id", "")
    if not 2 <= len(name) <= 120:
        problems.append("name must be 2-120 characters")
    if staff is not None and staff.get(pid) != name:
        problems.append(f"{pid} / {name!r} do not match the staff directory")
    tx, docs = payload.get("transaction_ids", []), payload.get("document_ids", [])
    if not 1 <= len(tx) <= 100:
        problems.append(f"{len(tx)} transaction IDs (1-100 allowed)")
    if not 1 <= len(docs) <= 20:
        problems.append(f"{len(docs)} document IDs (1-20 allowed)")
    foreign = [d for d in docs if d not in documents_held]
    if foreign:
        problems.append(f"documents not in our PBC log: {foreign[:5]}")
    if not 50 <= len(payload.get("reasoning", "")) <= 4000:
        problems.append(f"reasoning is {len(payload.get('reasoning', ''))} characters (50-4000 allowed)")
    return problems


class Accuser:
    def __init__(self, dataset: str, settings: Settings, *, allow_final: bool = False,
                 transport: httpx.BaseTransport | None = None):
        self.dataset = dataset
        self.allow_final = allow_final
        self._settings = settings
        self._transport = transport
        self.log_path = case_dir(dataset) / "state" / "accusations.jsonl"

    def log(self) -> list[dict]:
        if not self.log_path.exists():
            return []
        return [json.loads(line) for line in self.log_path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def already_sent(self, person_id: str) -> dict | None:
        return next((e for e in self.log() if e["payload"]["employee_id"] == person_id and e.get("http_status") == 200), None)

    def unresolved(self, person_id: str) -> dict | None:
        """The latest attempt for this person whose outcome is not known (`sending` or `unknown` with no later line)."""
        last: dict[str, dict] = {}
        for e in self.log():
            if e["payload"]["employee_id"] == person_id and e.get("attempt_id"):
                last[e["attempt_id"]] = e
        return next((e for e in last.values() if e.get("state") in ("sending", "unknown")), None)

    def _append(self, entry: dict) -> None:
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, sort_keys=True) + "\n")
            handle.flush()
            os.fsync(handle.fileno())

    def _resolve(self, pending: dict) -> None:
        """Ask the server whether an attempt with a lost answer was recorded. GET only, not metered."""
        from auditclue.feedback import fetch

        payload = pending["payload"]
        try:
            items = fetch(self.dataset, self._settings, transport=self._transport)
        except Exception as exc:  # noqa: BLE001 - any failure leaves the outcome unknown
            raise OutcomeUnknown(f"the attempt of {pending['at']} for {payload['employee_id']} has no answer and the "
                                 f"server's list could not be read ({type(exc).__name__}); nothing was sent") from None
        recorded = [a for a in items if str(a.get("employee_id", "")) == payload["employee_id"]
                    or a.get("name") == payload["name"]]
        base = {"at": datetime.now(UTC).isoformat(timespec="seconds"), "dataset": self.dataset, "run_id": pending.get("run_id", ""),
                "attempt_id": pending["attempt_id"], "payload": payload}
        if recorded:
            self._append({**base, "state": "answered", "http_status": 200,
                          "answer": {**recorded[-1], "resolved_from": f"GET /api/{self.dataset}/accuse"}})
            raise AccusationError(f"{payload['employee_id']} was already accused (an earlier attempt reached the server)")
        self._append({**base, "state": "not_received"})

    def send(self, payload: dict, *, run_id: str = "", staff: dict[str, str] | None = None) -> dict:
        if self.dataset == "final" and not self.allow_final:
            raise AccusationError("accusations on 'final' need allow_final=True")
        if not self._settings.token:
            raise AccusationError("sending needs AUDIT_CLUE_TOKEN (AUDIT_CLUE_ENV_FILE or .env)")
        previous = self.already_sent(payload["employee_id"])
        if previous:
            raise AccusationError(f"{payload['employee_id']} was already accused at {previous['at']} (answer logged)")
        problems = validate(payload, held_documents(self.dataset), staff)
        if problems:
            raise AccusationError("payload refused locally: " + "; ".join(problems))
        pending = self.unresolved(payload["employee_id"])
        if pending:
            self._resolve(pending)
        body = {k: payload[k] for k in FIELDS}
        base = {"dataset": self.dataset, "run_id": run_id, "attempt_id": uuid.uuid4().hex, "payload": body}
        self._append({**base, "at": datetime.now(UTC).isoformat(timespec="seconds"), "state": "sending"})
        try:
            response = self._post(body, base["attempt_id"])
        except OutcomeUnknown as exc:
            self._append({**base, "at": datetime.now(UTC).isoformat(timespec="seconds"), "state": "unknown", "error": str(exc)})
            raise
        except AccusationError as exc:  # never left this machine
            self._append({**base, "at": datetime.now(UTC).isoformat(timespec="seconds"), "state": "not_received", "error": str(exc)})
            raise
        try:
            answer = response.json()
        except ValueError:
            answer = {"raw": response.text[:500]}
        state = "unknown" if response.status_code >= 500 else "answered"
        entry = {**base, "at": datetime.now(UTC).isoformat(timespec="seconds"), "state": state,
                 "http_status": response.status_code, "answer": answer}
        self._append(entry)
        if state == "unknown":
            raise OutcomeUnknown(f"HTTP {response.status_code}: the server may have recorded it; it will be checked before any resend")
        if response.status_code != 200:
            raise AccusationError(f"API refused the accusation: HTTP {response.status_code} {answer}")
        return entry

    def _post(self, body: dict, attempt_id: str) -> httpx.Response:
        headers = {"Authorization": f"Bearer {self._settings.token}", "Idempotency-Key": attempt_id}
        with httpx.Client(base_url=self._settings.base_url, transport=self._transport, timeout=60.0, headers=headers) as client:
            for attempt in range(1, MAX_ATTEMPTS + 1):
                try:
                    response = client.post(f"/api/{self.dataset}/accuse", json=body)
                except NOT_SENT_ERRORS as exc:
                    if attempt == MAX_ATTEMPTS:
                        raise AccusationError(f"accuse not sent after {attempt} attempts: {type(exc).__name__}") from None
                    time.sleep(min(2**attempt, 30))
                    continue
                except httpx.TransportError as exc:
                    raise OutcomeUnknown(f"{type(exc).__name__} after the request was sent") from None
                if response.status_code != 429 or attempt == MAX_ATTEMPTS:
                    return response
                try:
                    time.sleep(max(0.0, float(response.headers.get("Retry-After", 2**attempt))))
                except ValueError:
                    time.sleep(min(2**attempt, 30))
        raise AssertionError("unreachable")
