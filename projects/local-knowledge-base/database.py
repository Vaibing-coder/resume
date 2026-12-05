import hashlib
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from text_processing import normalize_query, split_into_chunks


class KnowledgeStore:
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)

    def _connect(self):
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def initialize(self):
        with self._connect() as connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS documents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    original_filename TEXT NOT NULL UNIQUE,
                    stored_filename TEXT NOT NULL,
                    extension TEXT NOT NULL,
                    byte_size INTEGER NOT NULL,
                    content_hash TEXT NOT NULL,
                    imported_at TEXT NOT NULL,
                    chunk_count INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS chunks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                    chunk_index INTEGER NOT NULL,
                    start_line INTEGER NOT NULL,
                    end_line INTEGER NOT NULL,
                    text TEXT NOT NULL,
                    UNIQUE(document_id, chunk_index)
                );
                CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(text, content='chunks', content_rowid='id');
            """)

    def upsert_document(self, filename: str, content: str, size_bytes: int) -> dict:
        normalized = Path(filename).name
        extension = Path(normalized).suffix.lower()
        digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
        imported_at = datetime.now(timezone.utc).isoformat()
        chunks = split_into_chunks(content)
        with self._connect() as connection:
            old = connection.execute("SELECT id FROM documents WHERE original_filename = ?", (normalized,)).fetchone()
            if old:
                document_id = old["id"]
                old_chunk_ids = [row["id"] for row in connection.execute("SELECT id FROM chunks WHERE document_id = ?", (document_id,))]
                for chunk_id in old_chunk_ids:
                    connection.execute("DELETE FROM chunks_fts WHERE rowid = ?", (chunk_id,))
                connection.execute("DELETE FROM chunks WHERE document_id = ?", (document_id,))
                connection.execute("UPDATE documents SET stored_filename=?, extension=?, byte_size=?, content_hash=?, imported_at=?, chunk_count=? WHERE id=?", (normalized, extension, size_bytes, digest, imported_at, len(chunks), document_id))
            else:
                cursor = connection.execute("INSERT INTO documents(original_filename, stored_filename, extension, byte_size, content_hash, imported_at, chunk_count) VALUES (?, ?, ?, ?, ?, ?, ?)", (normalized, normalized, extension, size_bytes, digest, imported_at, len(chunks)))
                document_id = cursor.lastrowid
            for chunk in chunks:
                cursor = connection.execute("INSERT INTO chunks(document_id, chunk_index, start_line, end_line, text) VALUES (?, ?, ?, ?, ?)", (document_id, chunk["index"], chunk["start_line"], chunk["end_line"], chunk["text"]))
                connection.execute("INSERT INTO chunks_fts(rowid, text) VALUES (?, ?)", (cursor.lastrowid, chunk["text"]))
            connection.execute("INSERT INTO chunks_fts(chunks_fts) VALUES ('rebuild')")
            row = connection.execute("SELECT * FROM documents WHERE id=?", (document_id,)).fetchone()
            return dict(row)

    def list_documents(self) -> list[dict]:
        with self._connect() as connection:
            documents = [dict(row) for row in connection.execute("SELECT * FROM documents ORDER BY imported_at DESC")]
            for document in documents:
                document["filename"] = document["original_filename"]
            return documents

    def delete_document(self, document_id: int) -> bool:
        with self._connect() as connection:
            row = connection.execute("SELECT id FROM documents WHERE id=?", (document_id,)).fetchone()
            if not row:
                return False
            chunk_ids = [r["id"] for r in connection.execute("SELECT id FROM chunks WHERE document_id=?", (document_id,))]
            for chunk_id in chunk_ids:
                connection.execute("DELETE FROM chunks_fts WHERE rowid=?", (chunk_id,))
            connection.execute("DELETE FROM documents WHERE id=?", (document_id,))
            return True

    def search(self, query: str, limit: int = 8) -> list[dict]:
        query = normalize_query(query)
        if not query:
            return []
        tokens = [token for token in query.replace('"', ' ').split() if token]
        quoted_tokens = [f'"{token.replace(chr(34), "")}"' for token in tokens]
        limit_value = max(1, min(limit, 50))
        with self._connect() as connection:
            base_sql = """SELECT c.id chunk_id, c.document_id, d.original_filename filename,
                c.start_line, c.end_line, c.text, bm25(chunks_fts) score
                FROM chunks_fts JOIN chunks c ON c.id=chunks_fts.rowid JOIN documents d ON d.id=c.document_id
                WHERE chunks_fts MATCH ? ORDER BY score LIMIT ?"""
            exact_query = " AND ".join(quoted_tokens)
            rows = connection.execute(base_sql, (exact_query, limit_value)).fetchall()
            return [dict(row) for row in rows]
