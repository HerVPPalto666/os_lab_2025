import sqlite3
import threading
import time
import os
CHUNK = 4096


class Database:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.Lock()
        self._init_db()

    def _connect(self):
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_db(self):
        with self.lock:
            conn = self._connect()
            cursor = conn.cursor()
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS files (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    path TEXT UNIQUE NOT NULL,
                    mode INTEGER NOT NULL,
                    uid INTEGER NOT NULL,
                    gid INTEGER NOT NULL,
                    size INTEGER DEFAULT 0,
                    atime REAL NOT NULL,
                    mtime REAL NOT NULL,
                    ctime REAL NOT NULL,
                    nlink INTEGER DEFAULT 1
                )
                """
            )
            cursor.execute("BEGIN")
            columns = {row["name"] for row in cursor.execute("PRAGMA table_info(file_data)")}
            legacy = bool(columns) and "chunk_index" not in columns
            if legacy:
                cursor.execute("ALTER TABLE file_data RENAME TO old_data")
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS file_data (
                    file_id INTEGER NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    data BLOB NOT NULL,
                    PRIMARY KEY (file_id, chunk_index),
                    FOREIGN KEY(file_id) REFERENCES files(id) ON DELETE CASCADE
                )
                """
            )
            if legacy:
                for file_id, data in conn.execute("SELECT file_id, data FROM old_data"):
                    conn.executemany("INSERT INTO file_data VALUES (?,?,?)", (
                        (file_id, offset // CHUNK, data[offset:offset + CHUNK])
                        for offset in range(0, len(data), CHUNK)
                    ))
                cursor.execute("DROP TABLE old_data")
            conn.commit()
            conn.close()

    def get_file(self, path):
        with self.lock:
            conn = self._connect()
            row = conn.execute(
                "SELECT * FROM files WHERE path = ?", (path,)
            ).fetchone()
            conn.close()
            return dict(row) if row else None

    def list_children(self, path):
        with self.lock:
            conn = self._connect()
            prefix = path.rstrip("/") + "/"
            rows = conn.execute(
                "SELECT path FROM files WHERE substr(path,1,length(?))=? "
                "AND length(path)>length(?) AND instr(substr(path,length(?)+1),'/')=0",
                (prefix, prefix, prefix, prefix),
            ).fetchall()
            conn.close()
            names = []
            for row in rows:
                name = os.path.basename(row["path"])
                if name:
                    names.append(name)
            return names

    def create_file(self, path, mode, uid, gid, is_dir=False):
        now = time.time()
        nlink = 2 if is_dir else 1
        with self.lock:
            conn = self._connect()
            conn.execute(
                """
                INSERT INTO files (path, mode, uid, gid, size, atime, mtime, ctime, nlink)
                VALUES (?, ?, ?, ?, 0, ?, ?, ?, ?)
                """,
                (path, mode, uid, gid, now, now, now, nlink),
            )
            conn.commit()
            conn.close()

    def delete_file(self, path):
        with self.lock:
            conn = self._connect()
            conn.execute("DELETE FROM files WHERE path = ?", (path,))
            conn.commit()
            conn.close()

    def update_attrs(self, path, **kwargs):
        if not kwargs:
            return
        cols = []
        values = []
        for key, value in kwargs.items():
            cols.append(f"{key} = ?")
            values.append(value)
        values.append(path)
        with self.lock:
            conn = self._connect()
            conn.execute(
                f"UPDATE files SET {', '.join(cols)} WHERE path = ?", values
            )
            conn.commit()
            conn.close()

    def read_data(self, path, size, offset):
        with self.lock:
            conn = self._connect()
            try:
                row = conn.execute("SELECT id, size FROM files WHERE path=?", (path,)).fetchone()
                length = max(0, min(size, row["size"] - offset))
                result = bytearray(length)
                end = offset + length
                chunks = conn.execute(
                    "SELECT chunk_index, data FROM file_data WHERE file_id=? AND chunk_index BETWEEN ? AND ?",
                    (row["id"], offset // CHUNK, (end - 1) // CHUNK),
                )
                for index, blob in chunks:
                    start = index * CHUNK
                    left, right = max(offset, start), min(end, start + len(blob))
                    if left < right:
                        result[left-offset:right-offset] = blob[left-start:right-start]
                return bytes(result)
            finally:
                conn.close()

    def write_data(self, path, data, offset):
        with self.lock:
            conn = self._connect()
            try:
                with conn:
                    file_id = conn.execute("SELECT id FROM files WHERE path=?", (path,)).fetchone()[0]
                    copied = 0
                    while copied < len(data):
                        index, pos = divmod(offset + copied, CHUNK)
                        count = min(CHUNK - pos, len(data) - copied)
                        row = conn.execute("SELECT data FROM file_data WHERE file_id=? AND chunk_index=?",
                                           (file_id, index)).fetchone()
                        chunk = bytearray(row[0] if row else b"")
                        chunk.extend(bytes(max(0, pos + count - len(chunk))))
                        chunk[pos:pos + count] = data[copied:copied + count]
                        conn.execute("INSERT OR REPLACE INTO file_data VALUES (?,?,?)", (file_id, index, chunk))
                        copied += count
                    if copied:
                        now = time.time()
                        conn.execute("UPDATE files SET size=max(size,?),mtime=?,ctime=? WHERE id=?",
                                     (offset + copied, now, now, file_id))
            finally:
                conn.close()

    def truncate(self, path, length):
        with self.lock:
            conn = self._connect()
            try:
                with conn:
                    file_id = conn.execute("SELECT id FROM files WHERE path=?", (path,)).fetchone()[0]
                    index, tail = divmod(length, CHUNK)
                    conn.execute("DELETE FROM file_data WHERE file_id=? AND chunk_index>=?",
                                 (file_id, index + bool(tail)))
                    if tail:
                        conn.execute("UPDATE file_data SET data=substr(data,1,?) WHERE file_id=? AND chunk_index=?",
                                     (tail, file_id, index))
                    now = time.time()
                    conn.execute("UPDATE files SET size=?,mtime=?,ctime=? WHERE id=?", (length, now, now, file_id))
            finally:
                conn.close()

    def rename(self, old, new):
        with self.lock:
            conn = self._connect()
            conn.execute("DELETE FROM files WHERE path=?", (new,))
            conn.execute("UPDATE files SET path = ? WHERE path = ?", (new, old))
            children = conn.execute(
                "SELECT path FROM files WHERE substr(path,1,length(?)) = ?",
                (old + "/", old + "/"),
            ).fetchall()
            for child in children:
                new_child = new + child["path"][len(old) :]
                conn.execute(
                    "UPDATE files SET path = ? WHERE path = ?",
                    (new_child, child["path"]),
                )
            conn.commit()
            conn.close()

    def count_children(self, path):
        return len(self.list_children(path))
