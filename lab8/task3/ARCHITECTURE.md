# Architecture: Hybrid Storage for TechData Solutions

## 1. Executive Summary

Решение трёхуровневого гибридного хранилища для медиа-компании TechData Solutions (500+ TB видеоконтента). Активные проекты хранятся на локальном HOT-томе, недавние данные — в MinIO через s3fs (WARM), архивы — в COLD-симуляции. Менеджер `HybridStorageManager` автоматически demote/promote файлы по политике доступа.

## 2. Бизнес-требования

| Класс данных | Доля | SLA latency | Доступ |
|---|---|---|---|
| Активные проекты | 10% | < 10 мс | 24/7 |
| Недавние проекты | 30% | < 100 мс | ежедневно |
| Архивы | 60% | часы | редко |

Цель: минимизировать TCO при сохранении SLA.

## 3. Архитектура решения

```
App (HybridStorageManager)
 ├── HOT  : Docker volume (local SSD emulation)
 ├── WARM  : s3fs -> MinIO bucket hybrid-storage
 └── COLD : local volume (Glacier simulation)
```

Компоненты docker-compose:
- `minio` — S3-совместимое объектное хранилище
- `s3fs` — FUSE-монтирование bucket в `/mnt/s3`
- `app` — CLI put/get/status/migrate

## 4. Политики миграции

- HOT -> WARM: нет доступа дольше `HOT_TO_WARM_SEC` (по умолчанию 7 дней; в демо 5 сек)
- WARM -> COLD: нет доступа дольше `WARM_TO_COLD_SEC` (по умолчанию 30 дней; в демо 10 сек)
- При `get` файл автоматически promote на HOT

## 5. Экономический анализ (TCO, упрощённо)

| Tier | Ориентир $/TB-мес | Объём (из 500 TB) | Стоимость/мес |
|---|---|---|---|
| HOT SSD | 80 | 50 TB | 4000 |
| WARM object | 20 | 150 TB | 3000 |
| COLD archive | 4 | 300 TB | 1200 |
| **Итого** | | 500 TB | **8200** |

Альтернатива «всё на SSD»: 500 * 80 = 40000 $/мес. Экономия ~5x.

## 6. План внедрения

1. PoC на Docker (эта лабораторная)
2. Пилот на 10 TB активных проектов
3. Подключение production MinIO/S3 + мониторинг latency
4. Автоматические политики lifecycle + алерты
5. Полный rollout и аудит стоимости

## 7. Демонстрация

```bash
cd lab8/task3
docker compose up -d --build
docker compose run --rm app
# put demo.txt hello
# get demo.txt
# status
# migrate
```
