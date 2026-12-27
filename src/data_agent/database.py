"""Builds the database and runs queries that can only read."""

import os
import threading
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

import duckdb
import pandas as pd

DATA = Path(__file__).parent.parent.parent / "data"
SOURCE = DATA / "transactions.parquet"
MAX_ROWS = 2000
TIMEOUT_SECONDS = 15


class QueryError(Exception):
    """A message the agent can use to correct its query."""


def build(kind: str = "clean", folder: Path = DATA, source: Path = SOURCE) -> Path:
    """Creates the clean database, or the raw one used only for comparison."""
    path = folder / f"{kind}.duckdb"
    model = DATA / "model.sql"
    newest_input = max(source.stat().st_mtime, model.stat().st_mtime)
    if path.exists() and path.stat().st_mtime > newest_input:
        return path
    draft = folder / f"{kind}.{os.getpid()}.duckdb.tmp"
    draft.unlink(missing_ok=True)
    with duckdb.connect(str(draft)) as db:
        if kind == "clean":
            script = model.read_text(encoding="utf-8")
            db.execute(script.replace("$path", "'" + source.as_posix().replace("'", "''") + "'"))
        else:
            db.execute("CREATE TABLE transactions AS SELECT * FROM read_parquet(?)", [str(source)])
    try:
        os.replace(draft, path)
    except PermissionError as error:  # Windows will not replace a file that is in use
        draft.unlink(missing_ok=True)
        raise RuntimeError(
            "The data needs rebuilding. Close other running copies first."
        ) from error
    return path


@dataclass
class QueryResult:
    id: str
    purpose: str
    sql: str
    rows: pd.DataFrame
    truncated: bool = False


@dataclass
class Database:
    """Opens the file read-only, with no access to other files or the internet."""

    path: Path
    _db: duckdb.DuckDBPyConnection = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._db = duckdb.connect(
            str(self.path),
            read_only=True,
            config={
                "enable_external_access": "false",
                "memory_limit": "2GB",
                "lock_configuration": "true",
            },
        )

    def query(self, sql: str) -> tuple[pd.DataFrame, bool]:
        try:
            statements = duckdb.extract_statements(sql)
        except duckdb.Error as error:
            raise QueryError(str(error)) from error
        if len(statements) != 1 or statements[0].type != duckdb.StatementType.SELECT:
            raise QueryError("Only one SELECT statement is allowed.")
        cursor = self._db.cursor()
        timer = threading.Timer(TIMEOUT_SECONDS, cursor.interrupt)
        timer.start()
        try:
            # fetch_df_chunk looks simpler, but it can return only part of a small result.
            cursor.execute(statements[0])
            columns = [column[0] for column in cursor.description]
            found = cursor.fetchmany(MAX_ROWS + 1)
        except duckdb.InterruptException as error:
            raise QueryError(f"The query took over {TIMEOUT_SECONDS} seconds.") from error
        except duckdb.Error as error:
            raise QueryError(str(error)) from error
        finally:
            timer.cancel()
            cursor.close()
        if len(set(columns)) < len(columns):
            raise QueryError("Two columns have the same name. Give each column its own name.")
        rows = pd.DataFrame(found[:MAX_ROWS], columns=columns)
        for name in columns:
            if any(isinstance(value, Decimal) for value in rows[name]):
                rows[name] = rows[name].astype(float)
        return rows, len(found) > MAX_ROWS
