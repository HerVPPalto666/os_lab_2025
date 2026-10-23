# Отчёт по заданию 1: SQLite FUSE

## Цель

Реализовать FUSE-файловую систему с хранением метаданных и содержимого в SQLite.

## Реализация

- `database.py` — таблицы `files` / `file_data`, потокобезопасный доступ
- `sqlitefs.py` — Operations: getattr, readdir, create, read, write, unlink, mkdir, rmdir, chmod, chown, rename, truncate, utimens
- `test_sqlitefs.py` — unit-тесты операций и персистентности

## Тестирование

```bash
cd lab8/task1
../../.venv/bin/python test_sqlitefs.py
```

Монтирование:

```bash
mkdir -p /tmp/sqlitefs_mnt
../../.venv/bin/python sqlitefs.py /tmp/sqlitefs_mnt --database test.db --foreground
# в другом терминале: echo hi > /tmp/sqlitefs_mnt/a.txt && cat /tmp/sqlitefs_mnt/a.txt
fusermount -u /tmp/sqlitefs_mnt
```

## Выводы

Данные переживают перезапуск процесса (SQLite). Базовые POSIX-операции покрыты тестами.
