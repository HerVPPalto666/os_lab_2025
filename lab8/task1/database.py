import sqlite3
import threading
import time
import os
import stat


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
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS file_data (
                    file_id INTEGER PRIMARY KEY,
                    data BLOB NOT NULL,
                    FOREIGN KEY(file_id) REFERENCES files(id) ON DELETE CASCADE
                )
                """
            )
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
            if path == "/":
                rows = conn.execute(
                    "SELECT path FROM files WHERE path GLOB '/*' AND path NOT GLOB '/*/*' AND path != '/'"
                ).fetchall()
            else:
                base = path.rstrip("/")
                rows = conn.execute(
                    "SELECT path FROM files WHERE path GLOB ? AND path NOT GLOB ?",
                    (base + "/*", base + "/*/*"),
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
            if not is_dir:
                file_id = conn.execute(
                    "SELECT id FROM files WHERE path = ?", (path,)
                ).fetchone()["id"]
                conn.execute(
                    "INSERT INTO file_data (file_id, data) VALUES (?, ?)",
                    (file_id, b""),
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

    def read_data(self, path):
        with self.lock:
            conn = self._connect()
            row = conn.execute(
                """
                SELECT file_data.data FROM file_data
                JOIN files ON files.id = file_data.file_id
                WHERE files.path = ?
                """,
                (path,),
            ).fetchone()
            conn.close()
            return bytes(row["data"]) if row else b""

    def write_data(self, path, data):
        now = time.time()
        with self.lock:
            conn = self._connect()
            row = conn.execute(
                "SELECT id FROM files WHERE path = ?", (path,)
            ).fetchone()
            if row is None:
                conn.close()
                return False
            file_id = row["id"]
            existing = conn.execute(
                "SELECT file_id FROM file_data WHERE file_id = ?", (file_id,)
            ).fetchone()
            if existing:
                conn.execute(
                    "UPDATE file_data SET data = ? WHERE file_id = ?",
                    (data, file_id),
                )
            else:
                conn.execute(
                    "INSERT INTO file_data (file_id, data) VALUES (?, ?)",
                    (file_id, data),
                )
            conn.execute(
                "UPDATE files SET size = ?, mtime = ?, ctime = ? WHERE id = ?",
                (len(data), now, now, file_id),
            )
            conn.commit()
            conn.close()
            return True

    def rename(self, old, new):
        with self.lock:
            conn = self._connect()
            conn.execute("UPDATE files SET path = ? WHERE path = ?", (new, old))
            children = conn.execute(
                "SELECT path FROM files WHERE path LIKE ?",
                (old.rstrip("/") + "/%",),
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
        with self.lock:
            conn = self._connect()
            if path == "/":
                row = conn.execute(
                    "SELECT COUNT(*) AS c FROM files WHERE path GLOB '/*' AND path NOT GLOB '/*/*' AND path != '/'"
                ).fetchone()
            else:
                base = path.rstrip("/")
                row = conn.execute(
                    "SELECT COUNT(*) AS c FROM files WHERE path GLOB ? AND path NOT GLOB ?",
                    (base + "/*", base + "/*/*"),
                ).fetchone()
            conn.close()
            return row["c"]
