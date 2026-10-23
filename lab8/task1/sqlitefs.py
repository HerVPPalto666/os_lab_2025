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

    def getattr(self, path, fh=None):
        row = self.db.get_file(path)
        if row is None:
            raise FuseOSError(errno.ENOENT)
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
        if self.db.get_file(path) is None:
            raise FuseOSError(errno.ENOENT)
        return [".", ".."] + self.db.list_children(path)

    def create(self, path, mode, fi=None):
        if self.db.get_file(path) is not None:
            raise FuseOSError(errno.EEXIST)
        parent = os.path.dirname(path) or "/"
        if parent != "/" and self.db.get_file(parent) is None:
            raise FuseOSError(errno.ENOENT)
        self.db.create_file(
            path, stat.S_IFREG | (mode & 0o777), os.getuid(), os.getgid(), is_dir=False
        )
        self.fd += 1
        return self.fd

    def open(self, path, flags):
        if self.db.get_file(path) is None:
            raise FuseOSError(errno.ENOENT)
        self.fd += 1
        return self.fd

    def read(self, path, size, offset, fh):
        data = self.db.read_data(path)
        self.db.update_attrs(path, atime=time.time())
        return data[offset : offset + size]

    def write(self, path, data, offset, fh):
        current = bytearray(self.db.read_data(path))
        end = offset + len(data)
        if len(current) < end:
            current.extend(b"\x00" * (end - len(current)))
        current[offset:end] = data
        self.db.write_data(path, bytes(current))
        return len(data)

    def truncate(self, path, length, fh=None):
        current = self.db.read_data(path)
        if length < len(current):
            new_data = current[:length]
        else:
            new_data = current + b"\x00" * (length - len(current))
        self.db.write_data(path, new_data)

    def unlink(self, path):
        row = self.db.get_file(path)
        if row is None:
            raise FuseOSError(errno.ENOENT)
        if stat.S_ISDIR(row["mode"]):
            raise FuseOSError(errno.EISDIR)
        self.db.delete_file(path)

    def mkdir(self, path, mode):
        if self.db.get_file(path) is not None:
            raise FuseOSError(errno.EEXIST)
        parent = os.path.dirname(path) or "/"
        if parent != "/" and self.db.get_file(parent) is None:
            raise FuseOSError(errno.ENOENT)
        self.db.create_file(
            path, stat.S_IFDIR | (mode & 0o777), os.getuid(), os.getgid(), is_dir=True
        )

    def rmdir(self, path):
        row = self.db.get_file(path)
        if row is None:
            raise FuseOSError(errno.ENOENT)
        if not stat.S_ISDIR(row["mode"]):
            raise FuseOSError(errno.ENOTDIR)
        if path == "/":
            raise FuseOSError(errno.EBUSY)
        if self.db.count_children(path) > 0:
            raise FuseOSError(errno.ENOTEMPTY)
        self.db.delete_file(path)

    def chmod(self, path, mode):
        row = self.db.get_file(path)
        if row is None:
            raise FuseOSError(errno.ENOENT)
        new_mode = (row["mode"] & ~0o777) | (mode & 0o777)
        self.db.update_attrs(path, mode=new_mode, ctime=time.time())

    def chown(self, path, uid, gid):
        row = self.db.get_file(path)
        if row is None:
            raise FuseOSError(errno.ENOENT)
        updates = {"ctime": time.time()}
        if uid != -1:
            updates["uid"] = uid
        if gid != -1:
            updates["gid"] = gid
        self.db.update_attrs(path, **updates)

    def rename(self, old, new):
        if self.db.get_file(old) is None:
            raise FuseOSError(errno.ENOENT)
        if self.db.get_file(new) is not None:
            raise FuseOSError(errno.EEXIST)
        self.db.rename(old, new)

    def utimens(self, path, times=None):
        row = self.db.get_file(path)
        if row is None:
            raise FuseOSError(errno.ENOENT)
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
    FUSE(fs, args.mountpoint, foreground=args.foreground, allow_other=False)


if __name__ == "__main__":
    main()
