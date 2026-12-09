"""Local-only evidence extensions and immutable, reviewer-attributed decisions."""

import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from audit import ENGINE, ROOT, TITLES, digest, validate


class Workspace:
    def __init__(self, path=None):
        self.path = Path(path or ROOT / ".private" / "workspace.sqlite3")
        self.path.parent.mkdir(exist_ok=True, parents=True)
        with closing(self.connect()) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS additions (
                    id TEXT PRIMARY KEY, payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS reviews (
                    review_id INTEGER PRIMARY KEY,
                    pair_key TEXT NOT NULL,
                    reviewer TEXT NOT NULL,
                    decision TEXT NOT NULL,
                    rationale TEXT NOT NULL,
                    created TEXT NOT NULL,
                    blinded INTEGER NOT NULL,
                    engine_result TEXT NOT NULL,
                    record_hash TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS review_requests (
                    request_id TEXT PRIMARY KEY,
                    payload_hash TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS reviews_pair ON reviews(pair_key);
            """)

            db.execute("BEGIN IMMEDIATE")
            columns = {row[1] for row in db.execute("PRAGMA table_info(reviews)")}
            for column in ("engine_version", "audit_packet"):
                if column not in columns:
                    db.execute(f"ALTER TABLE reviews ADD COLUMN {column} TEXT")
            db.commit()

    def connect(self):
        db = sqlite3.connect(self.path, timeout=8)
        db.row_factory = sqlite3.Row
        return db

    @staticmethod
    def combined(seed, db):
        papers = {p["id"]: p for p in seed["papers"]}
        claims = list(seed["claims"])
        for row in db.execute("SELECT payload FROM additions ORDER BY rowid"):
            addition = json.loads(row[0])
            papers[addition["paper"]["id"]] = addition["paper"]
            claims.append(addition["claim"])
        return dict(
            version=seed["version"], papers=list(papers.values()), claims=claims
        )

    def catalog(self, seed):
        with closing(self.connect()) as db:
            return self.combined(seed, db)

    def add(self, seed, paper, claim):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            current = self.combined(seed, db)
            existing = next(
                (p for p in current["papers"] if p["id"] == paper.get("id")), None
            )
            if existing and existing != paper:
                raise ValueError(
                    "This paper ID already refers to a different source record."
                )
            if claim.get("paper") != paper.get("id"):
                raise ValueError("The claim and its source ID must match.")
            if not existing:
                current["papers"].append(paper)
            current["claims"].append(claim)
            validate(current)
            db.execute(
                "INSERT INTO additions VALUES (?,?)",
                (claim["id"], json.dumps({"paper": paper, "claim": claim})),
            )

    def record(self, audit, reviewer, decision, rationale, blinded, request_id=None):
        if not isinstance(reviewer, str) or not 1 <= len(reviewer.strip()) <= 80:
            raise ValueError("Enter a reviewer name or initials (up to 80 characters).")
        if not isinstance(rationale, str) or not 4 <= len(rationale.strip()) <= 2000:
            raise ValueError("Enter a rationale of 4–2000 characters.")
        if decision not in TITLES or type(blinded) is not bool:
            raise ValueError("Invalid assessment.")
        claims = sorted(audit["claims"], key=lambda c: c["id"])
        pair = " / ".join(c["id"] for c in claims)
        stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with closing(self.connect()) as db, db:
            if request_id is not None:
                if not isinstance(request_id, str) or not 1 <= len(request_id) <= 80:
                    raise ValueError("Invalid review request identifier.")
                payload_hash = digest(
                    [audit["sha256"], reviewer, decision, rationale, blinded]
                )
                db.execute("BEGIN IMMEDIATE")
                previous = db.execute(
                    "SELECT payload_hash FROM review_requests WHERE request_id=?",
                    (request_id,),
                ).fetchone()
                if previous:
                    if previous[0] != payload_hash:
                        raise ValueError(
                            "This request ID was already used for a different assessment."
                        )
                    return
                db.execute(
                    "INSERT INTO review_requests VALUES (?,?)",
                    (request_id, payload_hash),
                )
            db.execute(
                """INSERT INTO reviews(pair_key, reviewer, decision, rationale, created, blinded,
                       engine_result, record_hash, engine_version, audit_packet) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (
                    pair,
                    reviewer.strip(),
                    decision,
                    rationale.strip(),
                    stamp,
                    int(blinded),
                    audit["result"]["verdict"],
                    digest(claims),
                    ENGINE,
                    json.dumps(audit),
                ),
            )

    def review_packet(self, review_id):
        with closing(self.connect()) as db:
            row = db.execute(
                "SELECT audit_packet FROM reviews WHERE review_id=?", (review_id,)
            ).fetchone()
            if not row or not row[0]:
                raise ValueError("No replay packet is available for this assessment.")
            return json.loads(row[0])

    def reviews(self):
        with closing(self.connect()) as db:
            return [
                dict(r)
                for r in db.execute(
                    """SELECT review_id, pair_key, reviewer, decision, rationale, created, blinded, engine_result, record_hash, engine_version FROM reviews ORDER BY review_id DESC"""
                )
            ]
