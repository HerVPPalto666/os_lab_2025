# Отчёт по заданию 2: Benchmark S3 решений

## 1. Цель работы

Сравнить производительность доступа к данным через локальную ФС (baseline), native S3 API (boto3 + MinIO) и FUSE-монтирования (s3fs/goofys при наличии mount).

## 2. Методология

Нагрузки:
- Sequential write/read (~1 MB файлы)
- Random I/O (4 KB блоки)
- Small files (4 KB create/read/delete)

Метрики: throughput MB/s, IOPS, latency avg/p95/p99.

Стенд: локальный Linux, MinIO в Docker (`task2/docker-compose.yml`), Python benchmark framework в `benchmark/`.

Примечание: если `docker pull minio/minio` недоступен (registry/firewall), бенчмарк запускается с `--skip-s3` по local-fs; native S3 и s3fs/goofys подключаются при доступном MinIO и mount-точках (`--s3fs-mount`, `--goofys-mount`).

## 3. Результаты

Сырые данные: `results/raw_results.json`.  
Графики: `results/throughput.png`, `results/latency.png`.

Ожидаемый порядок (типично):
1. local-fs — максимум throughput / минимум latency
2. native-s3 (boto3) — ниже из-за HTTP/сериализации
3. s3fs/goofys — дополнительный overhead FUSE + кэш/метаданные

## 4. Анализ

FUSE добавляет контекстные переключения и преобразования path→object. Native API выгоднее для больших последовательных объектов. Small files сильнее страдают на object storage из-за per-object overhead.

## 5. Рекомендации

- Интерактивный POSIX-доступ к S3: s3fs/goofys
- Высокий throughput batch/backup: native boto3/SDK
- Latency-critical hot data: локальный диск / HOT tier (см. задание 3)
