from .base import Storage


class Filesystem(Storage):
    def __init__(self, root):
        self.root = root

    def write(self, name, data):
        (self.root / name).write_bytes(data)

    def read(self, name, offset=0, size=None):
        with (self.root / name).open("rb") as stream:
            stream.seek(offset)
            return stream.read() if size is None else stream.read(size)

    def delete(self, name):
        (self.root / name).unlink()
