"""Leave requests with a confirmation step, a role check, and an audit log.

The model never supplies the caller's role. The server process does, from
MCP_ACTOR_ID and MCP_ACTOR_ROLE. An employee can preview and confirm only
their own request. A manager can approve or reject. Only an admin can read
the audit log.

preview writes a pending row and returns a one-time token. confirm deletes
the usefulness of that token (it is stored as a SHA-256 hash, compared in
constant time, and marked consumed). Nothing is filed until confirm succeeds.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_EMPLOYEE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
_ROLES = {"employee", "manager", "admin"}
MAX_DAYS = 30


def _connect(path: str) -> sqlite3.Connection:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS pending_actions (
            id TEXT PRIMARY KEY,
            actor TEXT NOT NULL,
            tool TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            token_hash TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            consumed_at TEXT
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS leave_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id TEXT NOT NULL,
            start_date TEXT NOT NULL,
            end_date TEXT NOT NULL,
            days INTEGER NOT NULL,
            reason TEXT NOT NULL,
            status TEXT NOT NULL,
            decided_by TEXT,
            created_at TEXT NOT NULL
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT NOT NULL,
            actor TEXT NOT NULL,
            role TEXT NOT NULL,
            tool TEXT NOT NULL,
            outcome TEXT NOT NULL,
            detail TEXT NOT NULL
        )
        """
    )
    return connection


class LeaveStore:
    def __init__(
        self,
        path: str,
        *,
        ttl_seconds: int = 900,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if ttl_seconds < 1:
            raise ValueError("ttl_seconds must be positive")
        self.path = path
        self.ttl_seconds = ttl_seconds
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        with _connect(path):
            pass

    def preview(
        self,
        *,
        actor: str,
        role: str,
        employee_id: str | None,
        start_date: str,
        end_date: str,
        reason: str,
    ) -> dict[str, Any]:
        actor, role = _identity(actor, role)
        try:
            employee = (employee_id or actor).strip()
            if not _EMPLOYEE.fullmatch(employee):
                raise ValueError("employee_id must be 1-64 letters, numbers, dots, underscores, or hyphens")
            if role == "employee" and employee != actor:
                raise ValueError("You can only request leave for your own employee id.")
            start = _parse_date(start_date, "start_date")
            end = _parse_date(end_date, "end_date")
            if end < start:
                raise ValueError("end_date must be on or after start_date")
            days = (end - start).days + 1
            if days > MAX_DAYS:
                raise ValueError("Leave requests are limited to 30 days.")
            cleaned_reason = " ".join(reason.split())
            if not 8 <= len(cleaned_reason) <= 500:
                raise ValueError("reason must be between 8 and 500 characters")
        except ValueError as exc:
            self._audit(actor, role, "preview_leave_request", "denied", str(exc))
            raise

        payload = {
            "employee_id": employee,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "days": days,
            "reason": cleaned_reason,
        }
        token = secrets.token_urlsafe(18)
        pending_id = secrets.token_hex(4)
        expires_at = (self._clock() + timedelta(seconds=self.ttl_seconds)).replace(microsecond=0)
        with _connect(self.path) as connection:
            connection.execute(
                """
                INSERT INTO pending_actions (id, actor, tool, payload_json, token_hash, expires_at, consumed_at)
                VALUES (?, ?, ?, ?, ?, ?, NULL)
                """,
                (
                    pending_id,
                    actor,
                    "preview_leave_request",
                    json.dumps(payload, sort_keys=True),
                    _hash(token),
                    expires_at.isoformat(),
                ),
            )
            _write_audit(
                connection,
                now=self._clock(),
                actor=actor,
                role=role,
                tool="preview_leave_request",
                outcome="preview",
                detail=f"pending {pending_id} for {employee} {payload['start_date']}..{payload['end_date']}",
            )
        return {
            "status": "pending_confirmation",
            "pending_id": pending_id,
            "confirmation_token": token,
            "expires_at": expires_at.isoformat(),
            "preview": payload,
            "message": "No leave request was filed. Confirm with this pending id and token.",
        }

    def confirm(self, *, actor: str, role: str, pending_id: str, confirmation_token: str) -> dict[str, Any]:
        actor, role = _identity(actor, role)
        with _connect(self.path) as connection:
            row = connection.execute(
                "SELECT * FROM pending_actions WHERE id = ?",
                (pending_id.strip(),),
            ).fetchone()
            failure = _confirmation_failure(row, actor=actor, token=confirmation_token, now=self._clock())
            if failure is not None:
                _write_audit(
                    connection,
                    now=self._clock(),
                    actor=actor,
                    role=role,
                    tool="confirm_leave_request",
                    outcome="denied",
                    detail=failure,
                )
                raise ValueError("That confirmation does not match a pending request.")
            payload = json.loads(row["payload_json"])
            created_at = self._clock().replace(microsecond=0).isoformat()
            cursor = connection.execute(
                """
                INSERT INTO leave_requests (
                    employee_id, start_date, end_date, days, reason, status, decided_by, created_at
                ) VALUES (?, ?, ?, ?, ?, 'submitted', NULL, ?)
                """,
                (
                    payload["employee_id"],
                    payload["start_date"],
                    payload["end_date"],
                    int(payload["days"]),
                    payload["reason"],
                    created_at,
                ),
            )
            request_id = int(cursor.lastrowid)
            connection.execute(
                "UPDATE pending_actions SET consumed_at = ? WHERE id = ?",
                (created_at, row["id"]),
            )
            _write_audit(
                connection,
                now=self._clock(),
                actor=actor,
                role=role,
                tool="confirm_leave_request",
                outcome="committed",
                detail=f"filed leave {request_id} from pending {row['id']}",
            )
        return {"status": "submitted", "id": request_id, **payload, "created_at": created_at}

    def decide(self, *, actor: str, role: str, request_id: int, decision: str) -> dict[str, Any]:
        actor, role = _identity(actor, role)
        choice = decision.strip().lower()
        if role not in {"manager", "admin"}:
            self._audit(actor, role, "decide_leave_request", "denied", "role")
            raise ValueError("Only a manager can approve or reject a leave request.")
        if choice not in {"approve", "reject"}:
            self._audit(actor, role, "decide_leave_request", "denied", "bad decision")
            raise ValueError("decision must be approve or reject")
        status = "approved" if choice == "approve" else "rejected"
        with _connect(self.path) as connection:
            row = connection.execute("SELECT * FROM leave_requests WHERE id = ?", (int(request_id),)).fetchone()
            if row is None:
                _write_audit(connection, now=self._clock(), actor=actor, role=role, tool="decide_leave_request", outcome="denied", detail="missing")
                raise ValueError("Leave request not found.")
            if row["status"] != "submitted":
                _write_audit(connection, now=self._clock(), actor=actor, role=role, tool="decide_leave_request", outcome="denied", detail=f"status {row['status']}")
                raise ValueError("Only a submitted request can be decided.")
            connection.execute(
                "UPDATE leave_requests SET status = ?, decided_by = ? WHERE id = ?",
                (status, actor, int(request_id)),
            )
            _write_audit(
                connection,
                now=self._clock(),
                actor=actor,
                role=role,
                tool="decide_leave_request",
                outcome="committed",
                detail=f"{status} leave {int(request_id)}",
            )
        return self._request(int(request_id))

    def cancel(self, *, actor: str, role: str, request_id: int) -> dict[str, Any]:
        actor, role = _identity(actor, role)
        with _connect(self.path) as connection:
            row = connection.execute("SELECT * FROM leave_requests WHERE id = ?", (int(request_id),)).fetchone()
            if row is None:
                _write_audit(connection, now=self._clock(), actor=actor, role=role, tool="cancel_leave_request", outcome="denied", detail="missing")
                raise ValueError("Leave request not found.")
            if row["status"] != "submitted":
                _write_audit(connection, now=self._clock(), actor=actor, role=role, tool="cancel_leave_request", outcome="denied", detail=f"status {row['status']}")
                raise ValueError("Only a submitted request can be cancelled.")
            if role != "admin" and row["employee_id"] != actor:
                _write_audit(connection, now=self._clock(), actor=actor, role=role, tool="cancel_leave_request", outcome="denied", detail="not owner")
                raise ValueError("You can only cancel your own leave request.")
            connection.execute(
                "UPDATE leave_requests SET status = 'cancelled', decided_by = ? WHERE id = ?",
                (actor, int(request_id)),
            )
            _write_audit(
                connection,
                now=self._clock(),
                actor=actor,
                role=role,
                tool="cancel_leave_request",
                outcome="committed",
                detail=f"cancelled leave {int(request_id)}",
            )
        return self._request(int(request_id))

    def list_requests(self, *, actor: str, role: str) -> dict[str, Any]:
        actor, role = _identity(actor, role)
        with _connect(self.path) as connection:
            if role == "employee":
                rows = connection.execute(
                    "SELECT * FROM leave_requests WHERE employee_id = ? ORDER BY id DESC",
                    (actor,),
                ).fetchall()
            else:
                rows = connection.execute("SELECT * FROM leave_requests ORDER BY id DESC").fetchall()
            _write_audit(connection, now=self._clock(), actor=actor, role=role, tool="list_leave_requests", outcome="read", detail=f"{len(rows)} rows")
        return {"requests": [_request_dict(row) for row in rows], "count": len(rows)}

    def list_audit(self, *, actor: str, role: str, limit: int = 20) -> dict[str, Any]:
        actor, role = _identity(actor, role)
        if role != "admin":
            self._audit(actor, role, "list_audit_log", "denied", "role")
            raise ValueError("Only an admin can read the audit log.")
        capped = min(max(int(limit), 1), 100)
        with _connect(self.path) as connection:
            rows = connection.execute(
                "SELECT * FROM audit_log ORDER BY id DESC LIMIT ?",
                (capped,),
            ).fetchall()
            _write_audit(connection, now=self._clock(), actor=actor, role=role, tool="list_audit_log", outcome="read", detail=f"{len(rows)} rows")
            # The read of the audit log is itself a row. Return the rows as of the SELECT,
            # which intentionally excludes the row just written.
        return {"entries": [_audit_dict(row) for row in rows], "count": len(rows)}

    def _request(self, request_id: int) -> dict[str, Any]:
        with _connect(self.path) as connection:
            row = connection.execute("SELECT * FROM leave_requests WHERE id = ?", (request_id,)).fetchone()
        if row is None:
            raise KeyError(request_id)
        return _request_dict(row)

    def _audit(self, actor: str, role: str, tool: str, outcome: str, detail: str) -> None:
        with _connect(self.path) as connection:
            _write_audit(connection, now=self._clock(), actor=actor, role=role, tool=tool, outcome=outcome, detail=detail)


def _identity(actor: str, role: str) -> tuple[str, str]:
    cleaned_role = role.strip().lower()
    if cleaned_role not in _ROLES:
        cleaned_role = "employee"
    cleaned_actor = actor.strip() or "demo-employee"
    return cleaned_actor, cleaned_role


def _parse_date(value: str, field: str) -> date:
    text = (value or "").strip()
    if not _DATE.fullmatch(text):
        raise ValueError(f"{field} must be a valid date in YYYY-MM-DD format")
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise ValueError(f"{field} must be a valid date in YYYY-MM-DD format") from None


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _confirmation_failure(row: sqlite3.Row | None, *, actor: str, token: str, now: datetime) -> str | None:
    if row is None:
        return "unknown id"
    if row["consumed_at"]:
        return "already used"
    if row["actor"] != actor:
        return "wrong actor"
    try:
        expires_at = datetime.fromisoformat(row["expires_at"])
    except ValueError:
        return "bad expiry"
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        return "expired"
    if not hmac.compare_digest(row["token_hash"], _hash(token or "")):
        return "bad token"
    return None


def _write_audit(
    connection: sqlite3.Connection,
    *,
    now: datetime,
    actor: str,
    role: str,
    tool: str,
    outcome: str,
    detail: str,
) -> None:
    connection.execute(
        """
        INSERT INTO audit_log (ts, actor, role, tool, outcome, detail)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (now.replace(microsecond=0).isoformat(), actor, role, tool, outcome, detail[:500]),
    )


def _request_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "employee_id": row["employee_id"],
        "start_date": row["start_date"],
        "end_date": row["end_date"],
        "days": int(row["days"]),
        "reason": row["reason"],
        "status": row["status"],
        "decided_by": row["decided_by"],
        "created_at": row["created_at"],
    }


def _audit_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "ts": row["ts"],
        "actor": row["actor"],
        "role": row["role"],
        "tool": row["tool"],
        "outcome": row["outcome"],
        "detail": row["detail"],
    }
