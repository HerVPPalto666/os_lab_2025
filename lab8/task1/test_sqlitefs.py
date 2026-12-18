import errno
import os
import stat
import tempfile
import sqlite3
import unittest

from database import Database
from sqlitefs import SQLiteFS


class TestSQLiteFS(unittest.TestCase):
    def setUp(self):
        self.temp_db = tempfile.NamedTemporaryFile(delete=False)
        self.temp_db.close()
        self.db = Database(self.temp_db.name)
        self.fs = SQLiteFS(self.db)

    def tearDown(self):
        os.unlink(self.temp_db.name)

    def test_root_exists(self):
        attr = self.fs.getattr("/")
        self.assertTrue(stat.S_ISDIR(attr["st_mode"]))

    def test_create_file(self):
        self.fs.create("/test.txt", 0o644)
        attr = self.fs.getattr("/test.txt")
        self.assertTrue(stat.S_ISREG(attr["st_mode"]))

    def test_write_read(self):
        self.fs.create("/data.bin", 0o644)
        written = self.fs.write("/data.bin", b"hello fuse", 0, None)
        self.assertEqual(written, 10)
        data = self.fs.read("/data.bin", 100, 0, None)
        self.assertEqual(data, b"hello fuse")

    def test_unlink(self):
        self.fs.create("/tmp.txt", 0o644)
        self.fs.unlink("/tmp.txt")
        with self.assertRaises(Exception):
            self.fs.getattr("/tmp.txt")

    def test_mkdir_readdir_rmdir(self):
        self.fs.mkdir("/mydir", 0o755)
        self.fs.create("/mydir/a.txt", 0o644)
        names = self.fs.readdir("/mydir", None)
        self.assertIn("a.txt", names)
        self.fs.unlink("/mydir/a.txt")
        self.fs.rmdir("/mydir")
        with self.assertRaises(Exception):
            self.fs.getattr("/mydir")

    def test_chmod_chown(self):
        self.fs.create("/perms.txt", 0o644)
        self.fs.chmod("/perms.txt", 0o600)
        attr = self.fs.getattr("/perms.txt")
        self.assertEqual(attr["st_mode"] & 0o777, 0o600)
        self.fs.chown("/perms.txt", 1234, 5678)
        attr = self.fs.getattr("/perms.txt")
        self.assertEqual(attr["st_uid"], 1234)
        self.assertEqual(attr["st_gid"], 5678)

    def test_truncate_rename(self):
        self.fs.create("/old.txt", 0o644)
        self.fs.write("/old.txt", b"1234567890", 0, None)
        self.fs.truncate("/old.txt", 4)
        self.assertEqual(self.fs.read("/old.txt", 100, 0, None), b"1234")
        self.fs.rename("/old.txt", "/new.txt")
        attr = self.fs.getattr("/new.txt")
        self.assertEqual(attr["st_size"], 4)

    def test_utimens(self):
        self.fs.create("/t.txt", 0o644)
        self.fs.utimens("/t.txt", (100.0, 200.0))
        attr = self.fs.getattr("/t.txt")
        self.assertEqual(attr["st_atime"], 100.0)
        self.assertEqual(attr["st_mtime"], 200.0)

    def test_chunks_and_sparse_truncate(self):
        self.fs.create("/chunks", 0o600)
        self.fs.write("/chunks", b"abcd", 4094, None)
        self.fs.write("/chunks", b"!", 16384, None)
        self.assertEqual(self.fs.read("/chunks", 8, 4092, None), bytes(2) + b"abcd" + bytes(2))
        with sqlite3.connect(self.temp_db.name) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM file_data").fetchone()[0], 3)
        self.fs.truncate("/chunks", 4095)
        self.fs.truncate("/chunks", 16385)
        self.assertEqual(self.fs.read("/chunks", 5, 4094, None), b"a" + bytes(4))
        self.assertEqual(self.fs.read("/chunks", 20, 20000, None), b"")
        self.fs.truncate("/chunks", 0)
        self.assertEqual(self.fs.getattr("/chunks")["st_size"], 0)

    def test_legacy_blob_conversion(self):
        self.fs.create("/legacy", 0o600)
        data = b"x" * 4100
        with sqlite3.connect(self.temp_db.name) as conn:
            conn.execute("DROP TABLE file_data")
            conn.execute("CREATE TABLE file_data(file_id INTEGER PRIMARY KEY, data BLOB)")
            conn.execute("INSERT INTO file_data SELECT id,? FROM files WHERE path='/legacy'", (data,))
            conn.execute("UPDATE files SET size=? WHERE path='/legacy'", (len(data),))
        fs = SQLiteFS(Database(self.temp_db.name))
        self.assertEqual(fs.read("/legacy", len(data), 0, None), data)

    def test_directory_errors_and_replace(self):
        self.fs.mkdir("/a%[t]", 0o755)
        self.fs.create("/a%[t]/item", 0o600)
        self.assertIn("item", self.fs.readdir("/a%[t]", None))
        with self.assertRaises(OSError) as exc:
            self.fs.rmdir("/a%[t]")
        self.assertEqual(exc.exception.errno, errno.ENOTEMPTY)
        self.fs.rename("/a%[t]", "/dir")
        self.fs.create("/previous", 0o600)
        self.fs.write("/dir/item", b"new", 0, None)
        self.fs.rename("/dir/item", "/previous")
        self.assertEqual(self.fs.read("/previous", 3, 0, None), b"new")
        with self.assertRaises(OSError) as exc:
            self.fs.create("/previous/child", 0o600)
        self.assertEqual(exc.exception.errno, errno.ENOTDIR)
        with self.assertRaises(OSError) as exc:
            self.fs.unlink("/dir")
        self.assertEqual(exc.exception.errno, errno.EISDIR)

    def test_persistence(self):
        self.fs.create("/persist.txt", 0o644)
        self.fs.write("/persist.txt", b"keep", 0, None)
        fs2 = SQLiteFS(Database(self.temp_db.name))
        data = fs2.read("/persist.txt", 100, 0, None)
        self.assertEqual(data, b"keep")


if __name__ == "__main__":
    unittest.main()
