"""Read-only warehouse boundary, including SQL authorization and execution limits."""
import sqlite3
import time
from pathlib import Path

ALLOWED = {
    "pipelines", "dependencies", "runs", "deliveries", "profiles",
    "contracts", "catalog",
}
FUNCTIONS = {"count","sum","avg","min","max","round","coalesce","ifnull","abs",
             "lower","upper","length","substr","date","datetime","strftime","total"}
class QueryRejected(ValueError):
    pass

class Warehouse:
    def __init__(self, path: str | Path):
        self.path = Path(path).resolve()
        if not self.path.is_file():
            raise FileNotFoundError(self.path)

    def _connect(self):
        db = sqlite3.connect(self.path.as_uri()+"?mode=ro", uri=True, timeout=1)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        db.enable_load_extension(False)
        db.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 12000)
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 65536)
        return db

    def query(self, sql: str, params: tuple = (), limit: int = 50) -> list[dict]:
        if not isinstance(sql, str) or len(sql)>8000 or not 1 <= limit <= 100:
            raise QueryRejected("Invalid SQL or row budget")
        if not sql.lstrip().lower().startswith(("select ", "select\n", "with ", "with\n")):
            raise QueryRejected("Only SELECT or WITH queries are accepted")
        db = self._connect()
        def authorize(action, arg1, arg2, database, source):
            if action == sqlite3.SQLITE_SELECT:
                return sqlite3.SQLITE_OK
            if action == sqlite3.SQLITE_READ and arg1 in ALLOWED and (database == "main" or (database is None and arg2 == "")) and source is None:
                return sqlite3.SQLITE_OK
            if action == sqlite3.SQLITE_FUNCTION and (arg2 or "").lower() in FUNCTIONS:
                return sqlite3.SQLITE_OK
            return sqlite3.SQLITE_DENY
        db.set_authorizer(authorize)
        deadline = time.monotonic()+0.4
        steps = 0
        def progress():
            nonlocal steps
            steps += 1000
            return int(steps>250_000 or time.monotonic()>deadline)
        db.set_progress_handler(progress, 1000)
        try:
            # sqlite3.execute permits a single statement; no semicolon splitting.
            cursor = db.execute(sql, params)
            if cursor.description is None:
                raise QueryRejected("Query has no results")
            result = []
            for row in cursor.fetchmany(limit+1):
                if len(result) == limit:
                    raise QueryRejected("Result exceeds row budget; aggregate or add LIMIT")
                result.append(dict(row))
            return result
        except sqlite3.Error as exc:
            raise QueryRejected("SQL rejected or exceeded its execution budget") from exc
        finally:
            db.close()

    def retrieve(self, terms: str) -> list[dict]:
        # Only literal tokens are passed to FTS, not user-provided FTS operators.
        import re
        words = re.findall(r"[a-zA-Z0-9_]+", terms.lower())[:18]
        if not words:
            return []
        query = " OR ".join('"'+w+'"' for w in words)
        db = self._connect()
        try:
            return [dict(r) for r in db.execute(
                "SELECT id,topic,body FROM runbook_search WHERE runbook_search MATCH ? ORDER BY bm25(runbook_search),id LIMIT 3",(query,))]
        finally:
            db.close()
