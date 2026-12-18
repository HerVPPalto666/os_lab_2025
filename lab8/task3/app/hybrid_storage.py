#!/usr/bin/env python3
"""Демонстрационное хранилище с одним процессом-владельцем метаданных."""
import hashlib
import json
import os
import queue
import sys
import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path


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
    def __init__(self, hot_path, warm_path, cold_path, hot_to_warm_sec=7 * 86400,
                 warm_to_cold_sec=30 * 86400, meta_path=None):
        self.paths = dict(hot=Path(hot_path), warm=Path(warm_path), cold=Path(cold_path))
        for path in self.paths.values():
            path.mkdir(parents=True, exist_ok=True)
        self.hot_age = hot_to_warm_sec
        self.cold_age = warm_to_cold_sec
        self.meta_path = Path(meta_path) if meta_path else self.paths["hot"] / "metadata.json"
        raw = json.loads(self.meta_path.read_text()) if self.meta_path.exists() else {}
        self.metadata = {name: FileMetadata(**record) for name, record in raw.items()}
        self.moves = 0

    def _save(self):
        temporary = self.meta_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.status(), indent=2))
        temporary.replace(self.meta_path)

    def put(self, filename, data):
        if not filename or Path(filename).name != filename or filename in {".", "..", "metadata.json", "metadata.tmp"}:
            raise ValueError("Укажите простое имя файла, например demo.txt")
        previous = self.metadata.get(filename)
        (self.paths["hot"] / filename).write_bytes(data)
        now = time.time()
        meta = FileMetadata(filename, "hot", len(data), now, now, 1, hashlib.sha256(data).hexdigest())
        self.metadata[filename] = meta
        self._save()
        if previous and previous.tier != "hot":
            (self.paths[previous.tier] / filename).unlink(missing_ok=True)
        return meta

    def _read(self, meta):
        data = (self.paths[meta.tier] / meta.filename).read_bytes()
        # Старые записи менеджера содержат MD5.
        digest = hashlib.md5 if len(meta.checksum) == 32 else hashlib.sha256
        if digest(data).hexdigest() != meta.checksum:
            raise IOError(f"Контрольная сумма {meta.filename} отличается")
        return data

    def _move(self, meta, tier, data):
        source = self.paths[meta.tier] / meta.filename
        target = self.paths[tier] / meta.filename
        target.write_bytes(data)
        if target.read_bytes() != data:
            raise IOError(f"Ошибка копирования {meta.filename}")
        previous = meta.tier
        meta.tier = tier
        try:
            self._save()
        except OSError:
            meta.tier = previous
            raise
        source.unlink()
        self.moves += 1
        print(f"Миграция {meta.filename}: {previous} -> {tier}", flush=True)

    def get(self, filename):
        meta = self.metadata.get(filename)
        if meta is None:
            return None
        data = self._read(meta)
        if meta.tier != "hot":
            self._move(meta, "hot", data)
        meta.last_accessed = time.time()
        meta.access_count += 1
        self._save()
        return data

    def status(self):
        return {name: asdict(meta) for name, meta in self.metadata.items()}

    def metrics(self):
        tiers = {tier: {"files": 0, "bytes": 0} for tier in self.paths}
        for item in self.metadata.values():
            tiers[item.tier]["files"] += 1
            tiers[item.tier]["bytes"] += item.size
        return {"moves_since_start": self.moves, "tiers": tiers}

    def migrate(self):
        now = time.time()
        for meta in self.metadata.values():
            age = now - meta.last_accessed
            if meta.tier == "hot" and age >= self.hot_age:
                self._move(meta, "warm", self._read(meta))
            elif meta.tier == "warm" and age >= self.cold_age:
                self._move(meta, "cold", self._read(meta))


def read_commands(commands):
    for line in sys.stdin:
        commands.put(line.strip())
    commands.put("quit")


def main():
    mgr = HybridStorageManager(
        os.getenv("HOT_PATH", "/data/hot"), os.getenv("WARM_PATH", "/data/warm"),
        os.getenv("COLD_PATH", "/data/cold"), float(os.getenv("HOT_TO_WARM_SEC", 7 * 86400)),
        float(os.getenv("WARM_TO_COLD_SEC", 30 * 86400)),
    )
    commands = queue.Queue()
    threading.Thread(target=read_commands, args=(commands,), daemon=True).start()
    print("Команды: put <имя> <текст>, get <имя>, status, metrics, migrate, quit", flush=True)
    next_check = time.monotonic() + 1
    while True:
        try:
            if time.monotonic() >= next_check:
                next_check = time.monotonic() + 1
                mgr.migrate()
            try:
                line = commands.get(timeout=max(0, next_check - time.monotonic()))
            except queue.Empty:
                continue
            args = line.split(maxsplit=2)
            if not args:
                continue
            if args == ["quit"]:
                return
            if args == ["migrate"]:
                mgr.migrate()
            elif args == ["metrics"]:
                print(json.dumps(mgr.metrics(), indent=2))
            elif args == ["status"]:
                print(json.dumps(mgr.status(), indent=2))
            elif args[0] == "put" and len(args) == 3:
                print(mgr.put(args[1], args[2].encode()))
            elif args[0] == "get" and len(args) == 2:
                data = mgr.get(args[1])
                print("Файл отсутствует" if data is None else data.decode())
            else:
                print("Проверьте команду и число аргументов")
        except (ValueError, OSError) as exc:
            print(f"Ошибка: {exc}", file=sys.stderr, flush=True)


if __name__ == "__main__":
    main()
