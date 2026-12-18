#!/usr/bin/env python3
import argparse
import errno
import os
import stat
import time

from fuse import FUSE, FuseOSError, Operations

from database import Database


class SQLiteFS(Operations):
    def __init__(self, database):
        self.db = database
        self.fd = 0
        self._ensure_root()

    def _ensure_root(self):
        if self.db.get_file("/") is None:
            mode = stat.S_IFDIR | 0o755
            self.db.create_file("/", mode, os.getuid(), os.getgid(), is_dir=True)

    def _entry(self, path):
        row = self.db.get_file(path)
        if row is None:
            raise FuseOSError(errno.ENOENT)
        return row

    def _directory(self, path):
        if not stat.S_ISDIR(self._entry(path)["mode"]):
            raise FuseOSError(errno.ENOTDIR)

    def _regular(self, path):
        if stat.S_ISDIR(self._entry(path)["mode"]):
            raise FuseOSError(errno.EISDIR)

    def getattr(self, path, fh=None):
        row = self._entry(path)
        return {
            "st_mode": row["mode"],
            "st_nlink": row["nlink"],
            "st_uid": row["uid"],
            "st_gid": row["gid"],
            "st_size": row["size"],
            "st_atime": row["atime"],
            "st_mtime": row["mtime"],
            "st_ctime": row["ctime"],
        }

    def readdir(self, path, fh):
        self._directory(path)
        return [".", ".."] + self.db.list_children(path)

    def create(self, path, mode, fi=None):
        if self.db.get_file(path) is not None:
            raise FuseOSError(errno.EEXIST)
        parent = os.path.dirname(path) or "/"
        self._directory(parent)
        self.db.create_file(
            path, stat.S_IFREG | (mode & 0o777), os.getuid(), os.getgid(), is_dir=False
        )
        self.fd += 1
        return self.fd

    def open(self, path, flags):
        self._regular(path)
        self.fd += 1
        return self.fd

    def read(self, path, size, offset, fh):
        self._regular(path)
        data = self.db.read_data(path, size, offset)
        self.db.update_attrs(path, atime=time.time())
        return data

    def write(self, path, data, offset, fh):
        self._regular(path)
        self.db.write_data(path, data, offset)
        return len(data)

    def truncate(self, path, length, fh=None):
        self._regular(path)
        self.db.truncate(path, length)

    def unlink(self, path):
        row = self._entry(path)
        if stat.S_ISDIR(row["mode"]):
            raise FuseOSError(errno.EISDIR)
        self.db.delete_file(path)

    def mkdir(self, path, mode):
        if self.db.get_file(path) is not None:
            raise FuseOSError(errno.EEXIST)
        parent = os.path.dirname(path) or "/"
        self._directory(parent)
        self.db.create_file(
            path, stat.S_IFDIR | (mode & 0o777), os.getuid(), os.getgid(), is_dir=True
        )

    def rmdir(self, path):
        row = self._entry(path)
        if not stat.S_ISDIR(row["mode"]):
            raise FuseOSError(errno.ENOTDIR)
        if path == "/":
            raise FuseOSError(errno.EBUSY)
        if self.db.count_children(path) > 0:
            raise FuseOSError(errno.ENOTEMPTY)
        self.db.delete_file(path)

    def chmod(self, path, mode):
        row = self._entry(path)
        new_mode = (row["mode"] & ~0o777) | (mode & 0o777)
        self.db.update_attrs(path, mode=new_mode, ctime=time.time())

    def chown(self, path, uid, gid):
        row = self._entry(path)
        updates = {"ctime": time.time()}
        if uid != -1:
            updates["uid"] = uid
        if gid != -1:
            updates["gid"] = gid
        self.db.update_attrs(path, **updates)

    def rename(self, old, new):
        source = self._entry(old)
        if old == new:
            return
        if "/" in (old, new):
            raise FuseOSError(errno.EBUSY)
        self._directory(os.path.dirname(new) or "/")
        if new.startswith(old + "/"):
            raise FuseOSError(errno.EINVAL)
        target = self.db.get_file(new)
        if target:
            if stat.S_ISDIR(source["mode"]):
                self._directory(new)
                if self.db.count_children(new):
                    raise FuseOSError(errno.ENOTEMPTY)
            else:
                self._regular(new)
        self.db.rename(old, new)

    def utimens(self, path, times=None):
        row = self._entry(path)
        now = time.time()
        if times is None:
            atime, mtime = now, now
        else:
            atime, mtime = times
        self.db.update_attrs(path, atime=atime, mtime=mtime, ctime=now)


def main():
    parser = argparse.ArgumentParser(description="SQLite FUSE filesystem")
    parser.add_argument("mountpoint")
    parser.add_argument("--database", default="sqlitefs.db")
    parser.add_argument("--foreground", action="store_true")
    args = parser.parse_args()

    os.makedirs(args.mountpoint, exist_ok=True)
    db = Database(args.database)
    fs = SQLiteFS(db)
    FUSE(fs, args.mountpoint, foreground=args.foreground, nothreads=True, default_permissions=True)


if __name__ == "__main__":
    main()
