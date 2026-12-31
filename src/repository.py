"""SQLite persistence and explicit human approval gate."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import uuid4

from .domain import Brief, Content, evaluate, has_pii
from .generation import PROMPT_VERSION

SCHEMA = """
CREATE TABLE IF NOT EXISTS assets (
  id TEXT PRIMARY KEY, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
  brief_json TEXT NOT NULL, content_json TEXT NOT NULL,
  provider TEXT NOT NULL, model TEXT NOT NULL, prompt_version TEXT NOT NULL,
  policy_json TEXT NOT NULL, raw_content_json TEXT NOT NULL, normalization_json TEXT NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('BLOCKED','READY_FOR_REVIEW','APPROVED','REJECTED'))
);
CREATE TABLE IF NOT EXISTS reviews (
  id INTEGER PRIMARY KEY, asset_id TEXT NOT NULL REFERENCES assets(id),
  decision TEXT NOT NULL CHECK(decision IN ('APPROVED','REJECTED')),
  rationale TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
"""


class Repository:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db, db:
            db.executescript(SCHEMA)

    def _connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db

    def add(
        self,
        brief: Brief,
        content: Content,
        provider: str,
        model: str,
        raw_content=None,
        changes=None,
    ) -> str:
        policy = evaluate(brief, content)
        ident = uuid4().hex
        with closing(self._connect()) as db, db:
            db.execute(
                """INSERT INTO assets(id,brief_json,content_json,provider,model,prompt_version,
                       policy_json,status,raw_content_json,normalization_json) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (
                    ident,
                    json.dumps(brief.as_dict(), ensure_ascii=False),
                    json.dumps(content.as_dict(), ensure_ascii=False),
                    provider,
                    model,
                    PROMPT_VERSION,
                    json.dumps(policy),
                    policy["status"],
                    json.dumps((raw_content or content).as_dict(), ensure_ascii=False),
                    json.dumps(changes or [], ensure_ascii=False),
                ),
            )
        return ident

    def list(self):
        with closing(self._connect()) as db, db:
            rows = db.execute(
                "SELECT * FROM assets ORDER BY created_at DESC, id DESC"
            ).fetchall()
        return [self._decode(row) for row in rows]

    def get(self, ident):
        with closing(self._connect()) as db, db:
            row = db.execute("SELECT * FROM assets WHERE id=?", (ident,)).fetchone()
        if row is None:
            raise KeyError("Peça não localizada.")
        return self._decode(row)

    @staticmethod
    def _decode(row):
        record = dict(row)
        for field in ("brief", "content", "policy", "raw_content", "normalization"):
            record[field] = json.loads(record.pop(field + "_json"))
        return record

    def review(self, ident, decision, rationale):
        if decision not in ("APPROVED", "REJECTED"):
            raise ValueError("Decisão inválida.")
        if not rationale.strip() or len(rationale) > 600 or has_pii(rationale):
            raise ValueError(
                "Justificativa obrigatória, sem dados pessoais, até 600 caracteres."
            )
        with closing(self._connect()) as db, db:
            # Recheck status and update in one transaction; a blocked asset cannot be approved.
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT status FROM assets WHERE id=?", (ident,)
            ).fetchone()
            if row is None:
                raise KeyError("Peça não localizada.")
            if row["status"] not in ("READY_FOR_REVIEW", "BLOCKED"):
                raise ValueError("Peça já revisada; gere uma nova versão.")
            if row["status"] == "BLOCKED" and decision == "APPROVED":
                raise ValueError("Peça bloqueada: gere uma nova versão.")
            db.execute("UPDATE assets SET status=? WHERE id=?", (decision, ident))
            db.execute(
                "INSERT INTO reviews(asset_id,decision,rationale) VALUES (?,?,?)",
                (ident, decision, rationale),
            )
