# Lab 8 — FUSE / S3 benchmark / Hybrid storage

Структура:

- `task1/` — SQLite FUSE (`database.py`, `sqlitefs.py`, тесты)
- `task2/` — benchmark framework + MinIO compose + отчёт
- `task3/` — hybrid storage PoC (docker-compose, ARCHITECTURE.md)
- `commands.txt` — команды для Arch и Ubuntu
- `requirements.txt` — Python зависимости

Быстрый старт:

```bash
cd lab8
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cd task1 && ../.venv/bin/python test_sqlitefs.py
```
