from __future__ import annotations

import json
import sqlite3
import uuid
from array import array
from typing import Any, Dict, List, Optional, Tuple

from .config import settings
from .store import Chunk, ChatMessage, Source, Twin, now_iso


SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS twins (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT,
    owner_id TEXT,
    twin_type TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sources (
    id TEXT PRIMARY KEY,
    twin_id TEXT NOT NULL,
    type TEXT NOT NULL,
    title TEXT,
    url TEXT,
    text TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chunks (
    id TEXT PRIMARY KEY,
    twin_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    text TEXT NOT NULL,
    embedding TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chats (
    id TEXT PRIMARY KEY,
    twin_id TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def _use_adb() -> bool:
    return settings.db_backend.lower() == "adb"


def _connect_sqlite() -> sqlite3.Connection:
    conn = sqlite3.connect(settings.db_path)
    conn.row_factory = sqlite3.Row
    return conn


def _connect_adb():
    import oracledb  # local import
    import os

    if settings.adb_wallet_dir:
        os.environ["TNS_ADMIN"] = settings.adb_wallet_dir

    return oracledb.connect(
        user=settings.adb_user,
        password=settings.adb_password,
        dsn=settings.adb_dsn,
        config_dir=settings.adb_wallet_dir or None,
        wallet_location=settings.adb_wallet_dir or None,
        wallet_password=settings.adb_wallet_password or None,
    )


def _adb_exec_ddl(cur, ddl: str) -> None:
    try:
        cur.execute(ddl)
    except Exception as exc:  # ORA-00955 name already used
        code = getattr(exc, "args", [None])[0]
        if "ORA-00955" in str(code) or "ORA-01430" in str(code):
            return
        raise


def init_db() -> None:
    if _use_adb():
        with _connect_adb() as conn:
            cur = conn.cursor()
            _adb_exec_ddl(
                cur,
                """
                CREATE TABLE twins (
                    id VARCHAR2(36) PRIMARY KEY,
                    name VARCHAR2(200) NOT NULL,
                    description CLOB,
                    owner_id VARCHAR2(320),
                    twin_type VARCHAR2(32),
                    created_at VARCHAR2(64) NOT NULL
                )
                """,
            )
            _adb_exec_ddl(cur, "ALTER TABLE twins ADD (owner_id VARCHAR2(320))")
            _adb_exec_ddl(cur, "ALTER TABLE twins ADD (twin_type VARCHAR2(32))")
            _adb_exec_ddl(
                cur,
                """
                CREATE TABLE sources (
                    id VARCHAR2(36) PRIMARY KEY,
                    twin_id VARCHAR2(36) NOT NULL,
                    type VARCHAR2(32) NOT NULL,
                    title VARCHAR2(400),
                    url VARCHAR2(1000),
                    text CLOB NOT NULL,
                    created_at VARCHAR2(64) NOT NULL
                )
                """,
            )
            _adb_exec_ddl(
                cur,
                f"""
                CREATE TABLE chunks (
                    id VARCHAR2(36) PRIMARY KEY,
                    twin_id VARCHAR2(36) NOT NULL,
                    source_id VARCHAR2(36) NOT NULL,
                    text CLOB NOT NULL,
                    embedding VECTOR({settings.adb_vector_dim}, FLOAT32)
                )
                """,
            )
            _adb_exec_ddl(
                cur,
                """
                CREATE TABLE chats (
                    id VARCHAR2(36) PRIMARY KEY,
                    twin_id VARCHAR2(36) NOT NULL,
                    role VARCHAR2(16) NOT NULL,
                    content CLOB NOT NULL,
                    created_at VARCHAR2(64) NOT NULL
                )
                """,
            )
            conn.commit()
    else:
        with _connect_sqlite() as conn:
            conn.executescript(SQLITE_SCHEMA)
            cols = {row["name"] for row in conn.execute("PRAGMA table_info(twins)").fetchall()}
            if "owner_id" not in cols:
                conn.execute("ALTER TABLE twins ADD COLUMN owner_id TEXT")
            if "twin_type" not in cols:
                conn.execute("ALTER TABLE twins ADD COLUMN twin_type TEXT")
            conn.commit()


# Common operations

def list_twins(owner_id: str | None = None) -> List[Dict[str, Any]]:
    if _use_adb():
        with _connect_adb() as conn:
            cur = conn.cursor()
            if owner_id:
                cur.execute(
                    "SELECT id, name, description, owner_id, twin_type, created_at FROM twins WHERE owner_id = :1 ORDER BY created_at DESC",
                    [owner_id],
                )
            else:
                cur.execute("SELECT id, name, description, owner_id, twin_type, created_at FROM twins ORDER BY created_at DESC")
            rows = cur.fetchall()
            results = []
            for r in rows:
                desc = r[2].read() if hasattr(r[2], "read") else r[2]
                results.append(
                    {
                        "id": r[0],
                        "name": r[1],
                        "description": desc,
                        "owner_id": r[3],
                        "twin_type": r[4] or "person",
                        "created_at": r[5],
                    }
                )
        return results

    with _connect_sqlite() as conn:
        if owner_id:
            rows = conn.execute("SELECT * FROM twins WHERE owner_id = ? ORDER BY created_at DESC", (owner_id,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM twins ORDER BY created_at DESC").fetchall()
    return [dict(r) for r in rows]


def get_twin(twin_id: str, owner_id: str | None = None) -> Optional[Dict[str, Any]]:
    if _use_adb():
        with _connect_adb() as conn:
            cur = conn.cursor()
            if owner_id:
                cur.execute(
                    "SELECT id, name, description, owner_id, twin_type, created_at FROM twins WHERE id = :1 AND owner_id = :2",
                    [twin_id, owner_id],
                )
            else:
                cur.execute("SELECT id, name, description, owner_id, twin_type, created_at FROM twins WHERE id = :1", [twin_id])
            row = cur.fetchone()
            if not row:
                return None
            desc = row[2].read() if hasattr(row[2], "read") else row[2]
            return {
                "id": row[0],
                "name": row[1],
                "description": desc,
                "owner_id": row[3],
                "twin_type": row[4] or "person",
                "created_at": row[5],
            }

    with _connect_sqlite() as conn:
        if owner_id:
            row = conn.execute("SELECT * FROM twins WHERE id = ? AND owner_id = ?", (twin_id, owner_id)).fetchone()
        else:
            row = conn.execute("SELECT * FROM twins WHERE id = ?", (twin_id,)).fetchone()
    return dict(row) if row else None


def create_twin(
    name: str,
    description: Optional[str],
    owner_id: str | None = None,
    twin_type: str | None = None,
) -> Dict[str, Any]:
    twin_id = str(uuid.uuid4())
    twin = Twin(
        id=twin_id,
        name=name,
        description=description,
        owner_id=owner_id,
        twin_type=twin_type or "person",
        created_at=now_iso(),
    )
    if _use_adb():
        with _connect_adb() as conn:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO twins (id, name, description, owner_id, twin_type, created_at) VALUES (:1, :2, :3, :4, :5, :6)",
                [twin.id, twin.name, twin.description, twin.owner_id, twin.twin_type, twin.created_at],
            )
            conn.commit()
        return twin.__dict__

    with _connect_sqlite() as conn:
        conn.execute(
            "INSERT INTO twins (id, name, description, owner_id, twin_type, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (twin.id, twin.name, twin.description, twin.owner_id, twin.twin_type, twin.created_at),
        )
        conn.commit()
    return twin.__dict__


def delete_twin(twin_id: str) -> None:
    if _use_adb():
        with _connect_adb() as conn:
            cur = conn.cursor()
            cur.execute("DELETE FROM chunks WHERE twin_id = :1", [twin_id])
            cur.execute("DELETE FROM sources WHERE twin_id = :1", [twin_id])
            cur.execute("DELETE FROM chats WHERE twin_id = :1", [twin_id])
            cur.execute("DELETE FROM twins WHERE id = :1", [twin_id])
            conn.commit()
        return

    with _connect_sqlite() as conn:
        conn.execute("DELETE FROM chunks WHERE twin_id = ?", (twin_id,))
        conn.execute("DELETE FROM sources WHERE twin_id = ?", (twin_id,))
        conn.execute("DELETE FROM chats WHERE twin_id = ?", (twin_id,))
        conn.execute("DELETE FROM twins WHERE id = ?", (twin_id,))
        conn.commit()


def list_sources(twin_id: Optional[str] = None) -> List[Dict[str, Any]]:
    if _use_adb():
        with _connect_adb() as conn:
            cur = conn.cursor()
            if twin_id:
                cur.execute(
                    "SELECT id, twin_id, type, title, url, text, created_at FROM sources WHERE twin_id = :1 ORDER BY created_at DESC",
                    [twin_id],
                )
            else:
                cur.execute(
                    "SELECT id, twin_id, type, title, url, text, created_at FROM sources ORDER BY created_at DESC"
                )
            rows = cur.fetchall()
            results = []
            for r in rows:
                text = r[5].read() if hasattr(r[5], "read") else r[5]
                results.append(
                    {
                        "id": r[0],
                        "twinId": r[1],
                        "type": r[2],
                        "title": r[3],
                        "url": r[4],
                        "text": text,
                        "createdAt": r[6],
                    }
                )
        return results

    with _connect_sqlite() as conn:
        if twin_id:
            rows = conn.execute(
                "SELECT * FROM sources WHERE twin_id = ? ORDER BY created_at DESC",
                (twin_id,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM sources ORDER BY created_at DESC").fetchall()
    return [dict(r) for r in rows]


def add_source(
    *,
    twin_id: str,
    source_type: str,
    title: Optional[str],
    url: Optional[str],
    text: str,
) -> Dict[str, Any]:
    source_id = str(uuid.uuid4())
    source = Source(
        id=source_id,
        twin_id=twin_id,
        type=source_type,
        title=title,
        url=url,
        text=text,
        created_at=now_iso(),
    )
    if _use_adb():
        with _connect_adb() as conn:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO sources (id, twin_id, type, title, url, text, created_at) VALUES (:1, :2, :3, :4, :5, :6, :7)",
                [
                    source.id,
                    source.twin_id,
                    source.type,
                    source.title,
                    source.url,
                    source.text,
                    source.created_at,
                ],
            )
            conn.commit()
        return source.__dict__

    with _connect_sqlite() as conn:
        conn.execute(
            "INSERT INTO sources (id, twin_id, type, title, url, text, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                source.id,
                source.twin_id,
                source.type,
                source.title,
                source.url,
                source.text,
                source.created_at,
            ),
        )
        conn.commit()
    return source.__dict__


def add_chunks(chunks: List[Chunk]) -> None:
    if _use_adb():
        with _connect_adb() as conn:
            cur = conn.cursor()
            rows = []
            for c in chunks:
                if not c.embedding:
                    raise RuntimeError("Embedding vector is empty. Check embedding provider output.")
                if settings.adb_vector_dim and len(c.embedding) != settings.adb_vector_dim:
                    raise RuntimeError(
                        f"Embedding dimension mismatch: got {len(c.embedding)} "
                        f"expected {settings.adb_vector_dim}"
                    )
                vec = array("f", c.embedding)
                rows.append((c.id, c.twin_id, c.source_id, c.text, vec))
            cur.executemany(
                "INSERT INTO chunks (id, twin_id, source_id, text, embedding) VALUES (:1, :2, :3, :4, :5)",
                rows,
            )
            conn.commit()
        return

    with _connect_sqlite() as conn:
        conn.executemany(
            "INSERT INTO chunks (id, twin_id, source_id, text, embedding) VALUES (?, ?, ?, ?, ?)",
            [
                (
                    c.id,
                    c.twin_id,
                    c.source_id,
                    c.text,
                    json.dumps(c.embedding),
                )
                for c in chunks
            ],
        )
        conn.commit()


def list_chunks_by_twin(twin_id: str) -> List[Chunk]:
    if _use_adb():
        raise RuntimeError("list_chunks_by_twin not supported for ADB. Use search_chunks.")

    with _connect_sqlite() as conn:
        rows = conn.execute(
            "SELECT * FROM chunks WHERE twin_id = ?",
            (twin_id,),
        ).fetchall()
    chunks: List[Chunk] = []
    for r in rows:
        chunks.append(
            Chunk(
                id=r["id"],
                twin_id=r["twin_id"],
                source_id=r["source_id"],
                text=r["text"],
                embedding=json.loads(r["embedding"]),
            )
        )
    return chunks


def search_chunks(twin_id: str, query_vec: List[float], top_k: int) -> List[Tuple[Chunk, float]]:
    if not _use_adb():
        raise RuntimeError("search_chunks is only for ADB.")

    with _connect_adb() as conn:
        cur = conn.cursor()
        vec = array("f", query_vec)
        cur.execute(
            """
            SELECT id, twin_id, source_id, text, VECTOR_DISTANCE(embedding, :1) AS score
            FROM chunks
            WHERE twin_id = :2
            ORDER BY score
            """,
            [vec, twin_id],
        )
        rows = cur.fetchmany(top_k)

        results: List[Tuple[Chunk, float]] = []
        for r in rows:
            text = r[3].read() if hasattr(r[3], "read") else r[3]
            results.append(
                (
                    Chunk(
                        id=r[0],
                        twin_id=r[1],
                        source_id=r[2],
                        text=text,
                        embedding=[],
                    ),
                    float(r[4]) if r[4] is not None else 0.0,
                )
            )
        return results


def add_chat_message(twin_id: str, role: str, content: str) -> None:
    msg = ChatMessage(role=role, content=content, created_at=now_iso())
    if _use_adb():
        with _connect_adb() as conn:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO chats (id, twin_id, role, content, created_at) VALUES (:1, :2, :3, :4, :5)",
                [str(uuid.uuid4()), twin_id, msg.role, msg.content, msg.created_at],
            )
            conn.commit()
        return

    with _connect_sqlite() as conn:
        conn.execute(
            "INSERT INTO chats (id, twin_id, role, content, created_at) VALUES (?, ?, ?, ?, ?)",
            (str(uuid.uuid4()), twin_id, msg.role, msg.content, msg.created_at),
        )
        conn.commit()
