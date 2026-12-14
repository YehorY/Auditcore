"""PBC gateway: the only code allowed to call the metered document API.

Every served request costs one unit per transaction ID, and asking again is charged again, so
the gateway keeps an append-only log in `data/<dataset>/state/pbc.jsonl` and never sends an ID
that the log already holds. A `sending` line (carrying `Idempotency-Key`) is written and flushed
to disk BEFORE the POST, so a lost response or crashed run reuses the same key on the next try;
the outcome line (`ready` or `no_evidence`) is flushed before its documents are downloaded, and
downloads are free, so missing files are re-fetched lazily from their `download_path`.
"""

import hashlib
import json
import os
import re
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

import httpx

from auditclue.config import Settings, case_dir
from auditclue.models import Document

MAX_IDS_PER_REQUEST = 100
MAX_ATTEMPTS = 5
RETRY_STATUSES = {408, 429, 500, 502, 503, 504}


class PbcError(RuntimeError):
    """The API refused or failed a call."""


class UnitCapExceeded(PbcError):
    """Sending these IDs would spend more units than this gateway is allowed."""


class FinalNotAllowed(PbcError):
    """A call to dataset `final` without `allow_final=True`."""


class UnknownTransaction(PbcError):
    """The API does not know one or more of the requested transaction IDs."""

    def __init__(self, entry_ids: list[str], message: str):
        super().__init__(f"unknown transaction ID(s) {', '.join(entry_ids)}: {message}")
        self.entry_ids = entry_ids


def _safe_filename(name: str) -> str:
    cleaned = re.sub(r"[/\\\x00-\x1f]", "_", name).lstrip(".")
    return cleaned or "document"


def _relative_api_path(path: str) -> str:
    """A path on the API host only. An absolute or scheme-relative URL would make httpx send the bearer token elsewhere."""
    if not isinstance(path, str) or not path.startswith("/") or path.startswith("//") or "\\" in path:
        raise PbcError(f"refused download path {path!r}: only paths on the API host are followed")
    return path


def _parse_log(log_path: Path) -> tuple[list[dict], dict[tuple[str, ...], str], str | None]:
    """Read `pbc.jsonl` into `(resolved_entries, pending_keys_by_scope, clean_prefix_if_torn)`."""
    if not log_path.is_file():
        return [], {}, None
    lines = log_path.read_text(encoding="utf-8").splitlines()
    entries: list[dict] = []
    pending: dict[tuple[str, ...], str] = {}
    clean_prefix: str | None = None
    for number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            if number == len(lines):  # torn final write: that line never finished flushing
                clean_prefix = "".join(prev + "\n" for prev in lines[: number - 1] if prev.strip())
                break
            raise
        scope = tuple(record.get("entry_ids") or ())
        status = record.get("status")
        if status == "sending":
            if scope and record.get("idempotency_key"):
                pending[scope] = record["idempotency_key"]
        elif status == "rejected":
            pending.pop(scope, None)
        else:
            pending.pop(scope, None)
            entries.append(record)
    return entries, pending, clean_prefix


def logged_units_used(dataset: str) -> int:
    """Cumulative PBC units recorded in `data/<dataset>/state/pbc.jsonl` across all runs."""
    entries, _, _ = _parse_log(case_dir(dataset) / "state" / "pbc.jsonl")
    return sum(int(entry.get("units", 0)) for entry in entries)


class PbcGateway:
    """Cached, capped access to `/api/<dataset>/pbc`.

    `unit_cap` limits the units this instance may spend; `units_used()` is the total over the log.
    """

    def __init__(
        self,
        dataset: str,
        settings: Settings,
        *,
        unit_cap: int,
        total_cap: int | None = None,
        dry_run: bool = False,
        allow_final: bool = False,
        transport: httpx.BaseTransport | None = None,
    ):
        self.dataset = dataset
        self.unit_cap = unit_cap
        self.total_cap = total_cap
        self.dry_run = dry_run
        self.allow_final = allow_final
        self.would_send: list[str] = []  # IDs a dry run would have requested
        self._settings = settings
        self._transport = transport
        self._client: httpx.Client | None = None
        self._spent = 0
        root = case_dir(dataset)
        self._log_path = root / "state" / "pbc.jsonl"
        self._documents_dir = root / "documents"
        self._log, self._pending, self._clean_prefix = self._read_log()

    # --- cache -------------------------------------------------------------------------------

    def _read_log(self) -> tuple[list[dict], dict[tuple[str, ...], str], str | None]:
        return _parse_log(self._log_path)

    def _write_log(self, entry: dict) -> None:
        if self._clean_prefix is not None:
            partial = self._log_path.with_name(self._log_path.name + ".part")
            with partial.open("w", encoding="utf-8") as handle:
                handle.write(self._clean_prefix)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(partial, self._log_path)
            self._clean_prefix = None
        with self._log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, sort_keys=True) + "\n")
            handle.flush()
            os.fsync(handle.fileno())

    def _append_log(self, entry: dict) -> None:
        self._write_log(entry)
        self._log.append(entry)

    def log(self) -> list[dict]:
        return [dict(entry) for entry in self._log]

    def units_used(self) -> int:
        return sum(entry["units"] for entry in self._log)

    def held(self, entry_id: str) -> bool:
        return any(entry_id in entry["entry_ids"] for entry in self._log)

    def documents_for(self, entry_id: str) -> list[Document]:
        """Documents held for `entry_id`, downloading (free) any file that is missing locally."""
        documents: dict[str, Document] = {}
        for entry in self._log:
            if entry_id not in entry["entry_ids"]:
                continue
            for raw in entry["documents"]:
                if raw["document_id"] not in documents:
                    documents[raw["document_id"]] = self._materialise(raw, entry["entry_ids"])
        return list(documents.values())

    def _materialise(self, raw: dict, entry_ids: list[str]) -> Document:
        # both parts come from the server: neither may lead out of the documents folder
        path = self._documents_dir / f"{_safe_filename(str(raw['document_id']))}__{_safe_filename(raw['filename'])}"
        if path.parent.resolve() != self._documents_dir.resolve() or path.name in (".", ".."):
            raise PbcError(f"refused document {raw['document_id']!r}: its file would land outside {self._documents_dir}")
        sha256 = raw.get("sha256")
        if not path.exists() and not self.dry_run:
            sha256 = self._download(raw["download_path"], path, sha256)
        elif sha256 is None and path.exists():
            sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
        return Document(
            document_id=raw["document_id"],
            filename=raw["filename"],
            content_type=raw["content_type"],
            entry_ids=list(entry_ids),
            path=path,
            sha256=sha256,
        )

    # --- requests ----------------------------------------------------------------------------

    def request(self, entry_ids: list[str], *, batch: bool = False) -> list[Document]:
        """Documents for `entry_ids`. Held IDs come from the cache; new ones are sent one per call
        (or up to 100 per call with `batch=True`, which loses the per-entry document mapping)."""
        wanted = list(dict.fromkeys(entry_ids))
        new = [entry_id for entry_id in wanted if not self.held(entry_id)]
        if new:
            self._check_final()
            size = MAX_IDS_PER_REQUEST if batch else 1
            planned_scopes = {tuple(new[start : start + size]) for start in range(0, len(new), size)}
            unclosed_other = sum(len(sc) for sc in self._pending if sc not in planned_scopes)
            if self._spent + len(new) > self.unit_cap:
                raise UnitCapExceeded(
                    f"{len(new)} new ID(s) would bring this run to {self._spent + len(new)} units, "
                    f"over the cap of {self.unit_cap}; nothing was sent"
                )
            if self.total_cap is not None and self.units_used() + unclosed_other + len(new) > self.total_cap:
                raise UnitCapExceeded(
                    f"{len(new)} new ID(s) (plus {unclosed_other} unresolved in-flight unit(s)) would bring total dataset spend "
                    f"to {self.units_used() + unclosed_other + len(new)} units, over the cumulative total cap of {self.total_cap}; nothing was sent"
                )
            if self.dry_run:
                self.would_send.extend(entry_id for entry_id in new if entry_id not in self.would_send)
            else:
                for start in range(0, len(new), size):
                    self._fetch(new[start : start + size])
        documents: dict[str, Document] = {}
        for entry_id in wanted:
            for document in self.documents_for(entry_id):
                documents.setdefault(document.document_id, document)
        return list(documents.values())

    def _fetch(self, entry_ids: list[str]) -> None:
        scope = tuple(entry_ids)
        key = self._pending.get(scope)
        if key is None:
            key = str(uuid.uuid4())
            self._write_log(self._log_entry(entry_ids, key, "sending", 0, {}, [], []))
            self._pending[scope] = key
        response = self._http(
            "POST", f"/api/{self.dataset}/pbc", json={"transaction_ids": entry_ids}, headers={"Idempotency-Key": key}
        )
        if response.status_code == 200:
            body = response.json()
            units = (body.get("metered") or {}).get("transaction_units", len(entry_ids))
            entry = self._log_entry(entry_ids, key, "ready", units, body, body["documents"], body["unavailable"])
            self._append_log(entry)
            self._pending.pop(scope, None)
            self._spent += units
            for raw in body["documents"]:
                self._materialise(raw, entry_ids)
            return
        error = self._error(response)
        if 400 <= response.status_code < 500 and response.status_code not in (408, 409, 429):
            if response.status_code == 422 and error.get("code") == "CLARIFICATION_REQUIRED":
                if error.get("reason") == "too_broad" and len(entry_ids) > 1:
                    self._write_log(self._log_entry(entry_ids, key, "rejected", 0, error, [], []))
                    self._pending.pop(scope, None)
                    middle = len(entry_ids) // 2
                    self._fetch(entry_ids[:middle])
                    self._fetch(entry_ids[middle:])
                    return
                if error.get("reason") == "no_evidence":
                    self._append_log(self._log_entry(entry_ids, key, "no_evidence", 0, error, [], []))
                    self._pending.pop(scope, None)
                    return
            self._write_log(self._log_entry(entry_ids, key, "rejected", 0, error, [], []))
            self._pending.pop(scope, None)
            if response.status_code == 422 and error.get("code") == "UNKNOWN_TRANSACTION":
                raise UnknownTransaction(entry_ids, error.get("message", ""))
        raise PbcError(self._describe(response, error))

    def _log_entry(
        self, entry_ids: list[str], key: str, status: str, units: int, body: dict, documents: list, unavailable: list
    ) -> dict:
        return {
            "at": datetime.now(UTC).isoformat(timespec="seconds"),
            "dataset": self.dataset,
            "dataset_version": body.get("dataset_version"),
            "request_id": body.get("request_id"),
            "idempotency_key": key,
            "entry_ids": list(entry_ids),
            "status": status,
            "units": units,
            "documents": documents,
            "unavailable": unavailable,
            "server_usage": body.get("usage"),
        }

    def _download(self, download_path: str, path: Path, expected: str | None) -> str:
        response = self._http("GET", _relative_api_path(download_path))
        if response.status_code != 200:
            raise PbcError(self._describe(response, self._error(response)))
        content = response.content
        actual = hashlib.sha256(content).hexdigest()
        for claimed in (response.headers.get("X-Content-SHA256"), expected):
            if claimed and claimed.lower() != actual:
                raise PbcError(f"checksum mismatch for {download_path}: expected {claimed}, got {actual}")
        partial = path.with_name(path.name + ".part")
        partial.write_bytes(content)
        os.replace(partial, path)
        return actual

    # --- transport ---------------------------------------------------------------------------

    def _check_final(self) -> None:
        if self.dataset == "final" and not self.allow_final:
            raise FinalNotAllowed("calls to dataset 'final' require allow_final=True")

    def _http(self, method: str, path: str, **kwargs) -> httpx.Response:
        """One logical call, retried (same Idempotency-Key) on timeouts, 5xx and 429."""
        self._check_final()
        if self.dry_run:
            raise PbcError("dry run: no HTTP calls are made")
        if self._client is None:
            self._client = httpx.Client(
                base_url=self._settings.base_url,
                transport=self._transport,
                headers={"Authorization": f"Bearer {self._settings.token}"},
                timeout=60.0,
            )
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                response = self._client.request(method, path, **kwargs)
            except httpx.TransportError as exc:
                if attempt == MAX_ATTEMPTS:
                    raise PbcError(f"{method} {path} failed after {attempt} attempts: {type(exc).__name__}") from None
                time.sleep(min(2**attempt, 30))
                continue
            if response.status_code not in RETRY_STATUSES or attempt == MAX_ATTEMPTS:
                return response
            time.sleep(self._retry_after(response, attempt))
        raise AssertionError("unreachable")

    @staticmethod
    def _retry_after(response: httpx.Response, attempt: int) -> float:
        try:
            return max(0.0, float(response.headers["Retry-After"]))
        except (KeyError, ValueError):
            return float(min(2**attempt, 30))

    @staticmethod
    def _error(response: httpx.Response) -> dict:
        try:
            body = response.json()
        except ValueError:
            return {}
        return body if isinstance(body, dict) else {}

    @staticmethod
    def _describe(response: httpx.Response, error: dict) -> str:
        parts = [f"HTTP {response.status_code} from {response.request.method} {response.request.url.path}"]
        for field in ("code", "reason", "message", "request_id"):
            if error.get(field):
                parts.append(f"{field}={error[field]}")
        return " ".join(parts)
