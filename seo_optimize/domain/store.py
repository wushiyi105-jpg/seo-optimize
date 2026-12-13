"""SQLite persistence for seo_optimize."""
from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from typing import Any

ENV_DB = "SEO_OPTIMIZE_DB"
DEFAULT_DB = Path("build") / "seo-optimize.sqlite3"

SCHEMA = """
CREATE TABLE IF NOT EXISTS seo_revisions (
    report_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL,
    title TEXT NOT NULL,
    input_sha256 TEXT NOT NULL,
    version INTEGER NOT NULL,
    status TEXT NOT NULL,
    title_chars INTEGER NOT NULL,
    body_chars INTEGER NOT NULL,
    coverage_after INTEGER NOT NULL,
    gates_passed INTEGER NOT NULL,
    gates_total INTEGER NOT NULL,
    payload TEXT NOT NULL,
    facts TEXT NOT NULL,
    gates TEXT NOT NULL,
    report TEXT NOT NULL,
    revision TEXT NOT NULL,
    proof TEXT NOT NULL,
    edits TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    agent_plan TEXT NOT NULL DEFAULT '[]',
    plan_sha256 TEXT NOT NULL DEFAULT '',
    final_sha256 TEXT NOT NULL DEFAULT ''
);
"""


def default_db_path() -> Path:
    return Path(os.environ.get(ENV_DB, str(DEFAULT_DB)))


class Store:
    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path else default_db_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self._migrate()
        self.conn.commit()

    def _migrate(self) -> None:
        columns = {row["name"] for row in self.conn.execute("PRAGMA table_info(seo_revisions)")}
        for name, default in (
            ("agent_plan", "'[]'"),
            ("plan_sha256", "''"),
            ("final_sha256", "''"),
        ):
            if name not in columns:
                self.conn.execute(
                    f"ALTER TABLE seo_revisions ADD COLUMN {name} TEXT NOT NULL DEFAULT {default}"
                )

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> Store:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def save(self, record: dict[str, Any]) -> None:
        self.conn.execute(
            """
            INSERT INTO seo_revisions (
                report_id, case_id, title, input_sha256, version, status, title_chars,
                body_chars, coverage_after, gates_passed, gates_total, payload, facts,
                gates, report, revision, proof, edits, updated_at,
                agent_plan, plan_sha256, final_sha256
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(report_id) DO UPDATE SET
                title=excluded.title,
                version=excluded.version,
                status=excluded.status,
                title_chars=excluded.title_chars,
                body_chars=excluded.body_chars,
                coverage_after=excluded.coverage_after,
                gates_passed=excluded.gates_passed,
                gates_total=excluded.gates_total,
                payload=excluded.payload,
                gates=excluded.gates,
                report=excluded.report,
                revision=excluded.revision,
                proof=excluded.proof,
                edits=excluded.edits,
                updated_at=excluded.updated_at,
                agent_plan=excluded.agent_plan,
                plan_sha256=excluded.plan_sha256,
                final_sha256=excluded.final_sha256
            """,
            (
                record["report_id"],
                record["case_id"],
                record["title"],
                record["input_sha256"],
                record["version"],
                record["status"],
                record["title_chars"],
                record["body_chars"],
                record["coverage_after"],
                record["gates_passed"],
                record["gates_total"],
                json.dumps(record["payload"], ensure_ascii=False),
                json.dumps(record["facts"], ensure_ascii=False),
                json.dumps(record["gates"], ensure_ascii=False),
                record["report"],
                record["revision"],
                record["proof"],
                json.dumps(record.get("edits", []), ensure_ascii=False),
                record["updated_at"],
                json.dumps(record.get("agent_plan", []), ensure_ascii=False),
                record.get("plan_sha256", ""),
                record.get("final_sha256", ""),
            ),
        )
        self.conn.commit()

    def get(self, report_id: str) -> dict[str, Any] | None:
        row = self.conn.execute(
            "SELECT * FROM seo_revisions WHERE report_id = ?", (report_id,)
        ).fetchone()
        if row is None:
            return None
        return {
            "report_id": row["report_id"],
            "case_id": row["case_id"],
            "title": row["title"],
            "input_sha256": row["input_sha256"],
            "version": row["version"],
            "status": row["status"],
            "title_chars": row["title_chars"],
            "body_chars": row["body_chars"],
            "coverage_after": row["coverage_after"],
            "gates_passed": row["gates_passed"],
            "gates_total": row["gates_total"],
            "payload": json.loads(row["payload"]),
            "facts": json.loads(row["facts"]),
            "gates": json.loads(row["gates"]),
            "report": row["report"],
            "revision": row["revision"],
            "proof": row["proof"],
            "edits": json.loads(row["edits"]),
            "updated_at": row["updated_at"],
            "agent_plan": json.loads(row["agent_plan"]),
            "plan_sha256": row["plan_sha256"],
            "final_sha256": row["final_sha256"],
        }

    def history(self, limit: int = 20) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            """
            SELECT report_id, case_id, title, version, status, title_chars, body_chars,
                   coverage_after, gates_passed, gates_total, updated_at
            FROM seo_revisions ORDER BY updated_at DESC LIMIT ?
            """,
            (int(limit),),
        ).fetchall()
        return [dict(row) for row in rows]

    def counts(self) -> dict[str, int]:
        total = self.conn.execute("SELECT COUNT(*) FROM seo_revisions").fetchone()[0]
        confirmed = self.conn.execute(
            "SELECT COUNT(*) FROM seo_revisions WHERE status = 'confirmed'"
        ).fetchone()[0]
        changes = self.conn.execute(
            "SELECT COALESCE(SUM(gates_total), 0) FROM seo_revisions"
        ).fetchone()[0]
        return {"revisions": int(total), "confirmed": int(confirmed), "checks": int(changes)}

    def agent_stats(self) -> dict[str, int]:
        rows = self.conn.execute("SELECT agent_plan FROM seo_revisions").fetchall()
        runs = 0
        tool_calls = 0
        for row in rows:
            plan = json.loads(row["agent_plan"] or "[]")
            if plan:
                runs += 1
            tool_calls += sum(
                1
                for item in plan
                if item.get("action") == "tool" and item.get("ok") is True
            )
        return {"agent_runs": runs, "tool_calls": tool_calls}
