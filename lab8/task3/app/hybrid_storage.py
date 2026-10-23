#!/usr/bin/env python3
import os
import shutil
import time
import hashlib
import json
from dataclasses import dataclass, asdict
from enum import Enum
from typing import Optional, Dict
from pathlib import Path


class StorageTier(Enum):
    HOT = "hot"
    WARM = "warm"
    COLD = "cold"


@dataclass
class FileMetadata:
    filename: str
    tier: str
    size: int
    created_at: float
    last_accessed: float
    access_count: int
    checksum: str


class HybridStorageManager:
    def __init__(
        self,
        hot_path: str,
        warm_path: str,
        cold_path: str,
        hot_to_warm_sec: float = 7 * 86400,
        warm_to_cold_sec: float = 30 * 86400,
        meta_path: str = None,
    ):
        self.paths = {
            StorageTier.HOT: Path(hot_path),
            StorageTier.WARM: Path(warm_path),
            StorageTier.COLD: Path(cold_path),
        }
        self.hot_to_warm_sec = hot_to_warm_sec
        self.warm_to_cold_sec = warm_to_cold_sec
        self.meta_path = Path(meta_path) if meta_path else self.paths[StorageTier.HOT] / "metadata.json"
        self.metadata: Dict[str, FileMetadata] = {}
        self._ensure_dirs()
        self._load_meta()

    def _ensure_dirs(self):
        for path in self.paths.values():
            path.mkdir(parents=True, exist_ok=True)

    def _load_meta(self):
        if self.meta_path.exists():
            raw = json.loads(self.meta_path.read_text())
            self.metadata = {k: FileMetadata(**v) for k, v in raw.items()}

    def _save_meta(self):
        payload = {k: asdict(v) for k, v in self.metadata.items()}
        self.meta_path.write_text(json.dumps(payload, indent=2))

    def put(self, filename: str, data: bytes) -> FileMetadata:
        path = self.paths[StorageTier.HOT] / filename
        path.write_bytes(data)
        meta = FileMetadata(
            filename=filename,
            tier=StorageTier.HOT.value,
            size=len(data),
            created_at=time.time(),
            last_accessed=time.time(),
            access_count=1,
            checksum=hashlib.md5(data).hexdigest(),
        )
        self.metadata[filename] = meta
        self._save_meta()
        return meta

    def get(self, filename: str) -> Optional[bytes]:
        if filename not in self.metadata:
            return None
        meta = self.metadata[filename]
        tier = StorageTier(meta.tier)
        if tier != StorageTier.HOT:
            self._promote(filename)
            tier = StorageTier.HOT
        path = self.paths[tier] / filename
        meta.last_accessed = time.time()
        meta.access_count += 1
        self._save_meta()
        return path.read_bytes()

    def status(self) -> Dict[str, dict]:
        return {name: asdict(meta) for name, meta in self.metadata.items()}

    def _move(self, filename: str, src: StorageTier, dst: StorageTier):
        src_path = self.paths[src] / filename
        dst_path = self.paths[dst] / filename
        shutil.move(str(src_path), str(dst_path))
        self.metadata[filename].tier = dst.value
        self._save_meta()

    def _promote(self, filename: str):
        meta = self.metadata[filename]
        current = StorageTier(meta.tier)
        if current == StorageTier.HOT:
            return
        self._move(filename, current, StorageTier.HOT)

    def _demote(self, filename: str, target: StorageTier):
        meta = self.metadata[filename]
        current = StorageTier(meta.tier)
        if current == target:
            return
        self._move(filename, current, target)

    def migrate(self):
        now = time.time()
        for filename, meta in list(self.metadata.items()):
            age = now - meta.last_accessed
            tier = StorageTier(meta.tier)
            if tier == StorageTier.HOT and age > self.hot_to_warm_sec:
                self._demote(filename, StorageTier.WARM)
            elif tier == StorageTier.WARM and age > self.warm_to_cold_sec:
                self._demote(filename, StorageTier.COLD)


def main():
    hot = os.environ.get("HOT_PATH", "/data/hot")
    warm = os.environ.get("WARM_PATH", "/data/warm")
    cold = os.environ.get("COLD_PATH", "/data/cold")
    hot_age = float(os.environ.get("HOT_TO_WARM_SEC", str(7 * 86400)))
    warm_age = float(os.environ.get("WARM_TO_COLD_SEC", str(30 * 86400)))
    mgr = HybridStorageManager(hot, warm, cold, hot_age, warm_age)

    print("Hybrid Storage CLI. Commands: put <name> <text>, get <name>, status, migrate, quit")
    while True:
        try:
            line = input("> ").strip()
        except EOFError:
            break
        if not line:
            continue
        parts = line.split(" ", 2)
        cmd = parts[0].lower()
        if cmd == "quit":
            break
        if cmd == "put" and len(parts) >= 3:
            meta = mgr.put(parts[1], parts[2].encode())
            print(meta)
        elif cmd == "get" and len(parts) >= 2:
            data = mgr.get(parts[1])
            print(data.decode() if data is not None else "NOT FOUND")
        elif cmd == "status":
            print(json.dumps(mgr.status(), indent=2))
        elif cmd == "migrate":
            mgr.migrate()
            print(json.dumps(mgr.status(), indent=2))
        else:
            print("Unknown command")


if __name__ == "__main__":
    main()
