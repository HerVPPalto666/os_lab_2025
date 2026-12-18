# Лабораторная работа № 8. FUSE и гибридное хранение

**ПИН-33 · Чукин Денис, Пудов Иван, Какунов Максим**

| Часть | Что показываем | Материалы |
|---|---|---|
| 1 | SQLiteFS хранит байты чанками. Обычный файл переживает размонтирование и повторный запуск. | [Реализация и тестирование](task1/report.md) |
| 2 | Один и тот же тест обращается к локальному диску контейнера, s3fs, goofys и boto3. | [Измерения и выводы](task2/report.md) |
| 3 | Таймер переносит файл из HOT через настоящий бакет MinIO в COLD. Чтение возвращает его в HOT. | [Архитектура и экономика](task3/ARCHITECTURE.md) |

## Запуск в GitHub Codespaces

На странице репозитория выберите ветку **develop**. Через **Code → Codespaces → … → New with options** выберите конфигурацию **ОС — ЛР8 (Docker и FUSE)** и машину x86-64. Откройте терминал. В этой конфигурации Docker работает внутри dev container, а учебные сервисы получают устройство FUSE. Если используете существующий Codespace, сначала проверьте доступность Docker Compose и устройства.

Из корня репозитория скопируйте команды по порядку. Первая сборка скачивает зависимости и компилирует фиксированный релиз MinIO. Её лучше выполнить до защиты. Следующие запуски используют собранные образы.

```bash
cd "$(git rev-parse --show-toplevel)/lab8"
docker compose version
ls -l /dev/fuse
docker compose -f task2/docker-compose.yml build

# 1. Тесты, покрытие, запись в смонтированную ФС и чтение после перемонтирования
docker compose -f task2/docker-compose.yml run --rm --no-deps lab sqlite-demo.sh

# 2. MinIO, оба FUSE-драйвера, полный замер и построение графиков
docker compose -f task2/docker-compose.yml run --rm lab
docker compose -f task2/docker-compose.yml down

# 3. Проверка полного жизненного цикла с независимым чтением из MinIO
docker compose -f task3/docker-compose.yml run --rm app bash -ec 'mount-s3.sh hybrid-storage && python /lab/task3/app/demo.py'

# Интерактивная защита: put demo.txt Привет, затем status, metrics, get demo.txt, quit
docker compose -f task3/docker-compose.yml run --rm app
docker compose -f task3/docker-compose.yml down
```

Команда `down` освобождает порт и сохраняет тома. Запускайте один экземпляр менеджера на комплект томов. Консоль MinIO открывается через **Ports → 9001** с приватной видимостью. Учётные данные локального учебного сервера — `minioadmin` / `minioadmin123`. Внутри сети Compose API доступен по `http://minio:9000`. У заданий 2 и 3 отдельные бакеты и тома.

В [commands.txt](commands.txt) есть команды ручной проверки. Исходное задание приведено в [методичке](FUSE_Lab_Guide.docx). Измерения в репозитории получены в локальном Docker на Linux. Повторный запуск в Codespaces записывает результаты именно этой машины.
