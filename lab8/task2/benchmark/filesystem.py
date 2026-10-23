import os
import random
from pathlib import Path

from .base import BenchmarkBase


class FilesystemSequentialWrite(BenchmarkBase):
    def __init__(self, root: str, size: int = 1024 * 1024):
        super().__init__(f"fs-seq-write:{Path(root).name}")
        self.root = Path(root)
        self.size = size
        self.index = 0
        self.payload = os.urandom(size)

    def setup(self):
        self.root.mkdir(parents=True, exist_ok=True)
        self.index = 0

    def run_iteration(self) -> float:
        path = self.root / f"seq_w_{self.index}.bin"
        path.write_bytes(self.payload)
        self.index += 1
        return float(self.size)

    def cleanup(self):
        for path in self.root.glob("seq_w_*.bin"):
            path.unlink(missing_ok=True)


class FilesystemSequentialRead(BenchmarkBase):
    def __init__(self, root: str, size: int = 1024 * 1024, files: int = 20):
        super().__init__(f"fs-seq-read:{Path(root).name}")
        self.root = Path(root)
        self.size = size
        self.files = files
        self.index = 0
        self.payload = os.urandom(size)

    def setup(self):
        self.root.mkdir(parents=True, exist_ok=True)
        for i in range(self.files):
            (self.root / f"seq_r_{i}.bin").write_bytes(self.payload)
        self.index = 0

    def run_iteration(self) -> float:
        path = self.root / f"seq_r_{self.index % self.files}.bin"
        data = path.read_bytes()
        self.index += 1
        return float(len(data))

    def cleanup(self):
        for path in self.root.glob("seq_r_*.bin"):
            path.unlink(missing_ok=True)


class FilesystemRandomIO(BenchmarkBase):
    def __init__(self, root: str, block: int = 4096, file_size: int = 1024 * 1024):
        super().__init__(f"fs-random-io:{Path(root).name}")
        self.root = Path(root)
        self.block = block
        self.file_size = file_size
        self.path = self.root / "random.bin"
        self.payload = os.urandom(block)

    def setup(self):
        self.root.mkdir(parents=True, exist_ok=True)
        self.path.write_bytes(os.urandom(self.file_size))

    def run_iteration(self) -> float:
        offset = random.randrange(0, self.file_size - self.block)
        with open(self.path, "r+b") as fh:
            fh.seek(offset)
            fh.write(self.payload)
            fh.seek(offset)
            fh.read(self.block)
        return float(self.block * 2)

    def cleanup(self):
        self.path.unlink(missing_ok=True)


class FilesystemSmallFiles(BenchmarkBase):
    def __init__(self, root: str, size: int = 4096):
        super().__init__(f"fs-small-files:{Path(root).name}")
        self.root = Path(root)
        self.size = size
        self.index = 0
        self.payload = os.urandom(size)

    def setup(self):
        self.root.mkdir(parents=True, exist_ok=True)
        self.index = 0

    def run_iteration(self) -> float:
        path = self.root / f"small_{self.index}.bin"
        path.write_bytes(self.payload)
        data = path.read_bytes()
        path.unlink()
        self.index += 1
        return float(len(data))

    def cleanup(self):
        for path in self.root.glob("small_*.bin"):
            path.unlink(missing_ok=True)
